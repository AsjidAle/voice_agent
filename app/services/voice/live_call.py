"""Live browser voice call pipeline: VAD, turn segmentation, speculative STT, brain, TTS, and transfers."""
import asyncio
import collections
from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
import re
import sys
import time
import traceback

import numpy as np
import soundfile as sf
from fastapi import WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from app.models import db
from app.services import handover, transfers
from app.services.brain import hearing
from app.services.voice import audio_cache, call_settings, phone, recording, stt, tts, turn as voice_turn
from app.utils import security

SR = 16000
WINDOW = 512
WINDOW_MS = WINDOW * 1000 // SR


def _env(name, default):
    return type(default)(os.environ.get(name, str(default)))


CALL_SLOTS = _env("CALL_SLOTS", max(1, (os.cpu_count() or 1) // 4))
THRESHOLD = _env("CALL_VAD_THRESHOLD", 0.5)
BARGE_THRESHOLD = _env("CALL_BARGE_THRESHOLD", 0.7)
START_MS = _env("CALL_START_MS", 200)
END_SILENCE_MS = _env("CALL_END_SILENCE_MS", 650)
PHONE_END_SILENCE_MS = _env("CALL_PHONE_END_SILENCE_MS", 1200)
MIN_SPEECH_MS = _env("CALL_MIN_SPEECH_MS", 200)
MIN_BARGE_SPEECH_MS = _env("CALL_MIN_BARGE_SPEECH_MS", 320)   # talking over the assistant: more than BARGE_MS, or a cough ends its reply
BARGE_MS = _env("CALL_BARGE_MS", 250)

ECHO_X = _env("CALL_ECHO_X", 1.3)
ECHO_WARM = 14
ECHO_PCT = _env("CALL_ECHO_PCT", 90)
BUILD_HOLD_MS = _env("CALL_BUILD_HOLD_MS", 0)
HINT_THRESHOLD = _env("CALL_HINT_THRESHOLD", 0.5)
HINT_MS = _env("CALL_HINT_MS", 160)
HINT_ECHO_X = _env("CALL_HINT_ECHO_X", 0.95)
HINT_WINDOW_S = _env("CALL_HINT_WINDOW_S", 1.5)
MAX_UTTERANCE_S = _env("CALL_MAX_UTTERANCE_S", 15.0)

NOISE_FLOOR_X = _env("CALL_NOISE_FLOOR_X", 2.0)
VOICE_RATIO = _env("CALL_VOICE_RATIO", 0.3)
VOICE_ROOM_X = _env("CALL_VOICE_ROOM_X", 5.0)
BACKGROUND_GAIN = _env("CALL_BACKGROUND_GAIN", 0.25)
NOISE_FLOOR_CAP = _env("CALL_NOISE_FLOOR_CAP", 0.025)

PREROLL_MS = 600
SPECULATE_MS = _env("CALL_SPECULATE_MS", 250)
FILLER_AFTER_S = _env("CALL_FILLER_AFTER_S", 2.0)
MAX_CALL_S = _env("CALL_MAX_S", 900.0)
REPEAT_MIN_MS = 600
RESUME_WITHIN_S = _env("CALL_RESUME_WITHIN_S", 8.0)
RESUME_MAX = 2
PLAYED_TIMEOUT_S = 30
CLAUSE_MIN_WORDS = 3

MAX_QUEUED_TURNS = _env("CALL_MAX_QUEUED_TURNS", 3)
PACE_X = _env("CALL_PACE_X", 1.5)
PACE_BURST_S = _env("CALL_PACE_BURST_S", 3.0)
MAX_DROPPED_FRAMES = _env("CALL_MAX_DROPPED", 200)
MAX_BAD_FRAMES = _env("CALL_MAX_BAD_FRAMES", 20)
SUSPENSION_CHECK_S = 15
MAX_FRAME = 64 * 1024

STRAY_WITHIN_S = float(os.environ.get("STRAY_WITHIN_S", "6"))
CONNECT_MIN_S = 4.0

_LISTENING = re.compile(
    r"^\W*(m+h?m+|m+-?hm+|uh[- ]?huh|hmm+|ah+|oh+|aha|uh+|um+|er+m*|right|i see|got it|go on|"
    r"carry on|alright|all right|cool|great|nice|true|yeah|yep|yes|yup|ok|okay|sure)\W*$",
    re.I,
)
_ANSWER = re.compile(r"^\W*(yeah|yep|yes|yup|ok|okay|sure|no|nope)\W*$", re.I)
_CLAUSE = re.compile(r"(?<=[,;:—–])\s+")
_STRAY_WORDS = frozenset(
    "the a an and or but so uh um er erm hmm mm n in on of to it is that this then well like at".split()
)

TRANSFER_LINE = "I've let the team know. Tap the button on your screen to call them now."
TRANSFER_HOLD = "I'm ringing the team for you now. Please hold."
TIME_LIMIT = "I'm sorry, I have to end the call now. Thanks for calling, and goodbye."
BUSY_TEXT = "All our lines are busy. Please try again in a few minutes."
NO_MINUTES_TEXT = "Calls aren't available right now. Please use the chat instead."

_active = 0
_by_tenant = {}
_by_ip = {}

_silero = None
_silero_failed = False
_tts_pool = None


def _ctrl_attr(name, default):
    """Allow tests that patch attributes on app.http.controllers.call (time, CONNECT_MIN_S) to take effect."""
    mod = sys.modules.get("app.http.controllers.call")
    return getattr(mod, name, default) if mod is not None else default


def _monotonic():
    return _ctrl_attr("time", time).monotonic()


# ---------- VAD ----------

def _silero_session():
    """Shared Silero ONNX session, or None to fall back to the energy VAD."""
    global _silero, _silero_failed

    if _silero is None and not _silero_failed:
        try:
            import onnx_asr
            import onnxruntime as rt

            opts = rt.SessionOptions()
            opts.intra_op_num_threads = 1
            opts.inter_op_num_threads = 1
            _silero = onnx_asr.load_vad("silero", sess_options=opts, providers=["CPUExecutionProvider"])._model
        except Exception:
            traceback.print_exc()
            print("[call] Silero VAD unavailable, using the energy VAD")
            _silero_failed = True

    return _silero


class SileroStream:
    """Silero run window by window, keeping recurrent state and 64-sample context."""

    CONTEXT = 64

    def __init__(self, session):
        self.session = session
        self.state = np.zeros((2, 1, 128), dtype=np.float32)
        self.context = np.zeros(self.CONTEXT, dtype=np.float32)
        self.sr = np.array(SR, dtype=np.int64)

    def prob(self, window):
        inputs = np.concatenate([self.context, window])[None, :]
        out, self.state = self.session.run(
            ["output", "stateN"],
            {"input": inputs, "state": self.state, "sr": self.sr},
        )
        self.context = window[-self.CONTEXT:]
        return float(out[0, 0])


class EnergyStream:
    """Fallback VAD: RMS against an adaptive noise floor, mapped to 0..1."""

    def __init__(self):
        self.floor = 0.003

    def prob(self, window):
        rms = float(np.sqrt((window ** 2).mean()))
        if rms < self.floor * 2:
            if rms > self.floor:
                self.floor = 0.95 * self.floor + 0.05 * rms
            else:
                self.floor = 0.7 * self.floor + 0.3 * rms

        self.floor = max(self.floor, 0.0005)
        if rms <= 0.006:
            return 0.0
        return float(np.clip((rms / self.floor - 2.0) / 4.0, 0.0, 1.0))


# ---------- turn segmentation ----------

class LevelGate:
    """Separates the caller's voice from room noise and agent echo using adaptive loudness levels."""

    MIN_RMS = 0.002
    HISTORY = 190
    PERCENTILE = 80
    WARMUP = 16

    def __init__(self):
        self.floor = 0.003
        self.voice = None
        self.room = collections.deque(maxlen=self.HISTORY)
        self.echo = collections.deque(maxlen=94)
        self.echo_level = 0.0
        self.n = 0
        self.loud = True

    def room_threshold(self):
        return max(self.MIN_RMS, self.floor * NOISE_FLOOR_X)

    def threshold(self, playing):
        thr = self.room_threshold()

        if self.voice and not playing:
            voice_gate = min(self.voice * VOICE_RATIO, max(self.floor, self.MIN_RMS) * VOICE_ROOM_X)
            thr = max(thr, voice_gate)

        if playing:
            if len(self.echo) < ECHO_WARM and playing != "hint":
                return float("inf")
            multiplier = HINT_ECHO_X if playing == "hint" else ECHO_X
            thr = max(thr, self.echo_level * multiplier)

        return thr

    def _update_noise_estimates(self, rms, in_speech, playing, building):
        if not in_speech:
            if playing and not building:
                self.echo.append(rms)
                if len(self.echo) >= 4:
                    self.echo_level = float(np.percentile(self.echo, ECHO_PCT))
            else:
                self.room.append(rms)
            self.n += 1

        if self.n % 8 == 0 and len(self.room) >= self.WARMUP:
            cap = min(NOISE_FLOOR_CAP, self.voice * 0.4) if self.voice else NOISE_FLOOR_CAP
            self.floor = min(float(np.percentile(self.room, self.PERCENTILE)), cap)

    def check(self, rms, p, in_speech, playing, building=False):
        """Return VAD probability if loud enough to be the caller, else 0.0."""
        self._update_noise_estimates(rms, in_speech, playing, building)

        if len(self.room) + len(self.echo) < self.WARMUP:
            if playing or p < THRESHOLD or rms < self.threshold(False):
                self.loud = True
                return 0.0

        loud = rms >= self.threshold(playing)
        if loud and in_speech and not playing and p >= THRESHOLD:
            if self.voice is None:
                self.voice = rms
            else:
                self.voice = 0.97 * self.voice + 0.03 * rms

        self.loud = loud
        return p if loud else 0.0


class Segmenter:
    """State machine emitting ('start', barge), ('pause', pcm), ('end', pcm, speech_ms, paused), or ('blip',)."""

    def __init__(self, vad):
        self.vad = vad
        self.gate = LevelGate()
        self.buf = np.zeros(0, dtype=np.float32)
        self.preroll = []
        self.end_silence_ms = END_SILENCE_MS
        self.reset()

    def reset(self):
        self.in_speech = False
        self.run_ms = 0
        self.silence_ms = 0
        self.speech_ms = 0
        self.build_ms = 0
        self.audio = []
        self.paused = False
        self.barged = False

    def feed(self, pcm, playing):
        self.buf = np.concatenate([self.buf, pcm])
        events = []

        while len(self.buf) >= WINDOW:
            window = self.buf[:WINDOW]
            self.buf = self.buf[WINDOW:]
            rms = float(np.sqrt((window ** 2).mean()))

            self.build_ms = self.build_ms + WINDOW_MS if (self.run_ms > 0 and playing) else 0
            vad_prob = self.vad.prob(window)
            building = 0 < self.build_ms <= BUILD_HOLD_MS
            prob = self.gate.check(rms, vad_prob, self.in_speech, playing, building=building)
            voiced = vad_prob if rms >= self.gate.room_threshold() else 0.0
            # Keep mid-utterance speech unattenuated so soft syllables and digits aren't chopped up for STT.
            scaled_window = window if (self.gate.loud or (self.in_speech and not playing)) else window * BACKGROUND_GAIN

            ev = self._window(scaled_window, prob, playing, voiced)
            if ev:
                events.append(ev)
                if ev[0] == "start":
                    playing = False

        return events

    def _handle_idle_window(self, window, p, playing):
        max_preroll = PREROLL_MS // WINDOW_MS
        self.preroll = (self.preroll + [window])[-max_preroll:]

        thresholds = {
            "hint": (HINT_THRESHOLD, HINT_MS),
            True: (BARGE_THRESHOLD, BARGE_MS),
        }
        thr, need = thresholds.get(playing, (THRESHOLD, START_MS))

        if p >= thr:
            self.run_ms += WINDOW_MS
        elif playing:
            self.run_ms = max(0, self.run_ms - WINDOW_MS)
        elif p < thr - 0.15:
            self.run_ms = 0

        if self.run_ms < need:
            return None

        self.in_speech = True
        self.speech_ms = self.run_ms
        self.silence_ms = 0
        self.barged = bool(playing)
        self.audio = list(self.preroll)
        self.preroll = []
        return ("start", playing)

    def _need_ms(self):
        """How much speech makes a turn: more of it when it began over the assistant's own voice."""
        return MIN_BARGE_SPEECH_MS if self.barged else MIN_SPEECH_MS

    def _window(self, window, p, playing, voiced=None):
        voiced = p if voiced is None else voiced
        if not self.in_speech:
            return self._handle_idle_window(window, p, playing)

        self.audio.append(window)
        if p >= THRESHOLD:
            self.speech_ms += WINDOW_MS
            self.silence_ms = 0
            self.paused = False
        elif p < THRESHOLD - 0.15:
            self.silence_ms += WINDOW_MS
            if voiced >= THRESHOLD and not self.barged:
                self.speech_ms += WINDOW_MS

        reached_max_duration = len(self.audio) * WINDOW_MS >= MAX_UTTERANCE_S * 1000
        if self.silence_ms >= self.end_silence_ms or reached_max_duration:
            pcm = np.concatenate(self.audio)
            speech_ms = self.speech_ms
            paused = self.paused
            need = self._need_ms()
            self.reset()
            return ("end", pcm, speech_ms, paused) if speech_ms >= need else ("blip",)

        should_speculate = (
            self.silence_ms >= SPECULATE_MS
            and not self.paused
            and self.speech_ms >= self._need_ms()
            and SPECULATE_MS < END_SILENCE_MS
        )
        if should_speculate:
            self.paused = True
            return ("pause", np.concatenate(self.audio))

        return None


# ---------- text & audio helpers ----------

def _plain(text):
    """Strip characters speech synthesis cannot pronounce, returning empty if identical."""
    cleaned = re.sub(r"[^\w\s.,!?;:'’£$€%&@/()-]", " ", text or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if re.search(r"[A-Za-z0-9]", cleaned) and cleaned != (text or "").strip():
        return cleaned
    return ""


def _clauses(sentence):
    """Split long sentences at commas/dashes so the first piece plays sooner."""
    raw = _CLAUSE.split(sentence)
    too_short = len(sentence.split()) < 2 * CLAUSE_MIN_WORDS + 2
    tiny_middle = any(len(part.split()) <= 2 for part in raw[1:-1])
    if too_short or tiny_middle:
        return [sentence]

    out = []
    for piece in raw:
        if out and len(out[-1].split()) < CLAUSE_MIN_WORDS:
            out[-1] = f"{out[-1]} {piece}"
        else:
            out.append(piece)

    if len(out) > 1 and len(out[-1].split()) < CLAUSE_MIN_WORDS:
        out[-2:] = [f"{out[-2]} {out[-1]}"]

    return out


def _wav16k(pcm):
    buf = io.BytesIO()
    sf.write(buf, pcm, SR, format="WAV", subtype="PCM_16")
    return buf.getvalue()


# ---------- auth & admission ----------

def _tenant_for_ws(ws: WebSocket, key, session):
    """WebSocket twin of tenant_for_widget + live call feature check."""
    from fastapi import HTTPException
    from app.http.controllers.widget import call_enabled
    from app.services.billing import entitlements

    tenant = db.tenants.find_one({"public_key": key})
    if not tenant:
        return None, "Unknown agent key"
    if tenant.get("suspended"):
        return None, "This assistant isn't available right now."

    ip = security.client_ip(ws)
    path = ws.url.path
    try:
        security.check_debounce(tenant, "call", ip, path)
        security.rate_limit(tenant, "call", ip, path)
        host = security.check_origin(tenant, ws.headers.get("origin"), None, ip, path)
        security.check_session(tenant, host, session, ip, path)
    except HTTPException as exc:
        msg = "Please refresh the page and try again" if exc.detail == "session_expired" else exc.detail
        return None, msg

    if host not in security.LOCAL_HOSTS and host != security.own_host():
        if not entitlements.can_go_live(tenant):
            return None, "This assistant isn't live yet: the business needs to choose a plan."

    if not call_enabled(tenant):
        return None, "Calls are not enabled for this business"

    return tenant, None


def claim_call(tenant, lease_id, ip="", path=""):
    """Claim a call slot and minutes for this business. -> (max_seconds, None) | (0, error_message)."""
    max_call_s = MAX_CALL_S
    free = security.unlimited(ip)

    if ip and not free:
        sec = security.settings(tenant)
        ip_cap_calls = sec.get("ip_daily_calls", 3)
        ip_cap_seconds = sec.get("ip_daily_call_minutes", 10) * 60
        ip_used = security.ip_usage_today(tenant["_id"], ip)

        if ip_used["calls"] >= ip_cap_calls or ip_used["call_seconds"] >= ip_cap_seconds:
            security.log_event(tenant["_id"], "ip_credit_cap", "calls", ip, path)
            return 0, "You have reached the daily call limit. Please use the chat or contact us directly."

        ip_seconds_left = max(0.0, float(ip_cap_seconds - ip_used["call_seconds"]))
        if ip_seconds_left < security.MIN_CALL_S:
            security.log_event(tenant["_id"], "ip_credit_cap", "call_minutes", ip, path)
            return 0, "You have reached the daily call limit. Please use the chat or contact us directly."

        max_call_s = min(MAX_CALL_S, ip_seconds_left)

    allow, why = security.reserve_call(tenant, lease_id, max_call_s, ignore_minutes=free)
    if allow:
        if ip:
            security.record_call_start(tenant["_id"], ip)
        return allow, None

    event_kind = "rate_limited" if why == "busy" else "daily_cap"
    event_detail = "calls_at_once" if why == "busy" else "call_minutes"
    security.log_event(tenant["_id"], event_kind, event_detail, ip, path)
    return 0, BUSY_TEXT if why == "busy" else NO_MINUTES_TEXT


# ---------- threadpool & TTS executor ----------

async def _cpu(fn, *args, pool=None):
    """Run blocking CPU work in a thread, sharing the voice API's slot semaphore."""
    async with voice_turn._slots:
        if pool is None:
            return await run_in_threadpool(fn, *args)
        return await asyncio.get_running_loop().run_in_executor(pool, fn, *args)


def _warm_tts_thread():
    try:
        kokoro = tts._get()
        kokoro.create("Hello.", voice="bf_emma", lang="en-gb")
        kokoro.create("Hello.", voice="af_heart", lang="en-us")
    except Exception:
        traceback.print_exc()


def _tts_executor():
    global _tts_pool

    if _tts_pool is None:
        workers = max(1, CALL_SLOTS)
        _tts_pool = ThreadPoolExecutor(workers, thread_name_prefix="call-tts", initializer=_warm_tts_thread)
        for _ in range(workers):
            _tts_pool.submit(time.sleep, 0.5)

    return _tts_pool


# ---------- live call state ----------

class _Turn:
    def __init__(self, ended_at):
        self.ended_at = ended_at
        self.cancelled = asyncio.Event()
        self.first_audio_at = None
        self.reply_audio_at = None
        self.parts = []
        self.sent = {}
        self.heard = set()
        self.resumes = 0


class Call:
    def __init__(self, ws, tenant, conv, ip=""):
        self.ws = ws
        self.tenant = tenant
        self.conv = conv
        self.ip = ip or "?"
        self.voice = tts.voice_for(tenant)
        self.send_lock = asyncio.Lock()
        self.utterances = asyncio.Queue(maxsize=MAX_QUEUED_TURNS)

        self.audio_bytes = 0
        self.dropped = 0
        self.bad_frames = 0

        self.outstanding = {}
        self.drained = asyncio.Event()
        self.drained.set()

        self.turn = None
        self.speaking_turn = False
        self.hint_until = 0.0
        self.muted = False
        self.ending = False
        self.next_id = 0
        self.turns = 0

        now = _monotonic()
        self.started = now
        self.last_activity = now
        self.checks = 0
        self.end_reason = None
        self.forwarded = False
        self.done = asyncio.Event()
        self.state = None
        self.max_s = MAX_CALL_S
        self.channel = "voice"

        self.segmenter = None
        self.early = None
        self.interrupted = None
        self.recorder = None
        self.bridge = None

    # -- sending --

    async def send(self, msg):
        try:
            async with self.send_lock:
                await self.ws.send_json(msg)
        except Exception:
            self.finish("disconnect")

    async def send_bytes(self, data):
        try:
            async with self.send_lock:
                await self.ws.send_bytes(data)
        except Exception:
            self.finish("disconnect")

    async def set_state(self, state):
        if state != self.state and not self.done.is_set():
            self.state = state
            await self.send({"type": "state", "state": state})

    async def play(self, url, turn=None, last=True):
        if self.done.is_set() or (turn and turn.cancelled.is_set()):
            return None

        self.next_id += 1
        aid = f"a{self.next_id}"
        self.outstanding[aid] = turn
        self.drained.clear()

        if turn and turn.first_audio_at is None:
            turn.first_audio_at = _monotonic()
        if self.recorder:
            self.recorder.played(url)

        await self.send({"type": "audio", "id": aid, "url": url, "last": last})
        await self.set_state("speaking")
        return aid

    def played(self, aid):
        turn = self.outstanding.pop(aid, None)
        if turn is not None and aid in turn.sent:
            turn.heard.add(turn.sent[aid])
        self.last_activity = _monotonic()
        self._maybe_drained()

    def _maybe_drained(self):
        if not self.outstanding and not self.speaking_turn:
            self.drained.set()
            if not self.ending and not self.done.is_set():
                asyncio.ensure_future(self.set_state("listening"))

    async def wait_played(self):
        try:
            await asyncio.wait_for(self.drained.wait(), PLAYED_TIMEOUT_S)
        except asyncio.TimeoutError:
            pass

    async def audio_url(self, text):
        lead = (self.conv.get("state") or {}).get("lead") or {}
        if tts.is_personal(text, lead):
            return await _cpu(
                tts.save_private,
                self.tenant,
                self.conv["_id"],
                self.voice,
                text,
                pool=_tts_executor(),
            )

        url = tts.cached_audio(self.tenant["_id"], text, voice=self.voice)
        if url:
            return url
        return await _cpu(tts.save, self.tenant["_id"], self.voice, text, pool=_tts_executor())

    def fixed(self, name):
        return voice_turn._fixed(self.tenant, name)

    async def say_fixed(self, name, turn=None, last=True):
        text, url = self.fixed(name)
        await self.play(url or await self.audio_url(text), turn, last)
        return text

    def finish(self, reason):
        if not self.done.is_set():
            self.end_reason = self.end_reason or reason
            self.done.set()

    async def end(self, reason):
        self.ending = True
        await self.wait_played()
        if not self.done.is_set():
            await self.send({"type": "end", "reason": reason})
        self.finish(reason)

    # -- barge-in --

    async def barge_in(self):
        turn = self.turn
        if turn:
            turn.cancelled.set()
            left = next((i for i in range(len(turn.parts)) if i not in turn.heard), None)
            if left is not None and not self.ending:
                self.interrupted = (turn.parts[left:], _monotonic(), turn.resumes)

        if self.outstanding:
            if self.recorder:
                self.recorder.stopped()
            await self.send({"type": "stop_audio"})

        self.outstanding.clear()
        self.speaking_turn = False
        self.hint_until = 0.0
        self.drained.set()
        await self.set_state("listening")

    # -- incoming audio & control frames --

    def over_pace(self, nbytes):
        self.audio_bytes += nbytes
        allowed = (_monotonic() - self.started + PACE_BURST_S) * SR * 2 * PACE_X
        if self.audio_bytes <= allowed:
            return False

        self.audio_bytes -= nbytes
        self.dropped += 1
        if self.dropped >= MAX_DROPPED_FRAMES:
            self.finish("flood")
        return True

    async def _handle_segment_event(self, ev):
        self.last_activity = _monotonic()
        self.checks = 0
        kind = ev[0]

        if kind == "start":
            started = self.turn is not None and self.turn.first_audio_at is not None
            if self.outstanding or (self.speaking_turn and started):
                await self.barge_in()
            return

        if kind == "pause":
            if self.early is None or self.early.done():
                self.early = asyncio.ensure_future(self.transcribe(ev[1]))
            return

        if kind == "blip":
            if self.interrupted is not None:
                try:
                    self.utterances.put_nowait(None)
                except asyncio.QueueFull:
                    pass
            return

        if kind == "end":
            early = self.early if ev[3] else None
            self.early = None
            try:
                self.utterances.put_nowait((ev[1], ev[2], _monotonic(), early))
            except asyncio.QueueFull:
                if early is not None:
                    early.cancel()
                self.dropped += 1

    async def on_audio(self, segmenter, data):
        if len(data) < 2:
            return

        aligned = data[:len(data) // 2 * 2]
        if self.bridge is not None:
            if self.recorder:
                self.recorder.heard(b"\x00" * len(aligned) if self.muted else aligned)
            if not self.muted:
                await self.bridge.from_browser(data)
            return

        if self.over_pace(len(data)):
            return

        if self.recorder:
            self.recorder.heard(b"\x00" * len(aligned) if self.muted else aligned)

        if self.muted or self.ending:
            return

        st = self.conv.get("state") or {}
        expecting_phone = (st.get("flow") == "qualify" and st.get("pending") == "phone") or bool(st.get("number_awaited"))
        segmenter.end_silence_ms = PHONE_END_SILENCE_MS if expecting_phone else END_SILENCE_MS

        pcm = np.frombuffer(aligned, dtype="<i2").astype(np.float32) / 32768.0
        playing = bool(self.outstanding)
        if playing and _monotonic() < self.hint_until:
            playing = "hint"

        for ev in segmenter.feed(pcm, playing):
            await self._handle_segment_event(ev)

    async def receiver(self):
        vad = SileroStream(_silero_session()) if _silero_session() else EnergyStream()
        segmenter = Segmenter(vad)
        self.segmenter = segmenter
        await self.receive_loop(segmenter)

    async def receive_loop(self, segmenter):
        try:
            while not self.done.is_set():
                msg = await self.ws.receive()
                if msg["type"] == "websocket.disconnect":
                    return self.finish("disconnect")

                try:
                    if msg.get("bytes"):
                        if len(msg["bytes"]) <= MAX_FRAME:
                            await self.on_audio(segmenter, msg["bytes"])
                    elif msg.get("text") and len(msg["text"]) <= 2000:
                        await self.on_text(segmenter, msg["text"])
                except Exception:
                    traceback.print_exc()
                    self.bad_frames += 1
                    if self.bad_frames >= MAX_BAD_FRAMES:
                        return self.finish("protocol_error")
        except (WebSocketDisconnect, RuntimeError):
            self.finish("disconnect")

    async def on_text(self, segmenter, text):
        try:
            payload = json.loads(text)
        except (ValueError, TypeError, RecursionError):
            payload = None

        if not isinstance(payload, dict) or not isinstance(payload.get("type"), str):
            self.bad_frames += 1
            if self.bad_frames >= MAX_BAD_FRAMES:
                self.finish("protocol_error")
            return

        kind = payload.get("type")
        if kind == "played":
            self.played(str(payload.get("id")))
        elif kind == "mute":
            self.muted = bool(payload.get("on"))
            segmenter.reset()
        elif kind == "hangup":
            self.finish("hangup")
        elif kind == "barge_hint" and (self.outstanding or self.speaking_turn) and not self.ending:
            self.hint_until = _monotonic() + HINT_WINDOW_S

    # -- turn handling --

    async def worker(self):
        while not self.done.is_set():
            item = await self.utterances.get()
            if self.ending:
                continue
            try:
                if item is None:
                    await self.resume()
                    continue
                pcm, speech_ms, ended_at, early = item
                await self.handle(pcm, speech_ms, ended_at, early)
            except Exception:
                traceback.print_exc()
                await self.send({"type": "error", "message": "Something went wrong with that turn."})
            finally:
                self.speaking_turn = False
                self._maybe_drained()

    async def _collect_turn(self, turn, pcm, speech_ms, ended_at, early):
        transcript = await early if early is not None else await self.transcribe(pcm)

        while True:
            more = await self.rest_of_turn(turn)
            if more is None:
                break
            pcm = np.concatenate([pcm, more[0]])
            speech_ms += more[1]
            ended_at = more[2]
            turn.ended_at = ended_at
            await self.set_state("thinking")
            transcript = await self.transcribe(pcm)

        if turn.cancelled.is_set() and turn.first_audio_at is not None:
            turn.cancelled = asyncio.Event()
            turn.first_audio_at = None
            self.speaking_turn = True

        if transcript:
            transcript = hearing.for_tenant(transcript, self.tenant)

        return transcript, speech_ms, ended_at

    def _log_turn_metrics(self, reply, turn, t0, t_stt, t_brain, ended_at):
        def fmt_ms(stamp):
            return f"{(stamp - ended_at) * 1000:.0f}ms" if stamp else "-"

        layer = next(
            (m.get("layer") for m in reversed(self.conv.get("messages") or []) if m.get("role") == "agent"),
            None,
        )
        print(
            f"[call:{self.conv['_id']}] ip={getattr(self, 'ip', '?')} turn {self.turns} path={reply['path']} layer={layer} "
            f"stt={(t_stt - t0) * 1000:.0f}ms brain={(t_brain - t_stt) * 1000:.0f}ms "
            f"first_audio={fmt_ms(turn.first_audio_at)} reply_audio={fmt_ms(turn.reply_audio_at)} "
            "(after end of turn)"
        )

    async def handle(self, pcm, speech_ms, ended_at, early=None):
        turn = _Turn(ended_at)
        self.turn = turn
        self.speaking_turn = True
        await self.set_state("thinking")
        filler = asyncio.ensure_future(self.filler_after(turn))

        try:
            t0 = _monotonic()
            transcript, speech_ms, ended_at = await self._collect_turn(turn, pcm, speech_ms, ended_at, early)
            t_stt = _monotonic()

            if self.interrupted is not None and self.only_listening(transcript):
                filler.cancel()
                if await self.resume():
                    return

            if self.stray(transcript):
                filler.cancel()
                print(f"[call:{self.conv['_id']}] ignored a stray fragment: {transcript!r}")
                await self.resume()
                return

            self.interrupted = None
            if transcript:
                self.last_said_at = _monotonic()
            else:
                filler.cancel()
                if speech_ms >= REPEAT_MIN_MS:
                    await self.say_fixed("repeat", turn)
                return

            self.turns += 1
            await self.send({"type": "user", "text": transcript})
            reply = await self.brain(transcript)
            t_brain = _monotonic()

            actions_list = reply.get("actions") or []
            await self.send({
                "type": "agent",
                "text": reply["text"],
                "path": reply["path"],
                "actions": actions_list,
            })

            actions = {a.get("type"): a for a in actions_list}
            if "forward" in actions or "end" in actions:
                self.ending = True

            await self.speak(reply["text"], turn, last="forward" not in actions, filler=filler)
            self._log_turn_metrics(reply, turn, t0, t_stt, t_brain, ended_at)

            if "forward" in actions:
                await self.forward(actions["forward"], turn)
            elif "end" in actions:
                self.speaking_turn = False
                await self.end("goodbye")
        finally:
            filler.cancel()

    async def transcribe(self, pcm):
        try:
            return await _cpu(stt.transcribe, _wav16k(pcm), "audio/wav")
        except ValueError:
            return ""

    async def rest_of_turn(self, turn):
        seg = self.segmenter
        if turn.first_audio_at is not None and not turn.cancelled.is_set():
            return None

        if seg is not None and seg.in_speech and self.utterances.empty():
            await self.set_state("listening")
            deadline = _monotonic() + MAX_UTTERANCE_S + 1
            while seg.in_speech and self.utterances.empty() and _monotonic() < deadline and not self.done.is_set():
                await asyncio.sleep(0.03)

        if self.utterances.empty():
            return None
        return self.utterances.get_nowait()

    async def brain(self, transcript):
        from app.services.brain.respond import respond

        try:
            return await run_in_threadpool(respond, self.tenant, self.conv, transcript, self.channel)
        except Exception:
            traceback.print_exc()
            return voice_turn._reply(
                "Sorry, I ran into a problem just then. Could you say that again?",
                path="error",
            )

    async def filler_after(self, turn):
        await asyncio.sleep(FILLER_AFTER_S)
        while self.segmenter is not None and self.segmenter.in_speech and not turn.cancelled.is_set():
            await asyncio.sleep(0.1)
        if turn.first_audio_at is None and not turn.cancelled.is_set():
            await self.say_fixed("filler", turn, last=False)

    async def speak(self, text, turn, last=True, filler=None):
        parts = [s for s in tts._SENTENCE.split((text or "").strip()) if s.strip()]
        tid = self.tenant["_id"]
        lead = (self.conv.get("state") or {}).get("lead") or {}

        whole = None
        if len(parts) > 1 and not tts.is_personal(text, lead):
            whole = tts.cached_audio(tid, text, voice=self.voice)
        if whole and not all(tts.media_path(tid, self.voice, s).exists() for s in parts):
            parts = [text]

        clauses = []
        for sentence in parts:
            if tts.cached_audio(tid, sentence, voice=self.voice):
                clauses.append(sentence)
            else:
                clauses.extend(_clauses(sentence))

        await self.speak_parts(clauses, turn, last, filler)

    async def speak_parts(self, parts, turn, last=True, filler=None):
        turn.parts = list(parts)
        first = True

        for idx, part in enumerate(parts):
            if turn.cancelled.is_set() or self.done.is_set():
                return

            url = await self.part_audio(part)
            if url is None:
                continue

            if first:
                first = False
                if filler:
                    filler.cancel()
                turn.reply_audio_at = _monotonic()

            aid = await self.play(url, turn, last=last and idx == len(parts) - 1)
            if aid:
                turn.sent[aid] = idx

    async def part_audio(self, part):
        for text in (part, _plain(part)):
            if not text:
                continue
            try:
                return await self.audio_url(text)
            except Exception:
                traceback.print_exc()

        print(f"[call:{self.conv['_id']}] no audio for {part[:80]!r}: skipped, the rest of the reply goes on")
        return None

    def stray(self, transcript):
        if not transcript or _monotonic() - getattr(self, "last_said_at", 0.0) > STRAY_WITHIN_S:
            return False

        words = re.findall(r"[A-Za-z']+|\d+", transcript.lower())
        all_filler = 0 < len(words) <= 2 and all(w in _STRAY_WORDS or len(w) == 1 for w in words)
        pending = (self.conv.get("state") or {}).get("pending")
        return all_filler and not _ANSWER.match(transcript) and not pending

    def only_listening(self, transcript):
        if not transcript:
            return True
        if not _LISTENING.match(transcript):
            return False
        st = self.conv.get("state") or {}
        if (st.get("offer") or st.get("pending")) and _ANSWER.match(transcript):
            return False
        first_part = self.interrupted[0][0] if (self.interrupted and self.interrupted[0]) else ""
        asked = first_part.rstrip().endswith("?")
        return not (asked and _ANSWER.match(transcript))

    async def resume(self):
        it = self.interrupted
        self.interrupted = None
        if not it or self.done.is_set() or self.ending:
            return False

        parts, at, resumes = it
        if not parts or _monotonic() - at > RESUME_WITHIN_S or resumes >= RESUME_MAX:
            return False

        turn = _Turn(_monotonic())
        turn.resumes = resumes + 1
        self.turn = turn
        self.speaking_turn = True

        try:
            await self.speak_parts(parts, turn)
            print(f"[call:{self.conv['_id']}] resumed the reply after a false barge-in ({len(parts)} pieces)")
        finally:
            self.speaking_turn = False
            self._maybe_drained()

        return True

    # -- transfers --

    async def forward(self, action, turn):
        from app.http.controllers import twilio

        if self.channel == "voice" and await self.ring_team(action, turn):
            return

        self.forwarded = True
        ho = await run_in_threadpool(handover.open_for, self.conv["_id"])
        if ho and ho.get("to_number") and not (self.channel == "voice" and twilio.ready(self.tenant)):
            await self.send({
                "type": "transfer",
                "number": ho["to_number"],
                "handover_id": ho["_id"],
                "mode": "tap_to_call",
            })
            await run_in_threadpool(_mark_handover, self.tenant, self.conv)
            await self.play(await self.audio_url(TRANSFER_LINE), turn)
            self.speaking_turn = False
            return await self.end("forwarded")

        await run_in_threadpool(phone.execute_forward, self.tenant, self.conv, action)
        self.speaking_turn = False
        try:
            await self.back_for_details()
        except Exception as exc:  # noqa: BLE001
            print(f"[call:{self.conv['_id']}] couldn't carry on after a failed transfer: {exc!r}")
            await self.say_fixed("callback", turn)
            await self.end("forwarded")

    async def back_for_details(self):
        from app.http.controllers import twilio
        from app.services.brain import forwarding
        from app.services.brain.respond import resume_after_no_answer

        def _close_waiting_handover():
            ho = handover.open_for(self.conv["_id"])
            if ho and ho.get("status") == "waiting":
                handover.end(ho, "closed")

        await run_in_threadpool(_close_waiting_handover)
        promise = await run_in_threadpool(forwarding.callback_promise, self.tenant, None, twilio.flow(self.tenant))
        text = await run_in_threadpool(resume_after_no_answer, self.tenant, self.conv, promise)

        self.ending = False
        if self.segmenter is not None:
            self.segmenter.reset()
        self.last_activity = _monotonic()
        self.checks = 0

        await self.send({"type": "agent", "text": text, "path": "flow", "actions": []})
        parts = [x for x in tts._SENTENCE.split(text) if x.strip()]
        for idx, sentence in enumerate(parts):
            await self.play(await self.audio_url(sentence), None, last=idx == len(parts) - 1)

    async def ring_team(self, action, turn):
        from app.http.controllers import twilio, web_transfer

        to = handover.dial_number(action.get("to"), self.tenant.get("region") or "uk")
        already_rang = (self.conv.get("state") or {}).get("rang_team")
        if not to or already_rang or not twilio.ready(self.tenant) or not transfers.allowed(self.tenant):
            return False

        await self.wait_played()
        was_ending = self.ending
        self.ending = True
        held = _monotonic()

        await self.send({"type": "hold", "status": "ringing"})
        result = await web_transfer.ring(self, to)

        min_connect_s = _ctrl_attr("CONNECT_MIN_S", CONNECT_MIN_S)
        if result in ("failed", "no_answer") and not self.done.is_set():
            remaining = min_connect_s - (_monotonic() - held)
            if remaining > 0:
                await asyncio.sleep(remaining)

        if result == "failed":
            print(f"[call:{self.conv['_id']}] couldn't ring the team on {to}: nothing could be dialled")
            await self.send({"type": "hold", "status": "no_answer"})
            self.ending = was_ending
            return False

        self.speaking_turn = False
        if result == "connected":
            await self.end("forwarded")
        elif result == "no_answer" and not self.done.is_set():
            await self.send({"type": "hold", "status": "no_answer"})
            await self.back_for_details()

        return True

    async def start_transfer(self):
        from app.http.controllers import twilio

        state = self.conv.get("state") or {}
        if not state.get("call_offer") or state.get("rang_team"):
            return False
        if not twilio.ready(self.tenant) or not transfers.allowed(self.tenant):
            return False

        to = state["call_offer"]
        if not isinstance(to, str):
            return False

        self.ending = True
        await self.say_line(TRANSFER_HOLD, "handover")
        if not await self.ring_team({"type": "forward", "to": to}, None):
            self.ending = False
            return False
        return True

    # -- timers & greeting --

    async def still_allowed(self):
        tenant = await run_in_threadpool(db.tenants.find_one, {"_id": self.tenant["_id"]}, {"suspended": 1})
        return bool(tenant) and not tenant.get("suspended")

    async def _check_silence(self, now):
        settings = call_settings.silence()
        quiet = now - self.last_activity

        if self.checks < settings["checks"]:
            wait_s = settings["first_s"] if self.checks == 0 else settings["between_s"]
            if quiet >= wait_s:
                self.checks += 1
                prompts = settings["prompts"]
                prompt = prompts[min(self.checks, len(prompts)) - 1]
                await self.say_line(prompt, "silence_check")
        elif quiet >= settings["between_s"]:
            self.ending = True
            await self.say_line(settings["goodbye"], "silence_goodbye")
            await self.end("silence")

    async def watchdog(self):
        checked = _monotonic()
        while not self.done.is_set():
            await asyncio.sleep(1)
            now = _monotonic()

            if now - checked >= SUSPENSION_CHECK_S:
                checked = now
                if not await self.still_allowed():
                    self.ending = True
                    await self.send({"type": "end", "reason": "unavailable"})
                    self.finish("suspended")
                    continue

            if self.ending:
                continue

            if now - self.started >= self.max_s:
                self.ending = True
                await self.play(await self.audio_url(TIME_LIMIT))
                await self.end("time_limit")
                continue

            idle = not self.outstanding and not self.speaking_turn and self.utterances.empty()
            if idle:
                await self._check_silence(now)

    async def say_line(self, text, path):
        await self.send({"type": "agent", "text": text, "path": path, "actions": []})
        self.conv.setdefault("messages", []).append({
            "role": "agent",
            "text": text,
            "path": path,
            "at": db.now(),
        })
        await self.play(await self.audio_url(text))

    async def greet(self):
        text, url = self.fixed("greeting")
        await self.send({"type": "agent", "text": text, "path": "greeting", "actions": []})

        turn = _Turn(_monotonic())
        turn.parts = [text]
        self.turn = turn

        aid = await self.play(url or await self.audio_url(text), turn)
        if aid:
            turn.sent[aid] = 0

        audio_cache.ensure_fixed(self.tenant)
        self.conv.setdefault("messages", []).append({
            "role": "agent",
            "text": text,
            "path": "greeting",
            "at": db.now(),
        })


# ---------- DB logging & lifecycle ----------

def _mark_handover(tenant, conv):
    latest = db.forward_events.find_one(
        {"tenant_id": tenant["_id"], "conversation_id": conv["_id"]},
        sort=[("at", -1)],
    )
    if latest:
        db.forward_events.update_one(
            {"_id": latest["_id"]},
            {"$set": {"executed_at": db.now(), "via": "handover"}},
        )
    db.conversations.update_one(
        {"_id": conv["_id"]},
        {"$set": {"outcome": "forwarded", "updated_at": db.now()}},
    )


def _open_conversation(tenant, conversation_id, visitor_id, country=None):
    from app.services.brain.respond import load_conversation

    conv = load_conversation(tenant, conversation_id, "voice", visitor_id)
    new_country = country if country and not conv.get("country") else None
    if new_country:
        conv["country"] = new_country

    if not db.conversations.find_one({"_id": conv["_id"]}, {"_id": 1}):
        db.conversations.insert_one(conv)
    elif new_country:
        db.conversations.update_one({"_id": conv["_id"]}, {"$set": {"country": new_country}})

    return conv


def _start_call_doc(conv, visitor_id, started_at, ip=""):
    call_id = db.new_id("call")
    db.calls.insert_one({
        "_id": call_id,
        "tenant_id": conv["tenant_id"],
        "conversation_id": conv["_id"],
        "visitor_id": visitor_id,
        "ip": ip or None,
        "channel": "web_call",
        "started_at": started_at,
        "ended_at": None,
        "duration_s": 0,
        "turns": 0,
        "end_reason": None,
        "first_message_index": len(conv.get("messages") or []),
        "lead_id": None,
        "booking_id": None,
        "forwarded": False,
    })
    return call_id


def _log_call(call_id, call, started_at):
    conv = call.conv
    ended_at = db.now()
    reason = call.end_reason or "error"
    summary = {
        "started_at": started_at,
        "ended_at": ended_at,
        "turns": call.turns,
        "end_reason": reason,
    }
    conv["call"] = summary

    db.conversations.update_one(
        {"_id": conv["_id"]},
        {"$set": {"call": summary, "messages": conv.get("messages") or [], "updated_at": ended_at}},
    )
    db.calls.update_one(
        {"_id": call_id},
        {
            "$set": {
                "ended_at": ended_at,
                "duration_s": int((ended_at - started_at).total_seconds()),
                "turns": call.turns,
                "end_reason": reason,
                "lead_id": conv.get("lead_id"),
                "booking_id": (conv.get("state") or {}).get("booking_id"),
                "forwarded": call.forwarded,
            }
        },
    )


def supervise(call, jobs):
    def on_done(task):
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:
            traceback.print_exception(type(exc), exc, exc.__traceback__)
            call.finish("error")

    tasks = [asyncio.ensure_future(job()) for job in jobs]
    for task in tasks:
        task.add_done_callback(on_done)
    return tasks


async def _reject_ws(ws, message):
    await ws.send_json({"type": "error", "message": message})
    await ws.close(code=4403)


async def _send_busy(ws, tenant):
    text, url = voice_turn._fixed(tenant, "storm")
    await ws.send_json({"type": "busy", "text": text, "url": url})
    await ws.close()


async def _admit_call(ws, key, session):
    """Validate tenant, IP concurrency, CPU slots, and database call lease. -> (tenant, caller_ip, lease, max_s) or None."""
    global _active

    tenant, error = await run_in_threadpool(_tenant_for_ws, ws, key, session)
    if error:
        print(f"[call] rejected ip={security.client_ip(ws)} key={key} reason={error}", flush=True)
        await _reject_ws(ws, error)
        return None

    caller_ip = security.client_ip(ws)
    if _by_ip.get(caller_ip, 0) >= 1 and not security.unlimited(caller_ip):
        await _reject_ws(
            ws,
            "A call is already active from your device. Please finish or end that call first.",
        )
        return None

    if _active >= CALL_SLOTS:
        await _send_busy(ws, tenant)
        return None

    _active += 1
    _by_ip[caller_ip] = _by_ip.get(caller_ip, 0) + 1
    lease = db.new_id("lease")

    try:
        max_s, error = await run_in_threadpool(claim_call, tenant, lease, caller_ip, ws.url.path)
    except Exception:
        traceback.print_exc()
        max_s, error = 0, BUSY_TEXT

    if error:
        _active -= 1
        _by_ip[caller_ip] = max(0, _by_ip.get(caller_ip, 1) - 1)
        await _reject_ws(ws, error)
        return None

    return tenant, caller_ip, lease, max_s


async def _cleanup_call(ws, tid, caller_ip, lease, started_at, call, call_id):
    global _active

    _active -= 1
    _by_tenant[tid] = max(0, _by_tenant.get(tid, 1) - 1)
    _by_ip[caller_ip] = max(0, _by_ip.get(caller_ip, 1) - 1)

    await run_in_threadpool(security.release_call, tid, lease)
    duration = (db.now() - started_at).total_seconds()
    security.add_call_seconds(tid, duration, ip=caller_ip)

    if call:
        if call.recorder:
            call.recorder.finish()
        await run_in_threadpool(_log_call, call_id, call, started_at)
        print(
            f"[call:{call.conv['_id']}] ended ip={caller_ip} reason={call.end_reason or 'error'} "
            f"turns={call.turns} duration={int(duration)}s",
            flush=True,
        )
    elif call_id:
        db.calls.update_one({"_id": call_id}, {"$set": {"ended_at": db.now(), "end_reason": "error"}})

    try:
        await ws.close()
    except Exception:
        pass


async def run_call_ws(ws: WebSocket, key: str, visitor_id: str = "", conversation_id: str | None = None,
                      session: str = "", transfer: str = ""):
    await ws.accept()
    admitted = await _admit_call(ws, key, session)
    if not admitted:
        return

    tenant, caller_ip, lease, max_s = admitted
    tid = tenant["_id"]
    _by_tenant[tid] = _by_tenant.get(tid, 0) + 1

    started_at = db.now()
    call = None
    call_id = None
    short_vid = visitor_id[:100]

    try:
        conv = await run_in_threadpool(
            _open_conversation,
            tenant,
            conversation_id,
            short_vid,
            security.client_country(ws),
        )
        call_id = await run_in_threadpool(_start_call_doc, conv, short_vid, started_at, caller_ip)
        await run_in_threadpool(_silero_session)
        _tts_executor()

        call = Call(ws, tenant, conv, ip=caller_ip)
        print(f"[call:{conv['_id']}] started ip={caller_ip} tenant={tid} visitor={short_vid}", flush=True)
        call.max_s = max_s
        call.recorder = await run_in_threadpool(recording.start, tenant, call_id, "web_call")
        await call.send({"type": "ready", "conversation_id": conv["_id"]})

        tasks = supervise(call, (call.receiver, call.worker, call.watchdog))
        if not (transfer == "1" and await call.start_transfer()):
            if not call.done.is_set():
                await call.greet()

        try:
            await asyncio.wait_for(call.done.wait(), max_s + 60)
        except asyncio.TimeoutError:
            call.finish("time_limit")

        for task in tasks:
            task.cancel()
    finally:
        await _cleanup_call(ws, tid, caller_ip, lease, started_at, call, call_id)
