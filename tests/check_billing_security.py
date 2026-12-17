"""Billing and account fixes, without any network: Paddle can't be tricked into a plan or a business through
custom_data, Stripe and Polar take the plan from what's paid for, a declined card never means past_due, "manual"
checkout only on a developer's machine, referral rewards are held, capped and policed, admin numbers are bounded,
emailed codes can't be guessed, a password change logs out other devices, the CSV export and booking emails are
safe with what visitors type. Throwaway database; prints one PASS/FAIL line per check (tests/run.py)."""
import hashlib
import hmac
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import timedelta

os.environ["MONGO_DB"] = "va_test_billsec"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-billsec-")
os.environ.update(PUBLIC_SIGNUP="1", VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1",
                  PADDLE_WEBHOOK_SECRET="pdl_ntfset_test_secret")
for k in ("BILLING_PROVIDER", "BILLING_MANUAL_CHECKOUT", "PADDLE_API_KEY", "PADDLE_CLIENT_TOKEN", "STRIPE_SECRET_KEY",
          "POLAR_ACCESS_TOKEN", "KELVIQ_API_KEY", "BREVO_API_KEY", "SMTP_URL", "RESEND_API_KEY"):
    os.environ.pop(k, None)
sys.path.insert(0, os.getcwd())

from fastapi import HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from app.services import accounts, billing
from app.utils import config, email_template, login_guard
from app.models import db  # noqa: E402
from app.services.billing import coupons, credits, referrals, service
from app.models import plans, billing_store as store  # noqa: E402
from app.services.billing.providers import paddle, polar, stripe  # noqa: E402
from app.main import app  # noqa: E402

db._client.drop_database("va_test_billsec")
db.ensure_indexes()
accounts.ensure_indexes()
billing.setup()
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
NOW = db.now()
PW = "Long-Enough-Pass-2026"


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S.000000Z")


def tenant(tid, **billing_fields):
    b = {**service.empty(), "plan_id": "pro", "status": "pending", **billing_fields}
    db.tenants.insert_one({"_id": tid, "name": tid, "region": "us", "created_at": NOW, "billing": b, "public_key": "pk_" + tid})
    return db.tenants.find_one({"_id": tid})


def bill(tid):
    return db.tenants.find_one({"_id": tid})["billing"]


def raises(fn, status):
    try:
        fn()
    except HTTPException as e:
        return e.status_code == status
    except Exception as e:      # noqa: BLE001
        return getattr(e, "status", None) == status
    return False


# our Paddle prices: made on the fly (provider_auto) and pasted in the plan editor (provider_price_ids)
store.plans.update_one({"_id": "starter"}, {"$set": {"provider_auto.paddle": {"product": "pro_s", "month:12900:USD:0": "pri_starter_m",
                                                                              "month:12900:USD:14": "pri_starter_trial"},
                                                     "provider_auto.stripe": {"month:12900:usd": "price_starter_m"},
                                                     "provider_auto.polar": {"month:usd12900": "prod_starter_m"}}})
store.plans.update_one({"_id": "business"}, {"$set": {"provider_auto.paddle": {"month:69900:USD:0": "pri_business_m"},
                                                      "provider_price_ids.paddle": {"month": None, "year": "pri_business_y"}}})

# ---------- 1. which plan a price belongs to ----------
ok(plans.for_price("paddle", "pri_starter_m") == ("starter", "month") and plans.for_price("paddle", "pri_business_y") == ("business", "year")
   and plans.for_price("paddle", "pri_starter_trial") == ("starter", "month"), "a price id gives its plan and interval (made or pasted)")
ok(plans.for_price("paddle", "pri_someone_elses") == (None, None) and plans.for_price("paddle", {"$ne": None}) == (None, None)
   and plans.for_price("paddle", "pro_s") == (None, None), "an unknown id, a query object or a product id gives no plan")


# ---------- 2. Paddle, through the signed webhook ----------
def deliver(event):
    """POST it to our Paddle webhook handler, signed. -> "ok" | "retry"."""
    raw = json.dumps(event).encode()
    ts = str(int(time.time()))
    sig = hmac.new(config.PADDLE_WEBHOOK_SECRET.encode(), ts.encode() + b":" + raw, hashlib.sha256).hexdigest()
    try:
        service.handle_webhook("paddle", {"paddle-signature": f"ts={ts};h1={sig}"}, raw)
        return "ok"
    except service.RetryLater:
        return "retry"


