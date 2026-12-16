import datetime as dt, hashlib, os, sys, re
os.environ["MONGO_DB"] = "va_test_storage"
for k in list(os.environ):
    if k.startswith(("R2_", "S3_")): del os.environ[k]
sys.path.insert(0, os.getcwd())
import httpx
from botocore.auth import S3SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.credentials import Credentials
import botocore.auth
from app.models import db
from app.utils import object_storage as st
from app.services import storage_admin as sa
from app.http.controllers.base import ApiError
db._client.drop_database("va_test_storage")
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)
AK, SK = "AKIAEXAMPLEKEY123456", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"

def boto_auth(method, url, body, region, when):
    class Fixed(dt.datetime):
        @classmethod
        def utcnow(cls): return when.replace(tzinfo=None)
        @classmethod
        def now(cls, tz=None): return when if tz else when.replace(tzinfo=None)
    real = botocore.auth.datetime.datetime
    botocore.auth.datetime.datetime = Fixed
    try:
        req = AWSRequest(method=method, url=url, data=body)
        req.context["payload_signing_enabled"] = True
        S3SigV4Auth(Credentials(AK, SK), "s3", region).add_auth(req)
        return req.headers["Authorization"]
    finally:
        botocore.auth.datetime.datetime = real

# 1. signatures identical to botocore's
when = dt.datetime(2026, 11, 29, 12, 0, 0, tzinfo=dt.timezone.utc)
cases = [("s3", {"region": "eu-west-2", "bucket": "reyoz-media", "endpoint": ""}, "https://reyoz-media.s3.eu-west-2.amazonaws.com/mail/a.png", "eu-west-2"),
         ("s3", {"region": "us-east-1", "bucket": "media.reyoz.com", "endpoint": ""}, "https://s3.us-east-1.amazonaws.com/media.reyoz.com/mail/a.png", "us-east-1"),
         ("s3", {"region": "us-east-1", "bucket": "b1", "endpoint": "https://s3.wasabisys.com"}, "https://s3.wasabisys.com/b1/mail/a.png", "us-east-1"),
         ("r2", {"account_id": "a" * 32, "bucket": "reyoz-media"}, f"https://{'a'*32}.r2.cloudflarestorage.com/reyoz-media/mail/a.png", "auto")]
body = b"\x89PNG-data"
for prov, s, url, region in cases:
    scheme, host, path, reg = st._target(prov, {**{"endpoint": "", "region": ""}, **s}, "mail/a.png")
    ours = st.signed_headers("PUT", host, path, body, AK, SK, now=when, region=reg)["Authorization"]
    ok(f"{scheme}://{host}{path}" == url and ours == boto_auth("PUT", url, body, region, when), f"{prov} {url}: address and signature match botocore")

