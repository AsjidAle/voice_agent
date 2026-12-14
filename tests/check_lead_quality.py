"""Lead details (app/brain/lead_quality.py): before the team sees a lead, a name that isn't one ("Like", "Callback")
becomes "not given" and filler words come off a real one ("Like John" -> "John"); a number or email that doesn't check
out becomes "not sure", kept "as given" only if it could be part of one (digits, an "@"), never a sentence. Real
names stay exactly as written. No database."""
import os
import sys

os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1", SESSION_SECRET="test-secret")
sys.path.insert(0, os.getcwd())

from app.services.brain.lead_quality import clean  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731

cases = [
    ({"name": "Like", "phone": "8"}, "us", {"name": "not given", "phone": "not sure"}, "\"Like\" and \"8\": not a name, not a number"),
    ({"name": "Like John", "phone": "It is 8", "phone_as_given": "Leaking roof"}, "us", {"name": "John", "phone": "not sure"},
     "filler off the name; a sentence is never kept as the number"),
    ({"name": "Callback", "phone": "+1 814 904 3909"}, "us", {"name": "not given", "phone": "+1 814 904 3909"}, "\"Callback\" isn't a name; a good number stays"),
    ({"name": "um"}, "uk", {"name": "not given"}, "\"um\" isn't a name"),
    ({"name": "van der Berg", "phone": "07700 900123"}, "uk", {"name": "van der Berg", "phone": "07700 900123"}, "real details stay exactly as written"),
    ({"name": "محمد علی"}, "uk", {"name": "محمد علی"}, "names in any alphabet stay"),
    ({"phone": "814 904 39"}, "us", {"phone": "not sure", "phone_as_given": "814 904 39"}, "part of a number is kept as given, for the team"),
    ({"email": "sara at gmail"}, "uk", {"email": "not sure"}, "an email without an @ isn't kept"),
    ({"email": "sara@gmail"}, "uk", {"email": "not sure", "email_as_given": "sara@gmail"}, "an email that nearly checks out is kept as given"),
    ({"name": "not given", "phone": "not sure"}, "uk", {"name": "not given", "phone": "not sure"}, "\"not given\" / \"not sure\" left alone"),
]
for fields, region, want, what in cases:
    got, _ = clean(fields, region)
    ok(got == want, f"{what} ({fields} -> {got})")
