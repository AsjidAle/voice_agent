"""Voice cloning engine: F5-TTS (zero-shot studio clone) and OpenVoice v2 (timbre converter).

Engines:
1. F5-TTS (Flow-matching Diffusion): Studio-grade, pixel-perfect voice cloning.
   Conditioned directly on reference audio and text. Replicates natural cadence,
   breathing, pitch inflections, and timbre. Runs on Apple Silicon GPU (MPS),
   NVIDIA GPU (CUDA), or multi-threaded CPU.
2. OpenVoice v2 + Kokoro (Timbre Converter): Lightweight CPU conversion.
   Kokoro provides base speech, OpenVoice applies tone-color conversion.
   Refined with gender/pitch matching, TAU=0.0 deterministic synthesis,
   L2-normalized embeddings, and studio sinc resampling (soxr).

Engine, hardware device (MPS/CUDA/CPU), and weights can be switched dynamically
from the Platform Admin console or via environment variables:
  CLONE_ENGINE=f5-tts | openvoice | auto
  CLONE_DEVICE=auto | mps | cuda | cpu
  CLONE_TAU=0.0
  F5_NFE_STEPS=32
"""
import io
import json
import logging
import os
import shutil
import subprocess
import threading
import traceback
from collections import OrderedDict

import numpy as np
import onnxruntime as rt
import soundfile as sf

from app.utils import config
from app.models import db
from app.services.voice import f5_clone, stt, tts

log = logging.getLogger(__name__)

ENGINE_OPENVOICE = "openvoice-v2+kokoro"
ENGINE_F5 = "f5-tts"

MODEL_DIR = config.MODELS_DIR / "openvoice"
VOICES_DIR = config.DATA_DIR / "voices"
SR = 22050                      # converter's internal rate
OUT_SR = 24000                  # Kokoro and F5-TTS output rate
N_FFT, HOP = 1024, 256
MIN_SPEECH_S = 20
SEGMENT_S = 10                   # embeddings are averaged over ~10 s pieces of the reading
THREADS = int(os.environ.get("CLONE_THREADS", str(tts.THREADS)))

# Kokoro base voices grouped by accent and gender
BASES = {
    "uk": {
        "female": ["bf_emma", "bf_isabella", "bf_alice", "bf_lily"],
        "male": ["bm_george", "bm_fable", "bm_lewis", "bm_daniel"],
    },
    "us": {
        "female": ["af_heart", "af_bella", "af_nicole", "af_sarah"],
        "male": ["am_michael", "am_fenrir", "am_puck", "am_adam"],
    }
}

BASE_TEXT = ("Hello, and thanks for calling. We look after roofs, gutters and chimneys right across the area. "
             "If you've spotted a leak or a few slipped tiles, we can usually get someone out within two days. "
             "Would you like a free quote? Just tell me your name, your phone number and where you are, "
             "and I'll pass the details straight to the team. Thank you, we really do appreciate it.")

_lock = threading.Lock()
_sessions = None
_marker = None
_voices = OrderedDict()          # clone id -> voice.json contents, small LRU
_base_se = {}


# ---------- platform settings & engine routing ----------

def platform_settings():
    """Retrieve active engine, compute device, and tuning weights."""
    try:
        doc = db.platform_settings.find_one({"_id": "voice_engine"}) or {}
    except Exception:
        doc = {}
    default_engine = ENGINE_F5 if f5_clone.available() else ENGINE_OPENVOICE
    engine = os.environ.get("CLONE_ENGINE") or doc.get("engine") or default_engine
    device = os.environ.get("CLONE_DEVICE") or doc.get("device") or "auto"
    tau = float(os.environ.get("CLONE_TAU", doc.get("openvoice_tau", 0.0)))
    nfe = int(os.environ.get("F5_NFE_STEPS", doc.get("f5_nfe_steps", 32)))
    enforce_gender = bool(doc.get("enforce_gender", True))
    watermark = os.environ.get("CLONE_WATERMARK", "0") == "1"
    return {
        "engine": engine,
        "device": device,
        "openvoice_tau": tau,
        "f5_nfe_steps": nfe,
        "enforce_gender": enforce_gender,
        "watermark": watermark,
    }


