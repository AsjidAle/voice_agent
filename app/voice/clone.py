"""Voice cloning on CPU: Kokoro speaks, then OpenVoice v2's tone colour converter makes it sound like the owner.

RESPONSIBLE USE: a voice may only be cloned with the speaker's recorded consent, and only the speaker
themself may enrol. app/api/voice_clone.py enforces this (consent sentence + random words read aloud,
checked by speech recognition) and keeps the consent record and original recording as evidence until the
clone is deleted. The agent still introduces itself as a virtual assistant in every greeting. Outputs
carry an inaudible Perth watermark when `resemble-perth` is installed (CLONE_WATERMARK=0 turns it off).

Engine: OpenVoice v2 converter (MIT, myshell-ai/OpenVoiceV2) exported to ONNX (models/openvoice/):
  ov_ref_enc.onnx   spectrogram -> 256-d speaker embedding ("tone colour")
  ov_convert.onnx   spectrogram + source/target embeddings -> waveform, 22.05 kHz
Kokoro supplies words, rhythm and accent (the base voice nearest the owner, in the tenant's accent),
the converter swaps the timbre. Speed is Kokoro's own speed control.

Files (0700 dirs / 0600 files): DATA_DIR/voices/<tenant>/<clone id>/
  sample.<ext>    the upload as recorded (consent evidence, sha256 in voice_clones.consent)
  reference.wav   trimmed, levelled speech at 22.05 kHz
  voice.json      {"base": kokoro voice id, "se": [256 floats], "base_se": [...], "engine"}
"""
import io
import json
import os
import shutil
import subprocess
import threading
import traceback
from collections import OrderedDict

import numpy as np
import onnxruntime as rt
import soundfile as sf

from .. import config, db
from . import stt, tts

ENGINE = "openvoice-v2+kokoro"
MODEL_DIR = config.MODELS_DIR / "openvoice"
VOICES_DIR = config.DATA_DIR / "voices"
SR = 22050                      # converter's rate
OUT_SR = 24000                  # same as Kokoro, so cached sentences can be joined
N_FFT, HOP = 1024, 256
TAU = float(os.environ.get("CLONE_TAU", "0.3"))  # converter randomness; 0.3 is OpenVoice's default
MIN_SPEECH_S = 20
SEGMENT_S = 10                   # embeddings are averaged over ~10 s pieces of the reading
WATERMARK = os.environ.get("CLONE_WATERMARK", "1") == "1"
THREADS = int(os.environ.get("CLONE_THREADS", str(tts.THREADS)))

# base voices to start from, per accent (Kokoro's better-sounding ones)
BASES = {"uk": ["bf_emma", "bf_isabella", "bf_alice", "bf_lily", "bm_george", "bm_fable", "bm_lewis", "bm_daniel"],
         "us": ["af_heart", "af_bella", "af_nicole", "af_sarah", "am_michael", "am_fenrir", "am_puck", "am_adam"]}
BASE_TEXT = ("Hello, and thanks for calling. We look after roofs, gutters and chimneys right across the area. "
             "If you've spotted a leak or a few slipped tiles, we can usually get someone out within two days. "
             "Would you like a free quote? Just tell me your name, your phone number and where you are, "
             "and I'll pass the details straight to the team. Thank you, we really do appreciate it.")

_lock = threading.Lock()
_sessions = None
_marker = None
_voices = OrderedDict()          # clone id -> voice.json contents, small LRU
_base_se = {}


# ---------- engine ----------

def available():
    """The converter models are built at setup (scripts/download_models.sh --with-clone); optional."""
    return (MODEL_DIR / "ov_ref_enc.onnx").exists() and (MODEL_DIR / "ov_convert.onnx").exists()


def _get():
    global _sessions
    with _lock:
        if _sessions is None:
            opts = rt.SessionOptions()
            opts.intra_op_num_threads = THREADS
            opts.inter_op_num_threads = 1
            mk = lambda name: rt.InferenceSession(str(MODEL_DIR / name), opts, providers=["CPUExecutionProvider"])
            _sessions = (mk("ov_ref_enc.onnx"), mk("ov_convert.onnx"))
        return _sessions


