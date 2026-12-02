"""Turn an emailed daily backup (reyoz-backup-...-daily.tar.gz.enc) back into the .tar.gz that Platform admin ->
Backups -> Upload a backup restores. The passphrase comes from BACKUP_PASSPHRASE, else ~/.reyoz/backup-passphrase,
else it's asked for. Standalone (needs only `cryptography`), the same format as app/services/daily_backup.py.

    .venv/bin/python scripts/decrypt_backup.py reyoz-backup-20261202-023000-daily.tar.gz.enc [out.tar.gz]
"""
import getpass
import os
import sys
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

MAGIC = b"REYOZBK1"


def passphrase():
    if os.environ.get("BACKUP_PASSPHRASE"):
        return os.environ["BACKUP_PASSPHRASE"]
    f = Path.home() / ".reyoz" / "backup-passphrase"
    if f.exists():
        return f.read_text().strip()
    return getpass.getpass("Backup passphrase: ")


def decrypt(blob, phrase):
    if not blob.startswith(MAGIC):
        raise SystemExit("Not an encrypted Reyoz backup.")
    salt, nonce, body = blob[8:24], blob[24:36], blob[36:]
    key = Scrypt(salt=salt, length=32, n=2 ** 15, r=8, p=1).derive(phrase.encode())
    try:
        return AESGCM(key).decrypt(nonce, body, MAGIC)
    except InvalidTag:
        raise SystemExit("Wrong passphrase, or the file is damaged.") from None


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_name(src.name.removesuffix(".enc"))
    data = decrypt(src.read_bytes(), passphrase())
    dst.write_bytes(data)
    os.chmod(dst, 0o600)
    print(f"{dst} ({len(data) / 1e6:.1f} MB): upload it in Platform admin -> Backups to restore")
