"""Text to speech on CPU: Kokoro-82M (kokoro-onnx), 24 kHz mono 16-bit WAV.

One onnxruntime session is shared by all threads (session.run is thread-safe and kokoro-onnx locks
espeak itself). Pre-recorded audio is content-addressed: DATA_DIR/media/<tenant>/<sha1(voice+text)>.wav,
served at /media/<tenant>/<file>.wav, so the same text in the same voice is only ever synthesized once.

Cloned voices (app/voice/clone.py) use the spec "clone:<id>" / "clone:<id>~<pct>"; their files live in
DATA_DIR/media/<tenant>/<clone id>/ so deleting a clone deletes all of its recordings.
"""
import hashlib
import hmac
import io
import os
import re
import threading
import time

import numpy as np
import onnxruntime as rt
import soundfile as sf
from kokoro_onnx import Kokoro

from app.utils import config
from app.models import db

MEDIA_DIR = config.DATA_DIR / "media"
DEFAULT_VOICE = {"uk": "bf_emma", "us": "af_heart"}

# Threads per synthesis. Short sentences stop scaling past ~4 threads, so on bigger boxes it's
# better to run several requests side by side (see routes.SLOTS).
THREADS = int(os.environ.get("TTS_THREADS", str(min(4, os.cpu_count() or 1))))

_kokoro = None
_lock = threading.Lock()


def _get():
    global _kokoro
    with _lock:
        if _kokoro is None:
            opts = rt.SessionOptions()
            opts.intra_op_num_threads = THREADS
            opts.inter_op_num_threads = 1
            sess = rt.InferenceSession(str(config.KOKORO_MODEL), opts, providers=["CPUExecutionProvider"])
            k = Kokoro.from_session(sess, str(config.KOKORO_VOICES))
            # the first run per language loads espeak data and allocates (~3 s); keep it off the hot path
            k.create("Hello there, how can I help?", voice="af_heart", lang="en-us")
            k.create("Hello there, how can I help?", voice="bf_emma", lang="en-gb")
            _kokoro = k
        return _kokoro


def lang_for(voice):
    """Kokoro voice ids start with a = American, b = British."""
    return "en-gb" if voice.startswith("b") else "en-us"


# A voice "spec" is the Kokoro id plus the speaking speed: "bf_emma" (normal) or "bf_emma~110" (1.1x).
# Every cache key and answer_bank.audio key uses the spec, so each speed has its own recordings.
# A cloned voice is "clone:<id>" in place of the Kokoro id.
SPEEDS = (0.85, 1.25)
CLONE = "clone:"


def spec(voice, speed=1.0):
    speed = round(min(max(float(speed or 1.0), SPEEDS[0]), SPEEDS[1]), 2)
    return voice if speed == 1.0 else f"{voice}~{int(round(speed * 100))}"


def parse_spec(voice_spec):
    """-> (kokoro voice id, speed)."""
    vid, _, pct = voice_spec.partition("~")
    return vid, (int(pct) / 100 if pct.isdigit() else 1.0)


def voice_for(tenant):
    from app.utils import config
    vid = tenant.get("voice") or DEFAULT_VOICE.get(tenant.get("region"), "af_heart")
    if vid.startswith(CLONE) and not config.VOICE_CLONE_ENABLED:      # cloning is switched off: a stock voice
        vid = DEFAULT_VOICE.get(tenant.get("region"), "af_heart")
    return spec(vid, tenant.get("voice_speed") or 1.0)


_PHONE = re.compile(r"(?<![\w£$€.,])(\+?\d[\d ]{6,16}\d)(?![\d,.]\d)")
_UK_POSTCODE = re.compile(r"\b([A-Z]{1,2}\d[A-Z\d]?) ?(\d[A-Z]{2})\b")
_EMAIL = re.compile(r"\b([\w.+-]+)@([\w-]+(?:\.[\w-]+)+)\b")


def speakable(text, lang="en-gb"):
    """Read phone numbers, postcodes, and email addresses the way people say them:
    ('07700 900123' -> 'oh seven seven oh oh, nine oh oh one two three';
     'LS1 4AB' -> 'L S 1, 4 A B';
     'dan@gmail.com' -> 'dan at gmail dot com')."""
    zero = "oh" if lang.startswith("en-gb") else "zero"
    names = {"0": zero, "1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven",
             "8": "eight", "9": "nine", "+": "plus"}

    def phone(m):
        digits = re.sub(r"\D", "", m.group(1))
        if len(digits) < 7:
            return m.group(0)
        groups = m.group(1).split() if " " in m.group(1).strip() else [m.group(1)]
        return ", ".join(" ".join(names[c] for c in g if c in names) for g in groups)

    def postcode(m):
        return " ".join(m.group(1)) + ", " + " ".join(m.group(2))
    def email(m):
        local = m.group(1).replace(".", " dot ").replace("_", " underscore ").replace("-", " dash ").replace("+", " plus ")
        domain = m.group(2).replace(".", " dot ").replace("-", " dash ")
        return f"{local} at {domain}"

    return _UK_POSTCODE.sub(postcode, _PHONE.sub(phone, _EMAIL.sub(email, text)))


