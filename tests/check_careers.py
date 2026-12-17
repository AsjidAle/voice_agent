"""Careers (app/careers.py, app/api/careers.py): /careers lists the open roles, each role has a page with JobPosting data
and an application form that works without JavaScript; a CV must really be a PDF or Word file of 5 MB at most; the same
email applying again for the same role updates the first application; robots and floods are turned away; what the
applicant typed is shown back safely; the platform admin lists, filters, updates, exports and deletes applications,
and nobody else can. Throwaway database; one PASS/FAIL line per check."""
import csv
import html
import io
import json
import os
import re
import sys
import tempfile

os.environ["MONGO_DB"] = "va_test_careers"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-careers-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1", PUBLIC_URL="https://reyoz.example",
                  TRUST_PROXY="1", CLIENT_IP_HEADER="x-test-ip")
sys.path.insert(0, os.getcwd())

from fastapi.testclient import TestClient  # noqa: E402
from app.services import careers as C
from app.models import db  # noqa: E402
from app.utils.auth import platform_admin  # noqa: E402
from app.main import app  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
db._client.drop_database("va_test_careers")
C.ensure_indexes()
client = TestClient(app)
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
DOCX = b"PK\x03\x04" + b"\x00" * 200


def form(**over):
    f = {"name": "Ayesha Khan", "email": "ayesha@example.com", "phone": "+92 300 1234567", "location": "Lahore, Pakistan",
         "experience": C.EXPERIENCE[1], "start": C.START[0], "linkedin": "https://www.linkedin.com/in/ayesha",
         "pay": "120,000", "pay_currency": "PKR", "answer": "I made 150 calls a day to US roofers and booked about 12 demos a week.",
         "message": "", "consent": "1"}
    f.update(over)
    return f


def send(slug, data, cv=("cv.pdf", PDF, "application/pdf"), ip="203.0.113.7"):
    files = {"cv": cv} if cv else None
    return client.post(f"/careers/{slug}", data=data, files=files, headers={"x-test-ip": ip}, follow_redirects=False)


# ---------- the pages ----------
r = client.get("/careers")
ok(r.status_code == 200 and all(html.escape(C.ROLES[s]["title"]) in r.text for s in C.open_roles()), "/careers lists every open role")
ok(all(C.ROLES[s]["type"] == "Full-time" for s in C.open_roles() if s != "sales-intern")
   and '"employmentType": "FULL_TIME"' in client.get("/careers/hr").text
   and '"employmentType": "INTERN"' in client.get("/careers/sales-intern").text,
   "every open role is full-time but the Sales Intern, which is an internship")
hidden = ("appointment-setter", "business-developer")
ok(not any(s in C.open_roles() or f'href="/careers/{s}"' in r.text or client.get(f"/careers/{s}").status_code != 404 for s in hidden)
   and "Appointment Setter" not in r.text and "Business Development Executive" not in r.text,
   "Appointment Setter and Business Development Executive are hidden for now")
ok("sales-intern" in C.open_roles() and 'href="/careers/sales-intern"' in r.text, "the Sales Intern role is open")
ok("frontend-developer" in C.open_roles() and C.ROLES["frontend-developer"]["team"] == "engineering"
   and "Frontend Developer" in r.text, "Frontend engineering role is open")
ok("People &amp; HR" in r.text, "HR has its own team on /careers")
ok("3 openings" in r.text, "roles with several openings say how many")
# the QA post split in two: one open, one hired for
ok(C.ROLES["software-qa"]["openings"] == 1
   and C.filled_roles() == ["sales-lead", "telephony-engineer", "full-stack-engineer", "devops-engineer", "software-qa-nov-2026"]
   and not any(s in C.open_roles() for s in ("software-qa-nov-2026", "telephony-engineer", "full-stack-engineer", "devops-engineer")),
   "Software QA is two posts (one open, one filled), and Sales Lead, Telephony Engineer, Full Stack Engineer, and DevOps Engineer are filled")
qsec = r.text[r.text.index('id="team-quality"'):]
qsec = qsec[:qsec.index("</section>")]
ok('id="filled"' not in r.text and 'class="jr filled" href="/careers/software-qa-nov-2026"' in qsec and "Posted" not in qsec
   and '<span>Full-time</span><span>Remote</span><span class="done">Filled</span>' in qsec
   and qsec.index('href="/careers/software-qa"') < qsec.index("software-qa-nov-2026") and "2 roles, 1 filled" in qsec,
   "/careers lists the filled QA post in the Quality team, after the open roles, with its tags and Filled (no posted date)")