def _watermarker():
    """Perth (Resemble AI, MIT) if installed, else None."""
    global _marker
    if not WATERMARK:
        return None
    with _lock:
        if _marker is None:
            try:
                import perth
                import torch
                torch.set_num_threads(min(2, THREADS))  # tiny model; don't fight onnxruntime for cores
                _marker = perth.PerthImplicitWatermarker(device="cpu")
            except Exception:
                traceback.print_exc()
                _marker = False
        return _marker or None


def warm():
    _get()
    _watermarker()


def _spec(y):
    """Linear magnitude spectrogram exactly like OpenVoice's spectrogram_torch(center=False). -> [1, 513, T]"""
    pad = (N_FFT - HOP) // 2
    y = np.pad(y.astype(np.float32), (pad, pad), mode="reflect")
    frames = 1 + (len(y) - N_FFT) // HOP
    idx = np.arange(N_FFT)[None, :] + HOP * np.arange(frames)[:, None]
    win = np.hanning(N_FFT + 1)[:-1].astype(np.float32)  # periodic Hann, as torch.hann_window
    mag = np.abs(np.fft.rfft(y[idx] * win, axis=1)) ** 2
    return np.sqrt(mag + 1e-6).T[None].astype(np.float32)


def _embed(y):
    """Speaker embedding of float32 audio at SR, averaged over SEGMENT_S pieces. -> [256]"""
    ref_enc, _ = _get()
    n = SEGMENT_S * SR
    parts = [y[i: i + n] for i in range(0, len(y), n) if len(y[i: i + n]) >= 3 * SR] or [y]
    ses = [ref_enc.run(None, {"spec": _spec(p)})[0].reshape(-1) for p in parts]
    return np.mean(ses, axis=0).astype(np.float32)


def _convert(y, src_se, tgt_se):
    _, conv = _get()
    out = conv.run(None, {"spec": _spec(y), "g_src": src_se.reshape(1, -1, 1), "g_tgt": tgt_se.reshape(1, -1, 1),
                          "tau": np.array(TAU, dtype=np.float32)})[0]
    return out.reshape(-1)


def _resample(y, sr_in, sr_out):
    """ffmpeg's resampler through pipes (float32 mono)."""
    if sr_in == sr_out:
        return y
    cmd = [stt.FFMPEG, "-hide_banner", "-loglevel", "error", "-f", "f32le", "-ar", str(sr_in), "-ac", "1",
           "-i", "pipe:0", "-f", "f32le", "-ar", str(sr_out), "pipe:1"]
    p = subprocess.run(cmd, input=y.astype(np.float32).tobytes(), capture_output=True, timeout=30, check=True)
    return np.frombuffer(p.stdout, dtype=np.float32)


def _base_embedding(voice):
    """Embedding of a Kokoro voice, computed once and kept in models/openvoice/base_se/."""
    if voice in _base_se:
        return _base_se[voice]
    path = MODEL_DIR / "base_se" / f"{voice}.npy"
    if path.exists():
        se = np.load(path)
    else:
        samples, sr = sf.read(io.BytesIO(tts.synthesize(BASE_TEXT, voice)), dtype="float32")
        se = _embed(_resample(samples, sr, SR))
        path.parent.mkdir(parents=True, exist_ok=True)
        np.save(path, se)
    _base_se[voice] = se
    return se


def _cos(a, b):
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))


def nearest_base(se, region):
    """The Kokoro voice (in the tenant's accent) whose timbre is closest to the owner's."""
    return max(BASES.get(region) or BASES["uk"], key=lambda v: _cos(_base_embedding(v), se))


# ---------- reference audio ----------

