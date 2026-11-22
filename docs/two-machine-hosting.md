# Hosting on two machines, with automatic failover

How to run Reyoz on two of your own machines: a **main** machine that handles all traffic, and a **standby**
machine (a laptop with a battery) that takes over automatically when the main machine loses power or crashes,
then hands traffic back when the main machine returns.

Files used by this guide are in [`deploy/two-machine/`](../deploy/two-machine/). The general install steps
(system tools, Python packages, models) are in [SETUP.md](../SETUP.md); this guide only adds what is different.

---

## 1. How it works

```
                 Cloudflare (reyoz.com or calls.reyoz.com)
                                 │
                        Cloudflare Tunnel
                 ┌───────────────┴───────────────┐
         always connected                connected only while
                 │                        the main machine is down
        ┌────────┴────────┐             ┌────────┴────────┐
        │  MAIN machine   │◄── checks ──│ STANDBY (T490s) │
        │  mains power    │  every 5 s  │ battery 1–1.5 h │
        └────────┬────────┘   over LAN  └────────┬────────┘
                 └───────────────┬───────────────┘
                          MongoDB Atlas
              (shared database, outside the house)
```

- **Both machines run the same app**, with the same code and the same `.env` secrets.
- **Both use the same database: MongoDB Atlas.** It's outside the house, so it survives power cuts, and the
  standby sees every conversation, lead and setting the moment it takes over. Never run the database on either
  machine for this setup.
- **Only one machine receives traffic at a time.** The main machine is always connected to the Cloudflare Tunnel.
  The standby runs a watchdog that checks the main machine's `/health` every 5 seconds over the home network:
  - main machine failing for **30 s** → the standby connects to the tunnel and takes the traffic;
  - main machine healthy again for **2 minutes** → the standby disconnects and traffic goes back.
- **The internet router must stay powered during a cut.** Ours runs from a power bank. Without that, the
  standby is on battery but unreachable.

### Why one machine at a time, not both together

While a call is in progress, the assistant's voice is saved as audio files on the machine handling the call,
and the caller's browser downloads them in separate requests. If both machines received traffic, some of those
downloads would reach the machine that doesn't have the file and the caller would hear silence. A few other
things also assume a single copy (call limits are counted per machine; a restart marks the other machine's
website-reading jobs as failed; Test playground sessions live in memory). Sharing calls across both machines
needs a code change first, mainly sending the audio inside the call connection itself.

---

## 2. What each machine can handle

Measured on one machine (Apple M1 Pro, 10 cores), with all models loaded once and shared by every call:

| Part | Model | Memory | Speed (M1 Pro) |
|---|---|---|---|
| Understanding wordings | bge-small embeddings | ~320 MB | instant |
| Speech-to-text | Parakeet TDT 0.6B | ~570 MB | 6 s of speech in 0.2 s |
| Text-to-speech | Kokoro v1.0 | ~300 MB | 5.7 s of speech in 1.7 s |
| Detecting speech | Silero VAD | ~50 MB | 0.4% of one core per call |
| Last-resort AI (optional) | Qwen3-1.7B, llama-server | 2.1 GB | 0.9 s per decision |
| **Total** | | **~3.4 GB** | |

Memory barely grows with the number of calls; **CPU is the limit**, and text-to-speech is most of it.
Recommended servers (no GPU), by number of calls at once:

| Calls at once | CPU (dedicated) | RAM | Storage |
|---|---|---|---|
| 3 | 6–8 vCPU | 8–16 GB | 40–60 GB SSD |
| 4 | 8–16 vCPU | 8–16 GB | 40–100 GB SSD |
| 10 | 16–32 vCPU | 16–32 GB | 40–100 GB SSD |

Use 16 GB rather than 8 GB if the larger Qwen3-4B model runs, or the database is on the same machine.
Shared or "burstable" CPUs make the voice stutter. Network: about 0.3–0.4 Mbps per call each way.

**ThinkPad T490s** (4-core / 8-thread Intel 8th gen U-series, 15 W, 16 GB, 256 GB SSD). Estimates, not yet
measured on that machine:

| | Calls at once | What callers notice |
|---|---|---|
| Comfortable | 1–2 | replies start about 1–2 s after the caller stops talking |
| Limit | 3 | replies often take 2–4 s, with occasional gaps between sentences |
| Problems | 4+, or 3 with the AI on | long silences and choppy audio |

Run the T490s **without** the last-resort AI (the app answers from approved facts only, as on Render), keep it
plugged in, set the power mode to performance and give it airflow: thin laptops slow down when hot.

