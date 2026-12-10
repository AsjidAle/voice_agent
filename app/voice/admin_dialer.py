"""Outbound and inbound calls in Platform Admin via Twilio or SignalWire, with stereo call recording,
local Parakeet STT transcription, and LLM-extracted sales strategy & notes.

Outbound:
- browser: dials `to_number` from `from_number`; when answered, streams audio via `<Connect><Stream>` to/from the
  admin's browser WebSocket (16 kHz mono PCM16 <-> 8 kHz mu-law) and records both sides into stereo Opus.
- phone: dials `my_number` from `from_number`; when the admin picks up, `<Dial callerId={from_number}>` connects
  them to `to_number` with dual-channel provider recording.

Inbound ("Kept for us" numbers):
- When a number marked "Kept for us" receives a call, `incoming_webhook` rings every open Platform Admin browser
  via `/api/platform/telephony/inbox/ws` and puts the caller on a brief hold. Clicking Answer redirects the caller's
  live leg into `<Connect><Stream>` and records + analyzes the call.
"""
import asyncio
import base64
import hashlib
import hmac
import json
import os
import queue
import re
import secrets
import subprocess
import tempfile
import threading
import time
import traceback
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

import httpx
import numpy as np
from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from .. import config, db, llm, security
from ..api.base import ApiError, NotFound
from ..services.common import audit
from . import twilio

router = APIRouter()

SR = 16000
REC_DIR = config.DATA_DIR / "admin_recordings"
_E164_RE = re.compile(r"^\+[1-9]\d{7,14}$")
_ENDED = ("completed", "busy", "no-answer", "failed", "canceled", "ended")
_VALID_STAGES = ("lead", "contacted", "demo_sent", "replied", "booked", "won", "lost")
_INBOX_TOKEN_S = 3600
_AUDIO_LINK_S = 3600

_calls = {}
_by_sid = {}
_inbox_clients = {}   # ws -> admin email
_inbox_tokens = {}    # token -> (email, expires_at)

_rec_jobs = queue.Queue(maxsize=200)
_rec_worker = None
_rec_lock = threading.Lock()


def _col():
    return db.db["admin_calls"]


def _audio_sig(call_id, exp):
    return hmac.new(security._master(), f"admin_rec|{call_id}|{exp}".encode(), hashlib.sha256).hexdigest()[:24]


def recording_url(call_id):
    exp = int(time.time()) + _AUDIO_LINK_S
    return f"/api/platform/telephony/call/{call_id}/audio?exp={exp}&sig={_audio_sig(call_id, exp)}"


def valid_recording_sig(call_id, exp, sig):
    try:
        return int(exp) > time.time() and hmac.compare_digest(sig or "", _audio_sig(call_id, int(exp)))
    except ValueError:
        return False


def _serialize(doc):
    if not doc:
        return None
    out = {
        "id": doc.get("_id") or doc.get("id"),
        "direction": doc.get("direction") or "outbound",
        "provider": doc.get("provider") or "twilio",
        "from_number": doc.get("from_number") or "",
        "to_number": doc.get("to_number") or "",
        "mode": doc.get("mode") or "browser",
        "my_number": doc.get("my_number") or "",
        "contact_email": doc.get("contact_email") or "",
        "contact_name": doc.get("contact_name") or "",
        "business": doc.get("business") or "",
        "call_sid": doc.get("call_sid") or "",
        "status": doc.get("status") or "ended",
        "created_at": doc.get("created_at") or 0,
        "ended_at": doc.get("ended_at"),
        "duration_s": int(doc.get("duration_s") or 0),
        "has_recording": bool(doc.get("has_recording")),
        "recording_url": recording_url(doc.get("_id") or doc.get("id")) if doc.get("has_recording") else None,
        "transcript": doc.get("transcript") or "",
        "summary": doc.get("summary") or "",
        "strategy": doc.get("strategy") or "",
        "extracted_notes": doc.get("extracted_notes") or "",
        "suggested_stage": doc.get("suggested_stage") or "",
        "analysis_status": doc.get("analysis_status") or "none",
    }
    return out


