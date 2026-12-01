#!/usr/bin/env bash
# First boot of the Reyoz server (EC2 user data on Ubuntu 24.04; also fine to run by hand, and safe to run again).
# Prepares the machine: the data disk at /srv/reyoz, Docker, swap, and the TTS/LLM model files. deploy/aws/deploy.sh
# then copies the code and settings over and starts the stack. Holds no secrets: user data is readable on the server.
set -euxo pipefail
export DEBIAN_FRONTEND=noninteractive
HOME_DIR=/srv/reyoz

# 1. The data disk (the EBS volume that outlives the server), found by its label, formatted on first boot only.
#    REYOZ_DATA_DISK=0: no separate disk, the data stays on the server's own disk (Hetzner: its daily backups cover
#    the server's disk, not attached volumes).
if [ "${REYOZ_DATA_DISK:-1}" = 0 ]; then
  mkdir -p "$HOME_DIR"
elif ! blkid -L reyoz-data >/dev/null 2>&1; then
  ROOT_DISK=/dev/$(lsblk -no PKNAME "$(findmnt -no SOURCE /)")
  DATA_DISK=""
  for d in $(lsblk -dpno NAME,TYPE | awk '$2=="disk"{print $1}'); do
    [ "$d" = "$ROOT_DISK" ] && continue
    [ -z "$(lsblk -no FSTYPE "$d" | tr -d '[:space:]')" ] && { DATA_DISK=$d; break; }   # empty: no filesystem anywhere
  done
  [ -n "$DATA_DISK" ] || { echo "No empty data disk found: attach the EBS data volume first"; exit 1; }
  mkfs.ext4 -L reyoz-data "$DATA_DISK"
fi
mkdir -p "$HOME_DIR"
if [ "${REYOZ_DATA_DISK:-1}" != 0 ]; then
  grep -q "LABEL=reyoz-data" /etc/fstab || echo "LABEL=reyoz-data $HOME_DIR ext4 defaults,nofail,noatime 0 2" >> /etc/fstab
  mount -a
fi

# 2. Swap on the root disk, so a memory spike slows the server down instead of killing a process.
if [ ! -f /swapfile ]; then
  fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile
  echo "/swapfile none swap sw 0 0" >> /etc/fstab
fi
swapon -a || true

# 3. Docker (Ubuntu's own packages) and security updates.
apt-get update
apt-get install -y docker.io docker-compose-v2 rsync curl unattended-upgrades
systemctl enable --now docker
id ubuntu >/dev/null 2>&1 && usermod -aG docker ubuntu

# 4. Folders. The app runs as uid 1000 inside its container, which is the ubuntu user here.
mkdir -p "$HOME_DIR"/{app,data,cache,mongo,caddy,models/llm}
chown 1000:1000 "$HOME_DIR" "$HOME_DIR"/{app,data,cache}      # deploy.sh writes the settings files into $HOME_DIR

# 5. Model files (about 1.5 GB; add the 4B model with REYOZ_LLM_4B=1). Speech-to-text downloads itself on first use.
fetch() { [ -s "$2" ] || { curl -fL --retry 5 -o "$2.part" "$1" && mv "$2.part" "$2"; }; }
M="$HOME_DIR/models"
fetch https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx "$M/kokoro-v1.0.onnx"
fetch https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin "$M/voices-v1.0.bin"
fetch https://huggingface.co/unsloth/Qwen3-1.7B-GGUF/resolve/main/Qwen3-1.7B-Q4_K_M.gguf "$M/llm/Qwen3-1.7B-Q4_K_M.gguf"
if [ "${REYOZ_LLM_4B:-0}" = 1 ]; then
  fetch https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf \
        "$M/llm/Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
fi

touch "$HOME_DIR/.bootstrapped"
echo "Bootstrap done. Next, from your Mac: deploy/aws/deploy.sh ubuntu@<this server's address>"
