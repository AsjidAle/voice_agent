"""Careers: /careers (the open roles), /careers/<role> (the role and its application form), and the platform admin's
list of applications (/api/platform/careers/...). Roles and storage: app/careers.py.

The form works without JavaScript: a plain multipart POST to /careers/<role>, then a redirect to /careers/<role>/thanks.
A mistake re-shows the form with what the applicant typed and what to fix. Each role page carries JobPosting
structured data so it can show in Google's job search."""
import csv
import html
import io
from datetime import timedelta

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from .. import careers as C, config, security
from ..auth import platform_admin
from ..services.common import audit
from .base import ApiRouter, NotFound
from .guides import _v, layout

router = APIRouter()
api = ApiRouter()
e = html.escape
LOCATION = "Remote (US)"

CSS = """<style>
.jobs{display:grid;gap:12px;margin:14px 0 34px;max-width:none!important}
.job{display:flex;align-items:center;justify-content:space-between;gap:18px;padding:20px 22px;border:1px solid var(--line);border-radius:16px;
 text-decoration:none;color:var(--ink2);background:linear-gradient(180deg,rgba(255,255,255,.035),rgba(255,255,255,.008));transition:border-color .2s}
.job:hover{border-color:rgba(255,255,255,.2)}
.job b{display:block;color:#fff;font-size:18px;font-weight:600;margin-bottom:4px}.job .s{font-size:15px;line-height:1.55;display:block}
.job .m{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
.chip{display:inline-block;font-size:12.5px;font-weight:600;padding:3px 10px;border-radius:999px;border:1px solid var(--line2);color:var(--ink2)}
.chip.hi{border-color:rgba(74,222,128,.4);color:#86efac}
.job .go{flex:none;font-size:14px;font-weight:650;color:#7fb0ff;white-space:nowrap}
.facts{display:grid;gap:10px;padding:20px;border-radius:16px;border:1px solid var(--line);background:rgba(255,255,255,.02);font-size:14.5px}
.facts div{display:flex;justify-content:space-between;gap:12px}.facts span{color:var(--mut)}.facts b{color:#fff;text-align:right}
.apply{margin-top:44px;padding:clamp(20px,3vw,32px);border-radius:20px;border:1px solid rgba(96,165,250,.3);
 background:radial-gradient(600px 200px at 0 0,rgba(59,130,246,.14),transparent),#0a1129;scroll-margin-top:90px}
.apply h2{margin-top:0!important}
.fg{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px 18px}
.fg .full{grid-column:1/-1}
.fl label{display:block;font-size:14px;font-weight:600;color:#fff;margin-bottom:6px}.fl label small{font-weight:400;color:var(--mut)}
.fl input,.fl select,.fl textarea{width:100%;font:inherit;font-size:15.5px;color:var(--ink);background:#060b1d;border:1px solid var(--line2);
 border-radius:10px;padding:11px 13px}
.fl textarea{min-height:120px;resize:vertical;line-height:1.55}
.fl input:focus,.fl select:focus,.fl textarea:focus{outline:2px solid #3b82f6;outline-offset:1px;border-color:transparent}
.fl input[type=file]{padding:9px}
.fl .hint{font-size:13px;color:var(--mut);margin-top:5px}
.consent{display:flex;gap:10px;align-items:flex-start;font-size:14.5px}.consent input{margin-top:4px;width:18px;height:18px;flex:none}
.err{padding:12px 16px;border-radius:12px;border:1px solid rgba(248,113,113,.45);background:rgba(248,113,113,.1);color:#fecaca;margin:0 0 18px}
.hp{position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden}
.apply .btn{font-size:16px;padding:13px 26px;border:0;cursor:pointer}
@media (max-width:700px){.fg{grid-template-columns:1fr}.job{flex-direction:column;align-items:flex-start}}
</style>"""

HOW = [("Apply", "Send the form with your CV. It takes about five minutes."),
       ("We read every application", "If your experience fits, we contact you by email or phone within a week."),
       ("A short call", "15 to 20 minutes about your experience and the role. Calling roles also make a short practice call."),
       ("Interview", "A conversation with the team you'd join, and for some roles a small task."),
       ("Offer", "We tell you the pay, the hours and the start date, in writing.")]


def _openings(r):
    n = r.get("openings")
    return f"{n} openings" if n and n > 1 else None


def _chips(r):
    out = [r["type"], LOCATION, C.TEAMS[r["team"]]]
    html_ = "".join(f'<span class="chip">{e(x)}</span>' for x in out)
    if _openings(r):
        html_ += f'<span class="chip hi">{e(_openings(r))}</span>'
    return html_


def _steps():
    return '<ol class="steps">' + "".join(f"<li><b>{e(t)}.</b> {e(d)}</li>" for t, d in HOW) + "</ol>"


