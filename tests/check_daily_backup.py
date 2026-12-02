"""The daily backup (app/services/daily_backup.py): the emailed copy is encrypted so only the passphrase opens it (and
scripts/decrypt_backup.py reads the same format); a wrong passphrase or a changed byte is refused; only the last
BACKUP_KEEP daily backups are kept, never manual or uploaded ones; the email carries the encrypted file, never the
backup in the clear; too big, or no passphrase: nothing is attached and the email says why; a failure emails FAILED.
No database: the backup itself is the one Platform admin -> Backups makes (checked by check_backups.py)."""
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.update(BREVO_API_KEY="xkeysib-test", SMTP_FROM="noreply@reyoz.com", RESEND_API_KEY="")
from app.services import backups, daily_backup as d  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731

data = os.urandom(50_000) + b"customer data"
blob = d.encrypt(data, "correct horse battery")
ok(blob.startswith(d.MAGIC) and b"customer data" not in blob and d.decrypt(blob, "correct horse battery") == data,
   "encrypted: unreadable without the passphrase, the same bytes back with it")
bad = []
for args in ((blob, "wrong"), (blob[:-1] + bytes([blob[-1] ^ 1]), "correct horse battery"), (b"plain tar.gz", "x")):
    try:
        d.decrypt(*args)
        bad.append(False)
    except Exception:      # noqa: BLE001
        bad.append(True)
ok(all(bad), "a wrong passphrase, a changed byte, or a file that isn't one is refused")

spec = importlib.util.spec_from_file_location("decrypt_backup", ROOT / "scripts" / "decrypt_backup.py")
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)
ok(script.decrypt(blob, "correct horse battery") == data, "scripts/decrypt_backup.py opens what the server encrypts")

tmp = Path(tempfile.mkdtemp())
backups.DIR = tmp
for i in range(10):
    name = f"reyoz-backup-202612{i + 1:02d}-023000-daily.tar.gz"
    (tmp / name).write_bytes(b"x")
    (tmp / (name + ".json")).write_text(json.dumps({"name": name, "kind": "daily", "status": "ready"}))
(tmp / "reyoz-backup-20261111-090000.tar.gz").write_bytes(b"x")
(tmp / "reyoz-backup-20261111-090000.tar.gz.json").write_text(json.dumps({"name": "reyoz-backup-20261111-090000.tar.gz",
                                                                          "kind": "manual", "status": "ready"}))
removed = d.prune(keep=7)
left = sorted(p.name for p in tmp.glob("*.tar.gz"))
ok(len(removed) == 3 and "reyoz-backup-20261201-023000-daily.tar.gz" in removed and len(left) == 8
   and "reyoz-backup-20261111-090000.tar.gz" in left and "reyoz-backup-20261210-023000-daily.tar.gz" in left,
   f"the newest 7 daily backups are kept, the manual one is never touched ({len(left)} left)")

sent = []


class Resp:
    status_code, text = 201, "{}"


d.httpx.post = lambda url, json=None, **kw: (sent.append((url, json)), Resp())[1]
backup = tmp / "reyoz-backup-20261210-023000-daily.tar.gz"
backup.write_bytes(b"BACKUP-PLAINTEXT" * 1000)
d._send("asjidale@gmail.com", "s", "t", ("f.enc", d.encrypt(backup.read_bytes(), "pw")))
att = sent[-1][1]["attachment"][0]
import base64  # noqa: E402
raw = base64.b64decode(att["content"])
ok(sent[-1][0].startswith("https://api.brevo.com") and sent[-1][1]["to"] == [{"email": "asjidale@gmail.com"}]
   and b"BACKUP-PLAINTEXT" not in raw and d.decrypt(raw, "pw") == backup.read_bytes(),
   "the email carries the encrypted file only, to the backup address")

for case, phrase, limit in (("no passphrase", "", 10_000_000), ("too big", "pw", 10)):
    sent.clear()
    d.EMAIL_MAX = limit
    d.backups._lock = lambda: True
    d.backups._unlock = lambda: None
    d.backups._new_name = lambda kind: backup.name
    d.backups._write_meta = lambda *a, **k: None
    d.backups._dump = lambda *a: {"status": "ready", "documents": 5, "collections": 2, "voices": 0, "made_at": "now"}
    d.db.now = lambda: "now"
    r = d.run(to="asjidale@gmail.com", passphrase=phrase)
    body = sent[-1][1]
    ok(r["ok"] and "attachment" not in body and "Not attached" in body["textContent"],
       f"{case}: the backup is made, nothing attached, and the email says why")

sent.clear()
d.backups._dump = lambda *a: {"status": "error", "error": "disk full"}
r = d.run(to="asjidale@gmail.com", passphrase="pw")
ok(not r["ok"] and "FAILED" in sent[-1][1]["subject"] and "disk full" in sent[-1][1]["textContent"],
   "a failed backup emails FAILED with the reason")