def available():
    """True if either F5-TTS or OpenVoice converter models are available."""
    if f5_clone.available():
        return True
    return (MODEL_DIR / "ov_ref_enc.onnx").exists() and (MODEL_DIR / "ov_convert.onnx").exists()


def active_engine():
    """Current engine used for new synthesis."""
    cfg = platform_settings()
    req = cfg["engine"].strip().lower()
    if req in (ENGINE_F5, "f5", "f5_tts") and f5_clone.available():
        return ENGINE_F5
    if (MODEL_DIR / "ov_ref_enc.onnx").exists() and (MODEL_DIR / "ov_convert.onnx").exists():
        return ENGINE_OPENVOICE
    if f5_clone.available():
        return ENGINE_F5
    return ENGINE_OPENVOICE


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
    """Perth (Resemble AI, MIT) if explicitly enabled."""
    global _marker
    cfg = platform_settings()
    if not cfg["watermark"]:
        return None
    with _lock:
        if _marker is None:
            try:
                import perth
                import torch
                torch.set_num_threads(min(2, THREADS))
                _marker = perth.PerthImplicitWatermarker(device="cpu")
            except Exception:
                traceback.print_exc()
                _marker = False
        return _marker or None


def clear_cache():
    """Clear in-memory voice metadata cache."""
    with _lock:
        _voices.clear()


def warm():
    """Pre-warm both engines."""
    clear_cache()
    cfg = platform_settings()
    if f5_clone.available():
        f5_clone.warm(cfg["device"])
    if (MODEL_DIR / "ov_ref_enc.onnx").exists():
        try:
            _get()
        except Exception:
            pass


# ---------- audio processing & pitch estimation ----------

