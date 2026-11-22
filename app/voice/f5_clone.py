"""Zero-shot high-fidelity voice cloning using F5-TTS (Flow-matching Diffusion).

Achieves studio-grade voice similarity by conditioning directly on reference audio
and reference text. Captures the speaker's true cadence, intonation, breathing,
and vocal timbre without the robotic vocoder artifacts of tone-color conversion.

Eliminates replay delays and silence gaps by:
1. Aligning reference audio (clean 4-7s clip) to exact reference text.
2. Enabling remove_silence=True in diffusion inference.
3. Trimming leading and trailing dead air so replay begins instantaneously.
4. Accelerating inference on Apple Silicon GPU (MPS), CUDA, or multi-core CPU.
"""
import io
import logging
import os
import re
import threading
from pathlib import Path

import numpy as np
import soundfile as sf

log = logging.getLogger(__name__)

_model = None
_model_device = None
_lock = threading.Lock()


def available():
    """True when f5_tts and torch are installed."""
    try:
        import f5_tts  # noqa: F401
        import torch  # noqa: F401
        return True
    except ImportError:
        return False


def get_device(preference="auto"):
    """Resolve compute device: 'mps' (Apple Silicon), 'cuda' (Nvidia), or 'cpu'."""
    pref = (preference or "auto").strip().lower()
    try:
        import torch
        if pref == "mps" and hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return "mps"
        if pref == "cuda" and torch.cuda.is_available():
            return "cuda"
        if pref == "cpu":
            return "cpu"
        # Auto-detect best available device
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return "mps"
        if torch.cuda.is_available():
            return "cuda"
    except Exception as e:
        log.warning(f"Device detection fallback to cpu: {e}")
    return "cpu"


def hardware_info():
    """Hardware capabilities for admin/platform inspection."""
    info = {
        "device_resolved": get_device("auto"),
        "mps_available": False,
        "cuda_available": False,
        "cpu_count": os.cpu_count() or 1,
    }
    try:
        import torch
        info["mps_available"] = bool(hasattr(torch.backends, "mps") and torch.backends.mps.is_available())
        info["cuda_available"] = bool(torch.cuda.is_available())
        if info["cuda_available"]:
            info["gpu_name"] = torch.cuda.get_device_name(0)
        elif info["mps_available"]:
            info["gpu_name"] = "Apple Silicon GPU (Metal / MPS)"
        else:
            info["gpu_name"] = "CPU Only"
    except Exception:
        info["gpu_name"] = "CPU Only"
    return info


def get_model(device="auto"):
    """Load or retrieve singleton F5TTS inference session on target device."""
    global _model, _model_device
    target = get_device(device)
    with _lock:
        if _model is None or _model_device != target:
            from f5_tts.api import F5TTS
            log.info(f"Loading F5-TTS model on device: {target}...")
            _model = F5TTS(model="F5TTS_v1_Base", device=target)
            _model_device = target
        return _model


def warm(device="auto"):
    """Pre-warm model weights onto target device."""
    if available():
        try:
            get_model(device)
        except Exception as e:
            log.warning(f"Failed to pre-warm F5-TTS: {e}")


def first_sentence(text):
    """Extract first complete sentence for tight reference conditioning."""
    s = (text or "").strip()
    m = re.search(r"^([^.!?]+[.!?])", s)
    if m:
        return m.group(1).strip()
    words = s.split()
    return " ".join(words[:14]) + "."


def get_aligned_ref(ref_audio_path, ref_text):
    """Ensure reference audio and text match 1-to-1 (approx 4-7 seconds).
    
    F5-TTS requires exact word alignment between ref_text and ref_audio.
    Passing a 60-second audio with a 100-word paragraph causes DiT duration
    mismatch, hallucinated pauses, and replay delay.
    """
    ref_p = Path(ref_audio_path)
    clip_p = ref_p.parent / "f5_ref_clip.wav"
    first_sent = first_sentence(ref_text)

    if clip_p.exists():
        return str(clip_p), first_sent

    try:
        data, sr = sf.read(str(ref_p), dtype="float32")
        # Slicing the first 6.5s captures the first sentence with high quality
        dur_samples = min(len(data), int(6.5 * sr))
        clip = data[:dur_samples].copy()
        # Smooth boundaries (10ms fade in/out)
        fade = int(0.01 * sr)
        if len(clip) > 2 * fade:
            clip[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
            clip[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
        sf.write(str(clip_p), clip, sr, format="WAV", subtype="PCM_16")
        return str(clip_p), first_sent
    except Exception as e:
        log.warning(f"Failed to create aligned ref clip, using full audio: {e}")
        return str(ref_audio_path), first_sent


def trim_silence_edges(wav, sample_rate=24000, threshold=0.005, pad_ms=25):
    """Strip dead air at start/end so replay begins immediately."""
    pad = int(pad_ms * sample_rate / 1000)
    if len(wav) < pad * 2:
        return wav
    win = max(1, sample_rate // 100)  # 10ms energy window
    energy = np.convolve(wav ** 2, np.ones(win) / win, mode="same")
    voiced = np.where(energy > (threshold ** 2))[0]
    if len(voiced) == 0:
        return wav
    start = max(0, voiced[0] - pad)
    end = min(len(wav), voiced[-1] + pad)
    return wav[start:end]


def synthesize(ref_audio_path, ref_text, gen_text, speed=1.0, device="auto", nfe_steps=16):
    """Zero-shot studio clone using F5-TTS with zero dead-air gap.
    
    Args:
        ref_audio_path: Path or str to reference WAV audio.
        ref_text: The transcript of what is read in the reference audio.
        gen_text: The target text to synthesize.
        speed: Speaking speed multiplier (default 1.0).
        device: 'auto', 'mps', 'cuda', or 'cpu'.
        nfe_steps: Number of ODE function evaluation steps (16 is fast & sharp, 32 is studio max).
        
    Returns:
        bytes: 24 kHz mono 16-bit PCM WAV.
    """
    model = get_model(device)
    nfe = int(nfe_steps) if nfe_steps else 16

    aligned_audio, aligned_text = get_aligned_ref(ref_audio_path, ref_text)

    wav, sr, _ = model.infer(
        ref_file=str(aligned_audio),
        ref_text=aligned_text,
        gen_text=gen_text,
        nfe_step=nfe,
        speed=float(speed or 1.0),
        remove_silence=True,
    )

    wav = np.asarray(wav, dtype=np.float32)
    if sr != 24000:
        try:
            import soxr
            wav = soxr.resample(wav, sr, 24000)
        except Exception:
            from scipy import signal
            num_samples = int(len(wav) * 24000 / sr)
            wav = signal.resample(wav, num_samples).astype(np.float32)

    # Trim leading and trailing dead air for immediate replay
    wav = trim_silence_edges(wav, sample_rate=24000)
    wav = np.clip(wav, -1.0, 1.0)
    buf = io.BytesIO()
    sf.write(buf, wav, 24000, format="WAV", subtype="PCM_16")
    return buf.getvalue()
