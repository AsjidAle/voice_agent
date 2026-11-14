# Setting up the voice agent on a new machine

This guide gets the voice agent running from a fresh clone. It covers the chat widget, voice replies, live calls, the owner dashboard and the local LLM. Everything runs on the CPU, with no GPU and no paid APIs.

It takes about 20 minutes, most of it model downloads (~2 GB).

## 1. Requirements

| | Minimum | Recommended |
|---|---|---|
| CPU | 8 cores (Apple M1+, or Intel/AMD from 2020 on) | 8+ performance cores; AVX-512 on x86 servers |
| RAM | 16 GB (8 GB works without the LLM) | 16–32 GB |
| Disk | 15 GB free | 30 GB |
| OS | macOS 13+, Ubuntu 22.04+, or Windows 11 with WSL2 (Ubuntu) | macOS or Linux |

Software:
- **Python 3.11**, installed for you by `uv` in step 2
- **uv**, the Python package manager
- **ffmpeg** and **espeak-ng**, used for audio decoding and speech
- **MongoDB 7** (Docker is easiest)
- **llama.cpp** (`llama-server`). This is optional: without it, the agent answers only from approved answers and facts (strict mode).

### macOS

```bash
brew install uv ffmpeg espeak-ng llama.cpp
brew install --cask docker        # or use an existing MongoDB
```

### Ubuntu / Debian (and Windows WSL2)

```bash
sudo apt update && sudo apt install -y ffmpeg espeak-ng curl git build-essential cmake
curl -LsSf https://astral.sh/uv/install.sh | sh          # then open a new terminal
# Docker: https://docs.docker.com/engine/install/ubuntu/
# llama.cpp (llama-server):
git clone https://github.com/ggml-org/llama.cpp ~/llama.cpp && cd ~/llama.cpp \
  && cmake -B build -DLLAMA_CURL=OFF && cmake --build build --config Release -j && cd -
# llama-server is then ~/llama.cpp/build/bin/llama-server
```

## 2. Get the code and install

```bash
git clone https://github.com/AsjidAle/voice_agent.git
cd voice_agent
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -r pyproject.toml
cp .env.example .env
```

## 3. Download the models

```bash
scripts/download_models.sh            # Kokoro TTS, Qwen3-1.7B LLM, Parakeet STT, Silero VAD, embeddings
# scripts/download_models.sh --with-4b   # also the larger Qwen3-4B (better answers, ~2x slower)
# scripts/download_models.sh --with-clone   # also voice cloning (OpenVoice v2, MIT; ~130 MB, needs git)
```

**Voice cloning is optional.** Without `--with-clone`, the dashboard's "Use your own voice" section shows "Coming soon" and everything else works. To also put an inaudible watermark on cloned audio, run `uv pip install --python .venv/bin/python -e ".[watermark]"`, which installs CPU torch, about 1 GB.

What it downloads:

| Model | For | Size | Licence |
|---|---|---|---|
| Kokoro-82M (ONNX) | Speech | 340 MB | Apache-2.0 |
| Qwen3-1.7B Q4_K_M (GGUF) | AI answers | 1.1 GB | Apache-2.0 |
| Parakeet TDT 0.6B v3 (int8 ONNX) | Speech to text | ~700 MB | CC-BY-4.0 |
| Silero VAD | Hearing when callers speak | 2 MB | MIT |
| bge-small-en-v1.5 | Search | 130 MB | MIT |

## 4. Start MongoDB

```bash
docker run -d --name voice-agent-mongo -p 27017:27017 -v voice-agent-mongo:/data/db mongo:7
# later: docker start voice-agent-mongo
```

## 5. Start the LLM server (optional, recommended)

```bash
llama-server -m models/llm/Qwen3-1.7B-Q4_K_M.gguf --port 8081 -c 4096 -t 8 -ngl 0 --reasoning-budget 0 --alias qwen3-4b
```

- `-t`: set it to the number of **performance** cores.
- `-ngl 0`: keeps it on the CPU, like the production servers.
- On Linux, use `~/llama.cpp/build/bin/llama-server`.

## 6. Start the app

```bash
.venv/bin/uvicorn app.main:app --port 3200 --env-file .env
```

Open **http://localhost:3200/admin/**:
1. Paste a roofing or guttering website, choose UK or US, and **save the dashboard key it shows** (`sk_…`). It's shown only once.
2. Wait for the crawl. Then check **Business profile**, approve the **Answer Bank** and press **Publish**.
3. Try it at **http://localhost:3200/demo/?key=pk_…&open=1** (add `&dark=1` to see a dark website), or paste the snippet from **Install** into a page.

The first start takes ~10 seconds while the speech models load. The first answer after a restart is a little slower than the rest.

## 7. Check it works

```bash
curl -s localhost:3200/health          # {"ok":true,"llm":true}  (llm false = LLM server not running: strict mode)
curl -s localhost:8081/health          # {"status":"ok"}
```

## Running on a server (production)

1. Use a CPU server in your customers' region, e.g. 16 vCPU / 32 GB dedicated. See the requirements in the README.
2. Put **Caddy** in front for HTTPS. Browsers only allow the microphone on HTTPS pages.
   ```
   agent.yourdomain.com {
       reverse_proxy 127.0.0.1:3200
   }
   ```
3. In `.env`, set:
   - `PUBLIC_URL=https://agent.yourdomain.com`
   - `ADMIN_BOOTSTRAP_TOKEN`, `SESSION_SECRET` (long random strings)
   - `TRUST_PROXY=1`
   - a MongoDB with authentication enabled
4. Run uvicorn and llama-server as systemd services (or under Docker), and keep MongoDB and llama-server bound to localhost.
5. Set `SMTP_URL` to send real emails. Without it, notifications are only logged, in the dashboard's outbox.

## Troubleshooting

| Problem | Fix |
|---|---|
| `No module named ...` | Re-run `uv pip install --python .venv/bin/python -r pyproject.toml` |
| Voice / Call button missing | `models/kokoro-v1.0.onnx` is missing. Run `scripts/download_models.sh` |
| `espeak` / phonemizer errors | Install `espeak-ng` (step 1) |
| Can't decode audio | Install `ffmpeg` |
| Crawl says the address couldn't be found | Check the site opens in a browser. The crawler also refuses private or internal addresses on purpose |
| Widget shows nothing on your site | Add the site under **Security → Websites allowed**, and check the browser console |
| `llm: false` in /health | Start llama-server (step 5). The agent still works in strict mode |
| Mic doesn't work on a phone or another computer | The page must be HTTPS (or `localhost`) |
