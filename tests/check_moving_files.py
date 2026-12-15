import datetime as dt, os, re, sys, tempfile
os.environ["MONGO_DB"] = "va_test_move"; os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-move-")
for k in list(os.environ):
    if k.startswith(("R2_", "S3_")): del os.environ[k]
sys.path.insert(0, os.getcwd())
import httpx
from botocore.auth import S3SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.credentials import Credentials
import botocore.auth
from app.models import db
from app.services import mailer
from app.utils import object_storage as st
from app.services import storage_admin as sa
from app.http.controllers.branding import MEDIA_DIR
db._client.drop_database("va_test_move")
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)
AK, SK = "AKIAEXAMPLEKEY123456", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
def boto_auth(method, url, body, region, when):
    class Fixed(dt.datetime):
        @classmethod
        def utcnow(cls): return when.replace(tzinfo=None)
        @classmethod
        def now(cls, tz=None): return when if tz else when.replace(tzinfo=None)
    real = botocore.auth.datetime.datetime; botocore.auth.datetime.datetime = Fixed
    try:
        req = AWSRequest(method=method, url=url, data=body); req.context["payload_signing_enabled"] = True
        S3SigV4Auth(Credentials(AK, SK), "s3", region).add_auth(req); return req.headers["Authorization"]
    finally: botocore.auth.datetime.datetime = real
store = {}
def fake_request(method, url, content=None, headers=None, timeout=None):
    body = content or b""
    when = dt.datetime.strptime(headers["x-amz-date"], "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc)
    region = re.search(r"/\d{8}/([^/]+)/s3/", headers["Authorization"]).group(1)
    if headers["Authorization"] != boto_auth(method, url, body, region, when):
        return httpx.Response(403, text="<Error><Code>SignatureDoesNotMatch</Code></Error>")
    if method == "PUT": store[url] = body; return httpx.Response(200)
    if method == "GET": return httpx.Response(200, content=store[url]) if url in store else httpx.Response(404, text="<Error><Code>NoSuchKey</Code></Error>")
    if method == "DELETE": store.pop(url, None); return httpx.Response(204)
def fake_get(url, timeout=None, **kw):
    tail = "/" + "/".join(httpx.URL(url).path.split("/")[-2:])      # e.g. /mail/<name>.png or /checks/<file>.png
    for k, v in store.items():
        if k.endswith(tail): return httpx.Response(200, content=v)
    return httpx.Response(404)
httpx.request, httpx.get = fake_request, fake_get
st.time.sleep = lambda s: None
admin = {"_id": "u1", "email": "a@x"}
S3 = {"region": "eu-west-2", "access_key_id": AK, "secret_access_key": SK, "bucket": "reyoz-media", "public_url": "", "endpoint": ""}
R2 = {"account_id": "b" * 32, "access_key_id": AK, "secret_access_key": SK, "bucket": "reyoz-media", "public_url": "https://media.reyoz.com"}
PNG = b"\x89PNG\r\n\x1a\n"
def refs():
    t = db.db.mail_templates.find_one({"_id": "tpl1"}); c = db.db.mail_campaigns.find_one({"_id": "c1"}); m = db.db.mail_messages.find_one({"_id": "m1"})
    return t["blocks"][0]["src"], t["html"], t["style"]["logo_url"], c["snapshot"]["blocks"][0]["src"], m["snapshot"]["html"]

# images uploaded while files are kept on this server
u1 = mailer.store_image(PNG + b"one" * 30)
ok(u1.startswith("/media/mail/") and (MEDIA_DIR / "mail" / u1.rsplit("/", 1)[1]).exists(), f"on this server: {u1[:30]}…")
db.db.mail_templates.insert_one({"_id": "tpl1", "blocks": [{"type": "image", "src": u1}], "html": f'<p><img src="{u1}" width="200"></p>', "style": {"logo_url": u1}})
db.db.mail_campaigns.insert_one({"_id": "c1", "status": "draft", "snapshot": {"blocks": [{"type": "image", "src": u1}]}})
db.db.mail_messages.insert_one({"_id": "m1", "status": "sent", "snapshot": {"html": f'<img src="{u1}">'}, "to": "x@y.z"})
ok(sa.existing_files() == {"disk": 1, "r2": 0, "s3": 0}, f"before: {sa.existing_files()}")

# switch to S3: nothing moves
sa.save("s3", {}, S3, admin)
ok(st.active() == "s3" and refs()[0] == u1 and sa.existing_files()["disk"] == 1, "switching to S3 moves nothing: emails still point at this server")
u2 = mailer.store_image(PNG + b"two" * 30)
ok(u2.startswith("https://reyoz-media.s3.eu-west-2.amazonaws.com/mail/"), "new images go to S3")
db.db.mail_templates.insert_one({"_id": "tpl2", "blocks": [{"type": "image", "src": u2}]})
ok(sa.existing_files() == {"disk": 1, "r2": 0, "s3": 1}, f"counts: {sa.existing_files()}")

# optional move: this server -> S3
r = sa.move_files(admin)
ok(r["moved"] == 1 and not r["failed"] and r["existing"] == {"disk": 0, "r2": 0, "s3": 2}, f"move to S3: {r['moved']} moved, updated {r['updated']}")
src, html, logo, camp, msg = refs()
want = "https://reyoz-media.s3.eu-west-2.amazonaws.com/mail/" + u1.rsplit("/", 1)[1]
ok(src == want and want in html and logo == want and camp == want and want in msg and 'width="200"' in html, "template block, HTML, logo, campaign and sent message all point at the S3 copy")
ok(db.media_files.find_one({"_id": u1}) and (MEDIA_DIR / "mail" / u1.rsplit("/", 1)[1]).exists(), "the original stays on this server (emails already sent keep it)")

# S3 -> R2 (read with S3's keys)
sa.save("r2", R2, {}, admin)
r = sa.move_files(admin)
ok(r["moved"] == 2 and r["existing"] == {"disk": 0, "r2": 2, "s3": 0} and refs()[0].startswith("https://media.reyoz.com/mail/"), f"move S3 -> R2: {r['moved']} moved")
ok(sum(1 for k in store if ".s3.eu-west-2.amazonaws.com/" in k) >= 2, "the S3 copies stay")

# R2 -> back to this server
sa.save("disk", {}, {}, admin)
r = sa.move_files(admin)
ok(r["moved"] == 2 and r["existing"] == {"disk": 2, "r2": 0, "s3": 0} and refs()[0] == u1, f"move R2 -> this server: {r['moved']} moved, addresses back to {refs()[0][:24]}…")

# a file that's gone: reported, its address left alone
sa.save("r2", R2, {}, admin)
gone = "https://media.reyoz.com/mail/" + "c" * 40 + ".png"
db.db.mail_templates.insert_one({"_id": "tpl3", "blocks": [{"type": "image", "src": gone}]})
sa.save("s3", {}, S3, admin)
r = sa.move_files(admin)
ok(len(r["failed"]) == 1 and db.db.mail_templates.find_one({"_id": "tpl3"})["blocks"][0]["src"] == gone, f"missing file: reported ({r['failed'][0][:60]}…), address unchanged")
ok(r["moved"] == 2, "the other images still moved")
db._client.drop_database("va_test_move")