# 2. fake bucket that checks every signature like AWS would
store, public_denied = {}, set()
def fake_request(method, url, content=None, headers=None, timeout=None):
    u = httpx.URL(url); body = content or b""
    when = dt.datetime.strptime(headers["x-amz-date"], "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc)
    region = re.search(r"/\d{8}/([^/]+)/s3/", headers["Authorization"]).group(1)
    expected = boto_auth(method, url, body, region, when)
    if headers["Authorization"] != expected or "REVOKED" in headers["Authorization"]:
        return httpx.Response(403, text="<Error><Code>SignatureDoesNotMatch</Code></Error>")
    if AK not in headers["Authorization"]:
        return httpx.Response(403, text="<Error><Code>InvalidAccessKeyId</Code></Error>")
    if method == "PUT": store[str(u)] = body; return httpx.Response(200)
    if method == "DELETE": store.pop(str(u), None); return httpx.Response(204)
    return httpx.Response(405)
def fake_get(url, timeout=None, **kw):
    host = httpx.URL(url).host
    if host in public_denied: return httpx.Response(403)
    # public address -> the stored object (bucket address or custom domain media.example.com -> bucket)
    for k, v in store.items():
        if k.endswith(httpx.URL(url).path): return httpx.Response(200, content=v)
    return httpx.Response(404)
httpx.request, httpx.get = fake_request, fake_get
st.time.sleep = lambda s: None
admin = {"_id": "u1", "email": "a@x"}
S3 = {"region": "eu-west-2", "access_key_id": AK, "secret_access_key": SK, "bucket": "reyoz-media", "public_url": "", "endpoint": ""}
R2 = {"account_id": "b" * 32, "access_key_id": AK, "secret_access_key": SK, "bucket": "reyoz-media", "public_url": "https://media.reyoz.com"}

ok(st.active() == "disk", "nothing set: files stay on the server")
v = sa.save("s3", {}, S3, admin)
ok(v["active"] == "s3" and not store, "switch to S3: checked end to end (test file uploaded, loaded, removed)")
doc = db.platform_settings.find_one({"_id": "storage"})
ok(SK not in str(doc) and doc["s3"]["secret_sealed"], "secret stored encrypted, never in clear")
ok(SK not in str(v) and v["providers"]["s3"]["secret_hint"].endswith(SK[-4:]), "admin view shows only the last 4 characters")
from app.services import mailer
url = mailer.store_image(b"\x89PNG\r\n\x1a\n" + b"x" * 50)
ok(url.startswith("https://reyoz-media.s3.eu-west-2.amazonaws.com/mail/") and any(k.endswith(url.split(".com", 1)[1]) for k in store), f"email image goes to S3: {url[:60]}…")
ok("reyoz-media.s3.eu-west-2.amazonaws.com" in st.public_hosts(), "S3 address allowed for thumbnails")
v = sa.save("s3", {}, {**S3, "secret_access_key": ""}, admin)
ok(v["active"] == "s3", "saving again with an empty secret keeps the saved one")
try:
    sa.save("r2", {**R2, "secret_access_key": "REVOKED" + SK[7:]}, {}, admin); ok(False, "bad r2")
except ApiError as e:
    ok(e.status_code == 422 and "nothing was changed" in e.detail and st.active() == "s3", "R2 with a wrong key: refused, still on S3 (" + e.detail[:60] + "…)")
public_denied.add("media.reyoz.com")
try:
    sa.save("r2", R2, {}, admin); ok(False, "private r2")
except ApiError as e:
    ok("didn't load publicly" in e.detail and st.active() == "s3", "R2 bucket not public: refused with how to fix it")
public_denied.clear()
v = sa.save("r2", R2, {}, admin)
ok(v["active"] == "r2" and v["providers"]["s3"]["complete"], "switch to R2: works, S3 details kept for switching back")
ok({"media.reyoz.com", "reyoz-media.s3.eu-west-2.amazonaws.com"} <= st.public_hosts(), "both stores' addresses still allowed (old emails keep their images)")
v = sa.save("disk", {}, {}, admin)
ok(v["active"] == "disk" and v["providers"]["r2"]["complete"], "back to this server: details kept")
from pydantic import ValidationError
from app.http.requests.platform import StorageIn
for bad, label in (({**S3, "region": "EU West"}, "region"), ({**S3, "public_url": "http://x.com"}, "http public address"), ({**S3, "bucket": "A_B"}, "bucket")):
    try: StorageIn(active="disk", s3=bad); ok(False, label)
    except ValidationError as e: ok(True, f"invalid {label} refused: {e.errors()[0]['msg']}")
r = sa.test("s3")
ok(r["ok"], "Test the saved details: " + r["message"])
# .env fallback (no saved settings)
db.platform_settings.delete_one({"_id": "storage"}); st.forget()
os.environ.update({"R2_ACCOUNT_ID": "c" * 32, "R2_ACCESS_KEY_ID": AK, "R2_SECRET_ACCESS_KEY": SK, "R2_BUCKET": "m", "R2_PUBLIC_URL": "https://m.example.com"})
ok(st.active() == "r2" and sa.view()["providers"]["r2"]["from_env"], ".env R2 settings still work as before (and show as coming from .env)")
db._client.drop_database("va_test_storage")
