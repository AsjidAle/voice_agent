"""Zero-shot high-fidelity voice cloning using F5-TTS (Flow-matching Diffusion).

Achieves studio-grade voice similarity by conditioning directly on reference audio
and reference text. Captures the speaker's true cadence, intonation, breathing,
and vocal timbre without the robotic vocoder artifacts of tone-color conversion.

Supports hardware acceleration:
- Apple Silicon GPU (MPS) for Mac development
- NVIDIA GPU (CUDA) for Linux production
- Multithreaded CPU fallback
"""
import io
import logging
import os
import threading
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
            _model = F5TTS(model_type="F5-TTS", device=target)
            _model_device = target
        return _model


def warm(device="auto"):
    """Pre-warm model weights onto target device."""
    if available():
        try:
            get_model(device)
        except Exception as e:
            log.warning(f"Failed to pre-warm F5-TTS: {e}")


def synthesize(ref_audio_path, ref_text, gen_text, speed=1.0, device="auto", nfe_steps=32):
    """Zero-shot studio clone using F5-TTS.
    
    Args:
        ref_audio_path: Path or str to reference WAV audio.
        ref_text: The transcript of what is read in the reference audio.
        gen_text: The target text to synthesize.
        speed: Speaking speed multiplier (default 1.0).
        device: 'auto', 'mps', 'cuda', or 'cpu'.
        nfe_steps: Number of ODE function evaluation steps (32 is studio standard, 16 is faster).
        
    Returns:
        bytes: 24 kHz mono 16-bit PCM WAV.
    """
    model = get_model(device)
    nfe = int(nfe_steps) if nfe_steps else 32
    wav, sr, _ = model.infer(
        ref_file=str(ref_audio_path),
        ref_text=ref_text or "",
        gen_text=gen_text,
        nfe_step=nfe,
        speed=float(speed or 1.0)
    )
    
    # Ensure 24 kHz mono float32
    wav = np.asarray(wav, dtype=np.float32)
    if sr != 24000:
        try:
            import soxr
            wav = soxr.resample(wav, sr, 24000)
        except Exception:
            from scipy import signal
            num_samples = int(len(wav) * 24000 / sr)
            wav = signal.resample(wav, num_samples).astype(np.float32)

    wav = np.clip(wav, -1.0, 1.0)
    buf = io.BytesIO()
    sf.write(buf, wav, 24000, format="WAV", subtype="PCM_16")
    return buf.getvalue()
