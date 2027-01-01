"""Our own assistant on our public pages (config.SITE_AGENT_KEY) and our business's website check
(config.SITE_VERIFY_TOKEN): the home page carries the tag the platform's own check looks for; the widget is on the
home, industry, blog and legal pages only while that business is here; the home page has one assistant in the
corner (ours, else the demo) and its words match the one that's there; and ours answers on our own site with no
plan and no websites listed, but not on anyone else's. Throwaway database; one PASS/FAIL line per check."""
import os
import re
import sys
import tempfile

os.environ["MONGO_DB"] = "va_test_site"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-site-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1",
                  PUBLIC_URL="https://reyoz.example")      # our own address, as in production (not a local one)
sys.path.insert(0, os.getcwd())

from fastapi.testclient import TestClient  # noqa: E402
from app.utils import config, site_snapshot
from app.models import db, seo_content as sc
from app.services import demo  # noqa: E402
from app.http.controllers.pages import ORDER as LEGAL  # noqa: E402
from app.services.ingest import verify  # noqa: E402
from app.main import app  # noqa: E402
from app.services.tenants import new_tenant  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
KEY, TOKEN, BRAND = config.SITE_AGENT_KEY, config.SITE_VERIFY_TOKEN, config.BRAND_NAME
client = TestClient(app)
WIDGET = re.compile(r'<script src="/widget\.js\?v=\d+" data-agent="([^"]+)"( data-no-ping)? async></script>')
PAGES = ["/industries", "/ai-receptionist-for-" + sc.INDUSTRY_ORDER[0], "/compare/" + sc.COMPARE_ORDER[0], "/blog",
         "/blog/" + sc.POST_ORDER[0], "/legal", "/legal/" + LEGAL[0]]


def home():
    r = client.get("/")
    return r.text if r.status_code == 200 else ""


def widgets(html):
    return [(k, not no_ping) for k, no_ping in WIDGET.findall(html)]      # (key, records the install)


def on_pages():
    return {p: widgets(client.get(p).text) for p in PAGES}


ok(KEY.startswith("pk_") and TOKEN.startswith("va-verify-"), "our assistant's key and our website check are set")

# ---- before our business is in this database (development, tests): the tag, but no widget that can't load
html = home()
head = html.split("</head>")[0]
ok(f'<meta name="voice-agent-verify" content="{TOKEN}">' in head and verify.has_token(html, TOKEN),
   "the home page's head has our website check, and the platform's own check finds it")
ok(widgets(html) == [] and all(v == [] for v in on_pages().values()),
   "without our business here: no widget on the home, industry, blog or legal pages")

# ---- our business, set up like any other: no plan, and reyoz.com not in its list of websites
t, _ = new_tenant(BRAND, config.PUBLIC_URL, [], "uk")
t.update(public_key=KEY, verify_token=TOKEN)
db.tenants.insert_one(t)
site_snapshot.refresh()
html = home()
ok(widgets(html) == [(KEY, True)], f"the home page loads our assistant, once, and records the install ({widgets(html)})")
pages = on_pages()
ok(all(v == [(KEY, True)] for v in pages.values()), f"and so do the industry, blog and legal pages ({pages})")
ok(f"our own receptionist, running on {BRAND}" in html and "set up for Tileford" not in html
   and "try the live demo" not in html and html.count("a made-up roofing business") == 1,
   "the page says the chat in the corner is ours; Tileford only labels the example calls")
ok(re.search(r'<a class="btn ghost" href="mailto:[^"]+" data-open-demo>Try the widget</a>', html) is not None,
   '"Try the widget" opens our assistant, with the email as the fallback')

verify._homepage = lambda website: client.get("/").text        # fetching our home page from outside, in a test
ok(verify.check_domain(db.tenants.find_one({"_id": t["_id"]})) and db.tenants.find_one({"_id": t["_id"]})["verified"],
   "our business's website check passes")

r = client.get(f"/api/widget/{KEY}/config", headers={"Origin": config.PUBLIC_URL})
other = client.get(f"/api/widget/{KEY}/config", headers={"Origin": "https://someone-else.example"})
ok(r.status_code == 200 and '"session"' in r.text and other.status_code == 403,
   f"it answers on our own site with no plan and no websites listed ({r.status_code}), not on another site ({other.status_code})")

# ---- with the demo too: still one assistant in the corner, ours
db.tenants.insert_one({"_id": demo.DEMO_ID, "name": demo.NAME, "public_key": "pk_demo_check", "demo": True})
site_snapshot.refresh()
ok(widgets(home()) == [(KEY, True)], "with the demo running too, the home page still loads ours alone")

# ---- our business suspended (or deleted): the demo takes the corner back, with its own words
db.tenants.update_one({"_id": t["_id"]}, {"$set": {"suspended": True}})
site_snapshot.refresh()
html = home()
ok(widgets(html) == [("pk_demo_check", False)] and "set up for Tileford Roofing" in html and "try the live demo" in html
   and "our own receptionist" not in html, "without ours, the demo's in the corner and the page describes the demo")
ok(all(v == [] for v in on_pages().values()), "and the other pages carry no widget")

db._client.drop_database("va_test_site")
