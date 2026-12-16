"""Platform Admin outbound/inbound dialer service: WebRTC/stream relay, stereo recording, STT, and AI insights."""
import asyncio
import hashlib
import hmac
import json
import os
from pathlib import Path
import queue
import re
import secrets
import subprocess
import tempfile
import threading
import time
import traceback
from xml.sax.saxutils import escape, quoteattr

from fastapi import HTTPException, Request, WebSocket, WebSocketDisconnect
import httpx
import numpy as np
from starlette.concurrency import run_in_threadpool

from app.http.controllers import twilio
from app.http.controllers.base import ApiError, NotFound
from app.models import db
from app.services.voice import telephony
from app.utils import config, llm, security
from app.utils.common import audit

SR = 16000
REC_DIR = config.DATA_DIR / "admin_recordings"
_ENDED = ("completed", "busy", "no-answer", "failed", "canceled", "ended")
_VALID_STAGES = ("lead", "contacted", "demo_sent", "replied", "booked", "won", "lost")
_INBOX_TOKEN_S = 3600
_AUDIO_LINK_S = 3600

_calls = {}
_by_sid = {}
_inbox_clients = {}
_inbox_tokens = {}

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
    call_id = doc.get("_id") or doc.get("id")
    has_rec = bool(doc.get("has_recording"))
    return {
        "id": call_id,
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
        "has_recording": has_rec,
        "recording_url": recording_url(call_id) if has_rec else None,
        "transcript": doc.get("transcript") or "",
        "summary": doc.get("summary") or "",
        "strategy": doc.get("strategy") or "",
        "extracted_notes": doc.get("extracted_notes") or "",
        "suggested_stage": doc.get("suggested_stage") or "",
        "analysis_status": doc.get("analysis_status") or "none",
    }


class AdminCall:
    def __init__(
        self,
        call_id,
        provider,
        from_number,
        to_number,
        mode,
        my_number,
        admin,
        direction="outbound",
        contact_email="",
        contact_name="",
        business="",
    ):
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
        self.remote_chunks = []
        self.admin_chunks = []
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
        merged = {
            **self.doc(),
            **(saved or {}),
            "status": self.status,
            "ended_at": self.ended_at,
            "duration_s": self.duration_s or int((saved or {}).get("duration_s") or 0),
        }
        return _serialize(merged)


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
        f'<Parameter name="token" value={quoteattr(token)}/>'
        "</Stream></Connect>",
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


def _mark_call_ended_sync(call, status=None):
    if status:
        call.status = status
    elif call.status not in _ENDED:
        call.status = "ended"
    call.ended_at = call.ended_at or time.time()
    call.closed.set()
    _remember(call)
    _queue_browser_recording(call)
    _drop_call(call)


async def _finalize_call(call, status=None, notify_browser=True, broadcast=True):
    _mark_call_ended_sync(call, status=status)
    if notify_browser:
        await _notify_browser(call, {"type": "status", "status": call.status})
    if broadcast:
        await _broadcast_inbox({"type": "incoming_handled", "id": call.id, "status": call.status})


# ---------- recording + background STT & AI strategy extraction ----------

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


_CHUNK_JITTER_SAMPLES = SR // 4   # absorb up to 250 ms of network/scheduler jitter without gaps