_n = [0]


def eid():
    _n[0] += 1
    return f"evt_{_n[0]:04d}"


def sub_created(sub, txn, price, custom=None, at=None, status="active"):
    return {"event_id": eid(), "event_type": "subscription.created", "occurred_at": iso(at or db.now()),
            "data": {"id": sub, "status": status, "customer_id": "ctm_" + sub, "transaction_id": txn,
                     "items": [{"price": {"id": price}, "quantity": 1}], "custom_data": custom or {},
                     "billing_cycle": {"interval": "month", "frequency": 1},
                     "current_billing_period": {"ends_at": iso(NOW + timedelta(days=30))}}}


def sub_updated(sub, price, status="active", custom=None, at=None):
    e = sub_created(sub, None, price, custom, at, status)
    e["event_type"] = "subscription.updated"
    e["data"].pop("transaction_id")
    return e


def txn(kind, txn_id, price, sub=None, origin="api", total="12900", custom=None):
    return {"event_id": eid(), "event_type": kind, "occurred_at": iso(db.now()),
            "data": {"id": txn_id, "origin": origin, "customer_id": "ctm_x", "subscription_id": sub, "currency_code": "USD",
                     "items": [{"price": {"id": price}, "quantity": 1}], "details": {"totals": {"grand_total": total}},
                     "custom_data": custom or {}}}


def our_checkout(tid, txn_id, plan_id="starter", price="pri_starter_m", coupon=None):
    store.checkouts.insert_one({"_id": f"paddle:{txn_id}", "tenant_id": tid, "provider": "paddle", "plan_id": plan_id,
                                "interval": "month", "price_id": price, "coupon_code": coupon, "at": NOW,
                                "expires_at": NOW + timedelta(days=180)})


tenant("t_evil")
tenant("t_victim", status="active", plan_id="pro", provider="paddle", subscription_id="sub_victim", customer_id="ctm_victim")

# the audit's attack: Paddle.js in the browser, Starter's price, customData claiming the biggest plan
evil = {"tenant_id": "t_evil", "plan_id": "business", "interval": "year"}
deliver(sub_created("sub_web", "txn_web", "pri_starter_m", custom=evil))
deliver(txn("transaction.completed", "txn_web", "pri_starter_m", sub="sub_web", origin="web", custom=evil))
b = bill("t_evil")
ok(b["status"] == "pending" and b["plan_id"] == "pro" and not b.get("subscription_id"),
   "a checkout opened with Paddle.js (any customData) switches nothing on")
r = deliver(sub_created("sub_web2", "txn_web2", "pri_starter_trial", custom=evil))
ok(bill("t_evil")["status"] == "pending" and r == "retry",
   "nor does one of the free-trial prices (its subscription isn't ours: Paddle is asked to retry, then it's dropped)")
deliver(sub_created("sub_web3", "txn_web3", "pri_starter_m", custom={"tenant_id": "t_victim", "plan_id": "starter"}))
deliver(txn("transaction.completed", "txn_web3", "pri_starter_m", sub="sub_web3", origin="web", custom={"tenant_id": "t_victim"}))
b = bill("t_victim")
ok(b["subscription_id"] == "sub_victim" and b["plan_id"] == "pro" and b["status"] == "active",
   "customData naming another business can't take over its subscription")
deliver(sub_updated("sub_web3", "pri_starter_m", status="canceled", custom={"tenant_id": {"$ne": None}},
                    at=db.now() - timedelta(hours=1)))
ok(bill("t_victim")["status"] == "active" and db.tenants.count_documents({"billing.status": "canceled"}) == 0,
   "a query object ({\"$ne\": null}) in customData reaches no business")
r = service.apply_event("kelviq", {"id": "k1", "type": "subscription.updated", "tenant_id": {"$ne": None},
                                   "status": "active", "plan_id": "business"})
ok(r is None and db.tenants.count_documents({"billing.plan_id": "business"}) == 0, "...from any provider (ids must be text)")

# an honest checkout: our transaction, paid with the price we offered
tenant("t_honest")
our_checkout("t_honest", "txn_ours", plan_id="starter")
deliver(sub_created("sub_ours", "txn_ours", "pri_starter_m", custom={"plan_id": "business"}))
b = bill("t_honest")
ok(b["subscription_id"] == "sub_ours" and b["status"] == "active" and b["plan_id"] == "starter" and b["interval"] == "month",
   "our own checkout: its subscription is linked and on, with the plan of the price paid (not customData's)")