These figures are extrapolated from single-call measurements. Before relying on them, run a load test on each
machine (simulated calls at once, reporting reply delays).

### Settings per machine

| Setting (`.env`) | Main machine | Standby (T490s) |
|---|---|---|
| `CALL_SLOTS` | depends on its CPU (see the table above) | `2` |
| `LLM_URL` | `http://127.0.0.1:8081/v1` if it runs the AI | leave pointing at a port nothing listens on, or unset llama-server |
| everything else | identical on both | identical on both |

`CALL_SLOTS` is how many calls one machine takes at once. Without it, the app allows one call per 4 CPU
threads (2 on a T490s). Callers above the limit hear "All our lines are busy".

---

## 3. Before you start

- [ ] Both machines on Ubuntu Server 22.04 or later (less memory used and steadier than Windows).
- [ ] Both machines on the home network, each with a **fixed local IP address** (set a DHCP reservation in the router).
- [ ] The router on its power bank, and the T490s charger plugged in.
- [ ] A **MongoDB Atlas** cluster, with network access allowed from your home IP (or `0.0.0.0/0` with a strong password).
- [ ] A **Cloudflare** account with your domain on it.
- [ ] The other machine's specs, to decide which one is main: `lscpu` and `free -h`.

**Which machine is main?** The stronger one, normally the machine on mains power. The T490s is the standby
because its battery keeps it running through a cut.

---

## 4. Set up both machines

Do this on **each** machine.

1. Install the system tools, code, Python packages and models as in [SETUP.md](../SETUP.md) steps 1 to 4
   (Ubuntu section). Skip step 5 (local MongoDB). Build llama.cpp only on the main machine.
   Use a dedicated user, for example `reyoz`, with the code in `/home/reyoz/voice-agent`.

2. Create `.env`. It must be **the same on both machines** except the per-machine lines in section 2:

   ```bash
   PUBLIC_URL=https://reyoz.com          # the address callers use
   MONGO_URI=mongodb+srv://…              # the Atlas connection string
   MONGO_DB=voice_agent
   SESSION_SECRET=…                       # openssl rand -hex 32 — SAME value on both machines
   ADMIN_BOOTSTRAP_TOKEN=…                # same on both
   TRUST_PROXY=1
   CLIENT_IP_HEADER=cf-connecting-ip      # Cloudflare passes the caller's real IP in this header
   CALL_SLOTS=2                           # per machine, see section 2
   # SMTP / Brevo, billing and Twilio keys: copy from the existing setup
   ```

   `SESSION_SECRET` must match. If it's missing, each machine invents its own, and after a failover everyone
   is logged out and open website chats fail until the page is reloaded.

   Copy `.env` between the machines with `scp`, never through git.

3. Install the app service and start it:

   ```bash
   sudo cp deploy/two-machine/reyoz-app.service /etc/systemd/system/
   sudo systemctl daemon-reload && sudo systemctl enable --now reyoz-app
   curl -s http://127.0.0.1:3200/health      # Check: {"ok":true,...}
   ```

4. **Main machine only**, if it has at least 8 fast cores: the last-resort AI.

   ```bash
   sudo cp deploy/two-machine/reyoz-llm.service /etc/systemd/system/
   sudo systemctl daemon-reload && sudo systemctl enable --now reyoz-llm
   ```