def _place_chunks(chunks):
    """Place sequential PCM16 chunks onto a continuous timeline without burst overlaps or jitter holes."""
    placements, cursor = [], None
    for offset_s, raw in chunks:
        samples = np.frombuffer(raw[:len(raw) // 2 * 2], dtype="<i2")
        if not len(samples):
            continue
        target = max(0, int(round(offset_s * SR)))
        if cursor is None or (target - cursor) > _CHUNK_JITTER_SAMPLES:
            start = target
        else:
            start = cursor
        cursor = start + len(samples)
        placements.append((start, samples))
    return placements, (cursor or 0)


def _mix_chunks(chunks, total, placements=None):
    buf = np.zeros(total, dtype=np.int16)
    if placements is None:
        placements, _ = _place_chunks(chunks)
    for start, samples in placements:
        if start >= total:
            continue
        end = min(total, start + len(samples))
        if end > start:
            buf[start:end] = samples[:end - start]
    return buf


def _save_browser_recording(call_id, remote_chunks, admin_chunks):
    remote_placed, remote_total = _place_chunks(remote_chunks)
    admin_placed, admin_total = _place_chunks(admin_chunks)
    total = max(remote_total, admin_total)
    if total < SR // 2:
        _col().update_one({"_id": call_id}, {"$set": {"analysis_status": "none"}})
        return

    stereo = np.zeros((total, 2), dtype=np.int16)
    stereo[:, 0] = _mix_chunks(remote_chunks, total, placements=remote_placed)
    stereo[:, 1] = _mix_chunks(admin_chunks, total, placements=admin_placed)

    REC_DIR.mkdir(parents=True, exist_ok=True)
    ogg_path = REC_DIR / f"{call_id}.ogg"
    wav_path = REC_DIR / f"{call_id}.wav"

    with tempfile.NamedTemporaryFile(suffix=".pcm", dir=REC_DIR, delete=False) as f:
        f.write(stereo.tobytes())
        raw_pcm = f.name

    try:
        try:
            subprocess.run(
                [
                    "nice", "-n", "19", "ffmpeg", "-nostdin", "-loglevel", "error", "-y",
                    "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", raw_pcm,
                    "-c:a", "libopus", "-b:a", "48k", "-application", "voip", str(ogg_path),
                ],
                check=True,
                timeout=600,
            )
            saved_path = ogg_path
        except Exception:
            import soundfile as sf

            sf.write(str(wav_path), stereo, SR, subtype="PCM_16")
            saved_path = wav_path
    finally:
        if os.path.exists(raw_pcm):
            os.unlink(raw_pcm)

    dur = max(1, int(round(total / SR)))
    _col().update_one(
        {"_id": call_id},
        {"$set": {"has_recording": True, "recording_file": saved_path.name, "duration_s": dur}},
    )
    analyze_call_recording(call_id)


def _save_remote_recording(call_id, url, provider, duration_s):
    _, sid, token, _ = twilio._api_target(provider=provider)
    if not sid or not token:
        return

    try:
        with httpx.Client(timeout=30, auth=(sid, token), follow_redirects=True) as client:
            response = client.get(url)
        if response.status_code >= 400 or not response.content:
            return
    except httpx.HTTPError:
        return

    REC_DIR.mkdir(parents=True, exist_ok=True)
    ext = ".wav" if url.lower().endswith(".wav") else ".mp3"
    out_path = REC_DIR / f"{call_id}{ext}"
    out_path.write_bytes(response.content)

    upd = {"has_recording": True, "recording_file": out_path.name, "analysis_status": "processing"}
    if duration_s:
        upd["duration_s"] = int(duration_s)

    _col().update_one({"_id": call_id}, {"$set": upd})
    analyze_call_recording(call_id)


def _decode_stereo_16k(path: Path):
    import soundfile as sf
    from app.services.voice import stt

    if path.suffix.lower() == ".wav":
        data, sr = sf.read(str(path), dtype="float32", always_2d=True)
        if sr != SR and len(data):
            n = int(len(data) * SR / sr)
            cols = [
                np.interp(np.linspace(0, len(data) - 1, n), np.arange(len(data)), data[:, ch])
                for ch in range(data.shape[1])
            ]
            data = np.stack(cols, axis=1).astype(np.float32)
        return data

    proc = subprocess.run(
        [
            stt.FFMPEG, "-hide_banner", "-loglevel", "error", "-i", str(path),
            "-f", "s16le", "-ac", "2", "-ar", str(SR), "pipe:1",
        ],
        capture_output=True,
        timeout=120,
    )
    if proc.returncode != 0 or not proc.stdout:
        raise ValueError("Could not decode recording")

    arr = np.frombuffer(proc.stdout[:len(proc.stdout) // 4 * 4], dtype="<i2").reshape(-1, 2)
    return arr.astype(np.float32) / 32768.0


def _voiced_segments(samples):
    """Split a mono 16 kHz float32 track into [(start_s, float32_chunk)] on pauses >= 0.6 s."""
    win = SR // 50
    n_frames = len(samples) // win
    if not n_frames:
        return []

    rms = np.sqrt((samples[:n_frames * win].reshape(n_frames, win) ** 2).mean(axis=1))
    peak = float(rms.max()) if len(rms) else 0.0
    if peak < 0.005:
        return []

    ref = float(np.percentile(rms, 98))
    voiced = rms > max(0.006, min(0.025, 0.07 * ref))
    gap_limit = 30
    max_frames = 1200
    min_samples = int(0.25 * SR)

    segs = []
    start = None
    last_voice = None

    for idx, is_voiced in enumerate(voiced):
        if is_voiced:
            if start is None:
                start = max(0, idx - 5)
            last_voice = idx
            if idx - start >= max_frames:
                segs.append((start * 0.02, samples[start * win:min(len(samples), (idx + 2) * win)]))
                start = None
                last_voice = None
        elif start is not None and (idx - last_voice) >= gap_limit:
            end = min(len(samples), (last_voice + 6) * win)
            if (end - start * win) >= min_samples:
                segs.append((start * 0.02, samples[start * win:end]))
            start = None
            last_voice = None

    if start is not None and last_voice is not None:
        end = min(len(samples), (last_voice + 6) * win)
        if (end - start * win) >= min_samples:
            segs.append((start * 0.02, samples[start * win:end]))

    return segs


def _transcribe_recording(path: Path):
    from app.services.voice import stt

    audio = _decode_stereo_16k(path)
    if not len(audio):
        return ""

    model = stt._get()
    tracks = [("Lead", audio[:, 0]), ("You", audio[:, 1])] if audio.shape[1] >= 2 else [("Call", audio[:, 0])]

    utterances = []
    for speaker, track in tracks:
        for start_s, chunk in _voiced_segments(track):
            text = (model.recognize(chunk, sample_rate=SR) or "").strip()
            if text:
                utterances.append((start_s, speaker, text))

    utterances.sort(key=lambda item: item[0])
    return "\n".join(f"[{spk}] {txt}" for _, spk, txt in utterances)


def _contact_context(doc):
    if not doc.get("contact_email"):
        return ""
    from app.services import mailer

    c = mailer.contacts.find_one({"_id": doc["contact_email"]}) or {}
    parts = [
        f"Lead: {c.get('name') or doc.get('contact_name') or doc['contact_email']}",
        f"Business: {c.get('business') or doc.get('business') or ''}",
        f"Stage: {c.get('stage') or 'lead'}",
        f"Ad offer: {c.get('ad_offer') or ''}",
        f"Existing notes: {c.get('notes') or ''}",
    ]
    return "\n".join(p for p in parts if not p.endswith(": "))


def _normalize_list_field(value):
    if isinstance(value, list):
        return "\n".join(f"- {item}" for item in value if str(item).strip())
    return str(value or "").strip()


def _extract_insights(doc, transcript):
    if not transcript.strip():
        return {
            "summary": "No speech detected in this recording.",
            "extracted_notes": "",
            "strategy": "",
            "suggested_stage": "",
        }

    contact_ctx = _contact_context(doc)
    if llm.available():
        try:
            res = llm.chat_json(
                [
                    {
                        "role": "system",
                        "content": (
                            "You are a B2B sales strategist analyzing a recorded sales call for Reyoz (AI receptionist & voice agent SaaS). "
                            "Return strict JSON with keys: "
                            '"summary" (1-2 sentence call recap), '
                            '"extracted_notes" (concise bullet list string of key facts, pain points, objections, decision-maker info, timeline/budget), '
                            '"strategy" (concrete recommended next-step sales strategy and follow-up angle tailored to this lead), '
                            '"suggested_stage" (one of: lead, contacted, demo_sent, replied, booked, won, lost).'
                        ),
                    },
                    {"role": "user", "content": f"{contact_ctx}\n\nCall transcript:\n{transcript[:6000]}".strip()},
                ],
                max_tokens=512,
                timeout=45,
            )
            stage = str(res.get("suggested_stage") or "").strip().lower()
            return {
                "summary": str(res.get("summary") or "").strip(),
                "extracted_notes": _normalize_list_field(res.get("extracted_notes")),
                "strategy": _normalize_list_field(res.get("strategy")),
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
        _col().update_one(
            {"_id": call_id},
            {"$set": {"transcript": transcript, **insights, "analysis_status": "ready"}},
        )
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        _col().update_one({"_id": call_id}, {"$set": {"analysis_status": "error"}})

    return _serialize(_col().find_one({"_id": call_id}))


def analyze_or_404(call_id):
    res = analyze_call_recording(call_id)
    if not res:
        raise NotFound("No recording found for that call")
    return res


# ---------- inbox ----------

def _ringing_calls():
    return [
        c.summary()
        for c in _calls.values()
        if c.direction == "inbound" and c.status == "ringing" and not c.closed.is_set()
    ]


def mint_inbox_token(admin):
    now = time.time()
    for tok in [k for k, (_email, exp) in _inbox_tokens.items() if exp < now]:
        _inbox_tokens.pop(tok, None)

    tok = secrets.token_urlsafe(24)
    _inbox_tokens[tok] = ((admin or {}).get("email") or "admin", now + _INBOX_TOKEN_S)
    return {"token": tok, "ringing": _ringing_calls(), "history": list_history()}


async def run_inbox_ws(ws: WebSocket):
    await ws.accept()
    tok = ws.query_params.get("token", "")
    info = _inbox_tokens.get(tok)
    if not info or info[1] < time.time():
        _inbox_tokens.pop(tok, None)
        return await ws.close(code=4403)

    _inbox_clients[ws] = info[0]
    try:
        await ws.send_text(json.dumps({"type": "snapshot", "ringing": _ringing_calls()}))
        while True:
            msg = await ws.receive_text()
            if msg == "ping":
                await ws.send_text('{"type":"pong"}')
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        _inbox_clients.pop(ws, None)


async def incoming_webhook(p, prov):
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
        await _finalize_call(call, status=st, notify_browser=True, broadcast=True)


# ---------- outbound & shared call controls ----------

def start_call(
    from_number,
    to_number,
    mode,
    my_number,
    admin,
    contact_email="",
    contact_name="",
    business="",
    provider="",
):
    from app.services import phone_admin

    if not twilio.configured():
        raise ApiError("Connect Twilio or SignalWire first before making calls", 409)

    from_e164 = from_number
    to_e164 = to_number
    my_e164 = my_number if mode == "phone" else ""

    prov = phone_admin.provider_for_number(from_e164, provider)
    cid = db.new_id("ac")
    call = AdminCall(
        cid,
        prov,
        from_e164,
        to_e164,
        mode,
        my_e164,
        admin,
        direction="outbound",
        contact_email=contact_email,
        contact_name=contact_name,
        business=business,
    )
    _calls[cid] = call

    prefix = twilio.webhook_prefix(prov)
    sig = twilio.link_token("admin", cid, provider=prov)
    answer_path = f"{prefix}/admin-call-answer" if mode == "browser" else f"{prefix}/admin-bridge-answer"
    answer_url = twilio.public_url(answer_path, id=cid, sig=sig)
    status_url = twilio.public_url(f"{prefix}/admin-call-status", id=cid, sig=sig)

    res, api_err = twilio._api_result(
        "/Calls.json",
        {
            "To": to_e164 if mode == "browser" else my_e164,
            "From": from_e164,
            "Url": answer_url,
            "Method": "POST",
            "StatusCallback": status_url,
            "StatusCallbackMethod": "POST",
            "StatusCallbackEvent": "completed",
            "TimeLimit": 3600,
        },
        provider=prov,
    )
    if not res or not res.get("sid"):
        _drop_call(call)
        call.status = "failed"
        call.ended_at = time.time()
        call.closed.set()
        _remember(call)
        hint = (
            " (If calling an international number like +92, make sure International Services / Geographic Permissions are enabled on your account.)"
            if not to_e164.startswith("+1")
            else ""
        )
        raise ApiError((api_err or "The telephony provider couldn't place that call.") + hint, 502)

    call.call_sid = res["sid"]
    _by_sid[call.call_sid] = call
    call.status = "ringing"
    _remember(call)
    audit(
        admin,
        "phone.outbound_call",
        to_e164,
        {"from": from_e164, "mode": mode, "provider": prov, "id": cid, "contact": call.contact_email},
    )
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
    query = {}
    cleaned = (contact_email or "").strip()
    if cleaned:
        query["contact_email"] = cleaned.lower()
    return [_serialize(doc) for doc in _col().find(query).sort("created_at", -1).limit(50)]


def recording_file_for(call_id):
    doc = _col().find_one({"_id": call_id}, {"recording_file": 1})
    name = (doc or {}).get("recording_file")
    if not name:
        return None
    path = REC_DIR / name
    return path if path.is_file() else None


def _find_live_or_saved(call_id):
    call = _calls.get(call_id)
    if call:
        return call, None
    doc = _col().find_one({"_id": call_id})
    if doc:
        return None, _serialize(doc)
    raise NotFound("Call not found")


async def hangup_call_async(call_id, admin=None):
    call, saved = _find_live_or_saved(call_id)
    if saved is not None:
        return saved

    await run_in_threadpool(_hangup_provider, call)
    await _finalize_call(call, notify_browser=True, broadcast=True)
    if admin:
        audit(admin, "phone.outbound_hangup", call.to_number, {"id": call_id, "provider": call.provider})
    return call.summary()


def hangup_call(call_id, admin=None):
    call, saved = _find_live_or_saved(call_id)
    if saved is not None:
        return saved

    _hangup_provider(call)
    _mark_call_ended_sync(call)
    if admin:
        audit(admin, "phone.outbound_hangup", call.to_number, {"id": call_id, "provider": call.provider})
    return call.summary()


# ---------- provider webhooks ----------

def _check_admin_link(request: Request):
    q = request.query_params
    prov = twilio._req_provider(request)
    cid = q.get("id", "")
    want = twilio.link_token("admin", cid, provider=prov)
    if not cid or not hmac.compare_digest(q.get("sig", ""), want):
        raise HTTPException(403, "Invalid link")
    return _calls.get(cid), cid, prov


async def handle_call_answer(request: Request):
    await twilio.verified_form(request)
    call, _cid, _prov = _check_admin_link(request)
    if not call or call.closed.is_set():
        return twilio._xml(twilio.twiml("<Hangup/>"))

    call.status = "connected"
    call.connected_at = call.connected_at or time.time()
    _remember(call)
    await _notify_browser(call, {"type": "status", "status": "connected"})
    return twilio._xml(_connect_stream_twiml(call))


async def handle_bridge_answer(request: Request):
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

    return twilio._xml(
        twilio.twiml(
            twilio.say("Connecting your call now."),
            f'<Dial callerId={quoteattr(call.from_number)} timeout="30" action={quoteattr(done_url)} method="POST" '
            f'record="record-from-answer-dual" recordingStatusCallback={quoteattr(rec_url)} recordingStatusCallbackMethod="POST">'
            f"<Number>{escape(call.to_number)}</Number></Dial>",
            "<Hangup/>",
        )
    )


async def handle_bridge_done(request: Request):
    params = await twilio.verified_form(request)
    call, _cid, _prov = _check_admin_link(request)
    if call:
        ds = (params.get("DialCallStatus") or "").strip().lower()
        call.status = ds if ds in _ENDED else "completed"
        call.ended_at = time.time()
        call.closed.set()
        _remember(call)
        _drop_call(call)
    return twilio._xml(twilio.twiml("<Hangup/>"))


async def handle_call_recording(request: Request):
    params = await twilio.verified_form(request)
    _call, cid, prov = _check_admin_link(request)
    url = params.get("RecordingUrl", "")
    dur = int(params.get("RecordingDuration") or 0)
    if url and twilio._valid_recording_url(url, prov):
        try:
            _rec_jobs.put_nowait(("save_remote", cid, url, prov, dur))
            _ensure_rec_worker()
        except Exception:  # noqa: BLE001
            traceback.print_exc()
    return twilio._xml(twilio.twiml())


async def handle_call_status(request: Request):
    params = await twilio.verified_form(request)
    call, _cid, _prov = _check_admin_link(request)
    if call:
        st = (params.get("CallStatus") or "").strip().lower()
        if st in _ENDED:
            await _finalize_call(call, status=st, notify_browser=True, broadcast=True)
    return twilio._xml(twilio.twiml())


def get_audio_file_or_404(call_id, exp=0, sig=""):
    if not valid_recording_sig(call_id, exp, sig):
        raise ApiError("Invalid or expired recording link", 403)
    path = recording_file_for(call_id)
    if not path:
        raise NotFound("Recording not found")
    if path.suffix == ".ogg":
        media = "audio/ogg"
    elif path.suffix == ".mp3":
        media = "audio/mpeg"
    else:
        media = "audio/wav"
    return path, media


# ---------- WebSocket audio relays ----------

async def _relay_provider_frames(ws: WebSocket, call: AdminCall):
    prev = 0.0
    while not call.closed.is_set():
        text = await ws.receive_text()
        ev, payload = telephony.parse_inbound_media_event(text)
        if ev == "media":
            pcm, prev = twilio.up_8k_to_16k(twilio.ulaw_decode(payload), prev)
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


async def run_call_stream(ws: WebSocket, call_id: str):
    await ws.accept()
    prov = twilio._ws_provider(ws)
    try:
        start = await twilio._start_event(ws) if twilio.configured(prov) else None
    except (asyncio.TimeoutError, ValueError, WebSocketDisconnect, RuntimeError):
        start = None

    custom = (start or {}).get("customParameters") or {}
    call = _calls.get(call_id)
    authorized = (
        start
        and call
        and not call.closed.is_set()
        and twilio.check_stream_token("admin", call_id, custom.get("token"), provider=prov)
    )
    if not authorized:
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

    try:
        await _relay_provider_frames(ws, call)
    except (WebSocketDisconnect, RuntimeError):
        pass
    except Exception:
        traceback.print_exc()
    finally:
        if call.ws_provider is ws:
            call.ws_provider = None
        final_status = call.status if call.status in _ENDED else "completed"
        await _finalize_call(call, status=final_status, notify_browser=True, broadcast=True)
        try:
            await ws.close()
        except Exception:
            pass


async def _relay_browser_frames(ws: WebSocket, call: AdminCall):
    while not call.closed.is_set():
        msg = await ws.receive()
        if msg.get("type") == "websocket.disconnect":
            break

        data = msg.get("bytes")
        if data and call.ws_provider is not None and call.stream_sid:
            if call.rec_t0 is not None:
                call.admin_chunks.append((max(0.0, time.monotonic() - call.rec_t0), bytes(data)))
            payload = telephony.down_16k_to_8k_ulaw_b64(data)
            if payload:
                try:
                    async with call.lock:
                        await call.ws_provider.send_text(
                            json.dumps({
                                "event": "media",
                                "streamSid": call.stream_sid,
                                "media": {"payload": payload},
                            })
                        )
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


async def run_browser_ws(ws: WebSocket, call_id: str):
    await ws.accept()
    call = _calls.get(call_id)
    token = ws.query_params.get("token", "")
    authorized = call and not call.closed.is_set() and token and hmac.compare_digest(token, call.ws_token)
    if not authorized:
        return await ws.close(code=4403)

    call.ws_browser = ws
    await _notify_browser(call, {"type": "status", "status": call.status})

    try:
        await _relay_browser_frames(ws, call)
    except (WebSocketDisconnect, RuntimeError):
        pass
    except Exception:
        traceback.print_exc()
    finally:
        if call.ws_browser is ws:
            call.ws_browser = None
        if not call.closed.is_set():
            await run_in_threadpool(_hangup_provider, call)
            await _finalize_call(call, notify_browser=False, broadcast=True)
        try:
            await ws.close()
        except Exception:
            pass