def _decode(audio_bytes, mime=""):
    """Any browser format -> float32 mono at SR (ffmpeg; same fallbacks as stt.decode)."""
    cmd = lambda src: [stt.FFMPEG, "-hide_banner", "-loglevel", "error", "-i", src,
                       "-f", "f32le", "-ac", "1", "-ar", str(SR), "pipe:1"]
    p = subprocess.run(cmd("pipe:0"), input=audio_bytes, capture_output=True, timeout=60)
    if p.returncode != 0 or not p.stdout:
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=stt._suffix(mime)) as f:
            f.write(audio_bytes)
            f.flush()
            p = subprocess.run(cmd(f.name), capture_output=True, timeout=60)
    if p.returncode != 0 or not p.stdout:
        raise ValueError("We couldn't read that recording. Please try again in Chrome, Edge, Firefox or Safari.")
    return np.frombuffer(p.stdout, dtype=np.float32).copy()


def _frames(y, ms=20):
    n = SR * ms // 1000
    k = len(y) // n
    return np.sqrt((y[: k * n].reshape(k, n) ** 2).mean(axis=1) + 1e-12), n


def _speech_only(y):
    """Trim the ends and shorten pauses over 0.4 s, so the duration counts speech, not silence."""
    rms, n = _frames(y)
    if len(rms) == 0:
        return y[:0]
    voiced = rms > max(0.004, 0.08 * rms.max())
    keep = voiced.copy()
    for i in np.flatnonzero(voiced):  # keep 0.2 s around speech
        keep[max(0, i - 10): i + 11] = True
    return np.concatenate([y[i * n: (i + 1) * n] for i in np.flatnonzero(keep)]) if keep.any() else y[:0]


def _db(x):
    return 20 * np.log10(max(float(x), 1e-9))


def quality(y, speech):
    """-> {"score": 0..1, "notes": [plain English]} from level, clipping, noise and length."""
    notes, score = [], 1.0
    rms, _ = _frames(y)
    voiced = rms[rms > max(0.004, 0.08 * rms.max())] if len(rms) else rms
    level = _db(np.median(voiced)) if len(voiced) else -90
    noise = _db(np.percentile(rms, 10)) if len(rms) else -90
    clipped = float(np.mean(np.abs(y) > 0.98)) if len(y) else 0
    seconds = len(speech) / SR
    if clipped > 0.001:
        score -= min(0.4, clipped * 100)
        notes.append("Some parts are too loud and distorted. Move back from the mic a little or turn the input down.")
    if level < -35:
        score -= 0.3
        notes.append("Very quiet. Move closer to the mic or turn the input volume up.")
    elif level < -28:
        score -= 0.1
        notes.append("A little quiet. Move closer to the mic.")
    snr = level - noise
    if snr < 15:
        score -= 0.35
        notes.append("There's a lot of background noise. Try a quieter room, away from fans, traffic and TVs.")
    elif snr < 25:
        score -= 0.15
        notes.append("A little background noise. A quieter room will make your voice copy cleaner.")
    if seconds < 35:
        score -= 0.1
        notes.append("A longer reading (about a minute) gives a closer copy.")
    if not notes:
        notes.append("Clear recording. Nice work.")
    return {"score": round(max(0.0, min(1.0, score)), 2), "notes": notes,
            "level_db": round(float(level), 1), "noise_db": round(float(noise), 1), "clipped": round(clipped, 4)}


def analyse(audio_bytes, mime=""):
    """Decode and check a reading before it's accepted. -> {seconds, quality}; ValueError when unusable."""
    y = _decode(audio_bytes, mime)
    speech = _speech_only(y)
    seconds = round(len(speech) / SR, 1)
    if seconds < 1:
        raise ValueError("We couldn't hear any speech. Check the right microphone is selected and try again.")
    if seconds < MIN_SPEECH_S:
        raise ValueError(f"We only heard {seconds:.0f} seconds of speech and need at least {MIN_SPEECH_S}. "
                         "Please read the whole script.")
    return {"seconds": seconds, "quality": quality(y, speech)}


# ---------- storage ----------

def new_id():
    return db.new_id("vc")


def _dir(tenant_id, clone_id=None):
    d = VOICES_DIR / tenant_id
    return d / clone_id if clone_id else d