deliver(txn("transaction.completed", "txn_ours", "pri_starter_m", sub="sub_ours"))
ok(bill("t_honest").get("last_payment_at") and bill("t_honest")["plan_id"] == "starter", "its payment is recorded")
deliver(sub_updated("sub_ours", "pri_business_m"))
ok(bill("t_honest")["plan_id"] == "business", "a later plan change (our API) follows the new price")
deliver(sub_updated("sub_ours", "pri_not_ours"))
ok(bill("t_honest")["plan_id"] == "business", "a price that isn't ours never changes the plan")

# our checkout, but its items were changed in the browser
tenant("t_swap")
our_checkout("t_swap", "txn_swap", plan_id="business", price="pri_business_m")
deliver(sub_created("sub_swap", "txn_swap", "pri_starter_m", at=db.now() - timedelta(hours=1)))
ok(bill("t_swap")["status"] == "pending" and bill("t_swap")["plan_id"] == "pro", "our checkout paid with a cheaper plan's price: nothing switched on")
tenant("t_trial")
our_checkout("t_trial", "txn_trial")
deliver(sub_created("sub_trial", "txn_trial", "pri_starter_trial", status="trialing", at=db.now() - timedelta(hours=1)))
ok(bill("t_trial")["status"] == "pending" and not bill("t_trial").get("subscription_id"),
   "...nor with one of our free-trial prices (a free month, over and over)")
tenant("t_foreign")
our_checkout("t_foreign", "txn_foreign")
deliver(sub_created("sub_foreign", "txn_foreign", "pri_one_dollar", at=db.now() - timedelta(hours=1)))
b = bill("t_foreign")
ok(b["status"] == "pending" and not b.get("subscription_id")
   and store.billing_events.find_one({"tenant_id": "t_foreign", "type": "ignored.checkout.wrong_price"}),
   "...nor with a price that isn't ours: flagged for a refund")
tenant("t_ended", status="canceled", plan_id="business", provider="paddle", subscription_id="sub_ended_old")
our_checkout("t_ended", "txn_ended")
deliver(txn("transaction.completed", "txn_ended", "pri_one_off", sub=None, total="100"))
ok(bill("t_ended")["status"] == "canceled", "a one-off payment on our checkout doesn't bring an ended plan back")

# declined cards
tenant("t_declined")
our_checkout("t_declined", "txn_declined")
deliver(txn("transaction.payment_failed", "txn_declined", "pri_starter_m", sub=None))
ok(bill("t_declined")["status"] == "pending", "a card declined at checkout isn't past_due (which would switch the plan on)")
service.apply_event("stripe", {"id": "s_fail", "type": "payment.failed", "tenant_id": "t_declined", "subscription_id": "sub_x"})
ok(bill("t_declined")["status"] == "pending", "...from any provider")
deliver(txn("transaction.payment_failed", "txn_renew", "pri_business_m", sub="sub_ours", origin="subscription_recurring"))
ok(bill("t_honest")["status"] == "past_due", "a failed renewal of the running subscription is past_due, as before")

# arriving before the checkout that links it
fresh = sub_updated("sub_unknown", "pri_starter_m")
old = sub_updated("sub_unknown", "pri_starter_m", at=db.now() - timedelta(hours=1))
ok(deliver(fresh) == "retry" and deliver(old) == "ok", "an unknown subscription's fresh event is asked for again; an old one is dropped")

# discounts can't be typed in at Paddle's checkout
d1 = paddle.Paddle()._discount_body({"kind": "percent", "value": 20, "code": "SAVE20", "duration": "once"})
d2 = paddle.Paddle()._discount_body({"kind": "percent", "value": 20, "code": "EPHEMERAL20", "ephemeral": True, "duration": "once"})
ok(d1["enabled_for_checkout"] is False and "code" not in d1 and d2["enabled_for_checkout"] is False and "code" not in d2,
   "Paddle discounts: not enabled for checkout, no code to type (only our server attaches them)")

# ---------- 3. Stripe and Polar: the plan from what's paid for ----------
sub = {"id": "sub_s", "customer": "cus_s", "status": "active", "metadata": {"tenant_id": "t_s", "plan_id": "business"},
       "items": {"data": [{"price": {"id": "price_starter_m", "recurring": {"interval": "month"}, "metadata": {}}}]}}
