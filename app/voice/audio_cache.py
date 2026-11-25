"""Pre-recording: every approved Answer Bank entry plus the fixed lines (greeting, fallback, filler,
"say that again", storm-mode message taking), in the tenant's voice, so most replies play instantly.

Files are content-addressed (tts.media_path), so re-running only records what's new or changed.
"""
import random
import re
import threading
import traceback

from .. import db
from . import tts

# Used when the industry pack is missing a line (it has no repeat/callback/storm lines).
BUILTIN = {
    "greeting": "Thanks for calling {business_name}. I'm the virtual assistant. "
                "Are you calling about a leak, a quote, or something else?",
    "fallback": "I'm not sure about that one. I can take your details and have someone call you back.",
    "filler": "Okay.",
    "repeat": "Sorry, I didn't catch that. Could you say it again?",
    "callback": "Nobody could pick up just now, so I've passed your details on "
                "and someone will call you back shortly.",
    "storm": "We're very busy right now. Please tell me your name, number and what's happened, "
             "and we'll call you back as soon as we can.",
}

_fixed_running = set()
_fixed_lock = threading.Lock()


def _pack():
    try:
        from ..industry import roofing_guttering as pack
        return pack
    except ImportError:
        return None


def _fields(tenant):
    try:
        from ..brain.bank import profile_fields
        fields = profile_fields(tenant["_id"])
    except ImportError:
        fields = {}
    if not fields.get("business_name") and tenant.get("name"):
        fields["business_name"] = tenant["name"]
    return fields


def _pack_line(pack, name, has_name, tenant=None):
    if pack and hasattr(pack, "tone_line") and name in ("greeting", "fallback", "filler", "goodbye", "smalltalk"):
        value = pack.tone_line(tenant, name)  # the tenant's tone, same text the brain says
    else:
        value = getattr(pack, name.upper(), None) if pack else None
    if isinstance(value, dict):  # GREETING is keyed by channel, "plain" when the name is unknown
        value = value.get("voice" if has_name else "plain") or value.get("voice")
    return value


def _fill(pack, text, fields, region):
    """Same filling as the brain, so its replies hash to the same pre-recorded files."""
    if pack and hasattr(pack, "fill_template"):
        return pack.fill_template(text, fields, region) or re.sub(r"\s*\{[a-z_.]+\}", "", text)
    return text.replace("{business_name}", fields.get("business_name") or "us")


def fixed_lines(tenant):
    """-> {name: [text, ...]} for the tenant (lists, since fillers have variants)."""
    pack, fields, region = _pack(), _fields(tenant), tenant.get("region") or "uk"
    out = {}
    for name, default in BUILTIN.items():
        value = _pack_line(pack, name, bool(fields.get("business_name")), tenant) or default
        texts = [t for t in (value if isinstance(value, (list, tuple)) else [value])
                 if isinstance(t, str) and t.strip()] or [default]
        out[name] = [_fill(pack, t, fields, region) for t in texts]
    return out


def line(tenant, name):
    """One text for a fixed line (random variant)."""
    return random.choice(fixed_lines(tenant)[name])


def fixed_audio(tenant):
    """-> {name: url|None} for the pre-recorded fixed lines (first variant; filler: a random one)."""
    voice, out = tts.voice_for(tenant), {}
    for name, texts in fixed_lines(tenant).items():
        urls = [tts.url_for(tenant["_id"], voice, t) for t in texts
                if tts.media_path(tenant["_id"], voice, t).exists()]
        out[name] = (random.choice(urls) if name == "filler" else urls[0]) if urls else None
    return out


def record_fixed(tenant):
    """Synchronously record any missing fixed lines. -> number recorded."""
    voice, n = tts.voice_for(tenant), 0
    for texts in fixed_lines(tenant).values():
        for t in texts:
            if not tts.media_path(tenant["_id"], voice, t).exists():
                tts.save(tenant["_id"], voice, t)
                n += 1
    return n


def ensure_fixed(tenant):
    """Record missing fixed lines in the background, at most one thread per tenant."""
    voice = tts.voice_for(tenant)
    if all(tts.media_path(tenant["_id"], voice, t).exists() for ts in fixed_lines(tenant).values() for t in ts):
        return
    with _fixed_lock:
        if tenant["_id"] in _fixed_running:
            return
        _fixed_running.add(tenant["_id"])

    def run():
        try:
            record_fixed(tenant)
        except Exception:
            traceback.print_exc()
        finally:
            with _fixed_lock:
                _fixed_running.discard(tenant["_id"])

    threading.Thread(target=run, daemon=True, name=f"fixed-audio-{tenant['_id']}").start()


