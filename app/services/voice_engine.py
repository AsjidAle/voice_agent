"""Which voice-cloning engine runs and on what hardware (platform admin)."""
from app.models import db
from app.http.controllers.base import ApiError
from app.utils.common import audit, out


def view():
    from app.services.voice import clone, f5_clone
    cfg = clone.platform_settings()
    hw = f5_clone.hardware_info()
    return out({
        "engine": cfg["engine"],
        "device": cfg["device"],
        "openvoice_tau": cfg["openvoice_tau"],
        "f5_nfe_steps": cfg["f5_nfe_steps"],
        "enforce_gender": cfg["enforce_gender"],
        "hardware": hw,
        "engines": [
            {
                "id": "f5-tts",
                "name": "F5-TTS (Studio Zero-Shot Diffusion)",
                "description": "Studio-grade, pixel-perfect voice cloning. Matches cadence, rhythm, breathing, and pitch inflections.",
                "available": f5_clone.available(),
                "accelerated": hw["mps_available"] or hw["cuda_available"],
            },
            {
                "id": "openvoice",
                "name": "OpenVoice v2 + Kokoro (Timbre Converter)",
                "description": "Fast CPU timbre conversion. Kokoro base voice with pitch-matched tone-color transfer.",
                "available": (clone.MODEL_DIR / "ov_ref_enc.onnx").exists(),
                "accelerated": False,
            }
        ]
    })


def update(body, admin):
    from app.services.voice import clone
    updates = {}
    if body.engine is not None:
        if body.engine not in ("f5-tts", "openvoice", "auto"):
            raise ApiError("Unknown voice engine", 422)
        updates["engine"] = body.engine
    if body.device is not None:
        if body.device not in ("auto", "mps", "cuda", "cpu"):
            raise ApiError("Unknown compute device", 422)
        updates["device"] = body.device
    if body.openvoice_tau is not None:
        updates["openvoice_tau"] = body.openvoice_tau
    if body.f5_nfe_steps is not None:
        updates["f5_nfe_steps"] = body.f5_nfe_steps
    if body.enforce_gender is not None:
        updates["enforce_gender"] = body.enforce_gender

    if updates:
        updates["updated_at"] = db.now()
        updates["updated_by"] = admin["_id"]
        db.platform_settings.update_one({"_id": "voice_engine"}, {"$set": updates}, upsert=True)
        audit(admin, "voice_engine.update", "platform", updates)
        clone.warm()
    return view()
