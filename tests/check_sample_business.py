"""The home page's sample business is made up (app/demo.py: Tileford Roofing): the landing page's pictures and the live
demo use its name and website, the page says it's made up, and no real company's name comes back (the pictures once
showed a real roofer's, which read as if we worked for them). Throwaway database; one PASS/FAIL line per check."""
import os
import subprocess
import sys
import tempfile

os.environ["MONGO_DB"] = "va_test_sample"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-sample-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1")
sys.path.insert(0, os.getcwd())

from fastapi.testclient import TestClient  # noqa: E402
from app.models import db
from app.services import demo  # noqa: E402
from app.main import app  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
REAL = ("hartley",)        # real companies the pictures used to name: never again

r = TestClient(app).get("/")
html = r.text
ok(r.status_code == 200 and demo.SAMPLE in html and demo.SAMPLE_SITE in html and f"{demo.SAMPLE_SHORT} assistant" in html,
   f"the landing page shows the made-up business, {demo.SAMPLE}, and its made-up website")
ok(html.count("a made-up roofing business") == 2, "it says the business is made up, by the example calls and the live demo")
ok(not any(x in html for x in ("{sample", "{demo.", "sample_site}", "sample_key}")), "every placeholder is filled in")
ok(demo.NAME == demo.SAMPLE + " & Guttering" and demo.PROFILE["business_name"] == demo.NAME, "the live demo business has the same name")
hits = subprocess.run(["git", "grep", "-l", "-i"] + [x for w in REAL for x in ("-e", w)] + ["--", "app", "static", "config", "SETUP.md"],
                      capture_output=True, text=True).stdout.split()
ok(not hits and not any(w in html.lower() for w in REAL), f"no real company's name in the product or on the page ({hits or 'none'})")
db._client.drop_database("va_test_sample")