ev = stripe.parse({"id": "evt_s1", "type": "customer.subscription.updated", "created": int(time.time()), "data": {"object": sub}})[0]
ok(ev["plan_id"] == "starter", "Stripe: the plan of the subscription's price, not its metadata (a portal switch)")
sub["items"]["data"][0]["price"] = {"id": "price_made_elsewhere", "recurring": {"interval": "month"}, "metadata": {"plan_id": "pro"}}
ev2 = stripe.parse({"id": "evt_s2", "type": "customer.subscription.updated", "created": int(time.time()), "data": {"object": sub}})[0]
sub["items"]["data"][0]["price"] = {"id": "price_unknown", "recurring": {"interval": "month"}}
ev3 = stripe.parse({"id": "evt_s3", "type": "customer.subscription.updated", "created": int(time.time()), "data": {"object": sub}})[0]
ok(ev2["plan_id"] == "pro" and "plan_id" not in ev3, "Stripe: a price naming its plan counts; an unknown one changes nothing")
pol = {"type": "subscription.created", "timestamp": iso(db.now()),
       "data": {"id": "psub", "status": "active", "product_id": "prod_starter_m", "recurring_interval": "month", "customer_id": "pc_1",
                "metadata": {"tenant_id": "t_victim", "plan_id": "business", "interval": "year"},
                "customer": {"id": "pc_1", "external_id": "t_evil"}}}
evs = polar.parse(pol, "msg_1")
ok(evs[0]["type"] == "checkout.completed" and evs[0]["tenant_id"] == "t_evil" and evs[0]["plan_id"] == "starter"
   and evs[0]["interval"] == "month", "Polar: the business from the customer's external id, the plan from the product")
pol["data"]["customer"] = {"id": "pc_2"}
evs = polar.parse(pol, "msg_2")
ok(all(e["type"] != "checkout.completed" and not e.get("tenant_id") for e in evs), "Polar: metadata alone names no business")

# ---------- 4. "manual" checkout: only on a developer's machine ----------
t = tenant("t_manual")
config.DEV_MODE = False
ok(raises(lambda: service.checkout(t, "pro", "month"), 503) and bill("t_manual")["status"] == "pending",
   "on a server, owners can't switch a plan on through the manual provider")
ok(service.owner_view(db.tenants.find_one({"_id": "t_manual"}))["can_checkout"] is False, "...and the billing page doesn't offer it")
os.environ["BILLING_MANUAL_CHECKOUT"] = "1"
ok(service.checkout(t, "pro", "month") == {"activated": True}, "BILLING_MANUAL_CHECKOUT=1 allows it on purpose")
os.environ.pop("BILLING_MANUAL_CHECKOUT")
config.DEV_MODE = True

# ---------- 5. referrals ----------
store.billing_settings.update_one({"_id": "referrals"}, {"$set": {
    "enabled": True, "referee": {"enabled": True, "kind": "percent", "value": 20, "months": 1},
    "referrer": {"enabled": True, "kind": "free_months", "value": 2}, "tiers": [], "version": 2}}, upsert=True)
boss = accounts.create_user("referrer@example.com", PW)
ref = tenant("t_referrer", status="active", plan_id="business", provider="stripe", subscription_id="sub_ref")
accounts.add_member("t_referrer", boss["_id"], "owner")
code = referrals.code_for(ref)


def referee(tid, owner=None):
    tenant(tid, status="active", plan_id="starter", provider="stripe", subscription_id="sub_" + tid, customer_id="cus_" + tid)
    u = owner or accounts.create_user(f"{tid}@example.com", PW)
    accounts.add_member(tid, u["_id"], "owner")
    db.tenants.update_one({"_id": tid}, {"$set": {"referred_by_code": code}})
    return referrals.attach(db.tenants.find_one({"_id": tid}))


def pays(tid, cents=5000):
    service.apply_event("stripe", {"id": "pay_" + tid + str(cents), "type": "payment.succeeded", "subscription_id": "sub_" + tid,
                                   "amount_cents": cents, "currency": "usd"})


ok(referee("t_mine", owner=boss) is None, "a business run by the referrer's own people isn't a referral")
ok(referee("t_friend") is not None, "another business with the code is")
pays("t_friend")
r = store.referrals.find_one({"referee_tenant_id": "t_friend"})
ok(r["status"] == "converted" and r["paid_cents"] == 5000 and not credits.balance("t_referrer"),
   f"their first payment converts it, but the reward waits {referrals.HOLD_DAYS} days")
