"""A one-word business name misheard by speech recognition is put back (app/brain/hearing.py). The heard forms are
what Parakeet wrote when Kokoro said "Reyoz" in four voices (plus "Rails" and "REIOS" from a real call); the others
are sentences that must come through untouched: people's own names, ordinary words, the assistant's name, a real
"iOS". Also wired where speech becomes text: the voice message endpoints. Throwaway database; one PASS/FAIL line each."""
import io
import os
import sys
import tempfile

os.environ["MONGO_DB"] = "va_test_hearing"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-hearing-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1")
sys.path.insert(0, os.getcwd())

from app.services.brain import hearing  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731

HEARD = ["What services does Rails offer?", "What services does Rayos offer?", "What services does Rayaz offer?",
         "How much does Rayors cost?", "How much does Rayor's cost?", "Tell me about Raios.", "Tell me about Rayyaz.",
         "Is REOS available in Canada?", "Is Rayaz available in Canada?", "I want to sign up for Ray Oz.",
         "I want to sign up for Ray Yaz.", "I want to sign up for Rayos.", "Rayos sounds great, how does it work?",
         "Raya sounds great, how does it work?", "Rayo sounds great, how does it work?", "Tell me about REIOS.",
         "What does Rayas do?", "I want to sign up for Raya's.", "Tell me about Ray Oz.", "I want to sign up for Ray O's.",
         "Is Ray OS available in Canada?", "Does Rajos work with Google?"]
KEEP = ["My name is Rose.", "Hi, this is Ross.", "Can I speak to Ray?", "Is Ray there?", "Maria Reyes called earlier.",
        "Carlos Rios here.", "I'd like to raise a complaint.", "Raise a ticket for me please.", "Do you have an iOS app?",
        "Does it work on iOS?", "I live in Israel.", "Hi Rey, how are you?", "Thanks Rey.", "Rhys from accounts here.",
        "Rose called about the roof.", "The rays were bright.", "Rice is fine.", "I spoke to Royce yesterday.",
        "Is Ross available tomorrow?", "My name is Maria Reyes.", "Can I talk to Rios?", "Is it Ray or Roy?",
        "Our office is in Reno.", "I'm Rayna, the office manager.", "We need new hand rails fitted."]

for region in ("us", "uk"):
    fixed = {s: hearing.fix_name(s, "Reyoz", region) for s in HEARD}
    missed = [s for s, out in fixed.items() if "Reyoz" not in out]
    ok(not missed, f"{region}: the name as speech recognition writes it is put back, in {len(HEARD) - len(missed)}/{len(HEARD)} ({missed})")
    changed = {s: out for s in KEEP if (out := hearing.fix_name(s, "Reyoz", region)) != s}
    ok(not changed, f"{region}: people's names, ordinary words, the assistant's own name and iOS are left alone ({changed})")

ok(hearing.fix_name("What services does Rails offer?", "Reyoz", "us") == "What services does Reyoz offer?"
   and hearing.fix_name("I want to sign up for Ray Oz.", "Reyoz", "us") == "I want to sign up for Reyoz."
   and hearing.fix_name("How much does Rayor's cost?", "Reyoz", "us") == "How much does Reyoz cost?",
   "only the misheard words change, with the sentence around them (and a misheard 's isn't kept)")
ok(hearing.fix_name("Is Reyoz like Rayaz?", "Reyoz", "us") == "Is Reyoz like Rayaz?"
   and hearing.fix_name("Compare Rayos with Rayaz please.", "Reyoz", "us") == "Compare Reyoz with Reyoz please.",
   "every misheard one in a sentence; none once the name was heard right")
ok(hearing.fix_name("What services does Rails offer?", "Reyoz Ltd", "us") == "What services does Reyoz offer?"
   and hearing.one_word_name("Tileford Roofing") is None
   and hearing.fix_name("Tell me about Rayos.", "Tileford Roofing", "uk") == "Tell me about Rayos.",
   "one-word names (company suffixes aside) only: longer names are respond._hear_fix's")

# wired where speech becomes text: the voice message endpoints (speech recognition faked)
from fastapi.testclient import TestClient  # noqa: E402
from app.utils import config
from app.models import db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.tenants import new_tenant  # noqa: E402
from app.services.voice import stt  # noqa: E402

t, _ = new_tenant("Reyoz", "https://reyoz.example", ["reyoz.example"], "us")
db.tenants.insert_one(t)
stt.transcribe = lambda data, mime="": "What services does Rails offer?"
client = TestClient(app)
origin = {"Origin": config.PUBLIC_URL}
origin["X-VA-Session"] = client.get(f"/api/widget/{t['public_key']}/config", headers=origin).json()["session"]
r1 = client.post(f"/api/widget/{t['public_key']}/transcribe", headers=origin,
                 files={"audio": ("a.wav", io.BytesIO(b"RIFF0000WAVEfmt "), "audio/wav")})
r2 = client.post(f"/api/widget/{t['public_key']}/transcribe/live", headers=origin,
                 files={"audio": ("a.wav", io.BytesIO(b"RIFF0000WAVEfmt "), "audio/wav")})
ok(r1.status_code == 200 and r1.json()["transcript"] == "What services does Reyoz offer?"
   and r2.json()["transcript"] == "What services does Reyoz offer?",
   "a voice message and its live caption show the name, not what was misheard")
db._client.drop_database("va_test_hearing")
