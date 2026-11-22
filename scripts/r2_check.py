"""Check the Cloudflare R2 set-up: upload a tiny image, load it from the public address, delete it.

    .venv/bin/python scripts/r2_check.py            (reads R2_* from .env)

Never prints the keys."""
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import os  # noqa: E402

for line in (ROOT / ".env").read_text().splitlines() if (ROOT / ".env").exists() else []:
    if line.startswith("R2_") and "=" in line:
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

import httpx  # noqa: E402
from app import r2  # noqa: E402

names = ["R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET", "R2_PUBLIC_URL"]
missing = [n for n in names if not os.environ.get(n, "").strip()]
if missing:
    sys.exit("Missing in .env: " + ", ".join(missing))
print("Settings found: " + ", ".join(names) + f"  (bucket {os.environ['R2_BUCKET']}, public {os.environ['R2_PUBLIC_URL']})")
png = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                    "1f15c4890000000d49444154789c6360f8cff00f0004ff02fea7d5a3ee0000000049454e44ae426082")
key = f"mail/r2-check-{int(time.time())}.png"
try:
    url = r2.put(key, png, "image/png")
    print(f"1. Upload: OK  -> {url}")
except Exception as e:
    sys.exit(f"1. Upload FAILED: {e}\n   Check R2_ACCOUNT_ID, the access key and secret, and that the token can write to this bucket.")
for i in range(6):
    r = httpx.get(url, timeout=15)
    if r.status_code == 200 and r.content == png:
        print(f"2. Public address: OK ({r.headers.get('content-type')}) -> images in emails will load")
        break
    time.sleep(2)
else:
    print(f"2. Public address FAILED: {url} answered {r.status_code}.\n   Check the bucket's custom domain (media.reyoz.com) "
          "is connected and active, and that R2_PUBLIC_URL matches it exactly.")
try:
    r2.delete(key)
    print("3. Clean-up: test file deleted")
except Exception as e:
    print(f"3. Clean-up failed (harmless, delete {key} by hand): {e}")