ok("Due" in referrals.reward_text(r), "the referrer sees when it's due")
ok(referrals.release_due() == 0, "nothing is given before the wait is over")
later = db.now() + timedelta(days=referrals.HOLD_DAYS + 1)
n = referrals.release_due(now=later)
ok(n == 1 and credits.balance("t_referrer").get("usd") == 5000,
   f"after it: credit, capped at what they paid (2 free months of Business would be 1398.00; got {credits.balance('t_referrer')})")
referee("t_refunder")
pays("t_refunder")
ev = stripe.parse({"id": "evt_rf", "type": "charge.refunded", "created": int(time.time()),
                   "data": {"object": {"customer": "cus_t_refunder", "refunded": True}}})[0]
service.apply_event("stripe", ev)
r = store.referrals.find_one({"referee_tenant_id": "t_refunder"})
ok(r["status"] == "void" and "refunded" in r["void_reason"] and bill("t_refunder").get("refunded_at"),
   "pay, then get the refund: the reward is cancelled")
referee("t_quitter")
pays("t_quitter")
db.tenants.update_one({"_id": "t_quitter"}, {"$set": {"billing.status": "canceled"}})
referee("t_late")
pays("t_late")
db.tenants.update_one({"_id": "t_late"}, {"$set": {"billing.status": "past_due"}})
referrals.release_due(now=later)
q, late = store.referrals.find_one({"referee_tenant_id": "t_quitter"}), store.referrals.find_one({"referee_tenant_id": "t_late"})
ok(q["status"] == "void" and "stopped paying" in q["void_reason"], "stopped paying within the wait: no reward")
ok(late["status"] == "converted" and late["reward_due_at"] > later, "renewal failing at that moment: looked at again a week later")
ok(credits.balance("t_referrer").get("usd") == 5000, "the referrer got exactly one reward")
referee("t_testmode")
config.DEV_MODE = False
service.apply_event("manual", {"id": "man_1", "type": "payment.succeeded", "subscription_id": "sub_t_testmode",
                               "amount_cents": 34900, "manual": True})
config.DEV_MODE = True
ok(store.referrals.find_one({"referee_tenant_id": "t_testmode"})["status"] == "signed_up",
   "a test-mode (manual) payment on a server converts nothing")

# ---------- 6. admin numbers ----------
nan = float("nan")
ok(raises(lambda: coupons.clean({"kind": "percent", "value": nan}), 422) and raises(lambda: coupons.clean({"kind": "amount", "value": 1e12}), 422)
   and raises(lambda: coupons.clean({"kind": "free_months", "value": 40}), 422)
   and raises(lambda: coupons.clean({"kind": "trial_days", "value": 400}), 422), "coupons: NaN and absurd amounts are refused")
ok(raises(lambda: coupons.clean({"kind": "percent", "value": 10, "max_redemptions": -3}), 422)
   and raises(lambda: coupons.clean({"kind": "percent", "value": 10, "duration_months": "abc"}), 422)
   and coupons.clean({"kind": "percent", "value": 12.5, "max_redemptions": 100})["value"] == 12.5, "coupons: uses and months are whole numbers")
ok(raises(lambda: referrals.clean_terms({"referee": {"kind": "percent", "value": nan}, "referrer": {"kind": "credit_amount", "value": 100}}), 422)
   and raises(lambda: referrals.clean_terms({"referee": {"kind": "percent", "value": 10}, "referrer": {"kind": "credit_amount", "value": 1e9}}), 422)
   and raises(lambda: referrals.clean_terms({"referee": {"kind": "percent", "value": 10, "months": "x"}, "referrer": {"kind": "credit_amount", "value": 1}}), 422),
   "referral terms: NaN, absurd credit and junk months are refused")
ok(raises(lambda: plans.clean({"name": "X", "price": {"month": 100, "year": 1000}, "prices": {"gbp": {"month": -5, "year": 10}}}), 422)
   and raises(lambda: plans.clean({"name": "X", "price": {"month": 10 ** 12, "year": 0}}), 422)
   and raises(lambda: plans.clean({"name": "X", "price": {"month": nan, "year": 0}}), 422), "plans: no negative, NaN or absurd prices, in any currency")