def detect_gender_and_pitch(y, sr):
    """Estimate fundamental frequency (F0) from speech audio.
    Returns (pitch_hz, 'male' | 'female').
    Adult male pitch is typically 85-155 Hz; female is typically 165-260 Hz.
    """
    try:
        import librosa
        f0 = librosa.yin(y, fmin=65, fmax=320, sr=sr)
        valid = f0[(f0 >= 65) & (f0 <= 320) & ~np.isnan(f0)]
        if len(valid) > 10:
            median_f0 = float(np.median(valid))
            gender = "male" if median_f0 < 165.0 else "female"
            return round(median_f0, 1), gender
    except Exception:
        pass

    try:
        step = max(1, sr // 4000)
        sub = y[::step]
        sub_sr = sr // step
        r = np.correlate(sub, sub, mode="full")
        r = r[len(sub) - 1:]
        min_lag = int(sub_sr / 320)
        max_lag = int(sub_sr / 65)
        if max_lag < len(r):
            peak = min_lag + int(np.argmax(r[min_lag:max_lag]))
            f0 = sub_sr / peak
            if 65 <= f0 <= 320:
                gender = "male" if f0 < 165.0 else "female"
                return round(float(f0), 1), gender
    except Exception:
        pass
    return 140.0, "male"


def _resample(y, sr_in, sr_out):
    """High-fidelity in-memory sinc resampling using soxr, scipy, or ffmpeg fallback."""
    if sr_in == sr_out:
        return y
    try:
        import soxr
        return soxr.resample(y, sr_in, sr_out)
    except Exception:
        pass
    try:
        from scipy import signal
        num = int(len(y) * sr_out / sr_in)
        return signal.resample(y, num).astype(np.float32)
    except Exception:
        pass
    cmd = [stt.FFMPEG, "-hide_banner", "-loglevel", "error", "-f", "f32le", "-ar", str(sr_in), "-ac", "1",
           "-i", "pipe:0", "-f", "f32le", "-ar", str(sr_out), "pipe:1"]
    p = subprocess.run(cmd, input=y.astype(np.float32).tobytes(), capture_output=True, timeout=30, check=True)
    return np.frombuffer(p.stdout, dtype=np.float32)


# ---------- OpenVoice feature extraction ----------

def _spec(y):
    """Linear magnitude spectrogram matching OpenVoice's spectrogram_torch(center=False). -> [1, 513, T]"""
    pad = (N_FFT - HOP) // 2
    y = np.pad(y.astype(np.float32), (pad, pad), mode="reflect")
    frames = 1 + (len(y) - N_FFT) // HOP
    idx = np.arange(N_FFT)[None, :] + HOP * np.arange(frames)[:, None]
    win = np.hanning(N_FFT + 1)[:-1].astype(np.float32)
    mag = np.abs(np.fft.rfft(y[idx] * win, axis=1)) ** 2
    return np.sqrt(mag + 1e-6).T[None].astype(np.float32)


def _embed(y):
    """Speaker embedding of float32 audio at SR, averaged over SEGMENT_S pieces.
    Normalized to unit L2 norm so vector magnitude is preserved on the hypersphere. -> [256]
    """
    ref_enc, _ = _get()
    n = SEGMENT_S * SR
    parts = [y[i: i + n] for i in range(0, len(y), n) if len(y[i: i + n]) >= 3 * SR] or [y]
    ses = [ref_enc.run(None, {"spec": _spec(p)})[0].reshape(-1) for p in parts]
    # Unit normalize each piece
    norm_ses = []
    for s in ses:
        norm = np.linalg.norm(s)
        norm_ses.append(s / (norm + 1e-9) if norm > 0 else s)
    mean_se = np.mean(norm_ses, axis=0)
    mean_norm = np.linalg.norm(mean_se)
    return (mean_se / (mean_norm + 1e-9)).astype(np.float32)


def _convert(y, src_se, tgt_se, tau=None):
    """OpenVoice v2 timbre conversion with deterministic phase (tau=0.0 default)."""
    _, conv = _get()
    cfg = platform_settings()
    t = float(tau if tau is not None else cfg["openvoice_tau"])
    # Ensure inputs are unit normalized
    src_norm = src_se / (np.linalg.norm(src_se) + 1e-9)
    tgt_norm = tgt_se / (np.linalg.norm(tgt_se) + 1e-9)
    out = conv.run(None, {
        "spec": _spec(y),
        "g_src": src_norm.reshape(1, -1, 1),
        "g_tgt": tgt_norm.reshape(1, -1, 1),
        "tau": np.array(t, dtype=np.float32)
    })[0]
    return out.reshape(-1)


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
    # Ensure L2 unit norm
    se = (se / (np.linalg.norm(se) + 1e-9)).astype(np.float32)
    _base_se[voice] = se
    return se


def _cos(a, b):
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))


def nearest_base(se, region, gender=None):
    """The Kokoro voice (in the tenant's accent and matching gender) closest to the owner's."""
    reg = region if region in BASES else "uk"
    cfg = platform_settings()
    if cfg["enforce_gender"] and gender in BASES[reg]:
        pool = BASES[reg][gender]
    else:
        pool = BASES[reg]["male"] + BASES[reg]["female"]
    return max(pool, key=lambda v: _cos(_base_embedding(v), se))


# ---------- reference audio & quality checks ----------

def _decode(audio_bytes, mime=""):
    """Any browser format -> float32 mono at SR."""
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
    """Trim silence and shorten pauses over 0.4 s."""
    rms, n = _frames(y)
    if len(rms) == 0:
        return y[:0]
    voiced = rms > max(0.004, 0.08 * rms.max())
    keep = voiced.copy()
    for i in np.flatnonzero(voiced):
        keep[max(0, i - 10): i + 11] = True
    return np.concatenate([y[i * n: (i + 1) * n] for i in np.flatnonzero(keep)]) if keep.any() else y[:0]


def _db(x):
    return 20 * np.log10(max(float(x), 1e-9))