esec = r.text[r.text.index('id="team-engineering"'):]
esec = esec[:esec.index("</section>")]
ok('class="jr filled" href="/careers/telephony-engineer"' in esec and 'class="jr filled" href="/careers/full-stack-engineer"' in esec
   and 'class="jr filled" href="/careers/devops-engineer"' in esec
   and esec.index('href="/careers/frontend-developer"') < esec.index("/careers/telephony-engineer")
   and esec.index('href="/careers/frontend-developer"') < esec.index("/careers/full-stack-engineer")
   and esec.index('href="/careers/frontend-developer"') < esec.index("/careers/devops-engineer")
   and '<span>Full-time</span><span>Remote</span><span class="done">Filled</span>' in esec
   and "1 role, 3 filled" in esec
   and send("telephony-engineer", form(email="telephony-late@example.com")).status_code == 404
   and send("full-stack-engineer", form(email="fullstack-late@example.com")).status_code == 404
   and send("devops-engineer", form(email="devops-late@example.com")).status_code == 404,
   "the Telephony, Full Stack, and DevOps Engineer roles are filled: listed after the open engineering role, with their tags and Filled, and closed to applications")
ssec = r.text[r.text.index('id="team-sales"'):]
ssec = ssec[:ssec.index("</section>")]
ok('class="jr filled" href="/careers/sales-lead"' in ssec and ssec.index('href="/careers/closer"') < ssec.index("/careers/sales-lead")
   and '<span>Full-time</span><span>On-site, Lahore</span><span class="done">Filled</span>' in ssec and "sales-lead" not in C.open_roles()
   and send("sales-lead", form(email="lead-late@example.com")).status_code == 404,
   "the Sales Lead role is filled: listed after the open sales roles, with its tags and Filled, and closed to applications")
ok(C.ROLES["software-qa-nov-2026"]["need"][0].startswith("8+ years") and C.ROLES["software-qa"]["need"][0].startswith("2+ years"),
   "the filled QA post asked for 8+ years; the open one asks for 2+")
f = client.get("/careers/software-qa-nov-2026")
fjobs = [x for x in (json.loads(y) for y in re.findall(r'<script type="application/ld\+json">(.*?)</script>', f.text, re.S))
         for x in (x if isinstance(x, list) else [x]) if x.get("@type") == "JobPosting"]
ok(f.status_code == 200 and "This role is filled" in f.text and "no longer taking applications for it" not in f.text and "Nov 27, 2026" in f.text and 'enctype="multipart/form-data"' not in f.text
   and 'href="#apply"' not in f.text and not fjobs and "noindex" in f.text,
   "the filled post's page says it's filled, has no form, no JobPosting and isn't indexed")
ok(send("software-qa-nov-2026", form(email="late@example.com")).status_code == 404, "nobody can apply for a filled role")
ok(all("All open roles" not in client.get(f"/careers/{s}").text for s in ("software-qa", "software-qa-nov-2026", "hr")),
   "role pages have no All open roles button")
ok(all(f'href="/careers/{s}"' in r.text for s in C.open_roles()), "each role links to its own page")
remote = [s for s in C.open_roles() if C.ROLES[s].get("remote")]
ok(remote == ["frontend-developer", "software-qa"]
   and "Johar Town, Lahore" in r.text and "in the US" not in r.text,
   "only the open engineering and software QA roles are remote; the rest are on-site in Lahore")
q = client.get("/careers/call-qa").text
qld = [x for x in (json.loads(y) for y in re.findall(r'<script type="application/ld\+json">(.*?)</script>', q, re.S))
       for x in (x if isinstance(x, list) else [x]) if x.get("@type") == "JobPosting"]
ok("On-site, Lahore" in q and "On-site, Johar Town, Lahore" in q and qld and "jobLocationType" not in qld[0]
   and qld[0]["jobLocation"]["address"]["addressLocality"] == "Lahore" and qld[0]["jobLocation"]["address"]["addressCountry"] == "PK",
   "an on-site role says so, and its JobPosting has the office's address")

tr = client.get("/careers/telephony-engineer")
tjobs = [x for x in (json.loads(y) for y in re.findall(r'<script type="application/ld\+json">(.*?)</script>', tr.text, re.S))
         for x in (x if isinstance(x, list) else [x]) if x.get("@type") == "JobPosting"]