def synthesize(text, voice):
    """-> WAV bytes, 24 kHz mono PCM16. `voice` may be a spec with a speed."""
    vid, speed = parse_spec(voice)
    if vid.startswith(CLONE):
        from app.services.voice import clone
        return clone.synthesize(vid[len(CLONE):], spoken(text), speed)
    samples, sr = _get().create(speakable(spoken(text).strip(), lang_for(vid)), voice=vid, lang=lang_for(vid), speed=speed)
    buf = io.BytesIO()
    sf.write(buf, np.asarray(samples, dtype=np.float32), sr, format="WAV", subtype="PCM_16")
    return buf.getvalue()


def spoken(text):
    """The words as the voice should say them (Platform admin -> Voice calls -> Pronunciations): "SaaS" -> "sass"."""
    from app.services.voice.call_settings import say_words
    try:
        return say_words(text)
    except Exception:      # noqa: BLE001 - never stop a reply being spoken over a pronunciation list
        return text


def audio_key(voice, text):
    """Keyed on what is said, so changing a pronunciation records the sentences that use it again (and only those)."""
    return hashlib.sha1((voice + spoken(text.strip())).encode()).hexdigest()


def _subdir(voice):
    """Cloned voices keep their recordings in a folder of their own: "<tenant>/<clone id>/"."""
    vid = parse_spec(voice)[0]
    return f"{vid[len(CLONE):]}/" if vid.startswith(CLONE) else ""


def media_path(tenant_id, voice, text):
    return MEDIA_DIR / tenant_id / f"{_subdir(voice)}{audio_key(voice, text)}.wav"


def url_for(tenant_id, voice, text):
    return f"/media/{tenant_id}/{_subdir(voice)}{audio_key(voice, text)}.wav"


def cached_audio(tenant_id, answer, voice=None):
    """Url of the pre-recorded file for an answer (answer_bank doc or plain text), or None."""
    text = answer["answer"] if isinstance(answer, dict) else answer
    if not text:
        return None
    if voice is None:
        tenant = db.tenants.find_one({"_id": tenant_id}, {"voice": 1, "region": 1}) or {}
        voice = voice_for(tenant)
    return url_for(tenant_id, voice, text) if media_path(tenant_id, voice, text).exists() else None


_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])")


def _write(path, wav):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".{threading.get_ident()}.tmp")
    tmp.write_bytes(wav)
    os.replace(tmp, path)  # atomic, so a half-written file is never served


def _sentence_samples(tenant_id, voice, sentence):
    """Each sentence is cached on its own, so replies that reuse a sentence (the leak safety line,
    "I'm putting you through...") only synthesize the new parts."""
    path = media_path(tenant_id, voice, sentence)
    if not path.exists():
        _write(path, synthesize(sentence, voice))
    samples, _ = sf.read(path, dtype="int16")
    return samples


def save(tenant_id, voice, text):
    """Synthesize unless already on disk, reusing cached sentences. -> url."""
    path = media_path(tenant_id, voice, text)
    if not path.exists():
        vid, _ = parse_spec(voice)
        # Cloned voices (F5-TTS / flow-matching) synthesize full text cohesively in a single pass
        # without awkward silence gaps or multi-step batching between sentences.
        if vid.startswith(CLONE):
            _write(path, synthesize(text, voice))
            return url_for(tenant_id, voice, text)

        parts = [s for s in _SENTENCE.split(text.strip()) if s.strip()]
        if len(parts) <= 1:
            _write(path, synthesize(text, voice))
        else:
            gap = np.zeros(int(0.18 * 24000), dtype=np.int16)  # short pause between sentences
            pieces = []
            for s in parts:
                pieces += [_sentence_samples(tenant_id, voice, s), gap]
            buf = io.BytesIO()
            sf.write(buf, np.concatenate(pieces[:-1]), 24000, format="WAV", subtype="PCM_16")
            _write(path, buf.getvalue())
    return url_for(tenant_id, voice, text)


# ---------- private audio: replies that carry a customer's own details ----------
# Shared answers ("We do roof repairs.") are cached under the public /media mount with content-derived names: anyone
# may replay them. A reply that reads back a customer's name, number, email, postcode or booking must not be: it is
# stored outside /media, in that conversation's own folder, under a name derived from a server secret, and is served
# only through a signed link that expires (PRIVATE_LINK_S). Files are deleted after PRIVATE_HOURS, or with the
# conversation.
PRIVATE_DIR = config.DATA_DIR / "media_private"
_PRIVATE_URL = re.compile(r"^/api/widget/[^/]+/audio/(.+)$")   # under /api/widget: the business's own CORS rules
PRIVATE_LINK_S = 30 * 60
PRIVATE_HOURS = 24
_EMAILISH = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")