# Short lines the brain puts in front of / between sentences in the details flow (app/brain/respond.py).
_CALL_ACKS = ["Thanks.", "No problem.", "Great.", "Thanks, I'll pass that on.", "I can help with that.",
              "Let me take a few details so the team can get back to you.", "And what would you like me to pass on?"]


def call_lines(tenant):
    """Sentences a live call strings together: on a call an answer usually has the next question added
    ("Yes, we do flat roofing. What's the best mobile number to reach you on?"), which no whole-answer
    recording matches. So every approved answer sentence by sentence, the details-flow questions and short
    acknowledgements are recorded one by one (app/voice/call.py speak() uses per-sentence files)."""
    pack, region = _pack(), tenant.get("region") or "uk"
    lines = list(_CALL_ACKS)
    if pack:
        lines += [q.get(region) or q["uk"] for q in pack.QUALIFY_FIELDS]
    for a in db.answer_bank.find({"tenant_id": tenant["_id"], "status": "approved"}, {"answer": 1}):
        lines += tts._SENTENCE.split((a.get("answer") or "").strip())
    return list(dict.fromkeys(s.strip() for s in lines if s and s.strip()))


def record_call_lines(tenant):
    """Synchronously record any missing call lines. -> number recorded."""
    voice, n = tts.voice_for(tenant), 0
    for t in call_lines(tenant):
        if not tts.media_path(tenant["_id"], voice, t).exists():
            tts.save(tenant["_id"], voice, t)
            n += 1
    return n


def record_bank(tenant_id):
    """Start a background job that pre-records the tenant's approved answers. -> job_id."""
    job_id = db.new_id("j")
    db.jobs.insert_one({"_id": job_id, "tenant_id": tenant_id, "kind": "audio", "status": "queued",
                        "progress": {"done": 0, "total": 0, "stage": "queued"}, "message": None,
                        "started_at": db.now(), "finished_at": None})
    threading.Thread(target=_run_bank, args=(job_id, tenant_id), daemon=True,
                     name=f"audio-{job_id}").start()
    return job_id


def _area_lines(tenant):
    """Sentences of the brain's area answers ("Yes, we cover Harrogate." + the quote offer), so the
    most common phone question plays instantly. Must match app.brain.respond area_fact wording."""
    from ..industry import roofing_guttering as pack
    profile = db.profiles.find_one({"_id": tenant["_id"]}) or {}
    areas = ((profile.get("fields") or {}).get("service_area") or {}).get("value") or []
    region = tenant.get("region", "uk")
    from .. import geo
    towns = list(dict.fromkeys(geo.spoken(a) for a in areas if not pack.is_area_code(a, region)))[:100]
    return [f"Yes, we cover {t}." for t in towns] + \
        [pack.fill_template("Would you like me to arrange a {v_quote}?", {}, region)]


def _progress(job_id, done, total, stage, **extra):
    db.jobs.update_one({"_id": job_id}, {"$set": {"progress": {"done": done, "total": total,
                                                               "stage": stage}, **extra}})


def _run_bank(job_id, tenant_id):
    try:
        tenant = db.tenants.find_one({"_id": tenant_id})
        if not tenant:
            raise ValueError(f"Unknown tenant {tenant_id}")
        voice = tts.voice_for(tenant)
        answers = list(db.answer_bank.find({"tenant_id": tenant_id, "status": "approved"},
                                           {"answer": 1, "audio": 1}))
        total = len(answers) + sum(len(v) for v in fixed_lines(tenant).values())
        _progress(job_id, 0, total, "answers", status="running")
        for i, a in enumerate(answers, 1):
            if a.get("answer", "").strip():
                url = tts.save(tenant_id, voice, a["answer"])
                if (a.get("audio") or {}).get(voice) != url:
                    db.answer_bank.update_one({"_id": a["_id"]}, {"$set": {f"audio.{voice}": url}})
            _progress(job_id, i, total, "answers")
        _progress(job_id, len(answers), total, "fixed lines")
        record_fixed(tenant)
        _progress(job_id, len(answers), total, "areas")
        for line in _area_lines(tenant):
            tts.save(tenant_id, voice, line)
        _progress(job_id, len(answers), total, "call lines")
        record_call_lines(tenant)
        db.jobs.update_one({"_id": job_id}, {"$set": {
            "status": "done", "progress": {"done": total, "total": total, "stage": "done"},
            "message": f"Recorded {len(answers)} answers in {voice}", "finished_at": db.now()}})
    except Exception as e:
        traceback.print_exc()
        db.jobs.update_one({"_id": job_id}, {"$set": {"status": "error", "message": str(e),
                                                      "finished_at": db.now()}})