ok(tr.status_code == 200 and "Telephony" in tr.text and "This role is filled" in tr.text
   and 'enctype="multipart/form-data"' not in tr.text and not tjobs and "noindex" in tr.text,
   "the filled telephony role page stays up as filled without a form or JobPosting")
ok(not any(w in tr.text for w in ("Twilio", "SIP", "FastAPI", "MongoDB", "WebSocket", "What you'll do", "Nice to have")),
   "the telephony role names nothing about how our calls work")

fs = client.get("/careers/full-stack-engineer")
fsjobs = [x for x in (json.loads(y) for y in re.findall(r'<script type="application/ld\+json">(.*?)</script>', fs.text, re.S))
          for x in (x if isinstance(x, list) else [x]) if x.get("@type") == "JobPosting"]
ok(fs.status_code == 200 and "Full Stack Engineer" in fs.text and "This role is filled" in fs.text
   and 'enctype="multipart/form-data"' not in fs.text and not fsjobs and "noindex" in fs.text,
   "the filled full-stack role page stays up as filled without a form or JobPosting")

dv = client.get("/careers/devops-engineer")
dvjobs = [x for x in (json.loads(y) for y in re.findall(r'<script type="application/ld\+json">(.*?)</script>', dv.text, re.S))
          for x in (x if isinstance(x, list) else [x]) if x.get("@type") == "JobPosting"]
ok(dv.status_code == 200 and "DevOps Engineer" in dv.text and "This role is filled" in dv.text
   and 'enctype="multipart/form-data"' not in dv.text and not dvjobs and "noindex" in dv.text,
   "the filled DevOps role page stays up as filled without a form or JobPosting")