from pydantic import ValidationError  # noqa: E402
from app.http.requests.platform import CreditIn  # noqa: E402
from app.services import organisations  # noqa: E402
try:
    CreditIn(amount_cents=10 ** 9, reason="x")
    huge = False
except ValidationError:
    huge = True
ok(huge and CreditIn(amount_cents=-500, reason="correction").amount_cents == -500, "credit: at most 10,000 either way (negative takes it back)")
try:
    CreditIn(amount_cents=0, reason="x")
    zero = False
except ValidationError:
    zero = True
ok(zero, "credit: zero is refused")

# ---------- 7. emailed codes ----------
u = accounts.create_user("guesser@example.com", PW)
accounts.users.update_one({"_id": u["_id"]}, {"$set": {"email_verified": False}})
right = accounts.prepare_email_code(u)
wrong = "000000" if right != "000000" else "111111"
codes = []
for _ in range(accounts.CODE_TRIES):
    codes.append(raises(lambda: accounts.check_email_code(u, wrong), 400))
ok(all(codes) and raises(lambda: accounts.check_email_code(u, right), 429), f"{accounts.CODE_TRIES} wrong codes: even the right one is refused")
for _ in range(3):                      # a new code every minute doesn't buy more guesses
    right = accounts.prepare_email_code(u)
    for _ in range(accounts.CODE_TRIES):
        accounts.check_email_code(u, wrong) if False else raises(lambda: accounts.check_email_code(u, wrong), 400)
right = accounts.prepare_email_code(u)
ok(raises(lambda: accounts.check_email_code(u, right), 429) and not accounts.users.find_one({"_id": u["_id"]})["email_verified"],
   "20 wrong codes in a day, across new codes: locked for the day, even with the right code")
v = accounts.create_user("honest@example.com", PW)
accounts.users.update_one({"_id": v["_id"]}, {"$set": {"email_verified": False}})
ok(accounts.check_email_code(v, accounts.prepare_email_code(v)) and accounts.users.find_one({"_id": v["_id"]})["email_verified"],
   "someone else's right code still works")
login_guard.failures.delete_many({})

# ---------- 8. changing the password logs out other devices ----------
c = TestClient(app)
accounts.create_user("mover@example.com", PW)
t1 = c.post("/api/auth/login", json={"email": "mover@example.com", "password": PW}).json()["data"]["token"]
t2 = c.post("/api/auth/login", json={"email": "mover@example.com", "password": PW}).json()["data"]["token"]
r = c.post("/api/auth/password", headers={"Authorization": "Bearer " + t1}, json={"current": PW, "new": PW + "-new"})
ok(r.status_code == 200 and r.json()["data"]["other_sessions_ended"] == 1, "password changed: the other login is ended")
ok(c.get("/api/auth/me", headers={"Authorization": "Bearer " + t2}).status_code == 401
   and c.get("/api/auth/me", headers={"Authorization": "Bearer " + t1}).status_code == 200, "the other device is out; this one stays in")

# ---------- 9. what visitors type: the CSV export and booking emails ----------
js = open("static/admin/app.js").read()
start = js.index("function downloadCsv(")
body = js[start:js.index("\n  }\n", start) + 4]
harness = ("var out; var URL = {createObjectURL: function (b) { out = b.parts[0]; return 'blob:'; }};"
           "function Blob(parts) { this.parts = parts; } var document = {body: {appendChild: function () {}}};"
           "function h() { return {click: function () {}, remove: function () {}}; }" + body +
           "downloadCsv('x.csv', [['=HYPERLINK(\"http://evil\",\"x\")', '+44 7700 900123', '@SUM(A1)', '-2+3+cmd|\\' /C calc\\'!A0', 'Sarah']]);"
           "console.log(out);")
try:
    csv = subprocess.run(["node", "-e", harness], capture_output=True, text=True, timeout=30).stdout.strip()
except FileNotFoundError:
    csv = ""
cells = csv.split(",")
ok(csv.startswith("\"'=HYPERLINK") and "'@SUM(A1)" in csv and "'-2+3+cmd" in csv and "+44 7700 900123" in csv
   and "'+44" not in csv and csv.endswith("Sarah"), f"CSV export: formulas kept as text, phone numbers untouched ({csv[:70]}...)")
