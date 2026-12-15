"""Call recordings: every call with an assistant is recorded, browser and phone, to investigate problems (a business
says a call went wrong, or the transcription missed something) and to refine the assistant.

Who is told: businesses agree to the Terms and Privacy Policy when they sign up (a required tick box that names call
recording; app/api/admin.py stores when); both pages say calls are recorded and why (app/api/pages.py). Phone callers
hear a short notice from Twilio before the assistant answers ("This call may be recorded for quality purposes.",
app/voice/twilio.py), which the platform admin can switch off or reword (Platform admin -> Call recording). Each
recording notes where a phone caller is (country, or US state from the area code) for reference.

No cost to the live call: the caller's audio is appended to a buffer in memory (16 kHz PCM, the same frames the
call already has); for the assistant's side only which reply audio started and when is noted (its files are on
disk already), and when a barge-in cut it. After the call, one background thread at the lowest CPU priority lines
the two sides up (caller left, assistant right), and ffmpeg (nice 19) writes Opus (about 0.2 MB a minute) to
DATA_DIR/recordings/<tenant>/<call>.ogg. Anything that goes wrong only loses that recording, never the call.
Recordings are kept for `retention_days` (0 = forever), erased with the business, and not part of the emailed
backup (size). Off the server, each one is also copied to a private Cloudflare R2 bucket of its own (no public address:
read with keys only) when RECORDINGS_R2_BUCKET and its keys are set: RECORDINGS_R2_ACCOUNT_ID (else the File storage
account), RECORDINGS_R2_ACCESS_KEY_ID and RECORDINGS_R2_SECRET_ACCESS_KEY, an R2 token for that bucket only. Copies
that fail are tried again hourly; a recording missing from the server is fetched back from R2 when it's played."""
import hashlib
import hmac
import os
import queue
import shutil
import subprocess
import tempfile
import threading
import time
import traceback
from datetime import timedelta

import numpy as np

from app.utils import config
from app.models import db

SR = 16000
DIR = config.DATA_DIR / "recordings"
LINK_S = 3600
NOTICE = "This call may be recorded for quality purposes."
STATES = {"AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA",
          "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK",
          "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY", "DC"}
STATE_NAMES = {"alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA", "colorado": "CO",
               "connecticut": "CT", "delaware": "DE", "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID",
               "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY", "louisiana": "LA",
               "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI", "minnesota": "MN",
               "mississippi": "MS", "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
               "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY",
               "north carolina": "NC", "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR",
               "pennsylvania": "PA", "rhode island": "RI", "south carolina": "SC", "south dakota": "SD",
               "tennessee": "TN", "texas": "TX", "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA",
               "washington state": "WA", "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY",
               "washington d.c.": "DC", "district of columbia": "DC"}
DEFAULTS = {"phone_notice": True, "notice_text": NOTICE, "retention_days": 0}


# ---------- settings (platform admin) ----------

def settings():
    doc = db.db["recording_settings"].find_one({"_id": "settings"}) or {}
    return {**DEFAULTS, **{k: v for k, v in doc.items() if k in DEFAULTS}}


def save_settings(new, by=None):
    s = settings()
    for k, v in (new or {}).items():
        if k == "phone_notice":
            s[k] = bool(v)
        elif k == "notice_text":
            s[k] = " ".join(str(v or "").split())[:200] or NOTICE
        elif k == "retention_days":
            s[k] = max(0, min(int(v or 0), 3650))
    db.db["recording_settings"].replace_one({"_id": "settings"}, {"_id": "settings", **s, "updated_at": db.now(),
                                                                  "updated_by": by}, upsert=True)
    return s


def phone_notice():
    """The line Twilio says before the assistant answers, or None when the platform admin switched it off."""
    try:
        s = settings()
        return s["notice_text"] if s["phone_notice"] else None
    except Exception:      # noqa: BLE001 - a database blip mustn't stop a call being answered: say it
        return NOTICE


# ---------- where a phone caller is (for reference on the recording) ----------

