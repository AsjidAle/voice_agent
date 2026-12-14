#!/usr/bin/env bash
# Download every model the voice agent needs (~2 GB; ~4.5 GB with --with-4b) into models/ and the
# Hugging Face cache. Safe to re-run: files that are already there are skipped.
#   scripts/download_models.sh            Qwen3-1.7B (default LLM)
#   scripts/download_models.sh --with-4b  also Qwen3-4B-Instruct-2507 (better answers, ~2x slower on CPU)
#   scripts/download_models.sh --with-clone  also build the voice-cloning models (OpenVoice v2, MIT;
#                                            ~130 MB, needs git; uses torch only for this one-off export)
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
HF=.venv/bin/hf
[ -x "$PY" ] || { echo "Run the setup first: uv venv --python 3.11 .venv && uv pip install --python .venv/bin/python -r pyproject.toml"; exit 1; }
mkdir -p models/llm

fetch() {  # fetch <url> <dest>
  if [ -s "$2" ]; then echo "ok    $2"; return; fi
  echo "get   $2"
  curl -fL --retry 3 -o "$2.part" "$1" && mv "$2.part" "$2"
}

# Text to speech: Kokoro-82M (ONNX), Apache-2.0
fetch https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx models/kokoro-v1.0.onnx
fetch https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin models/voices-v1.0.bin

# LLM for the strict answer path: Qwen3 GGUF for llama.cpp, Apache-2.0
"$HF" download unsloth/Qwen3-1.7B-GGUF Qwen3-1.7B-Q4_K_M.gguf --local-dir models/llm
if [[ " $* " == *" --with-4b "* ]]; then
  "$HF" download unsloth/Qwen3-4B-Instruct-2507-GGUF Qwen3-4B-Instruct-2507-Q4_K_M.gguf --local-dir models/llm
fi

# Voice cloning (optional): export OpenVoice v2's converter to ONNX. The app then runs it with
# onnxruntime only; torch is used just for this export, in a throwaway environment.
if [[ " $* " == *" --with-clone "* ]]; then
  if [ -s models/openvoice/ov_convert.onnx ] && [ -s models/openvoice/ov_ref_enc.onnx ]; then
    echo "ok    models/openvoice (voice cloning)"
  else
    tmp=$(mktemp -d)
    git clone --depth 1 https://github.com/myshell-ai/OpenVoice "$tmp/OpenVoice"
    "$HF" download myshell-ai/OpenVoiceV2 converter/config.json converter/checkpoint.pth --local-dir "$tmp/ov"
    mkdir -p models/openvoice
    uv run --no-project --python 3.11 --with torch,librosa,onnx,numpy \
      python scripts/export_openvoice.py "$tmp/OpenVoice" "$tmp/ov/converter" models/openvoice
    cp "$tmp/OpenVoice/LICENSE" models/openvoice/LICENSE-OpenVoice
    rm -rf "$tmp"
  fi
fi

# F5-TTS zero-shot studio voice cloning model pre-cache
if [[ " $* " == *" --with-f5 "* ]]; then
  echo "Pre-caching F5-TTS zero-shot voice cloning weights..."
  "$PY" -c "from app.services.voice import f5_clone; f5_clone.warm()"
  echo "ok    F5-TTS model cached"
fi


# Speech to text (Parakeet TDT 0.6B v2, int8), voice activity (Silero) and embeddings (bge-small):
# loading them once caches them in ~/.cache
VOICE_WARM=0 "$PY" - <<'EOF'
import onnx_asr
from fastembed import TextEmbedding
from app.utils import config
from app.services.voice import stt
onnx_asr.load_model(config.STT_MODEL, quantization=stt.QUANT)
onnx_asr.load_vad("silero")
TextEmbedding(config.EMBED_MODEL)
print("ok    speech-to-text, voice activity and embedding models cached")
EOF
echo "All models ready."