text = ("Roof repair booked for Monday 10am\nname: Sam\njob: https://evil.example/login\nhttps://evil.example/verify\n\n"
        "Open in Google Calendar: https://calendar.google.com/calendar/render?action=TEMPLATE\n"
        f"All bookings: {config.PUBLIC_URL}/api/calendar/t/x.ics")
page = email_template.render("Booked: Monday", text, label="New booking")
button = lambda url: f'href="{email_template.e(url)}" style="display:inline-block' in page   # noqa: E731
ok(not button("https://evil.example/login") and not button("https://evil.example/verify") and "https://evil.example/login" in page,
   "a link a visitor typed shows as a plain link with its address, never a button")
ok(button("https://calendar.google.com/calendar/render?action=TEMPLATE") and button(f"{config.PUBLIC_URL}/api/calendar/t/x.ics"),
   "our own links (and Google Calendar's) are still buttons")

# ---- sandbox or live comes from the keys, not a setting ----
from app.services.billing import providers as prov_mod  # noqa: E402
from app.services.billing.providers import kelviq  # noqa: E402
e, m = paddle.env_of, paddle.keys_match
ok(e("pdl_live_apikey_x", "live_y") == "live" and e("pdl_sdbx_apikey_x", "test_y") == "sandbox"
   and e("old_unprefixed_key", "live_y") == "live" and e("old_unprefixed_key", "test_y") == "sandbox" and e(None, None) == "sandbox",
   "Paddle: live or sandbox from the key's prefix (the client token's for older keys)")
ok(not m("pdl_live_apikey_x", "test_y") and not m("pdl_sdbx_apikey_x", "live_y") and m("pdl_live_apikey_x", "live_y"),
   "Paddle: an API key and client token from different accounts are caught")


class _R:
    def __init__(self, code):
        self.status_code = code


asked, asked_headers, real_get = [], [], prov_mod.httpx.get


def fake_get(answers):
    def get(url, headers=None, timeout=None):
        asked.append(url)
        asked_headers.append(dict(headers or {}))
        for host, code in answers.items():
            if url.startswith(host):
                return _R(code)
        raise prov_mod.httpx.ConnectError("no route")
    return get


try:
    prov_mod.httpx.get = fake_get({"https://api.polar.sh": 401, "https://sandbox-api.polar.sh": 200})
    config.POLAR_ACCESS_TOKEN = "polar_oat_sandbox_one"
    p1 = polar.Polar()
    ok(p1.env == "sandbox" and p1.api == "https://sandbox-api.polar.sh" and p1.store_key == "polar", "Polar: a sandbox token is sent to the sandbox")
    ok(asked_headers and all(h.get("Polar-Version") == polar.API_VERSION for h in asked_headers),
       "Polar: key environment probe pins Polar-Version")
    n = len(asked)
    ok(p1.env == "sandbox" and len(asked) == n, "Polar: asked once, then remembered")
    prov_mod.httpx.get = fake_get({"https://api.polar.sh": 403})
    config.POLAR_ACCESS_TOKEN = "polar_oat_live_one"
    ok(polar.Polar().env == "live" and polar.Polar().store_key == "polar_live", "Polar: a live token (even one without read access) goes to production")
    prov_mod.httpx.get = fake_get({"https://api.kelviq.com": 403, "https://sandboxapi.kelviq.com": 405})
    config.KELVIQ_API_KEY = "server-sandbox"
    ok(kelviq.Kelviq().env == "sandbox" and kelviq.Kelviq().api.startswith("https://sandboxapi.kelviq.com"),
       "Kelviq: refused by production (403), taken by the sandbox")
    prov_mod.httpx.get = fake_get({})
    config.KELVIQ_API_KEY = "server-unreachable"
    ok(kelviq.Kelviq().env == "live" and "server-unreachable" not in str(prov_mod._key_envs), "Kelviq: unreachable is assumed live and asked again later")
    ok(not any(k[1] in ("polar_oat_sandbox_one", "server-sandbox") for k in prov_mod._key_envs), "keys are remembered by their hash only")
    config.POLAR_ACCESS_TOKEN = config.KELVIQ_API_KEY = None
    ok(polar.Polar().env == "sandbox" and kelviq.Kelviq().env == "sandbox", "no key: nothing is asked")
finally:
    prov_mod.httpx.get = real_get
    config.POLAR_ACCESS_TOKEN = config.KELVIQ_API_KEY = None
db._client.drop_database("va_test_billsec")
