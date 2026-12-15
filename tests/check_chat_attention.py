"""The chat button's attention effect (Branding: branding.attention, widget.js .att / .tip): an animation around the
button (soft ripple, gentle pulse or floating) and a short message in a bubble above it, in colours the business
picks. Defaults for businesses that never set it, what the dashboard may save, saved settings kept when a save leaves
them out, the widget's config, and the widget code keeping the button's own click and position. Throwaway database.
One PASS/FAIL line per check."""
import os
import pathlib
import sys
import tempfile

os.environ["MONGO_DB"] = "va_test_attention"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-attention-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1")
sys.path.insert(0, os.getcwd())

from fastapi.testclient import TestClient  # noqa: E402
from app.utils import config
from app.models import db  # noqa: E402
from app.http.controllers.branding import ATTENTION_DEFAULTS, attention_of  # noqa: E402
from app.main import app  # noqa: E402
from app.services.tenants import new_tenant  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
client = TestClient(app)

t, token = new_tenant("Shop", "https://shop.example", ["shop.example"], "us")
db.tenants.insert_one(t)
auth = {"Authorization": "Bearer " + token}
BASE = {"color": "#1f6feb", "launcher": "icon", "position": "right", "theme": "site"}


def get():
    j = client.get("/api/admin/branding", headers=auth).json()
    return j.get("data", j)


def put(**over):
    return client.put("/api/admin/branding", headers=auth, json={**BASE, **over})


def widget_cfg():
    j = client.get(f"/api/widget/{t['public_key']}/config", headers={"Origin": config.PUBLIC_URL}).json()   # the dashboard preview: no plan needed
    return j.get("data", j) if "branding" not in j else j


# ---------- defaults ----------
a = get()["attention"]
ok(a == ATTENTION_DEFAULTS and a["animate"] and a["style"] == "ripple" and a["message_on"] and a["message"],
   "a business that never set it gets the soft ripple and the default message")
ok(widget_cfg()["branding"]["attention"] == ATTENTION_DEFAULTS, "the widget's config carries the attention settings")

# ---------- saving ----------
r = put(attention={"animate": True, "style": "float", "message_on": True, "message": "  Need help?\n Chat with us!  ",
                   "text_color": "#FFF", "bg_color": "#0B3D91"})
a = get()["attention"]
ok(r.status_code == 200 and a["style"] == "float" and a["message"] == "Need help? Chat with us!"
   and a["text_color"] == "#ffffff" and a["bg_color"] == "#0b3d91",
   "the style, message and colours save; spaces and line breaks are tidied, colours written out in full")
ok(widget_cfg()["branding"]["attention"]["message"] == "Need help? Chat with us!", "the widget gets the saved message")
ok(put(theme="dark").status_code == 200 and get()["attention"]["style"] == "float" and get()["theme"] == "dark",
   "a save that leaves the attention settings out keeps them")
ok(put(attention={**ATTENTION_DEFAULTS, "animate": False, "message_on": False}).status_code == 200
   and get()["attention"]["animate"] is False and get()["attention"]["message_on"] is False
   and get()["attention"]["message"] == ATTENTION_DEFAULTS["message"],
   "the animation and the message can each be turned off, and the message is kept for later")
bad = [put(attention={**ATTENTION_DEFAULTS, "style": "bounce"}), put(attention={**ATTENTION_DEFAULTS, "bg_color": "blue"}),
       put(attention={**ATTENTION_DEFAULTS, "message": "x" * 81}),
       put(attention={**ATTENTION_DEFAULTS, "message_on": True, "message": "   "})]
ok(all(x.status_code == 422 for x in bad) and get()["attention"]["animate"] is False,
   "an unknown style, a colour that isn't a hex code, a message over 80 characters or an empty message is refused")

# ---------- stored oddities ----------
db.tenants.update_one({"_id": t["_id"]}, {"$set": {"branding.attention": {"style": "spin", "text_color": 5, "message": ""}}})
a = get()["attention"]
ok(a["style"] == "ripple" and a["text_color"] == ATTENTION_DEFAULTS["text_color"] and a["message_on"] is False,
   "anything unusable in the database falls back to its default; no message means no bubble")
ok(attention_of(None) == ATTENTION_DEFAULTS and attention_of("junk") == ATTENTION_DEFAULTS, "no settings: the defaults")

# ---------- the widget ----------
js = (pathlib.Path(os.getcwd()) / "static/widget.js").read_text()
ok('ui.launch.addEventListener("click", function () { toggle(!state.open); });' in js
   and ".launch{position:fixed;right:20px;bottom:20px;width:60px;height:60px;" in js,
   "the chat button keeps its own click and position")
ok("pointer-events:none}" in js[js.index('".att{'):js.index('".att{') + 220] and 'att.setAttribute("aria-hidden", "true")' in js,
   "the rings behind the button never take a click and are hidden from screen readers")
ok(js.index("attention(wrap, brand.attention || {});") < js.index("wrap.appendChild(ui.launch);"),
   "the rings sit behind the button (added before it)")
ok(".wrap.open .att,.wrap.open .tip{display:none}.wrap.open .launch{animation:none}" in js and "if (open) hideTip();" in js,
   "the effect and the message stop while the chat is open; opening the chat puts the message away")
ok('sessionStorage.setItem(STORE + "tip", "1")' in js and 'aria-label", "Dismiss message"' in js,
   "the message has a labelled close button, and closing it keeps it away for the rest of the visit")
ok("@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}" in js,
   "visitors who ask for less motion see no animation")
ok("translate:0 -5px" in js and "transform:scale(1.06)" in js,
   "floating moves the button with translate, so its hover zoom still works")
adm = (pathlib.Path(os.getcwd()) / "static/admin/app.js").read_text()
ok("attention: { animate: !!A().animate, style: A().style, message_on: !!A().message_on" in adm
   and '"Animate the chat button"' in adm and '"Show a message above the chat button"' in adm,
   "the Branding page has the switches and saves the attention settings")

db._client.drop_database("va_test_attention")