# ---------- /careers ----------

@router.get("/careers", response_class=HTMLResponse, include_in_schema=False)
def careers_index():
    v = _v()
    groups = []
    for team, label in C.TEAMS.items():
        slugs = [s for s in C.open_roles() if C.ROLES[s]["team"] == team]
        if not slugs:
            continue
        items = "".join(
            f'<a class="job" href="/careers/{s}"><span><b>{e(C.ROLES[s]["title"])}</b><span class="s">{e(C.ROLES[s]["summary"])}</span>'
            f'<span class="m">{_chips(C.ROLES[s])}</span></span><span class="go">View role →</span></a>' for s in slugs)
        groups.append(f"<h2>{e(label)}</h2><div class=\"jobs\">{items}</div>")
    roles = "".join(groups) or "<p>We don't have open roles right now. Check back soon.</p>"
    body = f"""{CSS}<article>
<p class="lead">{e(v['brand'])} is an AI receptionist for roofers and other home-service businesses. It answers their
phone calls and website chats day and night, quotes from their own prices and books the job. We're a small, remote team
growing fast, and we're hiring people who like to own their work.</p>
{roles}
<h2>How we hire</h2>{_steps()}
<p>Questions about a role? Email <a href="mailto:{e(config.HELLO_EMAIL)}">{e(config.HELLO_EMAIL)}</a>.</p>
</article>"""
    return layout("/careers", f"Careers at {v['brand']}: open roles",
                  f"Open roles at {v['brand']}, the AI receptionist for home-service businesses: sales, calling, telephony "
                  "engineering, software QA, call quality and business development. Remote, US.",
                  "Careers", f"Work at {v['brand']}", None, body, [("Home", "/"), ("Careers", "/careers")], updated=C.UPDATED)


# ---------- /careers/<role> ----------

def _field(name, label, value="", kind="text", required=True, hint="", attrs="", full=False):
    req = " required" if required else ""
    opt = "" if required else " <small>(optional)</small>"
    return (f'<div class="fl{" full" if full else ""}"><label for="f-{name}">{e(label)}{opt}</label>'
            f'<input id="f-{name}" name="{name}" type="{kind}" value="{e(value or "")}"{req}{attrs}>'
            f'{f"<div class=hint>{e(hint)}</div>" if hint else ""}</div>')


def _select(name, label, options, value=""):
    opts = '<option value="">Choose…</option>' + "".join(
        f'<option{" selected" if o == value else ""}>{e(o)}</option>' for o in options)
    return f'<div class="fl"><label for="f-{name}">{e(label)}</label><select id="f-{name}" name="{name}" required>{opts}</select></div>'


def _area(name, label, value="", required=True, hint=""):
    opt = "" if required else " <small>(optional)</small>"
    return (f'<div class="fl full"><label for="f-{name}">{e(label)}{opt}</label>'
            f'<textarea id="f-{name}" name="{name}" maxlength="3000"{" required" if required else ""}>{e(value or "")}</textarea>'
            f'{f"<div class=hint>{e(hint)}</div>" if hint else ""}</div>')


def _form(slug, r, vals=None, error=None):
    f = vals or {}
    return f"""<section class="apply" id="apply" aria-labelledby="apply-h">
<h2 id="apply-h">Apply for this role</h2>
{f'<p class="err" role="alert">{e(error)}</p>' if error else ''}
<form method="post" action="/careers/{slug}#apply" enctype="multipart/form-data">
<div class="fg">
{_field("name", "Full name", f.get("name"), attrs=' autocomplete="name" maxlength="100"')}
{_field("email", "Email", f.get("email"), "email", attrs=' autocomplete="email" maxlength="200"')}
{_field("phone", "Phone (with country code)", f.get("phone"), "tel", attrs=' autocomplete="tel" maxlength="40"')}
{_field("location", "City and country", f.get("location"), attrs=' autocomplete="address-level2" maxlength="100"')}
{_select("experience", "Years of relevant experience", C.EXPERIENCE, f.get("experience"))}
{_select("start", "When could you start?", C.START, f.get("start"))}
{_field("linkedin", "LinkedIn profile", f.get("linkedin"), "url", required=False, attrs=' maxlength="300" placeholder="https://www.linkedin.com/in/your-name"')}
{_field("pay", "Expected monthly pay", f.get("pay"), required=False, attrs=' maxlength="100"', hint="In US dollars, e.g. $3,500.")}
{_area("answer", r["question"], f.get("answer"))}
{_area("message", "Anything else you'd like us to know?", f.get("message"), required=False)}
<div class="fl full"><label for="f-cv">Your CV</label><input id="f-cv" name="cv" type="file" required
 accept=".pdf,.doc,.docx,application/pdf,application/msword,application/vnd.openxmlformats-officedocument.wordprocessingml.document">
<div class="hint">PDF or Word, up to 5 MB.</div></div>
<div class="hp" aria-hidden="true"><label for="f-website">Leave this empty</label><input id="f-website" name="website" tabindex="-1" autocomplete="off"></div>
<label class="consent full"><input type="checkbox" name="consent" value="1" required{" checked" if f.get("consent") else ""}>
<span>I agree that {e(_v()['brand'])} can keep my application and CV to consider me for this and similar roles. I can ask for them
to be deleted at any time by emailing <a href="mailto:{e(config.PRIVACY_EMAIL)}">{e(config.PRIVACY_EMAIL)}</a>.</span></label>
<div class="full"><button class="btn primary" type="submit">Send application</button></div>
</div>
</form>
</section>"""