class AdminCall:
    def __init__(self, call_id, provider, from_number, to_number, mode, my_number, admin,
                 direction="outbound", contact_email="", contact_name="", business=""):
        self.id = call_id
        self.provider = provider
        self.direction = direction
        self.from_number = from_number
        self.to_number = to_number
        self.mode = mode
        self.my_number = my_number
        self.contact_email = (contact_email or "").strip().lower()
        self.contact_name = (contact_name or "").strip()
        self.business = (business or "").strip()
        self.admin_email = (admin or {}).get("email") or ""
        self.ws_token = secrets.token_urlsafe(24)
        self.call_sid = ""
        self.stream_sid = ""
        self.status = "initiating"
        self.created_at = time.time()
        self.ended_at = None
        self.connected_at = None
        self.duration_s = 0
        self.ws_browser = None
        self.ws_provider = None
        self.lock = asyncio.Lock()
        self.closed = asyncio.Event()
        self.rec_t0 = None
        self.remote_chunks = []   # [(offset_s, pcm16_bytes)]
        self.admin_chunks = []    # [(offset_s, pcm16_bytes)]
        self.rec_queued = False

    def doc(self):
        return {
            "_id": self.id,
            "direction": self.direction,
            "provider": self.provider,
            "from_number": self.from_number,
            "to_number": self.to_number,
            "mode": self.mode,
            "my_number": self.my_number,
            "contact_email": self.contact_email,
            "contact_name": self.contact_name,
            "business": self.business,
            "admin_email": self.admin_email,
            "call_sid": self.call_sid,
            "status": self.status,
            "created_at": self.created_at,
            "ended_at": self.ended_at,
            "duration_s": self.duration_s,
        }

    def summary(self):
        saved = _col().find_one({"_id": self.id})
        merged = {**self.doc(), **(saved or {}), "status": self.status, "ended_at": self.ended_at,
                  "duration_s": self.duration_s or int((saved or {}).get("duration_s") or 0)}
        return _serialize(merged)


def _clean_e164(raw, label):
    n = re.sub(r"[\s().-]", "", (raw or "").strip())
    if not _E164_RE.fullmatch(n):
        raise ApiError(f"{label}: enter a full E.164 phone number, e.g. +14409043909", 422)
    return n


def _remember(call):
    if call.connected_at and call.ended_at and not call.duration_s:
        call.duration_s = max(1, int(round(call.ended_at - call.connected_at)))
    _col().update_one({"_id": call.id}, {"$set": call.doc()}, upsert=True)


def _drop_call(call):
    _calls.pop(call.id, None)
    if call.call_sid and _by_sid.get(call.call_sid) is call:
        _by_sid.pop(call.call_sid, None)


def _connect_stream_twiml(call):
    stream_url = twilio.public_url(
        f"{twilio.webhook_prefix(call.provider)}/admin-call-stream/{call.id}"
    ).replace("https://", "wss://").replace("http://", "ws://")
    token = twilio.stream_token("admin", call.id, provider=call.provider)
    return twilio.twiml(
        f"<Connect><Stream url={quoteattr(stream_url)}>"
        f"<Parameter name=\"token\" value={quoteattr(token)}/>"
        f"</Stream></Connect>",
        "<Hangup/>",
    )


async def _notify_browser(call, payload):
    ws = call.ws_browser
    if ws is None:
        return
    try:
        await ws.send_text(json.dumps(payload))
    except Exception:
        pass


async def _broadcast_inbox(payload):
    msg = json.dumps(payload)
    for ws in list(_inbox_clients):
        try:
            await ws.send_text(msg)
        except Exception:
            _inbox_clients.pop(ws, None)


def _hangup_provider(call):
    if call.call_sid and call.status not in _ENDED:
        twilio._api(f"/Calls/{call.call_sid}.json", {"Status": "completed"}, provider=call.provider)


# ---------- Recording + Background STT & AI Strategy Extraction ----------

def _ensure_rec_worker():
    global _rec_worker
    with _rec_lock:
        if _rec_worker is None or not _rec_worker.is_alive():
            _rec_worker = threading.Thread(target=_work_recordings, name="admin-call-recordings", daemon=True)
            _rec_worker.start()


def _work_recordings():
    try:
        os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 19)
    except Exception:  # noqa: BLE001
        pass
    while True:
        job = _rec_jobs.get()
        try:
            kind = job[0]
            if kind == "save_browser":
                _save_browser_recording(*job[1:])
            elif kind == "save_remote":
                _save_remote_recording(*job[1:])
            elif kind == "analyze":
                analyze_call_recording(job[1])
        except Exception:  # noqa: BLE001
            traceback.print_exc()


def _queue_browser_recording(call):
    if call.rec_queued or (not call.remote_chunks and not call.admin_chunks):
        return
    call.rec_queued = True
    _col().update_one({"_id": call.id}, {"$set": {"analysis_status": "processing"}}, upsert=True)
    try:
        _rec_jobs.put_nowait(("save_browser", call.id, list(call.remote_chunks), list(call.admin_chunks)))
        _ensure_rec_worker()
    except Exception:  # noqa: BLE001
        traceback.print_exc()


