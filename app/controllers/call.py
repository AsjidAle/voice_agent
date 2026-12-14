"""Live call over a WebSocket: hands-free, phone-like conversation in the browser (contract: app/main.py).

    mic PCM16 16 kHz -> Silero VAD (32 ms windows) -> turn segmenter -> Parakeet STT -> brain
                     <- Kokoro TTS, one audio url per sentence, played by the client in order

Turn-taking: speech starts after START_MS of voiced audio and the turn ends after END_SILENCE_MS of
silence (MAX_UTTERANCE_S cap, blips shorter than MIN_SPEECH_MS are ignored). While the agent's audio is
playing, the caller must speak for BARGE_MS at the stricter BARGE_THRESHOLD (resists echo leaking past
the browser's echo cancellation); then the client is told to stop and the speech becomes the next turn.
Echo cancellation also turns the caller down while the agent talks, so the browser helps: when the mic gets
clearly louder than the echo it has been hearing, it ducks the agent's audio and sends "barge_hint"; for
HINT_WINDOW_S the server then accepts speech at HINT_THRESHOLD for HINT_MS, tolerating choppy audio.

Utterances are handled one at a time by a per-call worker, so the brain never sees two turns of one
conversation at once. A barge-in only cancels the remaining audio of a turn, never the brain call. If what cut in
turns out to be nothing (a cough, a knock, a burst of echo: too short to be a turn, or no words) or only "mm-hmm",
"okay", "right", the reply carries on from the start of the sentence it cut (resume), at most RESUME_MAX times.
A sentence whose audio can't be made is skipped; the rest of the reply is still spoken.
"""
import asyncio
import collections
import io
import json
import os
import re
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import soundfile as sf
from fastapi import WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from app.models import db
from app.services import handover, transfers
from app.utils import security
from app.services.brain import hearing
from app.services.voice import audio_cache, call_settings, phone, recording, stt, tts
from app.controllers import voice as voice_routes


SR = 16000
WINDOW = 512            # Silero's window at 16 kHz (32 ms)
WINDOW_MS = WINDOW * 1000 // SR


def _env(name, default):
    return type(default)(os.environ.get(name, str(default)))