def place_of(number):
    """E.164 number -> 'US-CA' (US: the state of the area code), 'PK' (other countries), or None (unknown)."""
    try:
        import phonenumbers
        from phonenumbers import geocoder
        p = phonenumbers.parse(number or "", None)
        country = phonenumbers.region_code_for_number(p)
    except Exception:      # noqa: BLE001 - not a number we can place
        return None
    if not country:
        return None
    if country != "US":
        return country
    desc = (geocoder.description_for_number(p, "en") or "").strip()
    if not desc:
        return None                     # toll-free, or no geography
    tail = desc.rsplit(",", 1)[-1].strip()
    st = tail if tail.upper() in STATES and len(tail) == 2 else STATE_NAMES.get(desc.lower()) or STATE_NAMES.get(tail.lower())
    return f"US-{st.upper()}" if st else None


# ---------- the recorder (live call: cheap appends only) ----------

class Recorder:
    def __init__(self, tenant_id, call_id, channel, mode, place):
        self.tenant_id, self.call_id, self.channel, self.mode, self.place = tenant_id, call_id, channel, mode, place
        self.t0 = time.monotonic()
        self.caller = bytearray()       # 16 kHz mono PCM16, as the call receives it
        self.events = []                # ("play", t, url) / ("stop", t)
        self.closed = False

    def heard(self, pcm16_bytes):
        if not self.closed:
            self.caller += pcm16_bytes

    def played(self, url):
        if not self.closed:
            self.events.append(("play", time.monotonic() - self.t0, url))

    def stopped(self):
        if not self.closed:
            self.events.append(("stop", time.monotonic() - self.t0))

    def finish(self):
        """Hand the recording to the background writer. Never blocks, never raises."""
        if self.closed:
            return
        self.closed = True
        try:
            _jobs.put_nowait(self)
            _ensure_worker()
        except Exception:      # noqa: BLE001
            traceback.print_exc()


def start(tenant, call_id, channel, number=None):
    """-> a Recorder for this call (every call is recorded). Never raises: recording never stops a call."""
    try:
        if not (tenant and call_id):
            return None
        place = place_of(number) if channel == "phone" else "browser"
        mode = "notice" if channel == "phone" and phone_notice() else "silent"
        return Recorder(tenant["_id"], call_id, channel, mode, place)
    except Exception:      # noqa: BLE001
        traceback.print_exc()
        return None


# ---------- the copy in R2 (private bucket) ----------

def r2():
    """-> the private recordings bucket's settings for app/object_storage.py, or None when it isn't set up."""
    bucket = os.environ.get("RECORDINGS_R2_BUCKET", "").strip()
    key_id = os.environ.get("RECORDINGS_R2_ACCESS_KEY_ID", "").strip()
    secret = os.environ.get("RECORDINGS_R2_SECRET_ACCESS_KEY", "").strip()
    account = os.environ.get("RECORDINGS_R2_ACCOUNT_ID", "").strip()
    if not account:
        try:
            from app.utils import object_storage
            account = object_storage.settings("r2").get("account_id") or ""
        except Exception:      # noqa: BLE001
            account = ""
    if not (bucket and key_id and secret and account):
        return None
    return {"account_id": account, "access_key_id": key_id, "secret_access_key": secret, "bucket": bucket, "public_url": ""}


def r2_key(rel):
    return "recordings/" + rel


def upload(entry, s=None):
    """Copy one saved recording to R2 and note it on the call. -> True when it's there."""
    s = s or r2()
    path = DIR / entry["file"]
    if not s or not path.is_file():
        return False
    from app.utils import object_storage
    r = object_storage._request("PUT", "r2", s, r2_key(entry["file"]), path.read_bytes(),
                                {"Content-Type": "audio/ogg", "Cache-Control": "private, no-store"})
    if r.status_code >= 300:
        raise RuntimeError(f"R2 upload failed ({object_storage._why(r)})")
    db.db.calls.update_one({"recordings.file": entry["file"]}, {"$set": {"recordings.$.r2": r2_key(entry["file"])}})
    return True


def upload_pending(limit=200):
    """Copy recordings not in R2 yet (an upload that failed, or ones made before R2 was set up). -> how many."""
    s = r2()
    if not s:
        return 0
    n = 0
    for c in db.db.calls.find({"recordings": {"$elemMatch": {"r2": {"$exists": False}}}}, {"recordings": 1}).limit(limit):
        for e in c.get("recordings") or []:
            if not e.get("r2"):
                try:
                    n += upload(e, s)
                except Exception:      # noqa: BLE001 - tried again next hour
                    traceback.print_exc()
                    return n
    return n