def quality(y, speech):
    """-> {'score': 0..1, 'notes': [...], 'gender': str, 'pitch_hz': float}."""
    notes, score = [], 1.0
    rms, _ = _frames(y)
    voiced = rms[rms > max(0.004, 0.08 * rms.max())] if len(rms) else rms
    level = _db(np.median(voiced)) if len(voiced) else -90
    noise = _db(np.percentile(rms, 10)) if len(rms) else -90
    clipped = float(np.mean(np.abs(y) > 0.98)) if len(y) else 0
    seconds = len(speech) / SR
    if clipped > 0.001:
        score -= min(0.4, clipped * 100)
        notes.append("Some parts are too loud and distorted. Move back from the mic a little.")
    if level < -35:
        score -= 0.3
        notes.append("Very quiet. Move closer to the mic or turn the input volume up.")
    elif level < -28:
        score -= 0.1
        notes.append("A little quiet. Move closer to the mic.")
    snr = level - noise
    if snr < 15:
        score -= 0.35
        notes.append("There's background noise. Try a quieter room.")
    elif snr < 25:
        score -= 0.15
        notes.append("A little background noise.")
    if seconds < 35:
        score -= 0.1
        notes.append("A longer reading (about a minute) gives a closer copy.")
    if not notes:
        notes.append("Clear recording. Nice work.")

    pitch_hz, gender = detect_gender_and_pitch(speech, SR)
    return {
        "score": round(max(0.0, min(1.0, score)), 2),
        "notes": notes,
        "level_db": round(float(level), 1),
        "noise_db": round(float(noise), 1),
        "clipped": round(clipped, 4),
        "gender": gender,
        "pitch_hz": pitch_hz,
    }


def analyse(audio_bytes, mime=""):
    """Decode and validate a reading before enrolment."""
    y = _decode(audio_bytes, mime)
    speech = _speech_only(y)
    seconds = round(len(speech) / SR, 1)
    if seconds < 1:
        raise ValueError("We couldn't hear any speech. Check the microphone and try again.")
    if seconds < MIN_SPEECH_S:
        raise ValueError(f"We only heard {seconds:.0f} seconds of speech and need at least {MIN_SPEECH_S}. "
                         "Please read the whole script.")
    q = quality(y, speech)
    return {"seconds": seconds, "quality": q, "gender": q["gender"], "pitch_hz": q["pitch_hz"]}


# ---------- storage & enrolment ----------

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


def enroll(tenant_id, wav_bytes, clone_id=None, mime="", region=None, reference_text=None):
    """Enrol a voice recording with support for both F5-TTS and OpenVoice engines. -> clone_id"""
    clone_id = clone_id or new_id()
    d = _dir(tenant_id, clone_id)
    _private_dir(d)
    ext = stt._suffix(mime).lstrip(".") if mime else "bin"
    _write_private(d / f"sample.{ext}", wav_bytes)

    y = _speech_only(_decode(wav_bytes, mime))
    if len(y) < MIN_SPEECH_S * SR:
        raise ValueError("not enough speech")

    peak = np.percentile(np.abs(y), 99.9)
    y = (y * (0.7 / peak) if peak > 0 else y).clip(-1, 1)

    # 1. Save reference WAV at 24 kHz (optimal for F5-TTS and Kokoro)
    y_24k = _resample(y, SR, OUT_SR)
    buf_24k = io.BytesIO()
    sf.write(buf_24k, y_24k, OUT_SR, format="WAV", subtype="PCM_16")
    _write_private(d / "reference.wav", buf_24k.getvalue())

    # 2. Extract pitch and gender
    pitch_hz, gender = detect_gender_and_pitch(y, SR)

    if region is None:
        region = (db.tenants.find_one({"_id": tenant_id}, {"region": 1}) or {}).get("region") or "uk"

    # 3. OpenVoice embedding (with matching gender base voice)
    se = _embed(y)
    base = nearest_base(se, region, gender=gender)
    base_se = _base_embedding(base)

    meta = {
        "engine": active_engine(),
        "gender": gender,
        "pitch_hz": pitch_hz,
        "base": base,
        "se": se.tolist(),
        "base_se": base_se.tolist(),
        "similarity_to_base": round(_cos(se, base_se), 3),
        "reference_text": reference_text or BASE_TEXT,
        "reference_wav": str(d / "reference.wav"),
    }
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
    d = _dir(doc["tenant_id"], clone_id)
    meta = json.loads((d / "voice.json").read_text())
    meta["tenant_id"] = doc["tenant_id"]
    meta["clone_id"] = clone_id
    meta["reference_wav"] = str(d / "reference.wav")
    if "se" in meta:
        meta["se"] = np.asarray(meta["se"], dtype=np.float32)
    if "base_se" in meta:
        meta["base_se"] = np.asarray(meta["base_se"], dtype=np.float32)
    with _lock:
        _voices[clone_id] = meta
        while len(_voices) > 64:
            _voices.popitem(last=False)
    return meta


