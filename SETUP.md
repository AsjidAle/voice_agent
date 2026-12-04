# Setting up Reyoz (voice agent) on a new machine

This guide takes a fresh machine to a working copy of the app. That includes the website chat widget, voice replies, live calls, the owner dashboard, the platform admin and all the AI models, which run locally. Everything runs on the CPU, with no GPU and no paid AI APIs.

It takes 20 to 40 minutes, most of it model downloads (about 2 GB, or 5 GB with the optional models).

> **If you are an AI assistant setting this up:** work through the checklist below in order, from step 1. Run each command, then run its **Check** before moving on. If a check fails, use the Troubleshooting table at the end, then retry the step. The rules:
> - Ask the person for passwords. Never invent them or commit them.
> - Never commit `.env`, `models/` or `data/`. They are already in `.gitignore`.
> - Use the person's operating system section in step 1 and skip the others.
> - Keep MongoDB, the LLM server and the app running in the background (for example `nohup … &` or separate terminals) and tell the person how to stop them.
> - When you finish, report the results of step 9 and the URLs from step 8.

---

## Checklist

| # | Step | Needed? |
|---|---|---|
| 1 | Install system tools | yes |
| 2 | Get the code | yes |
| 3 | Install the Python packages | yes |
| 4 | Download the AI models | yes (voice cloning and the larger LLM are optional) |
| 5 | Start MongoDB | yes |
| 6 | Start the local LLM server | recommended (without it: strict mode, answers only from approved facts) |
| 7 | Configure `.env` | yes |
| 8 | Start the app and sign in | yes |
| 9 | Check everything works | yes |

---

## 1. Install system tools

| | Minimum | Recommended |
|---|---|---|
| CPU | 8 cores (Apple M1 or later, or Intel/AMD from 2020 on) | 8+ performance cores |
| RAM | 16 GB (8 GB works without the LLM) | 16 to 32 GB |
| Disk | 15 GB free | 30 GB |
| OS | macOS 13+, Ubuntu 22.04+, or Windows 11 with WSL2 (Ubuntu) | macOS or Linux |

You need **git**, **uv** (which installs Python 3.11 for you), **ffmpeg**, **espeak-ng**, **Docker** (for MongoDB 7) and **llama.cpp** (`llama-server`).

### macOS

```bash
xcode-select --install 2>/dev/null || true          # git and compilers
brew install uv ffmpeg espeak-ng llama.cpp git
brew install --cask docker                          # then open Docker.app once so the engine starts
```

### Ubuntu / Debian (and Windows 11 inside WSL2 Ubuntu)

```bash
sudo apt update && sudo apt install -y git curl ffmpeg espeak-ng build-essential cmake
curl -LsSf https://astral.sh/uv/install.sh | sh     # then open a new terminal (or: source ~/.local/bin/env)
# Docker Engine: https://docs.docker.com/engine/install/ubuntu/  (then: sudo usermod -aG docker $USER, and log in again)
# llama.cpp (builds llama-server):
git clone https://github.com/ggml-org/llama.cpp ~/llama.cpp
cmake -S ~/llama.cpp -B ~/llama.cpp/build -DLLAMA_CURL=OFF
cmake --build ~/llama.cpp/build --config Release -j
sudo ln -sf ~/llama.cpp/build/bin/llama-server /usr/local/bin/llama-server
```

**Check:**

```bash
git --version && uv --version && ffmpeg -version | head -1 && espeak-ng --version && docker --version && llama-server --version
```

Each line should print a version.

## 2. Get the code

Ask the person for the repository address. If the repository is private, they need access to it: sign in with `gh auth login`, or use a token with **Contents: read** on that repo. Never write the token into a file in the project.

```bash
git clone <repository-url> voice-agent
cd voice-agent
```

**Check:** `ls` shows `app/`, `static/`, `scripts/`, `pyproject.toml` and this `SETUP.md`.

All later commands run from this `voice-agent` folder.

## 3. Install the Python packages

```bash
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -r pyproject.toml -c constraints.txt    # constraints.txt: the tested versions, as on the server
```

**Optional:** to add an inaudible watermark to cloned-voice audio, also run the next command. It installs CPU-only torch, about 1 GB.

```bash
uv pip install --python .venv/bin/python -e ".[watermark]"
```

**Check:** `.venv/bin/python -c "import fastapi, pymongo, onnxruntime, kokoro_onnx, onnx_asr, fastembed; print('ok')"` prints `ok`.

## 4. Download the AI models

```bash
scripts/download_models.sh                 # required models (~2 GB)
scripts/download_models.sh --with-clone    # optional: owner's own voice (voice cloning), ~130 MB, needs git
scripts/download_models.sh --with-4b       # optional: larger LLM, better answers, about 2x slower
```

The script is safe to re-run: files already present are skipped. What it fetches:

