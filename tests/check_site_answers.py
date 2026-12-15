"""The website's own questions and answers (app/ingest/site_answers.py, bank.rebuild_site_answers) and the check of
what each layer can answer (app/brain/coverage.py): FAQ markup, question blocks and question headings read, numbering
and duplicates dropped, long answers left for the owner, filed by layer; a new crawl updates, hides what's gone and
keeps the owner's edits; the assistant answers with them; the report covers every layer. Throwaway database."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import brain_replies  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
db, tenant = brain_replies.setup()                         # the demo business in a throwaway database

from fastapi.testclient import TestClient  # noqa: E402
from app.services.brain import bank, coverage, layers  # noqa: E402
from app.services.brain.respond import new_conversation, respond  # noqa: E402
from app.services.ingest import site_answers  # noqa: E402
from app.main import app  # noqa: E402

PAGE = """<html><head><script type="application/ld+json">{"@context":"https://schema.org","@type":"FAQPage","mainEntity":[
 {"@type":"Question","name":"Do you offer a payment plan?","acceptedAnswer":{"@type":"Answer","text":"<p>Yes, you can spread the cost over 12 months with no interest.</p>"}},
 {"@type":"Question","name":"What colours do your gutters come in?","acceptedAnswer":{"@type":"Answer","text":"Black, white, brown and grey."}}]}</script></head>