def _fetch_back(rel):
    """A recording missing from this server (a new server, a restored backup): fetched from R2. -> the path or None."""
    s = r2()
    if not s:
        return None
    from app.utils import object_storage
    try:
        data = object_storage.get(r2_key(rel), "r2", s)
    except Exception:      # noqa: BLE001
        return None
    path = DIR / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def _delete_r2(keys):
    s = r2()
    if not s:
        return
    from app.utils import object_storage
    for k in keys:
        try:
            object_storage.delete(k, "r2", s)
        except Exception:      # noqa: BLE001 - best effort
            traceback.print_exc()


# ---------- after the call: line up, encode, save (one low-priority thread) ----------

_jobs = queue.Queue(maxsize=200)
_worker = None
_worker_lock = threading.Lock()


def _ensure_worker():
    global _worker
    with _worker_lock:
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_work, name="call-recordings", daemon=True)
            _worker.start()


def _work():
    try:                                # this thread only: the lowest CPU priority (Linux)
        os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 19)
    except Exception:      # noqa: BLE001
        pass
    while True:
        rec = _jobs.get()
        try:
            save(rec)
        except Exception:      # noqa: BLE001 - only this recording is lost
            traceback.print_exc()


def _clip(url):
    """A reply's audio as 16 kHz int16 samples (the TTS writes 24 kHz WAV)."""
    import soundfile as sf
    from app.services.voice import tts
    data, sr = sf.read(str(tts.path_for_url(url)), dtype="int16", always_2d=False)
    if data.ndim > 1:
        data = data[:, 0]
    if sr != SR and len(data):
        n = int(len(data) * SR / sr)
        data = np.interp(np.linspace(0, len(data) - 1, n), np.arange(len(data)), data).astype(np.int16)
    return data


def timeline(events, length_of):
    """[(start sample, url, samples to use)]: replies play one after another from when they were sent; a barge-in
    ends the one playing and drops the rest of the queue (as the caller heard it)."""
    out, cursor = [], 0
    for ev in events:
        t = int(ev[1] * SR)
        if ev[0] == "play":
            try:
                n = length_of(ev[2])
            except Exception:      # noqa: BLE001 - a reply whose audio is gone: skip it
                continue
            start = max(t, cursor)
            out.append([start, ev[2], n])
            cursor = start + n
        else:
            out = [x for x in out if x[0] < t]
            for x in out:
                x[2] = min(x[2], max(0, t - x[0]))
            cursor = t
    return [tuple(x) for x in out if x[2] > 0]