def _job_ld(slug, r, v):
    desc = (f"<p>{e(r['about'])}</p><p><strong>What you'll do</strong></p><ul>{''.join(f'<li>{e(x)}</li>' for x in r['do'])}</ul>"
            f"<p><strong>What you need</strong></p><ul>{''.join(f'<li>{e(x)}</li>' for x in r['need'])}</ul>")
    ld = {"@context": "https://schema.org", "@type": "JobPosting", "title": r["title"], "description": desc,
          "datePosted": C.UPDATED.isoformat(), "validThrough": (C.UPDATED + timedelta(days=120)).isoformat() + "T23:59",
          "employmentType": "FULL_TIME" if r["type"] == "Full-time" else "PART_TIME",
          "hiringOrganization": {"@type": "Organization", "name": v["brand"], "sameAs": v["site"],
                                 "logo": f"{v['app']}/site/reyoz-mark-512.png"},
          "directApply": True, "url": f"{v['app']}/careers/{slug}"}
    if r.get("openings"):
        ld["totalJobOpenings"] = r["openings"]
    if C.APPLICANT_COUNTRIES:   # Google lists remote jobs only with the countries applicants may live in
        ld["jobLocationType"] = "TELECOMMUTE"
        ld["applicantLocationRequirements"] = [{"@type": "Country", "name": c} for c in C.APPLICANT_COUNTRIES]
    return ld


def _role_page(slug, vals=None, error=None, status=200):
    r = C.ROLES.get(slug)
    if not r or not r.get("open", True):
        raise HTTPException(404, "Not found")
    v = _v()
    ul = lambda xs: '<ul class="ticks">' + "".join(f"<li>{e(x)}</li>" for x in xs) + "</ul>"   # noqa: E731
    facts = "".join(f"<div><span>{e(k)}</span><b>{e(val)}</b></div>" for k, val in
                    [("Team", C.TEAMS[r["team"]]), ("Type", r["type"]), ("Location", LOCATION)]
                    + ([("Openings", str(r["openings"]))] if r.get("openings") else []))
    inner = f"""<p class="lead">{e(r['summary'])}</p>
<h2>About the role</h2><p>{e(r['about'])}</p>
<h2>What you'll do</h2>{ul(r['do'])}
<h2>What you need</h2>{ul(r['need'])}
{f"<h2>Nice to have</h2>{ul(r['nice'])}" if r.get('nice') else ''}
<h2>How we hire</h2>{_steps()}
{_form(slug, r, vals, error)}"""
    side = (f'<div class="facts">{facts}</div><div class="sidecta"><b>Interested?</b><p>Applying takes about five minutes. '
            f'Have your CV ready as a PDF or Word file.</p><a class="btn primary" href="#apply">Apply now</a></div>'
            f'<p class="meta"><a href="/careers">← All open roles</a></p>')
    body = (f'{CSS}<div class="rdg"><article>{inner}</article>'
            f'<aside class="rside" aria-label="About this role"><div class="in">{side}</div></aside></div>')
    # a form sent back with a mistake (422) is noindex: the role's own address is the one that's indexed
    return layout(f"/careers/{slug}", f"{r['title']} (Remote) | Careers at {v['brand']}",
                  f"{r['summary']} {r['type']}, remote in the US. Apply online at {v['brand']}.",
                  f"Careers · {C.TEAMS[r['team']]}", r["title"], None, body,
                  [("Home", "/"), ("Careers", "/careers"), (r["title"], f"/careers/{slug}")], [_job_ld(slug, r, v)],
                  updated=C.UPDATED, reading=True, status=status)


@router.get("/careers/{slug}", response_class=HTMLResponse, include_in_schema=False)
def role(slug: str):
    return _role_page(slug)