def _mix_chunks(chunks, total):
    buf = np.zeros(total, dtype=np.int32)
    for offset_s, raw in chunks:
        samples = np.frombuffer(raw[: len(raw) // 2 * 2], dtype="<i2")
        if not len(samples):
            continue
        start = max(0, int(round(offset_s * SR)))
        end = min(total, start + len(samples))
        if end > start:
            buf[start:end] += samples[: end - start]
    return np.clip(buf, -32768, 32767).astype(np.int16)


def _save_browser_recording(call_id, remote_chunks, admin_chunks):
    max_s = 0.0
    for chunk_list in (remote_chunks, admin_chunks):
        for off_s, raw in chunk_list:
            max_s = max(max_s, off_s + (len(raw) // 2) / SR)
    total = int(round(max_s * SR))
    if total < SR // 2:
        _col().update_one({"_id": call_id}, {"$set": {"analysis_status": "none"}})
        return
    stereo = np.zeros((total, 2), dtype=np.int16)
    stereo[:, 0] = _mix_chunks(remote_chunks, total)
    stereo[:, 1] = _mix_chunks(admin_chunks, total)

    REC_DIR.mkdir(parents=True, exist_ok=True)
    ogg_path = REC_DIR / f"{call_id}.ogg"
    wav_path = REC_DIR / f"{call_id}.wav"
    saved_path = None
    with tempfile.NamedTemporaryFile(suffix=".pcm", dir=REC_DIR, delete=False) as f:
        f.write(stereo.tobytes())
        raw_pcm = f.name
    try:
        try:
            subprocess.run([
                "nice", "-n", "19", "ffmpeg", "-nostdin", "-loglevel", "error", "-y",
                "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", raw_pcm,
                "-c:a", "libopus", "-b:a", "32k", "-application", "voip", str(ogg_path),
            ], check=True, timeout=600)
            saved_path = ogg_path
        except Exception:
            import soundfile as sf
            sf.write(str(wav_path), stereo, SR, subtype="PCM_16")
            saved_path = wav_path
    finally:
        if os.path.exists(raw_pcm):
            os.unlink(raw_pcm)

    dur = max(1, int(round(total / SR)))
    _col().update_one({"_id": call_id}, {"$set": {
        "has_recording": True,
        "recording_file": saved_path.name,
        "duration_s": dur,
    }})
    analyze_call_recording(call_id)


def _save_remote_recording(call_id, url, provider, duration_s):
    _, sid, token, _ = twilio._api_target(provider=provider)
    if not sid or not token:
        return
    try:
        with httpx.Client(timeout=30, auth=(sid, token), follow_redirects=True) as c:
            r = c.get(url)
        if r.status_code >= 400 or not r.content:
            return
    except httpx.HTTPError:
        return
    REC_DIR.mkdir(parents=True, exist_ok=True)
    ext = ".wav" if url.lower().endswith(".wav") else ".mp3"
    out_path = REC_DIR / f"{call_id}{ext}"
    out_path.write_bytes(r.content)
    upd = {"has_recording": True, "recording_file": out_path.name, "analysis_status": "processing"}
    if duration_s:
        upd["duration_s"] = int(duration_s)
    _col().update_one({"_id": call_id}, {"$set": upd})
    analyze_call_recording(call_id)


def _decode_stereo_16k(path: Path):
    import soundfile as sf
    if path.suffix.lower() == ".wav":
        data, sr = sf.read(str(path), dtype="float32", always_2d=True)
        if sr != SR and len(data):
            n = int(len(data) * SR / sr)
            cols = [np.interp(np.linspace(0, len(data) - 1, n), np.arange(len(data)), data[:, ch])
                    for ch in range(data.shape[1])]
            data = np.stack(cols, axis=1).astype(np.float32)
        return data
    from . import stt
    p = subprocess.run([
        stt.FFMPEG, "-hide_banner", "-loglevel", "error", "-i", str(path),
        "-f", "s16le", "-ac", "2", "-ar", str(SR), "pipe:1",
    ], capture_output=True, timeout=120)
    if p.returncode != 0 or not p.stdout:
        raise ValueError("Could not decode recording")
    arr = np.frombuffer(p.stdout[: len(p.stdout) // 4 * 4], dtype="<i2").reshape(-1, 2)
    return arr.astype(np.float32) / 32768.0


def _voiced_segments(samples):
    """Split a mono 16 kHz float32 track into [(start_s, float32_chunk)] on pauses >= 0.6 s (max 24 s)."""
    win = SR // 50  # 20 ms
    n_frames = len(samples) // win
    if not n_frames:
        return []
    rms = np.sqrt((samples[: n_frames * win].reshape(n_frames, win) ** 2).mean(axis=1))
    peak = float(rms.max()) if len(rms) else 0.0
    if peak < 0.005:
        return []
    thresh = max(0.006, 0.07 * peak)
    voiced = rms > thresh
    gap_limit = 30      # 0.6 s
    max_frames = 1200   # 24 s
    segs, start, last_voice = [], None, None
    for i, v in enumerate(voiced):
        if v:
            if start is None:
                start = max(0, i - 5)
            last_voice = i
            if i - start >= max_frames:
                segs.append((start * 0.02, samples[start * win: min(len(samples), (i + 2) * win)]))
                start, last_voice = None, None
        elif start is not None and (i - last_voice) >= gap_limit:
            end = min(len(samples), (last_voice + 6) * win)
            if (end - start * win) >= int(0.25 * SR):
                segs.append((start * 0.02, samples[start * win:end]))
            start, last_voice = None, None
    if start is not None and last_voice is not None:
        end = min(len(samples), (last_voice + 6) * win)
        if (end - start * win) >= int(0.25 * SR):
            segs.append((start * 0.02, samples[start * win:end]))
    return segs


def _transcribe_recording(path: Path):
    from . import stt
    audio = _decode_stereo_16k(path)
    if not len(audio):
        return ""
    model = stt._get()
    utterances = []
    if audio.shape[1] >= 2:
        tracks = [("Lead", audio[:, 0]), ("You", audio[:, 1])]
    else:
        tracks = [("Call", audio[:, 0])]
    for speaker, track in tracks:
        for start_s, chunk in _voiced_segments(track):
            text = (model.recognize(chunk, sample_rate=SR) or "").strip()
            if text:
                utterances.append((start_s, speaker, text))
    utterances.sort(key=lambda x: x[0])
    return "\n".join(f"[{spk}] {txt}" for _, spk, txt in utterances)


def _extract_insights(doc, transcript):
    if not transcript.strip():
        return {
            "summary": "No speech detected in this recording.",
            "extracted_notes": "",
            "strategy": "",
            "suggested_stage": "",
        }
    contact_ctx = ""
    if doc.get("contact_email"):
        from .. import mailer
        c = mailer.contacts.find_one({"_id": doc["contact_email"]}) or {}
        parts = [
            f"Lead: {c.get('name') or doc.get('contact_name') or doc['contact_email']}",
            f"Business: {c.get('business') or doc.get('business') or ''}",
            f"Stage: {c.get('stage') or 'lead'}",
            f"Ad offer: {c.get('ad_offer') or ''}",
            f"Existing notes: {c.get('notes') or ''}",
        ]
        contact_ctx = "\n".join(p for p in parts if not p.endswith(": "))

    if llm.available():
        try:
            res = llm.chat_json([
                {"role": "system", "content": (
                    "You are a B2B sales strategist analyzing a recorded sales call for Reyoz (AI receptionist & voice agent SaaS). "
                    "Return strict JSON with keys: "
                    "\"summary\" (1-2 sentence call recap), "
                    "\"extracted_notes\" (concise bullet list string of key facts, pain points, objections, decision-maker info, timeline/budget), "
                    "\"strategy\" (concrete recommended next-step sales strategy and follow-up angle tailored to this lead), "
                    "\"suggested_stage\" (one of: lead, contacted, demo_sent, replied, booked, won, lost)."
                )},
                {"role": "user", "content": (
                    f"{contact_ctx}\n\nCall transcript:\n{transcript[:6000]}"
                ).strip()},
            ], max_tokens=512, timeout=45)
            stage = str(res.get("suggested_stage") or "").strip().lower()
            notes = res.get("extracted_notes") or ""
            if isinstance(notes, list):
                notes = "\n".join(f"- {x}" for x in notes if str(x).strip())
            strat = res.get("strategy") or ""
            if isinstance(strat, list):
                strat = "\n".join(f"- {x}" for x in strat if str(x).strip())
            return {
                "summary": str(res.get("summary") or "").strip(),
                "extracted_notes": str(notes).strip(),
                "strategy": str(strat).strip(),
                "suggested_stage": stage if stage in _VALID_STAGES else "",
            }
        except Exception:  # noqa: BLE001
            traceback.print_exc()

    lines = [ln.strip() for ln in transcript.splitlines() if ln.strip()]
    return {
        "summary": f"Recorded call ({len(lines)} spoken segments).",
        "extracted_notes": "\n".join(f"- {ln}" for ln in lines[:8]),
        "strategy": "Follow up with a tailored demo email referencing the points discussed on this call.",
        "suggested_stage": "contacted",
    }


def analyze_call_recording(call_id):
    doc = _col().find_one({"_id": call_id})
    if not doc or not doc.get("recording_file"):
        return None
    path = REC_DIR / doc["recording_file"]
    if not path.is_file():
        return None
    _col().update_one({"_id": call_id}, {"$set": {"analysis_status": "processing"}})
    try:
        transcript = _transcribe_recording(path)
        insights = _extract_insights(doc, transcript)
        _col().update_one({"_id": call_id}, {"$set": {
            "transcript": transcript,
            **insights,
            "analysis_status": "ready",
        }})
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        _col().update_one({"_id": call_id}, {"$set": {"analysis_status": "error"}})
    return _serialize(_col().find_one({"_id": call_id}))


# ---------- Inbox (real-time incoming call alerts for Kept-for-us numbers) ----------

def mint_inbox_token(admin):
    now = time.time()
    for k in [k for k, (_e, exp) in _inbox_tokens.items() if exp < now]:
        _inbox_tokens.pop(k, None)
    tok = secrets.token_urlsafe(24)
    _inbox_tokens[tok] = ((admin or {}).get("email") or "admin", now + _INBOX_TOKEN_S)
    ringing = [c.summary() for c in _calls.values() if c.direction == "inbound" and c.status == "ringing" and not c.closed.is_set()]
    return {"token": tok, "ringing": ringing, "history": list_history()}


@router.websocket("/api/platform/telephony/inbox/ws")
async def admin_inbox_ws(ws: WebSocket):
    await ws.accept()
    tok = ws.query_params.get("token", "")
    info = _inbox_tokens.get(tok)
    if not info or info[1] < time.time():
        _inbox_tokens.pop(tok, None)
        return await ws.close(code=4403)
    _inbox_clients[ws] = info[0]
    ringing = [c.summary() for c in _calls.values() if c.direction == "inbound" and c.status == "ringing" and not c.closed.is_set()]
    try:
        await ws.send_text(json.dumps({"type": "snapshot", "ringing": ringing}))
        while True:
            msg = await ws.receive_text()
            if msg == "ping":
                await ws.send_text('{"type":"pong"}')
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        _inbox_clients.pop(ws, None)


async def incoming_webhook(p, prov):
    """Handle an inbound call to a 'Kept for us' number: ring Platform Admin browsers if online."""
    from_num = (p.get("From") or "Unknown").strip()
    to_num = re.sub(r"[\s().-]", "", p.get("To") or "")
    call_sid = (p.get("CallSid") or "").strip()
    if not _inbox_clients:
        return twilio.twiml(
            twilio.say("Sorry, nobody is available to take your call right now. Please try again later."),
            "<Hangup/>",
        )
    cid = db.new_id("ac")
    call = AdminCall(cid, prov, from_num, to_num, "browser", "", None, direction="inbound")
    call.call_sid = call_sid
    call.status = "ringing"
    _calls[cid] = call
    if call_sid:
        _by_sid[call_sid] = call
    _remember(call)
    await _broadcast_inbox({"type": "incoming_call", "call": call.summary()})
    return twilio.twiml(
        twilio.say("Connecting you now, please hold."),
        '<Pause length="25"/>',
        twilio.say("Sorry, nobody could answer right now. Please try again later."),
        "<Hangup/>",
    )


def answer_inbound(call_id, admin):
    call = _calls.get(call_id)
    if not call or call.direction != "inbound" or call.closed.is_set() or call.status in _ENDED:
        raise NotFound("That incoming call is no longer ringing")
    res = twilio._api(
        f"/Calls/{call.call_sid}.json",
        {"Twiml": _connect_stream_twiml(call)},
        provider=call.provider,
    )
    if not res:
        raise ApiError("Couldn't connect that incoming call right now", 502)
    call.status = "connected"
    call.connected_at = call.connected_at or time.time()
    call.admin_email = (admin or {}).get("email") or call.admin_email
    _remember(call)
    audit(admin, "phone.inbound_answer", call.from_number, {"to": call.to_number, "provider": call.provider, "id": call.id})
    return {**call.summary(), "ws_token": call.ws_token}


async def on_provider_status(call_sid, status):
    call = _by_sid.get(call_sid)
    if not call:
        return
    st = (status or "").strip().lower()
    if st in _ENDED:
        call.status = st
        call.ended_at = call.ended_at or time.time()
        call.closed.set()
        _remember(call)
        _queue_browser_recording(call)
        _drop_call(call)
        await _notify_browser(call, {"type": "status", "status": st})
        await _broadcast_inbox({"type": "incoming_handled", "id": call.id, "status": st})


# ---------- Outbound & shared call controls ----------

def start_call(from_number, to_number, mode, my_number, admin, contact_email="", contact_name="", business="", provider=""):
    if not twilio.configured():
        raise ApiError("Connect Twilio or SignalWire first before making calls", 409)
    if mode not in ("browser", "phone"):
        raise ApiError("Choose either browser or phone call mode", 422)
    from_e164 = _clean_e164(from_number, "From number")
    to_e164 = _clean_e164(to_number, "To number")
    my_e164 = _clean_e164(my_number, "Your phone number") if mode == "phone" else ""
    if mode == "phone" and my_e164 == to_e164:
        raise ApiError("Your phone number and destination number cannot be the same", 422)

    from ..services import phone_admin
    prov = phone_admin.provider_for_number(from_e164, provider)   # the account the From number is in
    cid = db.new_id("ac")
    call = AdminCall(cid, prov, from_e164, to_e164, mode, my_e164, admin, direction="outbound",
                     contact_email=contact_email, contact_name=contact_name, business=business)
    _calls[cid] = call

    prefix = twilio.webhook_prefix(prov)
    sig = twilio.link_token("admin", cid, provider=prov)
    answer_path = f"{prefix}/admin-call-answer" if mode == "browser" else f"{prefix}/admin-bridge-answer"
    answer_url = twilio.public_url(answer_path, id=cid, sig=sig)
    status_url = twilio.public_url(f"{prefix}/admin-call-status", id=cid, sig=sig)

    res, api_err = twilio._api_result("/Calls.json", {
        "To": to_e164 if mode == "browser" else my_e164,
        "From": from_e164,
        "Url": answer_url,
        "Method": "POST",
        "StatusCallback": status_url,
        "StatusCallbackMethod": "POST",
        "StatusCallbackEvent": "completed",
        "TimeLimit": 3600,
    }, provider=prov)
    if not res or not res.get("sid"):
        _drop_call(call)
        call.status = "failed"
        call.ended_at = time.time()
        call.closed.set()
        _remember(call)
        hint = " (If calling an international number like +92, make sure International Services / Geographic Permissions are enabled on your account.)" if not to_e164.startswith("+1") else ""
        raise ApiError(
            (api_err or "The telephony provider couldn't place that call.") + hint,
            502,
        )

    call.call_sid = res["sid"]
    _by_sid[call.call_sid] = call
    call.status = "ringing"
    _remember(call)
    audit(admin, "phone.outbound_call", to_e164, {"from": from_e164, "mode": mode, "provider": prov, "id": cid, "contact": call.contact_email})
    return {**call.summary(), "ws_token": call.ws_token}


def get_call(call_id):
    call = _calls.get(call_id)
    if call:
        return call.summary()
    doc = _col().find_one({"_id": call_id})
    if doc:
        return _serialize(doc)
    raise NotFound("Call not found")


def list_history(contact_email=""):
    q = {}
    if (contact_email or "").strip():
        q["contact_email"] = contact_email.strip().lower()
    return [_serialize(d) for d in _col().find(q).sort("created_at", -1).limit(50)]


def recording_file_for(call_id):
    doc = _col().find_one({"_id": call_id}, {"recording_file": 1})
    name = (doc or {}).get("recording_file")
    if not name:
        return None
    path = REC_DIR / name
    return path if path.is_file() else None


async def hangup_call_async(call_id, admin=None):
    call = _calls.get(call_id)
    if not call:
        doc = _col().find_one({"_id": call_id})
        if doc:
            return _serialize(doc)
        raise NotFound("Call not found")
    await run_in_threadpool(_hangup_provider, call)
    if call.status not in _ENDED:
        call.status = "ended"
    call.ended_at = call.ended_at or time.time()
    call.closed.set()
    _remember(call)
    _queue_browser_recording(call)
    _drop_call(call)
    await _notify_browser(call, {"type": "status", "status": call.status})
    await _broadcast_inbox({"type": "incoming_handled", "id": call.id, "status": call.status})
    if admin:
        audit(admin, "phone.outbound_hangup", call.to_number, {"id": call_id, "provider": call.provider})
    return call.summary()


def hangup_call(call_id, admin=None):
    call = _calls.get(call_id)
    if not call:
        doc = _col().find_one({"_id": call_id})
        if doc:
            return _serialize(doc)
        raise NotFound("Call not found")
    _hangup_provider(call)
    if call.status not in _ENDED:
        call.status = "ended"
    call.ended_at = call.ended_at or time.time()
    call.closed.set()
    _remember(call)
    _queue_browser_recording(call)
    _drop_call(call)
    if admin:
        audit(admin, "phone.outbound_hangup", call.to_number, {"id": call_id, "provider": call.provider})
    return call.summary()


def _check_admin_link(request):
    q = request.query_params
    prov = twilio._req_provider(request)
    cid = q.get("id", "")
    want = twilio.link_token("admin", cid, provider=prov)
    if not cid or not hmac.compare_digest(q.get("sig", ""), want):
        raise HTTPException(403, "Invalid link")
    return _calls.get(cid), cid, prov


# ---------- Provider webhooks ----------

@router.post("/api/twilio/admin-call-answer")
@router.post("/api/signalwire/admin-call-answer")
async def admin_call_answer(request: Request):
    """Browser mode: remote party answered; connect their audio stream to the admin's browser WS."""
    await twilio.verified_form(request)
    call, _cid, _prov = _check_admin_link(request)
    if not call or call.closed.is_set():
        return twilio._xml(twilio.twiml("<Hangup/>"))
    call.status = "connected"
    call.connected_at = call.connected_at or time.time()
    _remember(call)
    await _notify_browser(call, {"type": "status", "status": "connected"})
    return twilio._xml(_connect_stream_twiml(call))


@router.post("/api/twilio/admin-bridge-answer")
@router.post("/api/signalwire/admin-bridge-answer")
async def admin_bridge_answer(request: Request):
    """Phone mode: admin picked up their phone; dial the destination using `from_number` as callerId with dual recording."""
    await twilio.verified_form(request)
    call, cid, prov = _check_admin_link(request)
    if not call or call.closed.is_set():
        return twilio._xml(twilio.twiml("<Hangup/>"))
    call.status = "dialing_callee"
    call.connected_at = call.connected_at or time.time()
    _remember(call)
    sig = twilio.link_token("admin", cid, provider=prov)
    done_url = twilio.public_url(f"{twilio.webhook_prefix(prov)}/admin-bridge-done", id=cid, sig=sig)
    rec_url = twilio.public_url(f"{twilio.webhook_prefix(prov)}/admin-call-recording", id=cid, sig=sig)
    return twilio._xml(twilio.twiml(
        twilio.say("Connecting your call now."),
        f'<Dial callerId={quoteattr(call.from_number)} timeout="30" action={quoteattr(done_url)} method="POST" '
        f'record="record-from-answer-dual" recordingStatusCallback={quoteattr(rec_url)} recordingStatusCallbackMethod="POST">'
        f"<Number>{escape(call.to_number)}</Number></Dial>",
        "<Hangup/>",
    ))


@router.post("/api/twilio/admin-bridge-done")
@router.post("/api/signalwire/admin-bridge-done")
async def admin_bridge_done(request: Request):
    p = await twilio.verified_form(request)
    call, _cid, _prov = _check_admin_link(request)
    if call:
        ds = (p.get("DialCallStatus") or "").strip().lower()
        call.status = ds if ds in _ENDED else "completed"
        call.ended_at = time.time()
        call.closed.set()
        _remember(call)
        _drop_call(call)
    return twilio._xml(twilio.twiml("<Hangup/>"))


@router.post("/api/twilio/admin-call-recording")
@router.post("/api/signalwire/admin-call-recording")
async def admin_call_recording(request: Request):
    p = await twilio.verified_form(request)
    _call, cid, prov = _check_admin_link(request)
    url = p.get("RecordingUrl", "")
    dur = int(p.get("RecordingDuration") or 0)
    if url and twilio._valid_recording_url(url, prov):
        try:
            _rec_jobs.put_nowait(("save_remote", cid, url, prov, dur))
            _ensure_rec_worker()
        except Exception:  # noqa: BLE001
            traceback.print_exc()
    return twilio._xml(twilio.twiml())


@router.post("/api/twilio/admin-call-status")
@router.post("/api/signalwire/admin-call-status")
async def admin_call_status(request: Request):
    p = await twilio.verified_form(request)
    call, _cid, _prov = _check_admin_link(request)
    if call:
        st = (p.get("CallStatus") or "").strip().lower()
        if st in _ENDED:
            call.status = st
            call.ended_at = call.ended_at or time.time()
            call.closed.set()
            _remember(call)
            _queue_browser_recording(call)
            _drop_call(call)
            await _notify_browser(call, {"type": "status", "status": st})
            await _broadcast_inbox({"type": "incoming_handled", "id": call.id, "status": st})
    return twilio._xml(twilio.twiml())


@router.get("/api/platform/telephony/call/{call_id}/audio")
def get_admin_call_audio(call_id: str, exp: int = 0, sig: str = ""):
    if not valid_recording_sig(call_id, exp, sig):
        raise HTTPException(403, "Invalid or expired recording link")
    path = recording_file_for(call_id)
    if not path:
        raise NotFound("Recording not found")
    media = "audio/ogg" if path.suffix == ".ogg" else "audio/mpeg" if path.suffix == ".mp3" else "audio/wav"
    return FileResponse(path, media_type=media, headers={"Cache-Control": "private, no-store"})


# ---------- Media stream & browser WebSockets ----------

@router.websocket("/api/twilio/admin-call-stream/{call_id}")
@router.websocket("/api/signalwire/admin-call-stream/{call_id}")
async def admin_call_stream(ws: WebSocket, call_id: str):
    """Provider media stream (8 kHz mu-law) relayed to/from the admin's browser WebSocket (16 kHz PCM16)."""
    await ws.accept()
    prov = twilio._ws_provider(ws)
    try:
        start = await twilio._start_event(ws) if twilio.configured(prov) else None
    except (asyncio.TimeoutError, ValueError, WebSocketDisconnect, RuntimeError):
        start = None
    custom = (start or {}).get("customParameters") or {}
    call = _calls.get(call_id)
    if not start or not call or call.closed.is_set() or not twilio.check_stream_token("admin", call_id, custom.get("token"), provider=prov):
        return await ws.close(code=4403)
    call.stream_sid = start.get("streamSid", "")
    call.ws_provider = ws
    call.rec_t0 = call.rec_t0 or time.monotonic()
    call.connected_at = call.connected_at or time.time()
    if call.status != "connected":
        call.status = "connected"
        _remember(call)
        await _notify_browser(call, {"type": "status", "status": "connected"})
        await _broadcast_inbox({"type": "incoming_handled", "id": call.id, "status": "connected"})
    prev = 0.0
    try:
        while not call.closed.is_set():
            text = await ws.receive_text()
            if len(text) > twilio.MAX_WS_TEXT:
                continue
            try:
                m = json.loads(text)
            except (ValueError, TypeError, RecursionError):
                continue
            ev = m.get("event") if isinstance(m, dict) else None
            if ev == "media" and (m.get("media") or {}).get("track", "inbound") == "inbound":
                try:
                    raw = base64.b64decode((m["media"].get("payload") or "")[:twilio.MAX_WS_TEXT])
                except ValueError:
                    continue
                if raw:
                    pcm, prev = twilio.up_8k_to_16k(twilio.ulaw_decode(raw), prev)
                    pcm_bytes = pcm.tobytes()
                    if call.rec_t0 is not None:
                        call.remote_chunks.append((max(0.0, time.monotonic() - call.rec_t0), pcm_bytes))
                    if call.ws_browser is not None:
                        try:
                            await call.ws_browser.send_bytes(pcm_bytes)
                        except Exception:
                            pass
            elif ev == "stop":
                break
    except (WebSocketDisconnect, RuntimeError):
        pass
    except Exception:
        traceback.print_exc()
    finally:
        if call.ws_provider is ws:
            call.ws_provider = None
        if call.status not in _ENDED:
            call.status = "completed"
        call.ended_at = call.ended_at or time.time()
        call.closed.set()
        _remember(call)
        _queue_browser_recording(call)
        _drop_call(call)
        await _notify_browser(call, {"type": "status", "status": call.status})
        await _broadcast_inbox({"type": "incoming_handled", "id": call.id, "status": call.status})
        try:
            await ws.close()
        except Exception:
            pass


@router.websocket("/api/platform/telephony/call/{call_id}/ws")
async def admin_browser_ws(ws: WebSocket, call_id: str):
    """Admin browser WebSocket: sends 16 kHz PCM16 mic frames, receives 16 kHz PCM16 callee audio + JSON status."""
    await ws.accept()
    call = _calls.get(call_id)
    token = ws.query_params.get("token", "")
    if not call or call.closed.is_set() or not token or not hmac.compare_digest(token, call.ws_token):
        return await ws.close(code=4403)
    call.ws_browser = ws
    await _notify_browser(call, {"type": "status", "status": call.status})
    try:
        while not call.closed.is_set():
            msg = await ws.receive()
            if msg.get("type") == "websocket.disconnect":
                break
            data = msg.get("bytes")
            if data and call.ws_provider is not None and call.stream_sid:
                if call.rec_t0 is not None:
                    call.admin_chunks.append((max(0.0, time.monotonic() - call.rec_t0), bytes(data)))
                pcm = np.frombuffer(data[: len(data) // 2 * 2], dtype="<i2")
                half = pcm[: len(pcm) // 2 * 2].astype(np.int32).reshape(-1, 2).mean(axis=1).astype(np.int16)
                payload = base64.b64encode(twilio.ulaw_encode(half)).decode() if len(half) else ""
                if payload:
                    try:
                        async with call.lock:
                            await call.ws_provider.send_text(json.dumps({
                                "event": "media",
                                "streamSid": call.stream_sid,
                                "media": {"payload": payload},
                            }))
                    except Exception:
                        break
            elif msg.get("text"):
                try:
                    evt = json.loads(msg["text"])
                except (ValueError, TypeError):
                    evt = {}
                if isinstance(evt, dict) and evt.get("type") == "hangup":
                    await run_in_threadpool(_hangup_provider, call)
                    call.status = "ended"
                    call.ended_at = call.ended_at or time.time()
                    call.closed.set()
                    break
    except (WebSocketDisconnect, RuntimeError):
        pass
    except Exception:
        traceback.print_exc()
    finally:
        if call.ws_browser is ws:
            call.ws_browser = None
        if not call.closed.is_set():
            await run_in_threadpool(_hangup_provider, call)
            if call.status not in _ENDED:
                call.status = "ended"
            call.ended_at = call.ended_at or time.time()
            call.closed.set()
            _remember(call)
            _queue_browser_recording(call)
            _drop_call(call)
            await _broadcast_inbox({"type": "incoming_handled", "id": call.id, "status": call.status})
        try:
            await ws.close()
        except Exception:
            pass