def _master():
    from app.utils import security
    return security._master()


def is_personal(text, lead=None):
    """Does this text read back details a customer gave? (Their own words, not the business's.)"""
    if not text:
        return False
    if _EMAILISH.search(text):
        return True
    low, digits = text.lower(), re.sub(r"\D", "", text)
    for key in ("name", "phone", "email", "postcode", "address", "appointment"):
        v = str((lead or {}).get(key) or "").strip()
        if not v or v in ("not given", "not sure") or len(v) < 3:
            continue
        if v.lower() in low:
            return True
        d = re.sub(r"\D", "", v)
        if key == "phone" and len(d) >= 7 and d[-7:] in digits:
            return True
    return False


def _private_name(tenant_id, conv_id, voice, text):
    mac = hmac.new(_master(), f"{tenant_id}|{conv_id}|{voice}|{spoken(text.strip())}".encode(), hashlib.sha256)
    return mac.hexdigest()[:32]


def _sign(rel, exp):
    return hmac.new(_master(), f"{rel}|{exp}".encode(), hashlib.sha256).hexdigest()[:32]


def private_url(public_key, rel):
    exp = int(time.time()) + PRIVATE_LINK_S
    return f"/api/widget/{public_key}/audio/{rel}?e={exp}&s={_sign(rel, exp)}"


def check_private(rel, exp, sig):
    """-> the file for a signed private link, or None (bad signature, expired, or gone)."""
    try:
        exp = int(exp)
    except (TypeError, ValueError):
        return None
    if exp < time.time() or not hmac.compare_digest(_sign(rel, exp), str(sig or "")):
        return None
    path = (PRIVATE_DIR / rel).resolve()
    if not str(path).startswith(str(PRIVATE_DIR.resolve()) + os.sep) or not path.exists():
        return None
    return path


def save_private(tenant, conv_id, voice, text):
    """Synthesize a personal reply into the conversation's private folder. Sentences without personal details
    still come from (and go to) the shared cache, so only the new parts are synthesized. -> signed url."""
    tenant_id = tenant["_id"]
    conv_id = re.sub(r"[^A-Za-z0-9_]", "", str(conv_id or "none"))[:40]
    rel = f"{tenant_id}/{conv_id}/{_private_name(tenant_id, conv_id, voice, text)}.wav"
    path = PRIVATE_DIR / rel
    if not path.exists():
        parts = [s for s in _SENTENCE.split(text.strip()) if s.strip()] or [text]
        gap = np.zeros(int(0.18 * 24000), dtype=np.int16)
        pieces = []
        for s in parts:
            if is_personal(s) or _PERSONALISH.search(s):
                samples, _ = sf.read(io.BytesIO(synthesize(s, voice)), dtype="int16")
            else:
                samples = _sentence_samples(tenant_id, voice, s)
            pieces += [samples, gap]
        buf = io.BytesIO()
        sf.write(buf, np.concatenate(pieces[:-1]), 24000, format="WAV", subtype="PCM_16")
        _write(path, buf.getvalue())
    return private_url(tenant["public_key"], rel)


_PERSONALISH = re.compile(r"\d|\b(thanks|thank you),? [A-Z]", re.I)   # a sentence of a personal reply with a number or a name


def path_for_url(url):
    """The file behind an audio url this server made (public or private). Raises ValueError for anything else."""
    bare = (url or "").split("?", 1)[0]
    m = _PRIVATE_URL.match(bare)
    root, rel = (PRIVATE_DIR, m.group(1)) if m else (MEDIA_DIR, bare.removeprefix("/media/")) if bare.startswith("/media/") else (None, None)
    if root is not None:
        path = (root / rel).resolve()
        if str(path).startswith(str(root.resolve()) + os.sep):
            return path
    raise ValueError("not an audio file of ours")


def delete_private(tenant_id, conv_id=None):
    """Remove a conversation's private audio (or a whole business's)."""
    import shutil
    root = PRIVATE_DIR / tenant_id / (re.sub(r"[^A-Za-z0-9_]", "", conv_id) if conv_id else "")
    if root.exists() and str(root.resolve()).startswith(str(PRIVATE_DIR.resolve())):
        shutil.rmtree(root, ignore_errors=True)


def sweep_private(hours=PRIVATE_HOURS):
    """Delete private audio older than `hours` (retention). -> files removed."""
    if not PRIVATE_DIR.exists():
        return 0
    cutoff, n = time.time() - hours * 3600, 0
    for f in PRIVATE_DIR.rglob("*.wav"):
        try:
            if f.stat().st_mtime < cutoff:
                f.unlink()
                n += 1
        except OSError:
            pass
    return n


def warm():
    _get()