r = client.get("/careers/frontend-developer")
ld = [json.loads(x) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', r.text, re.S)]
jobs = [x for block in ld for x in (block if isinstance(block, list) else [block]) if x.get("@type") == "JobPosting"]
ok(r.status_code == 200 and "Frontend Developer" in r.text and 'enctype="multipart/form-data"' in r.text, "a role page has the role and the form")
ok('<header class="nav">' in r.text and 'class="mmenu"' in r.text and "We&#x27;re hiring" not in r.text and "eyebrow" not in r.text,
   "careers pages have the home page's header and no badges")
ok(jobs and jobs[0]["title"] == "Frontend Developer" and jobs[0]["hiringOrganization"]["name"]
   and jobs[0]["datePosted"] and jobs[0]["employmentType"] == "FULL_TIME", "a role page carries JobPosting data")
ok(jobs and jobs[0].get("jobLocationType") == "TELECOMMUTE" and "applicantLocationRequirements" not in jobs[0]
   and jobs[0]["jobLocation"]["address"]["addressLocality"] == "Lahore" and "Remote, from anywhere" in r.text,
   "a remote role is a remote job from anywhere (with the office as its place, as Google needs one)")
ok('<link rel="canonical" href="https://reyoz.example/careers/frontend-developer">' in r.text, "a role page has its canonical address")
ok(client.get("/careers/astronaut").status_code == 404, "an unknown role is a 404")
hr = [s for s in C.ROLE_ORDER if C.ROLES[s]["team"] == "people"]
ok(hr == ["hr"] and C.ROLES["hr"]["openings"] == 1 and C.ROLES["hr"]["need"][0].startswith("4+ years")
   and C.ROLES["call-qa"]["need"][0].startswith("3+ years"), "one HR role (1 opening, 4+ years); Call QA asks for 3+ years")
ok(all(client.get(f"/careers/{s}", follow_redirects=False).headers.get("location") == "/careers/hr" for s in ("senior-hr", "junior-hr")),
   "the old Senior and Junior HR addresses go to the HR role")
C.applications.insert_one({"_id": "app_oldhr", "role": "junior-hr", "role_title": "Junior HR Associate", "email": "x@example.com",
                           "status": "new", "created_at": db.now()})
ok(C.move_merged_roles() == 1 and C.applications.find_one({"_id": "app_oldhr"})["role"] == "hr",
   "applications sent to the old HR roles move to the HR role")
C.applications.delete_one({"_id": "app_oldhr"})
js = (__import__("pathlib").Path(__file__).resolve().parent.parent / "static/site/careers.js").read_text()
ok('class="selw"' in r.text and ".sel-list" in r.text and "sel-btn" in js and 'role", "listbox"' in js
   and 'sel.dispatchEvent(new Event("change"' in js, "the form's dropdowns open the site's own dark list (the browser's can't be styled); the <select> still sends the value")

sm = client.get("/sitemap.xml").text
ok("https://reyoz.example/careers</loc>" in sm and "https://reyoz.example/careers/call-qa</loc>" in sm, "the careers pages are in the sitemap")
ok('href="/careers"' in client.get("/").text and 'href="/careers"' in client.get("/blog").text, "the home page and blog link to careers")

# ---------- applying ----------
r = send("calling-agent", form())
ok(r.status_code == 303 and r.headers["location"] == "/careers/calling-agent/thanks", "a good application goes to the thank-you page")
a = C.applications.find_one({"email": "ayesha@example.com"})
f = C.application_files.find_one({"_id": a["_id"]}) if a else None
ok(a and a["status"] == "new" and a["role_title"] == "Calling Agent" and a["cv"]["type"] == "application/pdf"
   and f and bytes(f["data"]) == PDF, "the application and its CV are saved, as new")
t = client.get("/careers/calling-agent/thanks")
ok(t.status_code == 200 and 'content="noindex"' in t.text and "Calling Agent" in t.text, "the thank-you page names the role and isn't indexed")
ok("What happens next" in t.text and t.text.count('class="rc"') == 4 and 'href="/careers/calling-agent"' not in t.text,
   "the thank-you page says what happens next and suggests four other roles, not the one just applied for")

r = send("calling-agent", form(pay="140,000"), cv=("cv.docx", DOCX, "application/octet-stream"))
a2 = C.applications.find_one({"email": "ayesha@example.com"})
ok(r.status_code == 303 and C.applications.count_documents({"email": "ayesha@example.com"}) == 1 and a2["_id"] == a["_id"]
   and a2["times_applied"] == 2 and a2["pay"] == "PKR 140,000" and a2["cv"]["name"] == "cv.docx",
   "applying again for the same role updates the first application and replaces the CV")
send("call-qa", form())
ok(C.applications.count_documents({"email": "ayesha@example.com"}) == 2, "the same person can apply for another role")

r = send("closer", form(email="bob@example.com", name='<script>alert(1)</script>'), cv=("cv.pdf", b"MZ\x90\x00 not a pdf", "application/pdf"))
ok(r.status_code == 422 and "must be a PDF or a Word document" in r.text and C.applications.count_documents({"email": "bob@example.com"}) == 0,
   "a file that isn't really a PDF or Word document is refused")
ok("<script>alert(1)</script>" not in r.text and "&lt;script&gt;alert(1)&lt;/script&gt;" in r.text, "what they typed comes back escaped")
ok('value="bob@example.com"' in r.text and 'content="noindex"' in r.text, "the form keeps what they typed, and the error page isn't indexed")
r = send("closer", form(email="bob@example.com"), cv=("cv.docx", PDF, "application/pdf"))
ok(r.status_code == 303, "a real PDF is taken whatever its name says")
ok(send("closer", form(email="carl@example.com"), cv=("big.pdf", PDF + b"0" * C.MAX_CV, "application/pdf")).status_code == 422,
   "a CV over 5 MB is refused")
ok(send("closer", form(email="dee@example.com"), cv=None).status_code == 422, "no CV: refused")
r = send("closer", form(email="pay1@example.com", pay_currency=""), ip="198.51.100.20")
ok(r.status_code == 422 and "currency of your expected pay" in r.text and 'value="120,000"' in r.text,
   "an amount with no currency: asked to choose one, and the amount stays filled in")
send("closer", form(email="pay2@example.com", pay="", pay_currency=""), ip="198.51.100.21")
send("closer", form(email="pay3@example.com", pay="about 2,000 AED", pay_currency="Other"), ip="198.51.100.22")
send("closer", form(email="pay4@example.com", pay="3,500", pay_currency="USD"), ip="198.51.100.23")
pays = {x["email"]: x.get("pay") for x in C.applications.find({"email": {"$regex": "^pay"}})}
ok(pays == {"pay2@example.com": "", "pay3@example.com": "about 2,000 AED", "pay4@example.com": "USD 3,500"},
   f"pay is optional, saved with its currency, and kept as typed for Other ({pays})")
r = client.get("/careers/closer")
ok("In US dollars" not in r.text and 'name="pay_currency"' in r.text and '<option value="">Currency</option>' in r.text
   and r.text.count('class="selw"') == 3, "the applicant picks the currency; every dropdown has the styled wrapper")
for bad, why in [({"email": "not-an-email"}, "email"), ({"phone": "12"}, "phone"), ({"answer": "short"}, "the question"),
                 ({"experience": "a lot"}, "experience"), ({"consent": ""}, "the box"), ({"linkedin": "https://evil.example/x"}, "LinkedIn")]:
    rr = send("closer", form(**{"email": "eve@example.com", **bad}))
    ok(rr.status_code == 422 and C.applications.count_documents({"email": "eve@example.com"}) == 0, f"a bad field is refused: {why}")
ok(send("closed-or-missing", form()).status_code == 404, "applying for a role that doesn't exist is a 404")

r = send("closer", form(email="bot@example.com", website="http://spam.example"))
ok(r.status_code == 303 and C.applications.count_documents({"email": "bot@example.com"}) == 0, "a robot filling the hidden field is thanked and ignored")

for i in range(C.PER_IP_HOUR):
    send("software-qa", form(email=f"flood{i}@example.com"), ip="198.51.100.9")
r = send("software-qa", form(email="flood-last@example.com"), ip="198.51.100.9")
ok(r.status_code == 422 and "several applications" in r.text and C.applications.count_documents({"email": "flood-last@example.com"}) == 0,
   f"more than {C.PER_IP_HOUR} applications an hour from one address are refused")

# ---------- the platform admin ----------
ok(client.get("/api/platform/careers").status_code in (401, 403), "the applications list needs a platform admin")
ok(client.get(f"/api/platform/careers/applications/{a['_id']}/cv").status_code in (401, 403), "so does a CV")
app.dependency_overrides[platform_admin] = lambda: {"_id": "u_admin", "email": "boss@example.com", "platform_admin": True}
try:
    s = client.get("/api/platform/careers").json()["data"]
    ok(s["statuses"]["new"] == s["total"] and [x for x in s["roles"] if x["slug"] == "software-qa"][0]["total"] == C.PER_IP_HOUR,
       "the summary counts applications by status and by role")
    d = client.get("/api/platform/careers/applications?role=calling-agent").json()["data"]
    ok(d["total"] == 1 and d["applications"][0]["email"] == "ayesha@example.com" and "ip" not in d["applications"][0], "filtering by role works, and the IP isn't shown")
    ok(client.get("/api/platform/careers/applications?q=AYESHA@Example").json()["data"]["total"] == 2, "search is by name, email, phone or city")
    u = client.patch(f"/api/platform/careers/applications/{a['_id']}", json={"status": "shortlisted", "notes": "Strong caller"}).json()
    ok(u["success"] and u["data"]["status"] == "shortlisted" and u["data"]["notes"] == "Strong caller", "status and notes are saved")
    ok(client.patch(f"/api/platform/careers/applications/{a['_id']}", json={"status": "promoted"}).status_code == 422, "an unknown status is refused")
    ok(client.get("/api/platform/careers/applications?status=shortlisted").json()["data"]["total"] == 1, "filtering by status works")
    cv = client.get(f"/api/platform/careers/applications/{a['_id']}/cv")
    ok(cv.status_code == 200 and cv.content == DOCX and "attachment" in cv.headers["content-disposition"], "the CV downloads as a file")
    C.applications.update_one({"_id": a["_id"]}, {"$set": {"notes": "=HYPERLINK(\"http://x\")"}})
    rows = list(csv.reader(io.StringIO(client.get("/api/platform/careers/export?role=calling-agent").content.decode("utf-8-sig"))))
    ok(rows[0][:3] == ["created_at", "role_title", "status"] and len(rows) == 2 and rows[1][-1].startswith("'="),
       "the CSV export has a row per application, and a formula in a cell is never run")
    ok(client.delete(f"/api/platform/careers/applications/{a['_id']}").status_code == 200
       and not C.applications.find_one({"_id": a["_id"]}) and not C.application_files.find_one({"_id": a["_id"]}),
       "deleting removes the application and its CV")
finally:
    app.dependency_overrides.clear()


# ---------- CVs in the R2 bucket (a fake R2 here: requests are recorded, not sent) ----------
from app.utils import object_storage as OS  # noqa: E402

bucket, sent = {}, []


class _R:
    def __init__(self, code, content=b""):
        self.status_code, self.content, self.text = code, content, ""


def fake_request(method, provider, s, key, data=b"", extra=None):
    sent.append((method, provider, s["bucket"], key, dict(extra or {})))
    if method == "PUT":
        bucket[(s["bucket"], key)] = data
        return _R(200)
    if method == "GET":
        return _R(200, bucket[(s["bucket"], key)]) if (s["bucket"], key) in bucket else _R(404)
    bucket.pop((s["bucket"], key), None)
    return _R(204)


R2 = {"account_id": "acct", "access_key_id": "AK", "secret_access_key": "SK", "bucket": "reyoz-public", "public_url": "https://files.example"}
real = (OS.active, OS.settings, OS._request)
OS._request = fake_request
OS.settings = lambda provider, doc=None: dict(R2)
OS.active = lambda: "r2"
try:
    r = send("frontend-developer", form(email="r2@example.com"), ip="192.0.2.50")
    a = C.applications.find_one({"email": "r2@example.com"})
    f = C.application_files.find_one({"_id": a["_id"]}) if a else None
    put = [x for x in sent if x[0] == "PUT"]
    ok(r.status_code == 303 and f and f["store"] == "r2" and "data" not in f and a["cv"]["store"] == "r2",
       "with R2 set up, the CV goes to the bucket and not the database")
    ok(put and put[0][3].startswith(f"private/careers/{a['_id']}/") and len(put[0][3].rsplit("/", 1)[1]) > 40
       and put[0][4].get("Cache-Control") == "private, no-store" and "public" not in put[0][4].get("Cache-Control", ""),
       "it's stored under a long random name, marked private")
    ok(not any(R2["public_url"] in str(v) for v in (a or {}).values()) and "url" not in (f or {}), "its public address is never saved or shown")
    app.dependency_overrides[platform_admin] = lambda: {"_id": "u_admin", "email": "boss@example.com", "platform_admin": True}
    got = client.get(f"/api/platform/careers/applications/{a['_id']}/cv")
    ok(got.status_code == 200 and got.content == PDF, "the admin's download is read from the bucket by the server")
    old_key = f["key"]
    send("frontend-developer", form(email="r2@example.com"), cv=("cv.docx", DOCX, "application/octet-stream"), ip="192.0.2.50")
    f2 = C.application_files.find_one({"_id": a["_id"]})
    ok(f2["key"] != old_key and ("reyoz-public", old_key) not in bucket and bucket.get(("reyoz-public", f2["key"])) == DOCX,
       "a new CV replaces the old one in the bucket")
    os.environ["R2_PRIVATE_BUCKET"] = "reyoz-private"
    send("software-qa", form(email="private@example.com"), ip="192.0.2.51")
    fp = C.application_files.find_one({"_id": C.applications.find_one({"email": "private@example.com"})["_id"]})
    ok(fp["bucket"] == "reyoz-private" and ("reyoz-private", fp["key"]) in bucket, "with R2_PRIVATE_BUCKET set, CVs go to that private bucket")
    del os.environ["R2_PRIVATE_BUCKET"]
    ok(client.get(f"/api/platform/careers/applications/{fp['_id']}/cv").content == PDF, "and are read back from that bucket later")
    client.delete(f"/api/platform/careers/applications/{a['_id']}")
    ok(("reyoz-public", f2["key"]) not in bucket and not C.application_files.find_one({"_id": a["_id"]}), "deleting an application deletes its CV from the bucket")
    bucket.pop(("reyoz-private", fp["key"]))
    ok(client.get(f"/api/platform/careers/applications/{fp['_id']}/cv").status_code == 502, "a CV the bucket can't return is a clear error")

    OS._request = lambda *a, **k: _R(500)            # R2 is down: nothing is lost
    send("call-qa", form(email="down@example.com"), ip="192.0.2.52")
    fd = C.application_files.find_one({"_id": C.applications.find_one({"email": "down@example.com"})["_id"]})
    ok(fd["store"] == "db" and bytes(fd["data"]) == PDF, "if the upload fails, the CV is kept in the database so the application isn't lost")
    OS._request = fake_request                       # R2 is back: CVs in the database move to the bucket
    n = C.move_cvs_to_storage()
    fd = C.application_files.find_one({"_id": fd["_id"]})
    ok(n >= 1 and fd["store"] == "r2" and "data" not in fd and bucket.get(("reyoz-public", fd["key"])) == PDF
       and C.application_files.count_documents({"data": {"$ne": None}}) == 0, "CVs kept in the database move to the bucket once it works")
finally:
    OS.active, OS.settings, OS._request = real
    app.dependency_overrides.clear()

db._client.drop_database("va_test_careers")