# ---------- synthesis ----------

def synthesize(clone_id, text, speed=1.0):
    """Synthesize text in the cloned voice using the configured engine.
    -> WAV bytes, 24 kHz mono PCM16.
    """
    meta = _voice(clone_id)
    cfg = platform_settings()
    engine = active_engine()

    # Route 1: F5-TTS (Studio Zero-shot Flow-matching)
    if engine == ENGINE_F5 and f5_clone.available():
        ref_path = meta.get("reference_wav")
        ref_text = meta.get("reference_text") or BASE_TEXT
        try:
            return f5_clone.synthesize(
                ref_audio_path=ref_path,
                ref_text=ref_text,
                gen_text=text,
                speed=speed,
                device=cfg["device"],
                nfe_steps=cfg["f5_nfe_steps"],
            )
        except Exception as e:
            log.warning(f"F5-TTS synthesis failed, falling back to OpenVoice: {e}")

    # Route 2: OpenVoice v2 + Kokoro (Refined Timbre Converter)
    base_voice = meta.get("base")
    gender = meta.get("gender")
    if not base_voice or (gender == "male" and base_voice.startswith(("af_", "bf_"))):
        base_voice = "bm_george"
    elif not base_voice or (gender == "female" and base_voice.startswith(("am_", "bm_"))):
        base_voice = "bf_emma"

    base_audio = sf.read(io.BytesIO(tts.synthesize(text, tts.spec(base_voice, speed))), dtype="float32")[0]
    base_se = _base_embedding(base_voice)
    y_conv = _convert(_resample(base_audio, OUT_SR, SR), base_se, meta["se"], tau=cfg["openvoice_tau"])
    y = _resample(y_conv, SR, OUT_SR)

    # Trim dead air so speech begins immediately (<30ms pad)
    y = f5_clone.trim_silence_edges(y, sample_rate=OUT_SR, threshold=0.008, pad_ms=25)

    marker = _watermarker()
    if marker is not None:
        n = len(y)
        y = np.asarray(marker.apply_watermark(y, sample_rate=OUT_SR), dtype=np.float32)[:n]
        y = np.pad(y, (0, n - len(y)))

    buf = io.BytesIO()
    sf.write(buf, np.clip(y, -1.0, 1.0), OUT_SR, format="WAV", subtype="PCM_16")
    return buf.getvalue()


def delete(tenant_id, clone_id):
    """Remove a clone's files and pre-recorded audio."""
    with _lock:
        _voices.pop(clone_id, None)
    shutil.rmtree(_dir(tenant_id, clone_id), ignore_errors=True)
    shutil.rmtree(tts.MEDIA_DIR / tenant_id / clone_id, ignore_errors=True)


def delete_tenant(tenant_id):
    """Every clone file for a tenant."""
    for d in [p for p in _dir(tenant_id).glob("*") if p.is_dir()] if _dir(tenant_id).exists() else []:
        delete(tenant_id, d.name)
    shutil.rmtree(_dir(tenant_id), ignore_errors=True)
