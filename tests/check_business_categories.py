"""Business categories (app/business_categories.py, Platform admin -> Business categories): each kind of business has
the questions its chat widget suggests; a business uses its category's, or the default's when it has none or its
category was removed; renaming keeps the businesses in it. A stand-in database: no Mongo needed."""
import os
import sys

os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1", SESSION_SECRET="test-secret")
sys.path.insert(0, os.getcwd())

from app.models import business_categories as bc  # noqa: E402
from app.http.controllers import widget  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
store = {}


class Coll:
    def find_one(self, q, p=None):
        return store.get("doc")

    def replace_one(self, q, d, upsert=False):
        store["doc"] = d


class Tenants:
    rows = [{"_id": "a", "category": "software"}, {"_id": "b"}, {"_id": "c", "category": "roofing"}, {"_id": "d", "demo": True}]

    def find(self, q, p=None):
        return [r for r in self.rows if not r.get("demo")]


bc.db.db = {bc.COLLECTION: Coll()}
bc.db.tenants = Tenants()
widget.bank.profile_fields = lambda tid: {"business_name": "Reyoz"}

d = bc.all_categories()
ok([i["key"] for i in d["items"]] == ["roofing", "software"] and d["default"] == "roofing",
   "to start with: Roofing & guttering (the default) and Software & IT")
roof = widget.quick_replies({"_id": "t", "region": "uk"})
soft = widget.quick_replies({"_id": "t", "region": "us", "category": "software"})
ok(roof == ["I have a leak", "Get a quote", "Gutter cleaning", "Do you cover my area?"] and "Book a demo" in soft,
   f"the widget suggests its category's questions ({roof} / {soft})")
ok(bc.in_use() == {"roofing": 2, "software": 1}, "businesses counted in their category (none set: the default)")

d = bc.save([{"key": "roofing", "name": "Roofers", "questions": ["I have a leak", " ", "I have a leak", "x" * 80]},
             {"key": "software", "name": "Software & IT", "questions": ["What do you offer?", "Book a demo"]},
             {"name": "Plumbers", "questions": ["I have a burst pipe", "Get a {v_quote}"]}], default="software", by="me")
keys = [i["key"] for i in d["items"]]
ok(keys == ["roofing", "software", "plumbers"] and d["default"] == "software" and d["items"][0]["name"] == "Roofers"
   and d["items"][0]["questions"] == ["I have a leak", "x" * 60],
   "renamed (key kept), a new one gets a key from its name; blanks and repeats dropped, long questions cut")
plumb = widget.quick_replies({"_id": "t", "region": "uk", "category": "plumbers"})
ok(plumb == ["I have a burst pipe", "Get a quote"], f"a new category's questions, placeholders filled ({plumb})")
ok(widget.quick_replies({"_id": "t", "region": "uk"})[-1] == "Book a demo", "no category: the default's questions")

bc.save([{"key": "software", "name": "Software & IT", "questions": ["Book a demo"]}], default="software")
ok(bc.for_tenant({"category": "roofing"})["key"] == "software" and not bc.exists("roofing"),
   "a removed category's businesses use the default")
for bad, why in (([], "at least one"), ([{"name": "", "questions": ["a"]}], "a name"),
                 ([{"name": "A", "questions": []}], "at least one question"),
                 ([{"name": "A", "questions": ["q"]}, {"name": "a", "questions": ["q"]}], "two categories called")):
    try:
        bc.save(bad)
        ok(False, f"refused: {why}")
    except ValueError as e:
        ok(why in str(e), f"refused: {e}")
