"""Which questions each layer of a call can answer for a business, and the ones it can't yet (app/brain/coverage.py).

    python scripts/layer_coverage.py [tenant_id]      (the demo business when none is given)

Saves the result too, as a crawl does, so the dashboard shows it.
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.models import db
from app.services import demo  # noqa: E402
from app.services.brain import coverage, layers  # noqa: E402

tid = sys.argv[1] if len(sys.argv) > 1 else demo.DEMO_ID
tenant = db.tenants.find_one({"_id": tid})
if not tenant:
    sys.exit(f"No business {tid!r} in {db.db.name}.")
report = coverage.run(tenant)
for key in layers.BY_KEY:
    r = report.get(key) or {"asked": 0, "answered": 0, "missing": []}
    print(f"{layers.BY_KEY[key]['name']}: {r['answered']} of {r['asked']}")
    for q in r["missing"]:
        print(f"    not yet: {q}")
print(coverage.headline(report))