@router.post("/careers/{slug}", response_class=HTMLResponse, include_in_schema=False)
async def apply(slug: str, request: Request):
    if slug not in C.ROLES or not C.ROLES[slug].get("open", True):
        raise HTTPException(404, "Not found")
    form = await request.form()
    vals = {k: form.get(k) for k in ("name", "email", "phone", "location", "linkedin", "experience", "start", "pay",
                                     "answer", "message", "consent")}
    vals = {k: (x if isinstance(x, str) else None) for k, x in vals.items()}
    if (form.get("website") or "").strip():          # the hidden field only robots fill in
        return RedirectResponse(f"/careers/{slug}/thanks", status_code=303)
    up = form.get("cv")
    data, name = b"", ""
    if up is not None and hasattr(up, "read"):
        data = await up.read(C.MAX_CV + 1)
        name = getattr(up, "filename", "") or ""
    try:
        C.apply(slug, vals, data, name, security.client_ip(request))
    except C.ApplyError as err:
        return _role_page(slug, vals, str(err), status=422)
    return RedirectResponse(f"/careers/{slug}/thanks", status_code=303)


@router.get("/careers/{slug}/thanks", response_class=HTMLResponse, include_in_schema=False)
def thanks(slug: str):
    r = C.ROLES.get(slug)
    if not r:
        raise HTTPException(404, "Not found")
    v = _v()
    body = (f'{CSS}<article><p class="lead">Thank you. We\'ve received your application for <b>{e(r["title"])}</b>.</p>'
            '<p>We read every application. If your experience is a good fit, we\'ll contact you by email or phone within a '
            'week. If you sent an application for this role before, this one replaces it.</p>'
            f'<p><a class="btn ghost" href="/careers">See other open roles</a></p></article>')
    return layout(f"/careers/{slug}/thanks", f"Application received | {v['brand']}", "Your application was received.",
                  "Careers", "Application received", None, body,
                  [("Home", "/"), ("Careers", "/careers"), (r["title"], f"/careers/{slug}"), ("Thank you", f"/careers/{slug}/thanks")],
                  index=False)


def urls():
    """For the sitemap: [(path, lastmod, changefreq, priority)]."""
    return [("/careers", C.UPDATED, "weekly", "0.6")] + [(f"/careers/{s}", C.UPDATED, "weekly", "0.5") for s in C.open_roles()]


# ---------- platform admin: applications ----------

P = "/api/platform/careers"


@api.get(P)
def admin_summary(user=Depends(platform_admin)):
    return C.summary()


@api.get(f"{P}/applications")
def admin_list(role: str = Query("", max_length=60), status: str = Query("", max_length=20), q: str = Query("", max_length=100),
               page: int = Query(1, ge=1, le=10_000), user=Depends(platform_admin)):
    return C.search(role or None, status or None, q or None, page)


@api.get(f"{P}/applications/{{aid}}")
def admin_get(aid: str, user=Depends(platform_admin)):
    a = C.applications.find_one({"_id": aid})
    if not a:
        raise NotFound("Application not found")
    return C.public(a)


@api.patch(f"{P}/applications/{{aid}}")
def admin_update(aid: str, body: dict = Body(...), user=Depends(platform_admin)):
    try:
        a = C.update(aid, body.get("status"), body.get("notes"))
    except C.ApplyError as err:
        raise HTTPException(422, str(err))
    if not a:
        raise NotFound("Application not found")
    if body.get("status"):
        audit(user, "careers.status", aid, {"status": body["status"], "role": a.get("role")})
    return a


@api.delete(f"{P}/applications/{{aid}}")
def admin_delete(aid: str, user=Depends(platform_admin)):
    if not C.delete(aid):
        raise NotFound("Application not found")
    audit(user, "careers.delete", aid)
    return {"deleted": True}


@api.get(f"{P}/applications/{{aid}}/cv")
def admin_cv(aid: str, user=Depends(platform_admin)):
    f = C.cv(aid)
    if not f:
        raise NotFound("CV not found")
    return Response(bytes(f["data"]), media_type=f["type"], headers={
        "Content-Disposition": f'attachment; filename="{f["name"]}"', "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store"})


def _cell(x):
    """A spreadsheet never runs a cell that starts like a formula."""
    return "'" + x if x[:1] in ("=", "+", "-", "@", "\t", "\r") else x


@api.get(f"{P}/export")
def admin_export(role: str = Query("", max_length=60), status: str = Query("", max_length=20), q: str = Query("", max_length=100),
                 user=Depends(platform_admin)):
    buf = io.StringIO()
    w = csv.writer(buf)
    for row in C.export_rows(role or None, status or None, q or None):
        w.writerow([_cell(c) for c in row])
    audit(user, "careers.export", role or "all", {"status": status})
    return Response(buf.getvalue().encode("utf-8-sig"), media_type="text/csv", headers={
        "Content-Disposition": 'attachment; filename="applications.csv"', "Cache-Control": "no-store"})