| Model | Used for | Size | Where | Licence |
|---|---|---|---|---|
| Kokoro-82M (ONNX) + voices | Text to speech | 340 MB | `models/kokoro-v1.0.onnx`, `models/voices-v1.0.bin` | Apache-2.0 |
| Qwen3-1.7B Q4_K_M (GGUF) | AI answers (default LLM) | 1.1 GB | `models/llm/` | Apache-2.0 |
| Qwen3-4B-Instruct-2507 Q4_K_M | Optional bigger LLM | 2.5 GB | `models/llm/` | Apache-2.0 |
| Parakeet TDT 0.6B v2 (int8 ONNX, English) | Speech to text | ~700 MB | `~/.cache` | CC-BY-4.0 |
| Silero VAD | Detects when callers speak | 2 MB | `~/.cache` | MIT |
| bge-small-en-v1.5 | Search / matching questions | 130 MB | `~/.cache` | MIT |
| OpenVoice v2 converter (ONNX) | Optional voice cloning | 130 MB | `models/openvoice/` | MIT |

**Check:** the script ends with `All models ready.`, and `ls models models/llm` shows `kokoro-v1.0.onnx`, `voices-v1.0.bin` and `Qwen3-1.7B-Q4_K_M.gguf`.

## 5. Start MongoDB

```bash
docker run -d --name voice-agent-mongo -p 127.0.0.1:27017:27017 -v voice-agent-mongo:/data/db mongo:7
# after a reboot: docker start voice-agent-mongo
```

**Check:** `docker exec voice-agent-mongo mongosh --quiet --eval "db.runCommand({ping:1}).ok"` prints `1`.

## 6. Start the local LLM server

```bash
nohup llama-server -m models/llm/Qwen3-1.7B-Q4_K_M.gguf --port 8081 -c 4096 -t 8 -ngl 0 \
  --reasoning-budget 0 --alias qwen3-4b > llama.log 2>&1 &
```

- `-t`: the number of **performance** CPU cores. On macOS, `sysctl -n hw.perflevel0.physicalcpu` gives it; on Linux use the physical core count.
- `-ngl 0`: keeps the model on the CPU, matching the production servers.
- `--alias qwen3-4b`: must match `LLM_MODEL` in `.env`. Keep it, even when running the 1.7B model.
- To use the bigger model, replace the `-m` path with `models/llm/Qwen3-4B-Instruct-2507-Q4_K_M.gguf`.

**Check:** `curl -s localhost:8081/health` prints `{"status":"ok"}`. It can take a few seconds after starting.

## 7. Configure `.env`

```bash
cp .env.example .env
```

For local use the defaults work. Then set these in `.env`:

```bash
# The platform admin (the people running the service, at /platform/). Ask the person for the email
# and a strong password. The account is created or updated on startup.
PLATFORM_ADMIN_EMAIL=you@yourcompany.com
PLATFORM_ADMIN_PASSWORD=choose-a-long-password
```

Everything else is optional and explained in `.env.example`:

| Setting | When you need it |
|---|---|
| `SMTP_URL` | Real emails for lead notifications. Without it, emails are only stored in the database `outbox` collection |
| `BILLING_PROVIDER`, `STRIPE_*`, `PADDLE_*` | Taking payments. The default is `manual`: no payments, and plans switch on straight away. |
| `TWILIO_*` | Real phone numbers and call forwarding. See [docs/handover.md](docs/handover.md) |
| `PUBLIC_URL`, `SESSION_SECRET`, `ADMIN_BOOTSTRAP_TOKEN`, `TRUST_PROXY` | Production only (see the end of this guide) |

**Check:** `grep -c PLATFORM_ADMIN .env` prints `2` or more.

## 8. Start the app and sign in

```bash
nohup .venv/bin/uvicorn app.main:app --port 3200 --env-file .env > app.log 2>&1 &
```

The first start takes 10 to 20 seconds while the speech and search models load. A made-up sample business, "Tileford Roofing & Guttering" (app/demo.py), is created automatically for the home page demo. On reyoz.com our own assistant (`SITE_AGENT_KEY`) is in the corner instead; it loads only where that business is in the database, so a local copy shows the demo.

| Page | URL |
|---|---|
| Home page with the live demo | http://localhost:3200/ |
| Sign up a business (a 14-day trial in local mode) | http://localhost:3200/signup |
| Log in | http://localhost:3200/login |
| Owner dashboard | http://localhost:3200/dashboard |
| Platform admin (uses `PLATFORM_ADMIN_EMAIL` and `PLATFORM_ADMIN_PASSWORD`) | http://localhost:3200/platform/ |

To try the whole flow:
1. Open `/signup`. Enter a roofing or guttering business website, choose **UK** or **US**, and create the owner's email and password.
2. The website is read automatically, which takes a few minutes. Then go through **Business profile**, the **Answer Bank** (approve answers) and press **Publish** in the header.
3. Test the assistant in **Test playground**, or paste the snippet from **Install** into any web page.

## 9. Check everything works