<body><details><summary>01 Do you offer a payment plan?</summary><p>Yes, over 12 months.</p></details>
<details><summary>Q2: Who owns the company?</summary><p>Dave Mills, who founded it in 2007.</p></details>
<dl><dt>How long does a re-roof take?</dt><dd>Usually three to five days, weather allowing.</dd></dl>
<h2>Can you match my existing tiles?</h2><p>Nearly always: we source reclaimed tiles to match the colour and age.</p>
<h2>Our story</h2><p>Family run since 2007 and proud of it.</p>
<h3>Why does it take so long?</h3><p>""" + "Because we do it properly and check every detail twice. " * 12 + """</p>
<h3>What is your cookie policy?</h3><p>We use cookies to make the site work well.</p></body></html>"""

found = site_answers.extract([{"url": "https://tilefordroofing.co.uk/faq", "html": PAGE}])
qs = {f["question"]: f for f in found}
ok(list(qs)[:2] == ["Do you offer a payment plan?", "What colours do your gutters come in?"]
   and qs["Do you offer a payment plan?"]["answer"] == "Yes, you can spread the cost over 12 months with no interest.",
   "FAQ markup first, its answer as plain words")
ok({"Who owns the company?", "How long does a re-roof take?", "Can you match my existing tiles?"} <= set(qs)
   and "Our story" not in qs and not any("cookie" in q.lower() for q in qs) and len(found) == len(qs) == 6,
   f"question blocks, lists and question headings; numbering, duplicates, non-questions and site policy left out ({list(qs)})")
ok(not qs["Why does it take so long?"]["whole"] and len(qs["Why does it take so long?"]["answer"].split()) <= site_answers.MAX_WORDS
   and qs["Who owns the company?"]["whole"], "a long answer is cut to whole sentences and left for the owner to trim")
ok(qs["Do you offer a payment plan?"]["layer"] == "pricing" and qs["What colours do your gutters come in?"]["layer"] == "style_color"
   and qs["Who owns the company?"]["layer"] == "introduce_owner" and qs["Can you match my existing tiles?"]["layer"] == "color_details",
   "each filed under the layer it's about")

home = site_answers.extract([{"url": "https://reyoz.com/", "html": TestClient(app).get("/").text}])
from app.http.controllers.landing import FAQ as HOME_FAQ
ok(len(home) == len(HOME_FAQ) and all(f["how"] == "schema" for f in home),
   f"Reyoz's own home page: its {len(HOME_FAQ)} FAQ answers, once each ({len(home)})")

tid = tenant["_id"]
bank.rebuild_site_answers(tid, found)
site = lambda: {d["questions"][0]: d for d in db.answer_bank.find({"tenant_id": tid, "source": {"$in": ["site", "owner"]},   # noqa: E731
                                                                   "template_key": {"$regex": "^site:"}})}
s = site()
ok(len(s) == 6 and s["Who owns the company?"]["status"] == "approved" and s["Who owns the company?"]["layer"] == "introduce_owner"
   and s["Why does it take so long?"]["status"] == "suggested", "saved as answers: short ones approved, long ones suggested")

conv = new_conversation(tenant, "chat", "x")
conv["messages"] = []
r = respond(tenant, conv, "Do you do a payment plan?", "chat", dry_run=True)
ok("12 months" in r["text"] and conv["messages"][-1].get("layer") == "pricing",
   f"the assistant answers with the business's own words ({r['text'][:60]!r})")

edited = s["How long does a re-roof take?"]["_id"]
db.answer_bank.update_one({"_id": edited}, {"$set": {"answer": "About four days.", "source": "owner"}})
db.answer_bank.update_one({"_id": s["Can you match my existing tiles?"]["_id"]}, {"$set": {"status": "hidden", "hidden_reason": None}})
again = [dict(f, answer="Yes, over 24 months.") if f["question"] == "Do you offer a payment plan?" else f
         for f in found if f["question"] != "Who owns the company?"]
bank.rebuild_site_answers(tid, again)
s = site()
ok(s["Do you offer a payment plan?"]["answer"] == "Yes, over 24 months." and s["Who owns the company?"]["status"] == "hidden"
   and s["How long does a re-roof take?"]["answer"] == "About four days."
   and s["Can you match my existing tiles?"]["status"] == "hidden",
   "a new crawl updates them, hides what's gone, keeps the owner's edits and what they hid")
bank.rebuild_site_answers(tid, found)
ok(site()["Who owns the company?"]["status"] == "approved", "back on the site: back in use")

# a blog post's question headings are put to the reader, not to the business: for the owner to approve, never automatic
POST = """<html><head><meta property="og:type" content="article"></head><body><h1>Is your website winning you work?</h1>
<h2>Do you follow up?</h2><p>Every enquiry reaches you with the details already taken. You reply the same day.</p>
<details><summary>How often should gutters be cleaned?</summary><p>Once or twice a year for most homes.</p></details></body></html>"""
post = {f["question"]: f for f in site_answers.extract([{"url": "https://tilefordroofing.co.uk/blog/website-checklist", "html": POST},
                                                         {"url": "https://tilefordroofing.co.uk/faq", "html": PAGE}])}
ok(post["Do you follow up?"]["check"] and not post["How often should gutters be cleaned?"]["check"]
   and not post["Can you match my existing tiles?"]["check"],
   "a question heading in a blog post is marked for the owner to check; FAQ blocks there and headings elsewhere are not")
bank.rebuild_site_answers(tid, list(post.values()))
s = site()
ok(s["Do you follow up?"]["status"] == "suggested" and s["How often should gutters be cleaned?"]["status"] == "approved",
   "saved as a suggestion, not approved")
db.answer_bank.update_one({"_id": s["How often should gutters be cleaned?"]["_id"]}, {"$set": {"status": "approved", "approved_by": "site"}})
db.answer_bank.update_one({"_id": s["Do you follow up?"]["_id"]}, {"$set": {"status": "approved", "approved_by": "site"}})
bank.rebuild_site_answers(tid, list(post.values()))
ok(site()["Do you follow up?"]["status"] == "suggested", "one the import approved before this rule goes back to the owner on the next crawl")
db.answer_bank.update_one({"_id": s["Do you follow up?"]["_id"]}, {"$set": {"status": "approved", "approved_by": "u_owner"}})
bank.rebuild_site_answers(tid, list(post.values()))
ok(site()["Do you follow up?"]["status"] == "approved", "one the owner approved stays approved")
bank.rebuild_site_answers(tid, found)

report = coverage.run(db.tenants.find_one({"_id": tid}))
ok(set(report) == set(layers.BY_KEY) and all(v["asked"] >= v["answered"] for v in report.values())
   and report["style_color"]["asked"] >= 3 and "What colours do your gutters come in?" not in report["style_color"]["missing"]
   and coverage.latest(tid)["layers"] == report,
   f"what each layer can answer, saved ({coverage.summary(report)})")
ok(coverage.headline(report).startswith("It can answer "), coverage.headline(report))
db._client.drop_database("va_brain_replies")