5. Allow the standby to reach the main machine's health check, and nobody else on the network
   (main machine only; replace the address with the T490s's):

   ```bash
   sudo ufw allow from 192.168.1.30 to any port 3200 proto tcp
   sudo ufw allow OpenSSH && sudo ufw enable
   ```

   The app listens on all interfaces so the standby can check it. Outside traffic arrives only through the
   tunnel; no router ports are opened.

---

## 5. Cloudflare Tunnel

1. Install `cloudflared` on both machines:
   [developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/).
2. In the Cloudflare dashboard, **Zero Trust → Networks → Tunnels → Create a tunnel** (type Cloudflared).
   Name it `reyoz`. Add a public hostname: your domain (or a subdomain such as `calls.reyoz.com`) →
   service `http://localhost:3200`. Copy the tunnel **token**.
3. On **both** machines, store the token and install the connector service:

   ```bash
   sudo mkdir -p /etc/reyoz
   echo 'TUNNEL_TOKEN=eyJ…' | sudo tee /etc/reyoz/tunnel.env >/dev/null
   sudo chmod 600 /etc/reyoz/tunnel.env
   sudo cp deploy/two-machine/reyoz-tunnel.service /etc/systemd/system/
   sudo systemctl daemon-reload
   ```

4. **Main machine:** connect it permanently.

   ```bash
   sudo systemctl enable --now reyoz-tunnel
   ```

   **Standby: don't enable or start it.** The watchdog does that.

The same token on both machines is what lets the standby take over the same address without any DNS change.

> **Website on Render or at home?** Today reyoz.com (website and chat) runs on Render. You can point the whole
> domain at the tunnel, or keep reyoz.com on Render and give the tunnel a subdomain for calls. Keeping Render
> means the website and chat stay up even if both home machines are down, but the widget then needs a small
> change so calls connect to the subdomain.

---

## 6. The failover watchdog (standby machine only)

```bash
sudo tee /etc/reyoz/watchdog.env >/dev/null <<'EOF'
MAIN_URL=http://192.168.1.20:3200/health   # the main machine's fixed local IP
DOWN_AFTER=30      # seconds the main machine must fail before the standby takes over
UP_AFTER=120       # seconds it must be healthy again before traffic goes back
CHECK_EVERY=5
EOF
sudo cp deploy/two-machine/reyoz-standby.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now reyoz-standby
journalctl -u reyoz-standby -f      # Check: "watching http://192.168.1.20:3200/health …"
```

What the watchdog does ([`standby-watchdog.sh`](../deploy/two-machine/standby-watchdog.sh)):

- It takes over only if the standby's **own** app is healthy, so it never sends callers to a broken machine.
- Hand-back waits 2 minutes of good health, so a main machine that keeps restarting doesn't bounce traffic.
- If the standby itself loses the network, it "takes over" a connection that goes nowhere, which is harmless.

### Optional: keep the standby's saved audio in step

Common lines (greetings, fixed phrases) are synthesised once and saved under `data/media/`. A fresh standby
makes them again on first use, which adds a short delay to its first calls. To avoid it, copy them from the
main machine every 10 minutes (on the standby, as the `reyoz` user, after setting up an SSH key to the main machine):

```bash
crontab -e
*/10 * * * * rsync -a --exclude '.session_secret' reyoz@192.168.1.20:/home/reyoz/voice-agent/data/media/ /home/reyoz/voice-agent/data/media/
```

Uploaded logos don't need copying: they are kept in the database and restored on start.

---

## 7. What happens in a power cut

| Time | What happens |
|---|---|
| 0 s | Power goes. The main machine switches off; the router and T490s stay on. Calls in progress on the main machine drop. |
| ~30 s | The watchdog has seen 30 s of failures and connects the T490s to the tunnel. |
| ~30–60 s | Cloudflare sends traffic to the T490s. New callers, and callers who ring back, get through. Website chat continues (open chats may need one retry). |
| while on battery | Up to 2 calls at once, no last-resort AI. The battery lasts about 1–1.5 h, less under call load. |
| power back | The main machine boots and reconnects to the tunnel. For up to 2 minutes both machines are connected, so a few audio downloads may fail during the overlap. |
| +2 min | The watchdog hands traffic back to the main machine. |

If the battery is about to run out, the standby shuts down and the service is offline until power returns.

---

## 8. Test it before you rely on it

1. Make a test call through the public address. In `journalctl -u reyoz-app -f` on the main machine, see it arrive.
2. Pull the main machine's power plug (or `sudo systemctl stop reyoz-app` on it).
3. On the standby, `journalctl -u reyoz-standby -f` should show "taking over" within about 30 s.
4. Make another test call: it should now arrive on the standby.
5. Plug the main machine back in. After it's been healthy for 2 minutes, the watchdog logs "handing traffic back".

Repeat the test after any change to the network, `.env` or Cloudflare settings.

---

## 9. Keeping both machines up to date

Update the **standby first**, then the main machine, so there's always one healthy machine:

```bash
cd /home/reyoz/voice-agent && git pull
uv pip install --python .venv/bin/python -r pyproject.toml
sudo systemctl restart reyoz-app
```

Both machines must run the same version: they share one database. Platform settings exported to
`config/platform.json` are applied by each machine when it starts, so they stay in step automatically.

---

## 10. Known limits

- **A machine that stops answering its health check but stays connected to the tunnel** (a hung app, not a
  power cut) leads to both machines receiving traffic until it's fixed. systemd restarts the app if it crashes,
  but not if it hangs.
- **Calls in progress drop on failover.** Only a battery on the main machine would avoid that.
- **The standby has lower capacity.** During a cut, callers above 2 at once hear "All our lines are busy".
- **Everything depends on the house:** a broadband outage takes both machines offline together. Keeping the
  website and chat on Render (section 5) keeps those up when that happens.
