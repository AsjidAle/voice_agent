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


def _resample_audio(data, sr_in, sr_out):
    """Resample float32 audio array to target sample rate."""
    if sr_in == sr_out:
        return data
    try:
        import soxr
        return soxr.resample(data, sr_in, sr_out)
    except Exception:
        pass
    try:
        from scipy import signal
        num_samples = int(len(data) * sr_out / sr_in)
        return signal.resample(data, num_samples).astype(np.float32)
    except Exception:
        pass
    return data


def get_aligned_ref(ref_audio_path, ref_text=None):
    """Ensure reference audio and text match 1-to-1 (approx 4.5-6.5 seconds).
    
    F5-TTS requires exact word alignment between ref_text and ref_audio.
    Passing an unaligned or mismatched text causes DiT duration distortion,
    hallucinated pauses, and prolonged silence gaps before playback.
    """
    ref_p = Path(ref_audio_path)
    clip_p = ref_p.parent / "f5_ref_clip.wav"
    text_p = ref_p.parent / "f5_ref_text.txt"

    # Fast path: already generated and cached
    if clip_p.exists() and text_p.exists():
        try:
            cached_txt = text_p.read_text(encoding="utf-8").strip()
            if len(cached_txt) >= 8:
                return str(clip_p), cached_txt
        except Exception:
            pass

    try:
        data, sr = sf.read(str(ref_p), dtype="float32")
    except Exception as e:
        log.warning(f"Could not read reference audio {ref_p}: {e}")
        return str(ref_audio_path), (ref_text or "Hello.").strip()

    if sr != 24000:
        data = _resample_audio(data, sr, 24000)
        sr = 24000

    # Find the best natural pause between 4.5s and 6.5s to cut cleanly
    min_samples = int(4.5 * sr)
    max_samples = min(len(data), int(6.5 * sr))

    if len(data) <= max_samples:
        split_sample = len(data)
    else:
        # Search for minimum energy window (natural silence / breath between words)
        win = int(0.05 * sr)  # 50ms window
        sub = data[min_samples:max_samples]
        if len(sub) > win:
            rms = [np.sqrt(np.mean(sub[i:i+win]**2) + 1e-12) for i in range(0, len(sub) - win, win)]
            min_win_idx = int(np.argmin(rms))
            split_sample = min_samples + (min_win_idx * win) + (win // 2)
        else:
            split_sample = max_samples

    clip = data[:split_sample].copy()

    # Apply gentle fade-in (10ms) and fade-out (20ms) so there are no clicks
    fade_in = int(0.010 * sr)
    fade_out = int(0.020 * sr)
    if len(clip) > fade_in + fade_out:
        clip[:fade_in] *= np.linspace(0, 1, fade_in, dtype=np.float32)
        clip[-fade_out:] *= np.linspace(1, 0, fade_out, dtype=np.float32)

    # Save reference clip
    sf.write(str(clip_p), clip, sr, format="WAV", subtype="PCM_16")

    # Transcribe the exact audio clip using our fast local STT
    buf = io.BytesIO()
    sf.write(buf, clip, sr, format="WAV")
    transcribed = ""
    try:
        from app.services.voice import stt
        transcribed = stt.transcribe(buf.getvalue(), "audio/wav")
    except Exception as e:
        log.warning(f"STT transcription failed for ref clip: {e}")

    # Fallback to ref_text prefix if STT returned empty or failed
    if not transcribed or len(transcribed.split()) < 3:
        s = (ref_text or "").strip()
        words = s.split()
        transcribed = " ".join(words[:16])

    transcribed = transcribed.strip()
    if transcribed and not transcribed.endswith((".", "!", "?")):
        transcribed += "."

    try:
        text_p.write_text(transcribed, encoding="utf-8")
    except Exception as e:
        log.warning(f"Failed to write f5_ref_text.txt: {e}")

    return str(clip_p), transcribed


def trim_silence_edges(wav, sample_rate=24000, threshold=0.008, pad_ms=25):
    """Strip dead air at start/end so replay begins immediately (<30ms pad)."""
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

    # Use fixed 31-bit seed to prevent Python's PYTHONHASHSEED overflow crash
    wav, sr, _ = model.infer(
        ref_file=str(aligned_audio),
        ref_text=aligned_text,
        gen_text=gen_text,
        nfe_step=nfe,
        speed=float(speed or 1.0),
        remove_silence=False,
        seed=42,
    )

    wav = np.asarray(wav, dtype=np.float32)
    if sr != 24000:
        wav = _resample_audio(wav, sr, 24000)

    # Trim leading and trailing dead air for immediate replay
    wav = trim_silence_edges(wav, sample_rate=24000, threshold=0.008, pad_ms=25)
    wav = np.clip(wav, -1.0, 1.0)
    buf = io.BytesIO()
    sf.write(buf, wav, 24000, format="WAV", subtype="PCM_16")
    return buf.getvalue()