```bash
curl -s localhost:3200/health        # {"ok":true,"llm":true}   ("llm":false = the LLM server isn't running: strict mode)
curl -s localhost:8081/health        # {"status":"ok"}
curl -s -o /dev/null -w "%{http_code}\n" localhost:3200/signup     # 200
tail -n 20 app.log                   # no tracebacks
```

Then open http://localhost:3200/ in a browser, click the chat bubble and ask "Do you do free quotes?". You should get an answer within a second or two.

## Before you push

Run `scripts/check.sh` and push only when it ends with "All checks passed". GitHub runs no checks on a push or a deploy,
so this is the gate: see [docs/before-you-push.md](docs/before-you-push.md).

## Stopping and starting again

```bash
pkill -f "uvicorn app.main:app"; pkill -f llama-server       # stop
docker start voice-agent-mongo                                # start, in this order:
nohup llama-server -m models/llm/Qwen3-1.7B-Q4_K_M.gguf --port 8081 -c 4096 -t 8 -ngl 0 --reasoning-budget 0 --alias qwen3-4b > llama.log 2>&1 &
nohup .venv/bin/uvicorn app.main:app --port 3200 --env-file .env > app.log 2>&1 &
```

## Updating to the latest code

```bash
git pull
uv pip install --python .venv/bin/python -r pyproject.toml -c constraints.txt    # constraints.txt: the tested versions, as on the server
scripts/download_models.sh            # only fetches what's missing
# then restart the app (see above)
```

---

## Running on a server (production)

> Hosting on two of your own machines, with automatic failover when one loses power: see [docs/two-machine-hosting.md](docs/two-machine-hosting.md).
> Hosting on AWS (one EC2 server, Docker Compose, moving from Render): see [deploy/aws/README.md](deploy/aws/README.md).

1. Use a CPU server in your customers' region, for example 16 vCPU / 32 GB, dedicated. Sizing is in the README.
2. Put **Caddy** in front for HTTPS. Browsers only allow the microphone on HTTPS pages.
   ```
   reyoz.com {
       reverse_proxy 127.0.0.1:3200
   }
   ```
3. In `.env`, set:
   - `PUBLIC_URL=https://reyoz.com`. This also switches off development mode.
   - `SESSION_SECRET` and `ADMIN_BOOTSTRAP_TOKEN`: long random strings, from `openssl rand -hex 32`.
   - `TRUST_PROXY=1`.
   - `MONGO_URI` pointing at a MongoDB with authentication enabled.
   - `PUBLIC_SIGNUP=1` if businesses should sign themselves up. It is off by default in production.
   - `SMTP_URL`, your billing provider keys and `TWILIO_*` as needed.
   - `DATA_DIR` on a disk that outlives the machine (uploads, cloned voices, backups), e.g. `/srv/reyoz/data`.
4. Run uvicorn and llama-server as systemd services (or under Docker). Keep MongoDB and llama-server bound to localhost.
5. Something must reach the server from outside for payment webhooks and Twilio. See [docs/handover.md](docs/handover.md).
6. **Backups:** Platform admin → Backups → Make a backup, then Download. A backup is one `.tar.gz` with every collection
   (in mongodump's BSON format) and the cloned voices. To move to a new server, upload it there and Restore, and copy
   `SESSION_SECRET` across: encrypted settings (the Twilio token, storage keys) only open with the same secret. If a
   proxy sits in front, allow large uploads on `/api/platform/backups/upload` (nginx: `client_max_body_size`).

## Troubleshooting

| Problem | Fix |
|---|---|
| `No module named …` | Re-run step 3 |
| `uv: command not found` after installing it | Open a new terminal, or run `source ~/.local/bin/env` |
| Voice or Call button missing | `models/kokoro-v1.0.onnx` is missing. Re-run `scripts/download_models.sh` |
| `espeak` / phonemizer errors | Install `espeak-ng` (step 1) |
| Can't decode audio | Install `ffmpeg` (step 1) |
| `"llm": false` in /health | Start llama-server (step 6). Check `llama.log`. The alias must be `qwen3-4b` (or change `LLM_MODEL` to match) |
| `ServerSelectionTimeoutError` (MongoDB) | `docker start voice-agent-mongo`, and make sure Docker is running |
| Port 3200 or 8081 already in use | Stop the other process (`lsof -i :3200`), or use another `--port` and update `PUBLIC_URL` / `LLM_URL` |
| "Use your own voice" says Coming soon | Run `scripts/download_models.sh --with-clone` and restart the app |
| The crawl says the address couldn't be found | Check the site opens in a browser. The crawler refuses private or internal addresses on purpose |
| The widget shows nothing on your site | Add the site under **Security → Allowed websites**, and check the browser console |
| The mic doesn't work on a phone or another computer | The page must be HTTPS, or `localhost` |
| Can't log in to /platform/ | Set `PLATFORM_ADMIN_EMAIL` and `PLATFORM_ADMIN_PASSWORD` in `.env` and restart the app |
