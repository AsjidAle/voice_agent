# The app: FastAPI, website chat, and the voice pipeline (Parakeet STT, Kokoro TTS; the LLM runs in its own container).
# Plain Docker, so the same image runs on AWS, any VPS, or a laptop (deploy/aws/docker-compose.yml).
#   models  mounted read-only at /app/models   (scripts/download_models.sh fills it once)
#   data    mounted at /data (DATA_DIR): uploads, cloned voices, backups
#   cache   mounted at /cache: the speech-to-text and embedding models downloaded on first use
FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DATA_DIR=/data HF_HOME=/cache/huggingface FASTEMBED_CACHE_PATH=/cache/fastembed

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg espeak-ng curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
# constraints.txt: the exact versions the checks passed with, so the image is what was tested
COPY requirements.txt constraints.txt ./
RUN pip install -r requirements.txt -c constraints.txt

COPY . .
RUN useradd --uid 1000 --create-home reyoz \
 && mkdir -p /data /cache /app/models \
 && chown -R reyoz /data /cache
USER reyoz

EXPOSE 3200
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
  CMD curl -fsS http://127.0.0.1:3200/health || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "3200", "--proxy-headers", "--forwarded-allow-ips=*"]