CALL_SLOTS = _env("CALL_SLOTS", max(1, (os.cpu_count() or 1) // 4))
THRESHOLD = _env("CALL_VAD_THRESHOLD", 0.5)
BARGE_THRESHOLD = _env("CALL_BARGE_THRESHOLD", 0.7)
START_MS = _env("CALL_START_MS", 200)
END_SILENCE_MS = _env("CALL_END_SILENCE_MS", 650)
MIN_SPEECH_MS = _env("CALL_MIN_SPEECH_MS", 300)
BARGE_MS = _env("CALL_BARGE_MS", 250)
# While the agent's audio plays, the mic also hears its echo (whatever the browser's echo cancellation leaves).
# That echo is learnt on its own, never as room noise, and talking over the agent must be ECHO_X times louder
# than it. Until ECHO_WARM windows of echo are known (the first half second of the call's first answer) only the
# browser's own talk-over check (barge_hint) can interrupt.
ECHO_X = _env("CALL_ECHO_X", 1.3)    # 1.15 let bursty echo through in tests; 1.6 missed callers 1.6x the echo
ECHO_WARM = 14
ECHO_PCT = _env("CALL_ECHO_PCT", 90)   # how the echo's level is read from the last 3 s of it
BUILD_HOLD_MS = _env("CALL_BUILD_HOLD_MS", 0)   # >0: a possible talk-over pauses echo learning this long (tests: no gain, more false barge-ins)
HINT_THRESHOLD = _env("CALL_HINT_THRESHOLD", 0.5)   # while the browser says the caller is talking over the agent
HINT_MS = _env("CALL_HINT_MS", 160)
# the browser compared the mic with what it is playing and heard the caller above the echo: trust it this much
HINT_ECHO_X = _env("CALL_HINT_ECHO_X", 0.75)
HINT_WINDOW_S = _env("CALL_HINT_WINDOW_S", 1.5)
MAX_UTTERANCE_S = _env("CALL_MAX_UTTERANCE_S", 15.0)
# Loudness gate against background voices (TV, people in the room), which the VAD rightly hears as speech:
# a window only counts as the caller if it is NOISE_FLOOR_X times (6 dB) louder than the room's background talk and at least
# VOICE_RATIO of the caller's own speaking level (learnt as they talk; 0.3 = about 10 dB quieter).
NOISE_FLOOR_X = _env("CALL_NOISE_FLOOR_X", 2.0)
VOICE_RATIO = _env("CALL_VOICE_RATIO", 0.3)
VOICE_ROOM_X = _env("CALL_VOICE_ROOM_X", 5.0)   # ...but never more than this times the room's level (5 Dec 2026: a quiet "sure" was dropped)
BACKGROUND_GAIN = _env("CALL_BACKGROUND_GAIN", 0.25)
NOISE_FLOOR_CAP = _env("CALL_NOISE_FLOOR_CAP", 0.025)   # ~ -32 dBFS: the background estimate never goes above this
PREROLL_MS = 600        # a barge-in is only confirmed after BARGE_MS of confident speech: keep what came before it
SPECULATE_MS = _env("CALL_SPECULATE_MS", 250)       # start speech-to-text this far into a pause, before the turn ends
FILLER_AFTER_S = _env("CALL_FILLER_AFTER_S", 2.0)   # "one moment" only for genuinely slow (AI) answers
MAX_CALL_S = _env("CALL_MAX_S", 900.0)
REPEAT_MIN_MS = 600     # an empty transcript only gets "say that again" if they spoke this long
RESUME_WITHIN_S = _env("CALL_RESUME_WITHIN_S", 8.0)   # a reply cut by nothing this recently carries on
RESUME_MAX = 2          # times one reply carries on (an echo that keeps cutting in at the same place)
# only listening, not answering: the reply they talked over carries on ("mm-hmm", "okay", "right", "go on")
_LISTENING = re.compile(r"^\W*(m+h?m+|m+-?hm+|uh[- ]?huh|hmm+|ah+|oh+|aha|uh+|um+|er+m*|right|i see|got it|go on|"
                        r"carry on|alright|all right|cool|great|nice|true|yeah|yep|yes|yup|ok|okay|sure)\W*$", re.I)
_ANSWER = re.compile(r"^\W*(yeah|yep|yes|yup|ok|okay|sure|no|nope)\W*$", re.I)   # ...unless the cut sentence asked them
PLAYED_TIMEOUT_S = 30   # never wait longer than this for the client to report playback
# abuse limits for one call's input (a valid session is not a licence to flood the CPU)
MAX_QUEUED_TURNS = _env("CALL_MAX_QUEUED_TURNS", 3)   # finished turns waiting for an answer; more are dropped
PACE_X = _env("CALL_PACE_X", 1.5)                     # audio may arrive at most this much faster than real time…
PACE_BURST_S = _env("CALL_PACE_BURST_S", 3.0)         # …plus this many seconds of buffered audio
MAX_DROPPED_FRAMES = _env("CALL_MAX_DROPPED", 200)    # then the call is ended ("flood")
MAX_BAD_FRAMES = _env("CALL_MAX_BAD_FRAMES", 20)      # malformed control messages before the call is ended
SUSPENSION_CHECK_S = 15                               # how often a live call rechecks the business is still allowed

STRAY_WITHIN_S = float(os.environ.get("STRAY_WITHIN_S", "6"))
_STRAY_WORDS = frozenset("the a an and or but so uh um er erm hmm mm n in on of to it is that this then well like at".split())
TRANSFER_LINE = "I've let the team know. Tap the button on your screen to call them now."
TRANSFER_HOLD = "I'm ringing the team for you now. Please hold."
CONNECT_MIN_S = 4.0     # the ringing tone lasts at least this long when the team is tried, even if the try fails at once
TIME_LIMIT = "I'm sorry, I have to end the call now. Thanks for calling, and goodbye."

_active = 0  # open calls; only touched on the event loop
_by_tenant = {}  # open calls per tenant (security.settings calls_at_once)
_by_ip = {}  # open calls per IP (anti-DDoS: max 1 call at once per IP)
MAX_FRAME = 64 * 1024  # one audio frame is ~1.3 KB; bigger frames are dropped


# ---------- VAD ----------

_silero = None
_silero_failed = False


def _silero_session():
    """Shared Silero onnx session (session.run is thread-safe), or None to use the energy VAD."""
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
    """Silero run window by window, keeping its recurrent state and 64-sample context between calls."""

    CONTEXT = 64

    def __init__(self, session):
        self.session = session
        self.state = np.zeros((2, 1, 128), dtype=np.float32)
        self.context = np.zeros(self.CONTEXT, dtype=np.float32)
        self.sr = np.array(SR, dtype=np.int64)

    def prob(self, window):
        x = np.concatenate([self.context, window])[None, :]
        out, self.state = self.session.run(["output", "stateN"], {"input": x, "state": self.state, "sr": self.sr})
        self.context = window[-self.CONTEXT:]
        return float(out[0, 0])


class EnergyStream:
    """Fallback VAD: RMS against an adaptive noise floor, mapped to a 0..1 'probability'."""

    def __init__(self):
        self.floor = 0.003

    def prob(self, window):
        rms = float(np.sqrt((window ** 2).mean()))
        if rms < self.floor * 2:  # follow the floor down quickly and up slowly
            self.floor = 0.95 * self.floor + 0.05 * rms if rms > self.floor else 0.7 * self.floor + 0.3 * rms
        self.floor = max(self.floor, 0.0005)
        return float(np.clip((rms / self.floor - 2.0) / 4.0, 0.0, 1.0)) if rms > 0.006 else 0.0


# ---------- turn segmentation ----------


class LevelGate:
    """Tells the caller's voice from background speech by loudness: the person on the call is close to the mic,
    a TV or other people are further away and quieter. The room's level is a high percentile of the last few seconds
    of the mic while the caller isn't talking (background talk has gaps between words, so a low percentile would
    only measure the hiss), learnt during the agent's turns too; the caller's speaking level is learnt from windows
    already judged to be them."""

    MIN_RMS = 0.002        # ~ -54 dBFS: below this nothing counts, whatever the VAD says
    HISTORY = 190          # windows (6 s) of the room
    PERCENTILE = 80        # the background's talking level, not the gaps between its words
    WARMUP = 16            # windows (0.5 s) of room before anything counts (the greeting covers this)

    def __init__(self):
        self.floor = 0.003
        self.voice = None
        self.room = collections.deque(maxlen=self.HISTORY)
        self.echo = collections.deque(maxlen=94)   # 3 s of the agent's echo, kept across turns (it's the device's)
        self.echo_level = 0.0
        self.n = 0
        self.loud = True          # last window's verdict (Segmenter turns quiet stretches down for speech-to-text)

    def room_threshold(self):
        """Above the room's own level (hiss, a TV's usual level): the least that can be the caller at all."""
        return max(self.MIN_RMS, self.floor * NOISE_FLOOR_X)

    def threshold(self, playing):
        thr = self.room_threshold()
        if self.voice and not playing:   # while the agent talks, echo cancellation turns the caller down: floor only
            # The caller's own level raises the bar only up to VOICE_ROOM_X times the room's: in a quiet room a softer
            # answer ("sure", after a loud "connect me to a human") is still them; with talk in the background the
            # room is louder and the bar stays at VOICE_RATIO of their voice.
            thr = max(thr, min(self.voice * VOICE_RATIO, max(self.floor, self.MIN_RMS) * VOICE_ROOM_X))
        if playing:
            if len(self.echo) < ECHO_WARM and playing != "hint":
                return float("inf")          # echo not learnt yet: don't take the agent's own voice for the caller
            # the browser already saw them clearly above the echo (barge_hint): a little less is enough here
            thr = max(thr, self.echo_level * (HINT_ECHO_X if playing == "hint" else ECHO_X))
        return thr

    def check(self, rms, p, in_speech, playing, building=False):
        """-> the VAD probability, or 0 when the window is too quiet to be the caller. `building`: the caller may be
        starting to talk over the agent, so these windows aren't learnt as echo (it would raise the bar on them)."""
        if not in_speech:
            if playing and not building:   # echo of the agent: learnt apart, so it never raises the room's floor
                self.echo.append(rms)
                if len(self.echo) >= 4:
                    self.echo_level = float(np.percentile(self.echo, ECHO_PCT))
            else:
                self.room.append(rms)
            self.n += 1
        if self.n % 8 == 0 and len(self.room) >= self.WARMUP:
            # capped, so the caller's own voice can never be learnt as "background" and lock them out
            cap = min(NOISE_FLOOR_CAP, self.voice * 0.4) if self.voice else NOISE_FLOOR_CAP
            self.floor = min(float(np.percentile(self.room, self.PERCENTILE)), cap)
        if len(self.room) + len(self.echo) < self.WARMUP:   # the greeting starts at once: its echo counts too
            # a caller who speaks in the call's first half second, before the greeting plays, is still heard:
            # clear speech above the starting floor counts (their opening words used to be dropped)
            if playing or p < THRESHOLD or rms < self.threshold(False):
                self.loud = True
                return 0.0
        loud = rms >= self.threshold(playing)
        if loud and in_speech and not playing and p >= THRESHOLD:
            self.voice = rms if self.voice is None else 0.97 * self.voice + 0.03 * rms
        self.loud = loud
        return p if loud else 0.0


class Segmenter:
    """Feeds 32 ms windows of probabilities through a small state machine.

    feed() returns a list of events: ("start", barge: bool) when speech is confirmed,
    ("pause", pcm so far) SPECULATE_MS into a silence (so speech-to-text can start early) and
    ("end", pcm float32, speech_ms, paused) when the turn is over, or ("blip",) when what started was too short to be
    a turn (dropped: the call may carry on with a reply it cut). `paused` is True when no speech came after the last
    "pause", so the early transcript covers the whole turn."""

    def __init__(self, vad):
        self.vad = vad
        self.gate = LevelGate()
        self.buf = np.zeros(0, dtype=np.float32)
        self.preroll = []
        self.reset()

    def reset(self):
        self.in_speech, self.run_ms, self.silence_ms, self.speech_ms = False, 0, 0, 0
        self.build_ms = 0
        self.audio = []
        self.paused = False
        self.barged = False        # this turn began over the agent's audio (its echo must never count as speech)

    def feed(self, pcm, playing):
        self.buf = np.concatenate([self.buf, pcm])
        events = []
        while len(self.buf) >= WINDOW:
            window, self.buf = self.buf[:WINDOW], self.buf[WINDOW:]
            rms = float(np.sqrt((window ** 2).mean()))
            # a real caller is confirmed within ~half a second; if it "builds" longer than that it's echo after all
            self.build_ms = self.build_ms + WINDOW_MS if self.run_ms > 0 and playing else 0
            vad = self.vad.prob(window)
            p = self.gate.check(rms, vad, self.in_speech, playing, building=0 < self.build_ms <= BUILD_HOLD_MS)
            # how long they spoke: the softer ends of their words count too, when above the room (a quick "sure" is
            # ~250 ms of loud sound plus its fade; counting only the loud part made it a blip, never a turn)
            voiced = vad if rms >= self.gate.room_threshold() else 0.0
            # inside a turn, stretches too quiet to be the caller are mostly background talk: turn them down
            # (-12 dB) so speech-to-text hears the caller, not the TV, between their words
            ev = self._window(window if self.gate.loud else window * BACKGROUND_GAIN, p, playing, voiced)
            if ev:
                events.append(ev)
                if ev[0] == "start":
                    playing = False  # the client is told to stop at once
        return events

    def _window(self, window, p, playing, voiced=None):
        """`voiced`: the VAD's probability when the window is above the room's level (not the caller's): counts
        towards how long they spoke, unless the turn began over the agent's audio (its echo would count)."""
        voiced = p if voiced is None else voiced
        if not self.in_speech:
            self.preroll = (self.preroll + [window])[-(PREROLL_MS // WINDOW_MS):]
            thr, need = {"hint": (HINT_THRESHOLD, HINT_MS), True: (BARGE_THRESHOLD, BARGE_MS)}.get(playing, (THRESHOLD, START_MS))
            if p >= thr:
                self.run_ms += WINDOW_MS
            elif playing:
                self.run_ms = max(0, self.run_ms - WINDOW_MS)   # speech under echo cancellation is choppy
            elif p < thr - 0.15:
                self.run_ms = 0
            if self.run_ms >= need:
                self.in_speech, self.speech_ms, self.silence_ms = True, self.run_ms, 0
                self.barged = bool(playing)
                self.audio, self.preroll = list(self.preroll), []
                return ("start", playing)
            return None
        self.audio.append(window)
        if p >= THRESHOLD:
            self.speech_ms += WINDOW_MS
            self.silence_ms = 0
            self.paused = False             # they carried on: an early transcript no longer covers the turn
        elif p < THRESHOLD - 0.15:
            self.silence_ms += WINDOW_MS
            if voiced >= THRESHOLD and not self.barged:
                self.speech_ms += WINDOW_MS     # the soft end of a word: still them speaking (the turn still ends)
        if self.silence_ms >= END_SILENCE_MS or len(self.audio) * WINDOW_MS >= MAX_UTTERANCE_S * 1000:
            pcm, speech_ms, paused = np.concatenate(self.audio), self.speech_ms, self.paused
            self.reset()
            return ("end", pcm, speech_ms, paused) if speech_ms >= MIN_SPEECH_MS else ("blip",)
        if (self.silence_ms >= SPECULATE_MS and not self.paused and self.speech_ms >= MIN_SPEECH_MS
                and SPECULATE_MS < END_SILENCE_MS):
            self.paused = True
            return ("pause", np.concatenate(self.audio))
        return None


_CLAUSE = re.compile(r"(?<=[,;:—–])\s+")


def _plain(text):
    """Only what speech synthesis can say: letters, digits and ordinary punctuation."""
    out = re.sub(r"[^\w\s.,!?;:'’£$€%&@/()-]", " ", text or "")
    out = re.sub(r"\s+", " ", out).strip()
    return out if re.search(r"[A-Za-z0-9]", out) and out != (text or "").strip() else ""
CLAUSE_MIN_WORDS = 3


def _clauses(sentence):
    """A long sentence split at its commas/dashes ("Overflowing gutters are usually blocked with leaves or moss," /
    "or have dropped out of line."). Kokoro takes ~0.25 s per second of speech, so the first piece is ready in about
    half the time and the rest is made while it plays. Short sentences and tiny pieces stay whole."""
    raw = _CLAUSE.split(sentence)
    if len(sentence.split()) < 2 * CLAUSE_MIN_WORDS + 2 or any(len(p.split()) <= 2 for p in raw[1:-1]):
        return [sentence]           # short, or a list ("Leeds, Bradford, Wakefield and York"): keep its flow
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


# ---------- auth ----------


def _tenant_for_ws(ws: WebSocket, key, session):
    """WebSocket twin of auth.tenant_for_widget (origin, session, rate limit) plus the call limits.
    -> (tenant|None, error message|None)."""
    from fastapi import HTTPException
    tenant = db.tenants.find_one({"public_key": key})
    if not tenant:
        return None, "Unknown agent key"
    if tenant.get("suspended"):
        return None, "This assistant isn't available right now."
    ip, path = security.client_ip(ws), ws.url.path
    try:
        security.check_debounce(tenant, "call", ip, path)
        security.rate_limit(tenant, "call", ip, path)
        host = security.check_origin(tenant, ws.headers.get("origin"), None, ip, path)
        security.check_session(tenant, host, session, ip, path)
    except HTTPException as e:
        return None, "Please refresh the page and try again" if e.detail == "session_expired" else e.detail
    if host not in security.LOCAL_HOSTS and host != security.own_host():   # same rule as chat (auth.tenant_for_widget)
        from app.services.billing import entitlements
        if not entitlements.can_go_live(tenant):
            return None, "This assistant isn't live yet: the business needs to choose a plan."
    try:
        from app.controllers.widget import call_enabled
        if not call_enabled(tenant):
            return None, "Calls are not enabled for this business"
    except ImportError:
        pass
    return tenant, None                 # call slots and minutes: claimed atomically in call_ws (security.reserve_call)


BUSY_TEXT = "All our lines are busy. Please try again in a few minutes."
NO_MINUTES_TEXT = "Calls aren't available right now. Please use the chat instead."


def claim_call(tenant, lease_id, ip="", path=""):
    """Claim a call slot and its minutes for this business. -> (max seconds, None) | (0, message for the caller)."""
    max_call_s = MAX_CALL_S
    free = security.unlimited(ip)             # LOCAL_TESTING on this computer: no daily call caps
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
    security.log_event(tenant["_id"], "rate_limited" if why == "busy" else "daily_cap",
                       "calls_at_once" if why == "busy" else "call_minutes", ip, path)
    return 0, BUSY_TEXT if why == "busy" else NO_MINUTES_TEXT


# ---------- the call ----------


async def _cpu(fn, *args, pool=None):
    """Blocking CPU work in a thread, sharing the voice API's slots (waits rather than refusing)."""
    async with voice_routes._slots:
        if pool is None:
            return await run_in_threadpool(fn, *args)
        return await asyncio.get_running_loop().run_in_executor(pool, fn, *args)


_tts_pool = None


def _warm_tts_thread():
    """phonemizer builds its espeak backend once per thread (~3.5 s), so TTS runs on a few long-lived,
    pre-warmed threads instead of the general threadpool."""
    try:
        k = tts._get()
        k.create("Hello.", voice="bf_emma", lang="en-gb")
        k.create("Hello.", voice="af_heart", lang="en-us")
    except Exception:
        traceback.print_exc()


def _tts_executor():
    global _tts_pool
    if _tts_pool is None:
        n = max(1, CALL_SLOTS)
        _tts_pool = ThreadPoolExecutor(n, thread_name_prefix="call-tts", initializer=_warm_tts_thread)
        for _ in range(n):  # start (and so warm) every worker now, not on the first reply
            _tts_pool.submit(time.sleep, 0.5)
    return _tts_pool


class _Turn:
    def __init__(self, ended_at):
        self.ended_at = ended_at        # monotonic time the end of turn was detected
        self.cancelled = asyncio.Event()
        self.first_audio_at = None      # filler or reply
        self.reply_audio_at = None      # first sentence of the reply itself
        self.parts = []                 # the reply's pieces in speaking order (speak)
        self.sent = {}                  # audio id -> index in parts
        self.heard = set()              # indexes the client finished playing
        self.resumes = 0                # times this reply carried on after a false barge-in


class Call:
    def __init__(self, ws, tenant, conv):
        self.ws, self.tenant, self.conv = ws, tenant, conv
        self.voice = tts.voice_for(tenant)
        self.send_lock = asyncio.Lock()
        # bounded: a client sending audio faster than anyone speaks can't pile up work (see on_audio's pacing too)
        self.utterances = asyncio.Queue(maxsize=MAX_QUEUED_TURNS)
        self.audio_bytes = 0            # PCM received, checked against real time
        self.dropped = 0
        self.bad_frames = 0
        self.outstanding = {}           # audio id -> turn, sent but not yet reported played
        self.drained = asyncio.Event()
        self.drained.set()
        self.turn = None                # turn whose audio may still be sending/playing
        self.speaking_turn = False      # a turn is still producing audio
        self.hint_until = 0.0           # browser says the caller is talking over the agent (see barge_hint)
        self.muted = False
        self.ending = False
        self.next_id = 0
        self.turns = 0
        self.started = time.monotonic()
        self.last_activity = time.monotonic()
        self.checks = 0                 # "are you still there?" said since the caller last made a sound (call_settings)
        self.end_reason = None
        self.forwarded = False
        self.done = asyncio.Event()
        self.state = None
        self.max_s = MAX_CALL_S
        self.channel = "voice"          # brain channel; "phone" for Twilio calls (app/voice/twilio.py)
        self.segmenter = None           # set by receiver(); handle() checks if the caller is mid-sentence
        self.early = None               # speech-to-text started during the caller's pause (Segmenter "pause")
        self.interrupted = None         # (parts not heard yet, when, resumes) of the reply the last barge-in cut
        self.recorder = None            # app/voice/recording.py: set when this call is recorded
        self.bridge = None              # app/voice/web_transfer.py: set while the team is being rung or is on the line

    # -- sending --
    async def send(self, msg):
        try:
            async with self.send_lock:
                await self.ws.send_json(msg)
        except Exception:
            self.finish("disconnect")

    async def send_bytes(self, data):
        """Live audio for the browser (the team member's voice on a transferred call): 16 kHz PCM16 frames."""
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
        """Queue one audio url on the client. -> its id (None if the turn was cut or the call is over)."""
        if self.done.is_set() or (turn and turn.cancelled.is_set()):
            return None
        self.next_id += 1
        aid = f"a{self.next_id}"
        self.outstanding[aid] = turn
        self.drained.clear()
        if turn and turn.first_audio_at is None:
            turn.first_audio_at = time.monotonic()
        if self.recorder:
            self.recorder.played(url)
        await self.send({"type": "audio", "id": aid, "url": url, "last": last})
        await self.set_state("speaking")
        return aid

    def played(self, aid):
        turn = self.outstanding.pop(aid, None)
        if turn is not None and aid in turn.sent:
            turn.heard.add(turn.sent[aid])
        self.last_activity = time.monotonic()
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
        if tts.is_personal(text, lead):   # reads back their details: private, signed, expiring (never the public cache)
            return await _cpu(tts.save_private, self.tenant, self.conv["_id"], self.voice, text, pool=_tts_executor())
        url = tts.cached_audio(self.tenant["_id"], text, voice=self.voice)
        return url or await _cpu(tts.save, self.tenant["_id"], self.voice, text, pool=_tts_executor())

    def fixed(self, name):
        return voice_routes._fixed(self.tenant, name)

    async def say_fixed(self, name, turn=None, last=True):
        text, url = self.fixed(name)
        await self.play(url or await self.audio_url(text), turn, last)
        return text

    def finish(self, reason):
        if not self.done.is_set():
            self.end_reason = self.end_reason or reason
            self.done.set()

    async def end(self, reason):
        """Let queued audio finish, then tell the client the call is over."""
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
            # what they hadn't heard yet, from the start of the sentence that was playing: if this turns out to be
            # nothing, resume() says it after all
            left = next((i for i in range(len(turn.parts)) if i not in turn.heard), None)
            if left is not None and not self.ending:
                self.interrupted = (turn.parts[left:], time.monotonic(), turn.resumes)
        if self.outstanding:
            if self.recorder:
                self.recorder.stopped()
            await self.send({"type": "stop_audio"})
        self.outstanding.clear()
        self.speaking_turn = False
        self.hint_until = 0.0
        self.drained.set()
        await self.set_state("listening")

    # -- incoming --
    def over_pace(self, nbytes):
        """Audio arriving faster than real time (plus a little burst for network jitter) isn't a person talking:
        it's dropped, and a client that keeps doing it is hung up on."""
        self.audio_bytes += nbytes
        allowed = (time.monotonic() - self.started + PACE_BURST_S) * SR * 2 * PACE_X
        if self.audio_bytes <= allowed:
            return False
        self.audio_bytes -= nbytes
        self.dropped += 1
        if self.dropped >= MAX_DROPPED_FRAMES:
            self.finish("flood")
        return True

    async def on_audio(self, segmenter, data):
        if self.bridge is not None:      # on hold, or talking to the team: the assistant isn't listening
            if not self.muted and len(data) >= 2:
                await self.bridge.from_browser(data)
            return
        if self.muted or self.ending or len(data) < 2 or self.over_pace(len(data)):
            return
        if self.recorder:
            self.recorder.heard(data[: len(data) // 2 * 2])
        pcm = np.frombuffer(data[: len(data) // 2 * 2], dtype="<i2").astype(np.float32) / 32768.0
        playing = bool(self.outstanding)
        if playing and time.monotonic() < self.hint_until:
            playing = "hint"
        for ev in segmenter.feed(pcm, playing):
            self.last_activity = time.monotonic()
            self.checks = 0
            # Speech while the agent is still thinking (nothing heard yet) is the caller carrying on after a pause:
            # handle() joins it to the turn. Only talking over audio that has started is a barge-in.
            started = self.turn is not None and self.turn.first_audio_at is not None
            if ev[0] == "start" and (self.outstanding or (self.speaking_turn and started)):
                await self.barge_in()
            elif ev[0] == "pause":
                if self.early is None or self.early.done():     # one speculative transcription at a time per call
                    self.early = asyncio.ensure_future(self.transcribe(ev[1]))
            elif ev[0] == "blip":
                if self.interrupted is not None:          # it cut in, then wasn't a turn after all: carry on
                    try:
                        self.utterances.put_nowait(None)
                    except asyncio.QueueFull:
                        pass
            elif ev[0] == "end":
                early, self.early = (self.early if ev[3] else None), None
                try:
                    self.utterances.put_nowait((ev[1], ev[2], time.monotonic(), early))
                except asyncio.QueueFull:                       # turns piling up faster than they can be answered
                    if early is not None:
                        early.cancel()
                    self.dropped += 1

    async def receiver(self):
        segmenter = self.segmenter = Segmenter(SileroStream(_silero_session()) if _silero_session() else EnergyStream())
        await self.receive_loop(segmenter)

    async def receive_loop(self, segmenter):
        """Read frames until the call ends. A frame that breaks a handler is logged and skipped (never kills the
        loop, which would leave a zombie call holding a slot); a client sending only bad frames is hung up on."""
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
        """Control messages: {"type": "played"|"mute"|"hangup"|"barge_hint", ...}. Anything else is ignored."""
        try:
            m = json.loads(text)
        except (ValueError, TypeError, RecursionError):
            m = None
        if not isinstance(m, dict) or not isinstance(m.get("type"), str):
            self.bad_frames += 1               # [], null, 1, "x", {"type": 5}: not a control message
            if self.bad_frames >= MAX_BAD_FRAMES:
                self.finish("protocol_error")
            return
        kind = m.get("type")
        if kind == "played":
            self.played(str(m.get("id")))
        elif kind == "mute":
            self.muted = bool(m.get("on"))
            segmenter.reset()
        elif kind == "hangup":
            self.finish("hangup")
        elif kind == "barge_hint" and (self.outstanding or self.speaking_turn) and not self.ending:
            self.hint_until = time.monotonic() + HINT_WINDOW_S

    # -- turns --
    async def worker(self):
        while not self.done.is_set():
            item = await self.utterances.get()
            if self.ending:
                continue
            try:
                if item is None:                          # a barge-in by a blip (on_audio)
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

    async def handle(self, pcm, speech_ms, ended_at, early=None):
        turn = self.turn = _Turn(ended_at)
        self.speaking_turn = True
        await self.set_state("thinking")
        filler = asyncio.ensure_future(self.filler_after(turn))
        try:
            t0 = time.monotonic()
            transcript = await early if early is not None else await self.transcribe(pcm)
            # A pause mid-sentence ends the turn early ("I need someone to look at my..." / "...gutters").
            # If they carried on before hearing anything back, wait for the rest and hear it as one turn.
            while True:
                more = await self.rest_of_turn(turn)
                if more is None:
                    break
                pcm, speech_ms = np.concatenate([pcm, more[0]]), speech_ms + more[1]
                ended_at = turn.ended_at = more[2]
                await self.set_state("thinking")
                transcript = await self.transcribe(pcm)
            if turn.cancelled.is_set() and turn.first_audio_at is not None:
                # only a filler had played and they talked over it: nothing was answered yet, so carry on
                turn.cancelled, turn.first_audio_at = asyncio.Event(), None
                self.speaking_turn = True
            t_stt = time.monotonic()
            # the business's own name back where speech recognition misheard it ("Rails" for "Reyoz"), before the
            # caller sees their words on screen or the brain reads them
            transcript = hearing.for_tenant(transcript, self.tenant) if transcript else transcript
            if self.interrupted is not None and self.only_listening(transcript):
                filler.cancel()
                if await self.resume():                   # what cut in was nothing, or "mm-hmm": carry on
                    return
            if self.stray(transcript):
                # the tail of what they were saying, heard as a turn of its own a moment after we began to answer
                # ("N the"): not answered with "sorry, I didn't catch that" on top of the reply already under way
                filler.cancel()
                print(f"[call:{self.conv['_id']}] ignored a stray fragment: {transcript!r}")
                await self.resume()
                return
            self.interrupted = None                       # they said something: answer that instead
            if transcript:
                self.last_said_at = time.monotonic()
            if not transcript:
                filler.cancel()
                if speech_ms >= REPEAT_MIN_MS:
                    await self.say_fixed("repeat", turn)
                return
            self.turns += 1
            await self.send({"type": "user", "text": transcript})
            reply = await self.brain(transcript)
            t_brain = time.monotonic()
            await self.send({"type": "agent", "text": reply["text"], "path": reply["path"],
                             "actions": reply.get("actions") or []})
            actions = {a.get("type"): a for a in reply.get("actions") or []}
            if "forward" in actions or "end" in actions:
                self.ending = True  # closing lines can't be barged over; the message must still be taken
            await self.speak(reply["text"], turn, last="forward" not in actions, filler=filler)
            ms = lambda t: f"{(t - ended_at) * 1000:.0f}ms" if t else "-"
            layer = next((m.get("layer") for m in reversed(self.conv.get("messages") or []) if m.get("role") == "agent"), None)
            print(f"[call:{self.conv['_id']}] turn {self.turns} path={reply['path']} layer={layer} stt={(t_stt - t0) * 1000:.0f}ms "
                  f"brain={(t_brain - t_stt) * 1000:.0f}ms first_audio={ms(turn.first_audio_at)} "
                  f"reply_audio={ms(turn.reply_audio_at)} (after end of turn)")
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
        """-> (pcm, speech_ms, ended_at) of speech the caller started before the reply began, or None."""
        seg = self.segmenter
        if turn.first_audio_at is not None and not turn.cancelled.is_set():
            return None                         # they've started hearing the reply
        if seg is not None and seg.in_speech and self.utterances.empty():
            await self.set_state("listening")
            deadline = time.monotonic() + MAX_UTTERANCE_S + 1
            while seg.in_speech and self.utterances.empty() and time.monotonic() < deadline and not self.done.is_set():
                await asyncio.sleep(0.03)
        return None if self.utterances.empty() else self.utterances.get_nowait()

    async def brain(self, transcript):
        from app.services.brain.respond import respond
        try:
            return await run_in_threadpool(respond, self.tenant, self.conv, transcript, self.channel)
        except Exception:
            traceback.print_exc()  # the caller hears the fallback rather than silence
            text, _ = self.fixed("fallback")
            return voice_routes._reply(text)

    async def filler_after(self, turn):
        await asyncio.sleep(FILLER_AFTER_S)
        while self.segmenter is not None and self.segmenter.in_speech and not turn.cancelled.is_set():
            await asyncio.sleep(0.1)             # they're still talking: never "one moment" over them
        if turn.first_audio_at is None and not turn.cancelled.is_set():
            await self.say_fixed("filler", turn, last=False)

    async def speak(self, text, turn, last=True, filler=None):
        """Sentence by sentence, so the first one plays while the rest are synthesized."""
        parts = [s for s in tts._SENTENCE.split((text or "").strip()) if s.strip()]
        tid = self.tenant["_id"]
        lead = (self.conv.get("state") or {}).get("lead") or {}
        whole = tts.cached_audio(tid, text, voice=self.voice) if len(parts) > 1 and not tts.is_personal(text, lead) else None
        if whole and not all(tts.media_path(tid, self.voice, s).exists() for s in parts):
            parts = [text]  # recorded before per-sentence caching: one file is quicker than synthesizing
        # sentences that aren't recorded yet go in clause-sized pieces, so the first is ready sooner
        parts = [p for s in parts for p in ([s] if tts.cached_audio(tid, s, voice=self.voice) else _clauses(s))]
        await self.speak_parts(parts, turn, last, filler)

    async def speak_parts(self, parts, turn, last=True, filler=None):
        turn.parts = list(parts)
        first = True
        for i, part in enumerate(parts):
            if turn.cancelled.is_set() or self.done.is_set():
                return
            url = await self.part_audio(part)
            if url is None:
                continue                # this piece couldn't be voiced: the rest still is (its text is on screen)
            if first:
                first = False
                if filler:
                    filler.cancel()
                turn.reply_audio_at = time.monotonic()
            aid = await self.play(url, turn, last=last and i == len(parts) - 1)
            if aid:
                turn.sent[aid] = i

    async def part_audio(self, part):
        """The audio url for one piece of a reply, or None when it can't be made: tried as it is, then once more
        with only plain words and punctuation (symbols speech synthesis has no sound for), never a lost reply."""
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
        """One or two little words with nothing in them ("N the", "and uh"), within a few seconds of their last turn:
        a piece of that sentence cut off by the pause, not something new to answer. A yes, a no, a name, a number or
        any real word is never a stray."""
        if not transcript or time.monotonic() - getattr(self, "last_said_at", 0.0) > STRAY_WITHIN_S:
            return False
        words = re.findall(r"[A-Za-z']+|\d+", transcript.lower())
        return 0 < len(words) <= 2 and all(w in _STRAY_WORDS or len(w) == 1 for w in words) \
            and not _ANSWER.match(transcript) and not (self.conv.get("state") or {}).get("pending")

    def only_listening(self, transcript):
        """Nothing said, or only "mm-hmm" / "okay"... while the agent talked: not a new turn. A yes or no is an answer
        when the sentence that was cut asked them something."""
        if not transcript:
            return True
        if not _LISTENING.match(transcript):
            return False
        asked = (self.interrupted[0][0] if self.interrupted and self.interrupted[0] else "").rstrip().endswith("?")
        return not (asked and _ANSWER.match(transcript))

    async def resume(self):
        """Carry on with the reply a false barge-in cut (barge_in kept what wasn't heard): from the start of the
        sentence that was cut, if it was cut recently and hasn't been resumed RESUME_MAX times. -> resumed?"""
        it, self.interrupted = self.interrupted, None
        if not it or self.done.is_set() or self.ending:
            return False
        parts, at, resumes = it
        if not parts or time.monotonic() - at > RESUME_WITHIN_S or resumes >= RESUME_MAX:
            return False
        turn = self.turn = _Turn(time.monotonic())
        turn.resumes = resumes + 1
        self.speaking_turn = True
        try:
            await self.speak_parts(parts, turn)
            print(f"[call:{self.conv['_id']}] resumed the reply after a false barge-in ({len(parts)} pieces)")
        finally:
            self.speaking_turn = False
            self._maybe_drained()
        return True

    async def forward(self, action, turn):
        """Put the caller through: a business with a phone number here has its team rung and joined to this call
        (ring_team). Otherwise, with a handover (app/handover.py), the widget gets a big tap-to-call button. Nobody
        to put them through to: the assistant takes the details for a call back, on the same call."""
        from app.controllers import twilio
        if self.channel == "voice" and await self.ring_team(action, turn):
            return
        self.forwarded = True
        ho = await run_in_threadpool(handover.open_for, self.conv["_id"])
        # A business whose phones this call can ring was tried just now (or already, in this conversation): no "tap the
        # button to call them" after that (it would dial the same people, or the assistant's own number), the details
        # are taken for a call back below. The tap-to-call hand-over is for a business that can't be rung from here.
        if ho and ho.get("to_number") and not (self.channel == "voice" and twilio.ready(self.tenant)):
            await self.send({"type": "transfer", "number": ho["to_number"], "handover_id": ho["_id"], "mode": "tap_to_call"})
            await run_in_threadpool(_mark_handover, self.tenant, self.conv)
            await self.play(await self.audio_url(TRANSFER_LINE), turn)
            self.speaking_turn = False
            return await self.end("forwarded")
        await run_in_threadpool(phone.execute_forward, self.tenant, self.conv, action)
        self.speaking_turn = False
        # Nobody can be put on the line. Never "someone will call you back" and goodbye to a caller whose name and
        # number we don't have: say so, promise the call back and take the details, on the same call.
        try:
            await self.back_for_details()
        except Exception as e:      # noqa: BLE001 - the brain couldn't carry on: the old closing line, then end
            print(f"[call:{self.conv['_id']}] couldn't carry on after a failed transfer: {e!r}")
            await self.say_fixed("callback", turn)
            await self.end("forwarded")

    async def back_for_details(self):
        """The team couldn't be put on the line: the assistant is back, promises a call back and asks for the details
        it doesn't have yet (app/brain/respond.py resume_after_no_answer). The call carries on."""
        from app.controllers import twilio
        from app.services.brain import forwarding
        from app.services.brain.respond import resume_after_no_answer
        promise = await run_in_threadpool(forwarding.callback_promise, self.tenant, None, twilio.flow(self.tenant))
        text = await run_in_threadpool(resume_after_no_answer, self.tenant, self.conv, promise)
        self.ending = False              # the assistant is listening again, on the same call
        if self.segmenter is not None:
            self.segmenter.reset()
        self.last_activity, self.checks = time.monotonic(), 0
        await self.send({"type": "agent", "text": text, "path": "flow", "actions": []})
        parts = [x for x in tts._SENTENCE.split(text) if x.strip()]
        for i, sentence in enumerate(parts):
            await self.play(await self.audio_url(sentence), None, last=i == len(parts) - 1)

    async def ring_team(self, action, turn):
        """Hold the visitor and ring the team's phones (app/voice/web_transfer.py). -> True when that dealt with the
        transfer: they talked and the call is over, or nobody answered and the assistant is back taking details.
        False: nothing could be rung (no phone number here, or the team was already tried), so carry on as before."""
        from app.controllers import twilio, web_transfer
        to = handover.dial_number(action.get("to"), self.tenant.get("region") or "uk")
        if not to or (self.conv.get("state") or {}).get("rang_team") or not twilio.ready(self.tenant) \
                or not transfers.allowed(self.tenant):         # an AI-only receptionist never rings anyone
            return False
        await self.wait_played()
        was, self.ending = self.ending, True     # on hold: no silence checks, no time limit, nothing to barge over
        # The ringing tone from the moment the line is tried (the widget makes it), and for at least CONNECT_MIN_S:
        # a try Twilio refuses at once (no number it may ring) still sounds like the line was tried, not an instant reply
        held = time.monotonic()
        await self.send({"type": "hold", "status": "ringing"})
        result = await web_transfer.ring(self, to)
        if result in ("failed", "no_answer") and not self.done.is_set():
            left = CONNECT_MIN_S - (time.monotonic() - held)
            if left > 0:
                await asyncio.sleep(left)
        if result == "failed":
            print(f"[call:{self.conv['_id']}] couldn't ring the team on {to}: nothing could be dialled (see [twilio] above)")
            await self.send({"type": "hold", "status": "no_answer"})    # the widget stops the tone: the assistant is back
            self.ending = was
            return False
        self.speaking_turn = False
        if result == "connected":
            await self.end("forwarded")
        elif result == "no_answer" and not self.done.is_set():
            await self.send({"type": "hold", "status": "no_answer"})
            await self.back_for_details()
        return True

    async def start_transfer(self):
        """A call started from the chat's "Call the team" button (the visitor asked for a person and was offered the
        call): no greeting, straight to ringing the team. -> False when it can't be done (greet as usual)."""
        from app.controllers import twilio
        st = self.conv.get("state") or {}
        if not st.get("call_offer") or st.get("rang_team") or not twilio.ready(self.tenant) or not transfers.allowed(self.tenant):
            return False
        to = st["call_offer"]                # the number the chat's offer was made for (introduce_owner.call_instead)
        if not isinstance(to, str):
            return False
        self.ending = True                   # like any transfer: nothing to barge over
        await self.say_line(TRANSFER_HOLD, "handover")
        if not await self.ring_team({"type": "forward", "to": to}, None):
            self.ending = False
            return False
        return True

    # -- timers --
    async def still_allowed(self):
        """A business suspended mid-call (platform admin) has its live calls ended too, within SUSPENSION_CHECK_S."""
        t = await run_in_threadpool(db.tenants.find_one, {"_id": self.tenant["_id"]}, {"suspended": 1})
        return bool(t) and not t.get("suspended")

    async def watchdog(self):
        checked = time.monotonic()
        while not self.done.is_set():
            await asyncio.sleep(1)
            now = time.monotonic()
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
            if not idle:
                continue
            # the caller has gone quiet: check in (Platform admin -> Voice calls), then say goodbye and end the call.
            # last_activity moves when the caller makes a sound and when a line finishes playing, so each wait starts
            # after the assistant stops talking.
            s, quiet = call_settings.silence(), now - self.last_activity
            if self.checks < s["checks"]:
                if quiet >= (s["first_s"] if self.checks == 0 else s["between_s"]):
                    self.checks += 1
                    await self.say_line(s["prompts"][min(self.checks, len(s["prompts"])) - 1], "silence_check")
            elif quiet >= s["between_s"]:
                self.ending = True
                await self.say_line(s["goodbye"], "silence_goodbye")
                await self.end("silence")

    async def say_line(self, text, path):
        """A line of the assistant's own (not an answer): shown on screen, spoken, and kept in the transcript."""
        await self.send({"type": "agent", "text": text, "path": path, "actions": []})
        self.conv.setdefault("messages", []).append({"role": "agent", "text": text, "path": path, "at": db.now()})
        await self.play(await self.audio_url(text))

    async def greet(self):
        text, url = self.fixed("greeting")
        await self.send({"type": "agent", "text": text, "path": "greeting", "actions": []})
        turn = self.turn = _Turn(time.monotonic())        # a turn of its own, so a false barge-in can resume it too
        turn.parts = [text]
        aid = await self.play(url or await self.audio_url(text), turn)
        if aid:
            turn.sent[aid] = 0
        audio_cache.ensure_fixed(self.tenant)
        self.conv.setdefault("messages", []).append({"role": "agent", "text": text, "path": "greeting",
                                                     "at": db.now()})


def _mark_handover(tenant, conv):
    """The brain logged the forward decision; note how it was carried out (Calls page: Forwarded)."""
    latest = db.forward_events.find_one({"tenant_id": tenant["_id"], "conversation_id": conv["_id"]}, sort=[("at", -1)])
    if latest:
        db.forward_events.update_one({"_id": latest["_id"]}, {"$set": {"executed_at": db.now(), "via": "handover"}})
    db.conversations.update_one({"_id": conv["_id"]}, {"$set": {"outcome": "forwarded", "updated_at": db.now()}})


def _open_conversation(tenant, conversation_id, visitor_id, country=None):
    from app.services.brain.respond import load_conversation
    conv = load_conversation(tenant, conversation_id, "voice", visitor_id)
    new_country = country if country and not conv.get("country") else None
    if new_country:
        conv["country"] = new_country                      # for a phone number said the way it's dialled at home
    if not db.conversations.find_one({"_id": conv["_id"]}, {"_id": 1}):
        db.conversations.insert_one(conv)
    elif new_country:
        db.conversations.update_one({"_id": conv["_id"]}, {"$set": {"country": new_country}})
    return conv


def _start_call_doc(conv, visitor_id, started_at):
    """Insert the `calls` doc now (ended_at None), so in-progress calls show up in the dashboard."""
    call_id = db.new_id("call")
    db.calls.insert_one({"_id": call_id, "tenant_id": conv["tenant_id"], "conversation_id": conv["_id"],
                         "visitor_id": visitor_id, "channel": "web_call", "started_at": started_at,
                         "ended_at": None, "duration_s": 0, "turns": 0, "end_reason": None,
                         "first_message_index": len(conv.get("messages") or []), "lead_id": None,
                         "booking_id": None, "forwarded": False})
    return call_id


def _log_call(call_id, call, started_at):
    conv, ended_at, reason = call.conv, db.now(), call.end_reason or "error"
    summary = {"started_at": started_at, "ended_at": ended_at, "turns": call.turns, "end_reason": reason}
    conv["call"] = summary
    # messages too: the greeting (and a turn cut off by hangup) may not have been saved by the brain
    db.conversations.update_one({"_id": conv["_id"]}, {"$set": {"call": summary, "messages": conv.get("messages") or [],
                                                               "updated_at": ended_at}})
    db.calls.update_one({"_id": call_id}, {"$set": {
        "ended_at": ended_at, "duration_s": int((ended_at - started_at).total_seconds()), "turns": call.turns,
        "end_reason": reason, "lead_id": conv.get("lead_id"),
        "booking_id": (conv.get("state") or {}).get("booking_id"), "forwarded": call.forwarded}})


def supervise(call, jobs):
    """Start the call's tasks; if any of them dies with an error, the call ends (and frees its slot) at once
    instead of waiting out its time limit."""
    def on_done(task):
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:
            traceback.print_exception(type(exc), exc, exc.__traceback__)
            call.finish("error")
    tasks = [asyncio.ensure_future(job()) for job in jobs]
    for t in tasks:
        t.add_done_callback(on_done)
    return tasks


async def _busy(ws, tenant):
    text, url = voice_routes._fixed(tenant, "storm")
    await ws.send_json({"type": "busy", "text": text, "url": url})
    await ws.close()


async def call_ws(ws: WebSocket, key: str, visitor_id: str = "", conversation_id: str | None = None,
                  session: str = "", transfer: str = ""):
    global _active
    await ws.accept()
    tenant, error = await run_in_threadpool(_tenant_for_ws, ws, key, session)
    if error:
        await ws.send_json({"type": "error", "message": error})
        return await ws.close(code=4403)
    caller_ip = security.client_ip(ws)
    if _by_ip.get(caller_ip, 0) >= 1 and not security.unlimited(caller_ip):   # LOCAL_TESTING: several tabs at once
        await ws.send_json({"type": "error", "message": "A call is already active from your device. Please finish or end that call first."})
        return await ws.close(code=4403)
    # this server's CPU slots: checked and taken with no await in between, so two calls can't both get the last one
    if _active >= CALL_SLOTS:
        return await _busy(ws, tenant)
    _active += 1
    _by_ip[caller_ip] = _by_ip.get(caller_ip, 0) + 1
    tid, lease = tenant["_id"], db.new_id("lease")
    try:   # the business's slots and minutes: one atomic claim in the database, shared by every worker
        max_s, error = await run_in_threadpool(claim_call, tenant, lease, caller_ip, ws.url.path)
    except Exception:
        traceback.print_exc()
        max_s, error = 0, BUSY_TEXT
    if error:
        _active -= 1
        _by_ip[caller_ip] = max(0, _by_ip.get(caller_ip, 1) - 1)
        await ws.send_json({"type": "error", "message": error})
        return await ws.close(code=4403)
    _by_tenant[tid] = _by_tenant.get(tid, 0) + 1
    started_at, call, call_id = db.now(), None, None
    try:
        conv = await run_in_threadpool(_open_conversation, tenant, conversation_id, visitor_id[:100],
                                       security.client_country(ws))
        call_id = await run_in_threadpool(_start_call_doc, conv, visitor_id[:100], started_at)
        await run_in_threadpool(_silero_session)
        _tts_executor()
        call = Call(ws, tenant, conv)
        call.max_s = max_s              # never longer than the minutes the business has left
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
        for t in tasks:
            t.cancel()
    finally:
        _active -= 1
        _by_tenant[tid] = max(0, _by_tenant.get(tid, 1) - 1)
        _by_ip[caller_ip] = max(0, _by_ip.get(caller_ip, 1) - 1)
        await run_in_threadpool(security.release_call, tid, lease)
        duration = (db.now() - started_at).total_seconds()
        security.add_call_seconds(tid, duration, ip=caller_ip)
        if call:
            if call.recorder:
                call.recorder.finish()  # saved after the call, in the background
            await run_in_threadpool(_log_call, call_id, call, started_at)
        elif call_id:
            db.calls.update_one({"_id": call_id}, {"$set": {"ended_at": db.now(), "end_reason": "error"}})
        try:
            await ws.close()
        except Exception:
            pass
