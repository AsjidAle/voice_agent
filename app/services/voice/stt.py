"""Speech to text on CPU: Parakeet TDT 0.6B v2 (English; v3 multilingual via STT_MODEL) (onnx-asr, int8), any browser audio format.

Browser audio (webm/opus, ogg, mp4, wav) is decoded to 16 kHz mono with ffmpeg through pipes, then
leading/trailing silence is trimmed so the model only sees speech.
"""
import io
import os
import shutil
import subprocess
import tempfile
import threading

import numpy as np
import onnxruntime as rt
import soundfile as sf

from app.utils import config

SR = 16000
FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
THREADS = int(os.environ.get("STT_THREADS", str(min(4, os.cpu_count() or 1))))
QUANT = os.environ.get("STT_QUANT", "int8") or None
MIN_SPEECH_S = 0.2

_model = None
_lock = threading.Lock()


def _get():
    global _model
    with _lock:
        if _model is None:
            import onnx_asr
            opts = rt.SessionOptions()
            opts.intra_op_num_threads = THREADS
            opts.inter_op_num_threads = 1
            m = onnx_asr.load_model(config.STT_MODEL, quantization=QUANT, sess_options=opts,
                                    providers=["CPUExecutionProvider"])
            m.recognize(np.zeros(SR, dtype=np.float32), sample_rate=SR)  # warm up
            _model = m
        return _model


def decode(audio_bytes, mime=""):
    """Any container/codec -> float32 mono 16 kHz."""
    pcm = _read_wav16k(audio_bytes)
    if pcm is not None:
        return pcm
    out = _ffmpeg(audio_bytes, "pipe:0")
    if out is None:
        # MP4/MOV from Safari can keep its index at the end, which a pipe can't seek to
        with tempfile.NamedTemporaryFile(suffix=_suffix(mime)) as f:
            f.write(audio_bytes)
            f.flush()
            out = _ffmpeg(None, f.name)
    if out is None:
        raise ValueError("Could not decode audio")
    return np.frombuffer(out, dtype="<i2").astype(np.float32) / 32768.0


def _read_wav16k(audio_bytes):
    """Fast path: a WAV that is already 16 kHz needs no ffmpeg."""
    if audio_bytes[:4] != b"RIFF":
        return None
    try:
        data, sr = sf.read(io.BytesIO(audio_bytes), dtype="float32", always_2d=True)
    except (RuntimeError, sf.LibsndfileError):
        return None
    return data.mean(axis=1) if sr == SR else None


def _ffmpeg(stdin_bytes, src):
    cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-i", src,
           "-f", "s16le", "-ac", "1", "-ar", str(SR), "pipe:1"]
    p = subprocess.run(cmd, input=stdin_bytes or b"", capture_output=True, timeout=30)
    return p.stdout if p.returncode == 0 and p.stdout else None


def _suffix(mime):
    for key, ext in (("mp4", ".mp4"), ("m4a", ".m4a"), ("quicktime", ".mov"), ("ogg", ".ogg"),
                     ("webm", ".webm"), ("wav", ".wav")):
        if key in (mime or ""):
            return ext
    return ".bin"


def trim_silence(pcm, frame_ms=20, pad_ms=250):
    """Cut leading/trailing frames whose energy is well below the loudest part. Empty if no speech."""
    n = SR * frame_ms // 1000
    frames = len(pcm) // n
    if frames == 0:
        return pcm[:0]
    rms = np.sqrt((pcm[: frames * n].reshape(frames, n) ** 2).mean(axis=1))
    # relative to the peak (capped so a single loud pop doesn't trim quiet speech or digits), with an absolute floor
    voiced = np.flatnonzero(rms > max(0.003, min(0.015, 0.05 * rms.max())))
    if len(voiced) == 0:
        return pcm[:0]
    pad = pad_ms // frame_ms
    start, end = max(0, voiced[0] - pad), min(frames, voiced[-1] + 1 + pad)
    return pcm[start * n: end * n]


def transcribe(audio_bytes, mime=""):
    """-> transcript text, "" when there was no speech."""
    pcm = trim_silence(decode(audio_bytes, mime))
    if len(pcm) < SR * MIN_SPEECH_S:
        return ""
    return _get().recognize(pcm, sample_rate=SR).strip()


def warm():
    _get()