def save(rec):
    caller = np.frombuffer(bytes(rec.caller[: len(rec.caller) // 2 * 2]), dtype="<i2")
    cache = {}

    def length_of(url):
        if url not in cache:
            cache[url] = _clip(url)
        return len(cache[url])
    plan = timeline(rec.events, length_of)
    total = max([len(caller)] + [s + n for s, _, n in plan])
    if total < SR // 2:
        return None                     # under half a second: nothing worth keeping
    stereo = np.zeros((total, 2), dtype=np.int16)
    stereo[: len(caller), 0] = caller
    agent = np.zeros(total, dtype=np.int32)
    for s, url, n in plan:
        agent[s: s + n] += cache[url][:n]
    stereo[:, 1] = np.clip(agent, -32768, 32767)
    folder = DIR / rec.tenant_id
    folder.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(DIR, 0o700)
    except OSError:
        pass
    n_existing = len((db.db.calls.find_one({"_id": rec.call_id}, {"recordings": 1}) or {}).get("recordings") or [])
    name = f"{rec.call_id}{'-' + str(n_existing + 1) if n_existing else ''}.ogg"
    with tempfile.NamedTemporaryFile(suffix=".pcm", dir=folder, delete=False) as f:
        f.write(stereo.tobytes())
        raw = f.name
    try:
        subprocess.run(["nice", "-n", "19", "ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "s16le", "-ar",
                        str(SR), "-ac", "2", "-i", raw, "-c:a", "libopus", "-b:a", "32k", "-application", "voip",
                        str(folder / name)], check=True, timeout=600)
    finally:
        os.unlink(raw)
    entry = {"file": f"{rec.tenant_id}/{name}", "seconds": round(total / SR, 1), "bytes": (folder / name).stat().st_size,
             "channel": rec.channel, "mode": rec.mode, "place": rec.place, "made_at": db.now()}
    db.db.calls.update_one({"_id": rec.call_id}, {"$push": {"recordings": entry}})
    try:
        upload(entry)                   # the off-server copy; if R2 is down, the hourly sweep tries again
    except Exception:      # noqa: BLE001
        traceback.print_exc()
    return entry


# ---------- playing them back (signed links: an <audio> tag can't send the login header) ----------

def _sig(rel, exp):
    return hmac.new(config.SESSION_SECRET.encode(), f"rec:{rel}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]


def link(rel, now=None):
    exp = int((now or time.time()) + LINK_S)
    return f"/api/recordings/{rel}?exp={exp}&sig={_sig(rel, exp)}"


def file_for(rel, exp, sig):
    """The file behind a signed link, or None (expired, wrong signature, or not a recording)."""
    try:
        if int(exp) < time.time() or not hmac.compare_digest(_sig(rel, int(exp)), sig or ""):
            return None
    except (TypeError, ValueError):
        return None
    path = (DIR / rel).resolve()
    if not str(path).startswith(str(DIR.resolve()) + os.sep):
        return None
    return path if path.is_file() else _fetch_back(rel)


def delete_for_conversation(tenant_id, conversation_id):
    """Erase the recordings of one conversation's calls, here and in R2 (a customer's deletion request). Called before
    those calls are deleted (it reads them). -> files removed."""
    n, keys = 0, []
    for c in db.db.calls.find({"tenant_id": tenant_id, "conversation_id": conversation_id}, {"recordings": 1}):
        for e in c.get("recordings") or []:
            if e.get("r2"):
                keys.append(e["r2"])
            rel = str(e.get("file") or "")
            path = (DIR / rel).resolve()
            if rel.startswith(f"{tenant_id}/") and str(path).startswith(str(DIR.resolve()) + os.sep) and path.is_file():
                path.unlink(missing_ok=True)
                n += 1
            elif e.get("r2"):
                n += 1
    _delete_r2(keys)
    return n


def delete_tenant(tenant_id):
    """Erase a business's recordings: here and in R2. Called before its calls are deleted (it reads them)."""
    keys = [e["r2"] for c in db.db.calls.find({"tenant_id": tenant_id, "recordings.r2": {"$exists": True}}, {"recordings": 1})
            for e in c.get("recordings") or [] if e.get("r2")]
    _delete_r2(keys)
    folder = DIR / tenant_id
    if ".." not in tenant_id and folder.is_dir():
        shutil.rmtree(folder, ignore_errors=True)


def sweep(s=None):
    """Delete recordings older than retention_days (0 = keep forever). -> files removed."""
    days = (s or settings())["retention_days"]
    if not days or not DIR.exists():
        return 0
    cutoff, n = time.time() - days * 86400, 0
    for p in DIR.glob("*/*.ogg"):
        if p.stat().st_mtime < cutoff:
            p.unlink(missing_ok=True)
            n += 1
    old = db.now() - timedelta(days=days)
    _delete_r2([e["r2"] for c in db.db.calls.find({"recordings.made_at": {"$lt": old}}, {"recordings": 1})
                for e in c.get("recordings") or [] if e.get("r2") and e.get("made_at") and e["made_at"] < old])
    if n:
        db.db.calls.update_many({}, {"$pull": {"recordings": {"made_at": {"$lt": db.now() - timedelta(days=days)}}}})
    return n


def admin_view():
    recorded_calls = db.db.calls.count_documents({"recordings.0": {"$exists": True}})
    waiting = db.db.calls.count_documents({"recordings": {"$elemMatch": {"r2": {"$exists": False}}}})
    bucket = (r2() or {}).get("bucket")

    return {
        "settings": settings(),
        "recorded_calls": recorded_calls,
        "default_notice": NOTICE,
        "r2_bucket": bucket,
        "r2_waiting": waiting,
    }


def update_admin_settings(body, user):
    from app.utils.common import audit

    saved = save_settings(body, by=user.get("email"))
    audit(user, "recording.settings", "phone notice on" if saved["phone_notice"] else "phone notice off")
    return admin_view()