def _private_dir(path):
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    for p in (VOICES_DIR, path.parent, path):
        os.chmod(p, 0o700)


def _write_private(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)


def enroll(tenant_id, wav_bytes, clone_id=None, mime="", region=None):
    """Store the reading and learn the voice. Slow-ish (a few seconds); run it off the request. -> clone_id"""
    clone_id = clone_id or new_id()
    d = _dir(tenant_id, clone_id)
    _private_dir(d)
    ext = stt._suffix(mime).lstrip(".") if mime else "bin"
    _write_private(d / f"sample.{ext}", wav_bytes)
    y = _speech_only(_decode(wav_bytes, mime))
    if len(y) < MIN_SPEECH_S * SR:
        raise ValueError("not enough speech")
    peak = np.percentile(np.abs(y), 99.9)
    y = (y * (0.7 / peak) if peak > 0 else y).clip(-1, 1)  # level it, so quiet mics still embed well
    buf = io.BytesIO()
    sf.write(buf, y, SR, format="WAV", subtype="PCM_16")
    _write_private(d / "reference.wav", buf.getvalue())
    se = _embed(y)
    if region is None:
        region = (db.tenants.find_one({"_id": tenant_id}, {"region": 1}) or {}).get("region") or "uk"
    base = nearest_base(se, region)
    meta = {"engine": ENGINE, "base": base, "se": se.tolist(), "base_se": _base_embedding(base).tolist(),
            "similarity_to_base": round(_cos(se, _base_embedding(base)), 3)}
    _write_private(d / "voice.json", json.dumps(meta).encode())
    return clone_id


def _voice(clone_id):
    with _lock:
        if clone_id in _voices:
            _voices.move_to_end(clone_id)
            return _voices[clone_id]
    doc = db.voice_clones.find_one({"_id": clone_id}, {"tenant_id": 1})
    if not doc:
        raise ValueError(f"Unknown voice clone {clone_id}")
    meta = json.loads((_dir(doc["tenant_id"], clone_id) / "voice.json").read_text())
    meta["se"] = np.asarray(meta["se"], dtype=np.float32)
    meta["base_se"] = np.asarray(meta["base_se"], dtype=np.float32)
    with _lock:
        _voices[clone_id] = meta
        while len(_voices) > 64:
            _voices.popitem(last=False)
    return meta


def synthesize(clone_id, text, speed=1.0):
    """-> WAV bytes, 24 kHz mono PCM16, in the cloned voice."""
    meta = _voice(clone_id)
    base = sf.read(io.BytesIO(tts.synthesize(text, tts.spec(meta["base"], speed))), dtype="float32")[0]
    y = _convert(_resample(base, OUT_SR, SR), meta["base_se"], meta["se"])
    y = _resample(y, SR, OUT_SR)
    marker = _watermarker()
    if marker is not None:
        n = len(y)
        y = np.asarray(marker.apply_watermark(y, sample_rate=OUT_SR), dtype=np.float32)[:n]
        y = np.pad(y, (0, n - len(y)))  # it can return a few ms short
    buf = io.BytesIO()
    sf.write(buf, np.clip(y, -1, 1), OUT_SR, format="WAV", subtype="PCM_16")
    return buf.getvalue()


def delete(tenant_id, clone_id):
    """Remove a clone's files and its pre-recorded audio (DATA_DIR/media/<tenant>/<clone id>/)."""
    with _lock:
        _voices.pop(clone_id, None)
    shutil.rmtree(_dir(tenant_id, clone_id), ignore_errors=True)
    shutil.rmtree(tts.MEDIA_DIR / tenant_id / clone_id, ignore_errors=True)


def delete_tenant(tenant_id):
    """Every clone file for a tenant (used when the owner deletes their voice)."""
    for d in [p for p in _dir(tenant_id).glob("*") if p.is_dir()] if _dir(tenant_id).exists() else []:
        delete(tenant_id, d.name)
    shutil.rmtree(_dir(tenant_id), ignore_errors=True)
