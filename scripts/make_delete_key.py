"""Make a deletion key for the platform admin (app/org_deletion.py).

    python scripts/make_delete_key.py

Prints a new key and its fingerprint. Keep the KEY in your password manager (not on the server, not in chat or email).
Put only the FINGERPRINT on Render: PLATFORM_DELETE_KEY_HASH=<fingerprint>. To change the key, run this again and
replace the fingerprint; the old key stops working at once.
"""
import hashlib
import secrets

key = "rdk_" + secrets.token_urlsafe(32)
print("Deletion key (keep it in your password manager):\n  " + key)
print("\nFingerprint (Render > Environment > PLATFORM_DELETE_KEY_HASH):\n  " + hashlib.sha256(key.encode()).hexdigest())
