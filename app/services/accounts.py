"""People and organizations: users, their memberships of businesses (tenants) with a role, login
sessions, and the platform admins who run the SaaS.

A business (tenant) is an organization. Small teams are the norm, so a business starts with just its
owner; adding more people is switched on by the owner (tenant.team.multi_user), never automatically.

Roles, highest first:
  owner    everything, and the only role that can delete
  manager  create and update
  rep      create only (plus working their leads: notes)
The legacy dashboard key (sk_...) acts as the owner, so existing businesses keep working.

Collections (see also app/models.py):
  users        {_id "u_...", email (lowercase, unique), name, password_hash, platform_admin: bool,
                created_at, last_login_at, disabled: bool}
  memberships  {_id "m_...", tenant_id, user_id, role, created_at, invited_by}  unique (tenant_id, user_id)
  sessions     {_id sha256(token), user_id, tenant_id|None, created_at, expires_at}   token "us_..."
"""
import hashlib
import hmac
import os
import re
import secrets
from datetime import timedelta

from fastapi import HTTPException

from app.utils import config
from app.models import db

ROLES = ("rep", "manager", "owner")          # low -> high
SESSION_DAYS = 30
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

users = db.db.users
memberships = db.db.memberships
sessions = db.db.sessions
password_resets = db.db.password_resets   # {_id: sha256(token), user_id, expires_at}; one-time
# Reset emails asked for, per email address and per client address: {_id: "email:<sha256>" | "ip:<addr>", sent: [datetime],
# expires_at}. In the database, so the limits hold across restarts and workers (see reset_slot).
reset_requests = db.db.reset_requests
RESET_EMAIL_LIMITS = ((timedelta(minutes=1), 1), (timedelta(hours=1), 3), (timedelta(days=1), 6))
RESET_IP_LIMITS = ((timedelta(hours=1), 20), (timedelta(days=1), 60))
email_codes = db.db.email_codes           # {_id: user_id, code_hash, expires_at, attempts}: confirm the email at sign-up
# A business inviting someone who already has an account: they join only when they accept (never silently, so nobody
# can pull another person's account into their business). {_id, tenant_id, user_id, role, invited_by, created_at,
# expires_at}. Accepting turns it into a membership.
invites = db.db.invites
INVITE_DAYS = 14


def ensure_indexes():
    users.create_index("email", unique=True)
    users.create_index("customer_no", unique=True, sparse=True)
    memberships.create_index([("tenant_id", 1), ("user_id", 1)], unique=True)
    memberships.create_index("user_id")
    sessions.create_index("expires_at", expireAfterSeconds=0)
    password_resets.create_index("expires_at", expireAfterSeconds=0)
    reset_requests.create_index("expires_at", expireAfterSeconds=0)
    email_codes.create_index("expires_at", expireAfterSeconds=0)
    invites.create_index([("tenant_id", 1), ("user_id", 1)], unique=True)
    invites.create_index("user_id")
    invites.create_index("expires_at", expireAfterSeconds=0)
    from app.utils import login_guard
    login_guard.ensure_indexes()


def role_at_least(role, needed):
    return ROLES.index(role) >= ROLES.index(needed)


# ---------- passwords ----------

def hash_password(password):
    salt = os.urandom(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${dk.hex()}"


_dummy_hash = []


def dummy_hash():
    """A real hash to check against when an email has no account, so it takes as long as a real login."""
    if not _dummy_hash:
        _dummy_hash.append(hash_password(secrets.token_hex(16)))
    return _dummy_hash[0]


def check_password(password, stored):
    try:
        _, salt, dk = (stored or "").split("$")
        got = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1, dklen=32)
        return hmac.compare_digest(got.hex(), dk)
    except (ValueError, TypeError):
        return False


LEAKED_MESSAGE = ("This password has appeared in a data breach, so attackers try it first. "
                  "Choose a different one: three or four unrelated words work well.")


def check_new_password(password):
    if len(password or "") < 10:
        raise HTTPException(422, "Use at least 10 characters for the password")
    if len(password) > 128:
        raise HTTPException(422, "Use at most 128 characters for the password")
    from app.utils import password_filter
    if password_filter.is_leaked(password):
        raise HTTPException(422, LEAKED_MESSAGE)


def flag_if_leaked(u, password):
    """At login: a correct password that has since shown up in breach lists must be changed before going on.
    -> the user doc as it now is."""
    from app.utils import password_filter
    if u.get("must_change_password") or not password_filter.is_leaked(password):
        return u
    users.update_one({"_id": u["_id"]}, {"$set": {"must_change_password": True, "password_reason": "leaked"}})
    return {**u, "must_change_password": True, "password_reason": "leaked"}


def normal_email(email):
    email = (email or "").strip().lower()
    if not EMAIL_RE.match(email):
        raise HTTPException(422, "Enter a valid email address")
    return email


def reset_email_key(email):
    return "email:" + hashlib.sha256(email.encode()).hexdigest()


def reset_slot(key, limits):
    """Take one reset-email slot for `key` if every (window, max) in `limits` still has room; else the seconds until
    one opens. Atomic: the check and the record are one update, so requests arriving together can't both slip through.
    A refused request isn't recorded, so someone hammering an address can't keep its owner from resetting for ever."""
    from pymongo.errors import DuplicateKeyError
    now = db.now()
    try:
        reset_requests.update_one({"_id": key}, {"$setOnInsert": {"sent": [], "expires_at": now + timedelta(days=1)}},
                                  upsert=True)
    except DuplicateKeyError:
        pass   # made by a request at the same moment
    room = [{"$lt": [{"$size": {"$filter": {"input": "$sent", "cond": {"$gt": ["$$this", now - w]}}}}, n]}
            for w, n in limits]
    longest, most = max(w for w, _ in limits), max(n for _, n in limits)
    if reset_requests.find_one_and_update(
            {"_id": key, "$expr": {"$and": room}},
            {"$push": {"sent": {"$each": [now], "$slice": -most}}, "$set": {"expires_at": now + longest}}):
        return 0
    sent = sorted((reset_requests.find_one({"_id": key}) or {}).get("sent") or [])
    wait = 60
    for w, n in limits:
        recent = [t for t in sent if t > now - w]
        if len(recent) >= n:
            wait = max(wait, (recent[-n] + w - now).total_seconds())
    return int(wait)


# ---------- users and memberships ----------

def _new_customer_no():
    from app.utils import config
    return f"{(config.BRAND_NAME or 'R')[0].upper()}{secrets.randbelow(9 * 10 ** 8) + 10 ** 8}"


def customer_number(u):
    """The account's customer number ("R482913650"), printed on its emails and quoted to support. Accounts older than
    the number get one the first time it's needed."""
    from pymongo.errors import DuplicateKeyError
    if not u or not u.get("_id"):
        return None
    if u.get("customer_no"):
        return u["customer_no"]
    for _ in range(5):
        try:
            users.update_one({"_id": u["_id"], "customer_no": {"$exists": False}}, {"$set": {"customer_no": _new_customer_no()}})
            break
        except DuplicateKeyError:
            continue
    u["customer_no"] = (users.find_one({"_id": u["_id"]}, {"customer_no": 1}) or {}).get("customer_no")
    return u["customer_no"]


def create_user(email, password=None, name="", platform_admin=False):
    """-> user doc. A user created without a password gets a one-time password the caller shows once
    (there may be no email server); it's returned as user["temp_password"] and not stored in clear."""
    email = normal_email(email)
    if users.find_one({"email": email}):
        raise HTTPException(409, "There's already an account with that email")
    temp = None
    if password is None:
        temp = "-".join(secrets.token_urlsafe(4) for _ in range(3))
        password = temp
    else:
        check_new_password(password)
    doc = {"_id": db.new_id("u"), "email": email, "name": (name or "").strip()[:80],
           "password_hash": hash_password(password), "platform_admin": bool(platform_admin),
           "must_change_password": temp is not None, "created_at": db.now(), "last_login_at": None, "disabled": False}
    users.insert_one(doc)
    customer_number(doc)
    if temp:
        doc["temp_password"] = temp
    return doc


def create_user_for(email, name, access, password=None, require_change=True):
    """An account made by a platform admin. access:
         "set"   the admin chose the password (hands it over); require_change: they pick their own at first login
         "temp"  a random one-time password, shown once
         "email" no password to hand over: they get an email link to set their own (valid SETUP_LINK_DAYS)
    No email code (OTP) is asked for: the admin vouches for the address. -> (user, {"temp_password"?, "link"?})."""
    if access == "set":
        if not password:
            raise HTTPException(422, "Enter a password for them, or choose another option")
        u = create_user(email, password, name=name)
        users.update_one({"_id": u["_id"]}, {"$set": {"must_change_password": bool(require_change)}})
        u["must_change_password"] = bool(require_change)
        extra = {}
    elif access == "email":
        u = create_user(email, secrets.token_urlsafe(24), name=name)
        extra = {"link": password_setup_link(u)}
    else:
        u = create_user(email, None, name=name)
        extra = {"temp_password": u.pop("temp_password", None)}
    users.update_one({"_id": u["_id"]}, {"$set": {"email_verified": True, "created_by_admin": True}})
    return u, extra


SETUP_LINK_DAYS = 7


def password_setup_link(u, days=SETUP_LINK_DAYS):
    """A one-time link to choose a password (the reset page), valid for `days`. -> the link."""
    token = secrets.token_urlsafe(32)
    password_resets.delete_many({"user_id": u["_id"]})
    password_resets.insert_one({"_id": hashlib.sha256(token.encode()).hexdigest(), "user_id": u["_id"],
                                "expires_at": db.now() + timedelta(days=days)})
    return f"{config.PUBLIC_URL.rstrip('/')}/reset#{token}"


def invite_existing(tenant_id, user_id, role, invited_by=None):
    """Invite someone who already has an account; they join when they accept (accept_invite). -> the invite."""
    if role not in ROLES:
        raise HTTPException(422, "Unknown role")
    if memberships.find_one({"tenant_id": tenant_id, "user_id": user_id}):
        raise HTTPException(409, "That person is already in this business")
    now = db.now()
    invites.update_one({"tenant_id": tenant_id, "user_id": user_id},
                       {"$set": {"role": role, "invited_by": invited_by, "created_at": now,
                                 "expires_at": now + timedelta(days=INVITE_DAYS)},
                        "$setOnInsert": {"_id": db.new_id("inv")}}, upsert=True)
    return invites.find_one({"tenant_id": tenant_id, "user_id": user_id})


def invites_for(user_id):
    """-> [{id, tenant_id, name, role, invited_by, created_at}]: invitations waiting for this person."""
    rows = list(invites.find({"user_id": user_id, "expires_at": {"$gt": db.now()}}).sort("created_at", -1))
    names = {t["_id"]: t.get("name") for t in db.tenants.find(
        {"_id": {"$in": [r["tenant_id"] for r in rows]}, "deletion": {"$exists": False}}, {"name": 1})}
    who = {u["_id"]: u.get("name") or u["email"] for u in users.find(
        {"_id": {"$in": [r.get("invited_by") for r in rows if r.get("invited_by")]}}, {"name": 1, "email": 1})}
    return [{"id": r["_id"], "tenant_id": r["tenant_id"], "name": names[r["tenant_id"]] or "A business", "role": r["role"],
             "invited_by": who.get(r.get("invited_by")), "created_at": r["created_at"].isoformat()}
            for r in rows if r["tenant_id"] in names]


def accept_invite(invite_id, user_id):
    """Join the business. -> its tenant id."""
    inv = invites.find_one_and_delete({"_id": invite_id, "user_id": user_id, "expires_at": {"$gt": db.now()}})
    if not inv or not db.tenants.find_one({"_id": inv["tenant_id"], "deletion": {"$exists": False}}, {"_id": 1}):
        raise HTTPException(404, "That invitation isn't there any more")
    if not memberships.find_one({"tenant_id": inv["tenant_id"], "user_id": user_id}):
        add_member(inv["tenant_id"], user_id, inv["role"], invited_by=inv.get("invited_by"))
    return inv["tenant_id"]


def decline_invite(invite_id, user_id):
    invites.delete_one({"_id": invite_id, "user_id": user_id})


def add_member(tenant_id, user_id, role, invited_by=None):
    if role not in ROLES:
        raise HTTPException(422, "Unknown role")
    doc = {"_id": db.new_id("m"), "tenant_id": tenant_id, "user_id": user_id, "role": role,
           "created_at": db.now(), "invited_by": invited_by}
    try:
        memberships.insert_one(doc)
    except Exception:
        raise HTTPException(409, "That person is already in this business")
    return doc


def orgs_for(user_id):
    """-> [{tenant_id, name, role}] for the businesses this user belongs to."""
    ms = list(memberships.find({"user_id": user_id}))
    names = {t["_id"]: t.get("name") for t in db.tenants.find({"_id": {"$in": [m["tenant_id"] for m in ms]}}, {"name": 1})}
    return [{"tenant_id": m["tenant_id"], "name": names.get(m["tenant_id"]) or "Business", "role": m["role"]}
            for m in ms if m["tenant_id"] in names]


def public_user(u):
    return {"id": u["_id"], "email": u["email"], "name": u.get("name") or "", "platform_admin": bool(u.get("platform_admin")),
            "two_factor": bool(u.get("totp_sealed")),
            "must_change_password": bool(u.get("must_change_password")),
            "password_reason": (u.get("password_reason") or "temporary") if u.get("must_change_password") else None,
            "email_verified": email_verified(u), "customer_number": u.get("customer_no")}


# ---------- confirming the email (new sign-ups) ----------

CODE_MINUTES, CODE_TRIES = 30, 5


def email_verified(u):
    """Only sign-ups made after this existed start unconfirmed; older and invited accounts count as confirmed."""
    return u.get("email_verified", True) is not False


def _code_hash(user_id, code):
    return hashlib.sha256(f"{user_id}:{code}".encode()).hexdigest()


def prepare_email_code(u):
    """Generate a fresh 6-digit verification code and store its hash in the database.
    Returns the plain code so it can be dispatched via background email task."""
    code = f"{secrets.randbelow(10 ** 6):06d}"
    email_codes.replace_one({"_id": u["_id"]}, {"_id": u["_id"], "code_hash": _code_hash(u["_id"], code), "attempts": 0,
                                                "expires_at": db.now() + timedelta(minutes=CODE_MINUTES)}, upsert=True)
    return code


def dispatch_email_code(u, tenant_id, code):
    """Dispatch the verification code email to the user (runs outside the request lifecycle)."""
    from app.utils import config, email_template
    from app.services import notify
    try:
        name = (u.get("name") or "").split(" ")[0]
        notify.send({"_id": tenant_id}, "email", u["email"], f"Your {config.BRAND_NAME} verification code is {code}",
                    f"Hi{' ' + name if name else ''},\n\nYour {config.BRAND_NAME} verification code is: {code}\n\n"
                    f"It works for {CODE_MINUTES} minutes. If you didn't sign up for {config.BRAND_NAME}, you can ignore this email.\n\n"
                    f"{config.BRAND_NAME}", html=email_template.verification(name, code, CODE_MINUTES, number=customer_number(u)), kind="account")
    except Exception as e:
        import logging
        logging.getLogger(__name__).exception("Failed to dispatch verification email to %s: %s", u.get("email"), e)


def send_email_code(u, tenant_id=None, background_tasks=None, sync=False):
    """Email a fresh 6-digit code (replaces any earlier one).
    Separates email sending out of the request lifecycle:
    - If background_tasks (FastAPI BackgroundTasks) is provided, scheduling runs post-response.
    - If sync=True, runs synchronously.
    - Otherwise, runs in a detached daemon background thread so the HTTP response is never blocked."""
    code = prepare_email_code(u)
    if sync:
        dispatch_email_code(u, tenant_id, code)
    elif background_tasks is not None:
        background_tasks.add_task(dispatch_email_code, u, tenant_id, code)
    else:
        import threading
        threading.Thread(target=dispatch_email_code, args=(u, tenant_id, code), daemon=True).start()
    return code


def check_email_code(u, code):
    """-> True and marks the email confirmed, or raises with a plain reason. Each try is counted before the code is
    compared (so parallel requests can't get more than CODE_TRIES per code), and wrong codes are capped per account
    per day however many new codes are sent (login_guard "code")."""
    from app.utils import login_guard
    key = "code:" + u["_id"]
    login_guard.check(key, what="codes")
    doc = email_codes.find_one_and_update({"_id": u["_id"], "attempts": {"$lt": CODE_TRIES}, "expires_at": {"$gt": db.now()}},
                                          {"$inc": {"attempts": 1}})
    if not doc:
        left = email_codes.find_one({"_id": u["_id"]})
        if not left or left["expires_at"] < db.now():
            raise HTTPException(400, "That code has expired. Send a new one.")
        raise HTTPException(429, "Too many wrong codes. Send a new one.")
    if not hmac.compare_digest(doc["code_hash"], _code_hash(u["_id"], (code or "").strip().replace(" ", ""))):
        login_guard.failed(key)
        raise HTTPException(400, "That code isn't right. Check the email and try again.")
    if not email_codes.delete_one({"_id": u["_id"], "code_hash": doc["code_hash"]}).deleted_count:
        raise HTTPException(400, "That code has expired. Send a new one.")   # replaced by a newer one meanwhile
    users.update_one({"_id": u["_id"]}, {"$set": {"email_verified": True, "email_verified_at": db.now()}})
    return True


# ---------- sessions ----------

def new_session(user_id, tenant_id=None, hours=None, **extra):
    """A sign-in token (only its hash is stored). hours: a shorter life than SESSION_DAYS; extra: more fields on the
    session (impersonated_by, ...)."""
    token = "us_" + secrets.token_urlsafe(32)
    life = timedelta(hours=hours) if hours else timedelta(days=SESSION_DAYS)
    sessions.insert_one({"_id": hashlib.sha256(token.encode()).hexdigest(), "user_id": user_id, "tenant_id": tenant_id,
                         "created_at": db.now(), "expires_at": db.now() + life, **extra})
    return token


def session_for(token):
    if not token or not token.startswith("us_"):
        return None
    s = sessions.find_one({"_id": hashlib.sha256(token.encode()).hexdigest()})
    if not s or s["expires_at"] < db.now():
        return None
    return s


def end_session(token):
    if token and token.startswith("us_"):
        sessions.delete_one({"_id": hashlib.sha256(token.encode()).hexdigest()})


def end_all_sessions(user_id):
    sessions.delete_many({"user_id": user_id})


# ---------- platform admins ----------

def platform_owner_email():
    """The main platform admin: the account in PLATFORM_ADMIN_EMAIL (bootstrap_platform_admin). Other platform admins
    (someone given access for a while) never see it in the users list and can't change it: not its password, name,
    access or memberships, and they can't view a business as it. "" when unset: then nobody is set apart."""
    return (os.environ.get("PLATFORM_ADMIN_EMAIL") or "").strip().lower()


def is_platform_owner(user_or_id):
    """True for the main platform admin's account (a user doc or a user id)."""
    owner = platform_owner_email()
    if not owner or not user_or_id:
        return False
    u = user_or_id if isinstance(user_or_id, dict) else users.find_one({"_id": user_or_id}, {"email": 1})
    return bool(u) and (u.get("email") or "").lower() == owner


def bootstrap_platform_admin():
    """Create (or promote) the platform admin from PLATFORM_ADMIN_EMAIL / PLATFORM_ADMIN_PASSWORD on startup."""
    email, password = os.environ.get("PLATFORM_ADMIN_EMAIL"), os.environ.get("PLATFORM_ADMIN_PASSWORD")
    if not email or not password:
        return
    email = email.strip().lower()
    u = users.find_one({"email": email})
    if u:
        if not u.get("platform_admin"):
            users.update_one({"_id": u["_id"]}, {"$set": {"platform_admin": True}})
    else:
        try:
            create_user(email, password, name="Platform admin", platform_admin=True)
        except HTTPException as e:   # e.g. a leaked or short PLATFORM_ADMIN_PASSWORD: don't stop the app
            print(f"[accounts] platform admin not created: {e.detail} Set a different PLATFORM_ADMIN_PASSWORD and restart.")


# ---------- authentication & session workflows ----------

RESET_MINUTES = 60


def _reset_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _wait_words(seconds):
    mins = max(1, -(-int(seconds) // 60))
    if mins < 120:
        return f"{mins} minute{'s' if mins != 1 else ''}"
    return f"{round(mins / 60)} hours"


def _ensure_not_impersonating(session, message="Not while viewing as a business"):
    if (session or {}).get("impersonated_by"):
        raise HTTPException(403, message)


def session_view(user, tenant_id):
    orgs = orgs_for(user["_id"])
    role = next((o["role"] for o in orgs if o["tenant_id"] == tenant_id), None)

    return {
        "user": public_user(user),
        "orgs": orgs,
        "tenant_id": tenant_id,
        "invites": invites_for(user["_id"]),
        "role": role,
    }


def login(email_raw, password, client_ip):
    from app.utils import login_guard

    email = (email_raw or "").strip().lower()
    keys = (login_guard.account_key(email), login_guard.address_key(client_ip))
    login_guard.check(*keys)  # check before password so a locked account stays locked

    user = users.find_one({"email": email})
    stored_hash = (user or {}).get("password_hash") or dummy_hash()
    password_ok = check_password(password, stored_hash)

    if not user or user.get("disabled") or not password_ok:
        login_guard.failed(*keys)
        raise HTTPException(401, "Wrong email or password")

    login_guard.cleared(keys[0])
    user = flag_if_leaked(user, password)

    orgs = orgs_for(user["_id"])
    tenant_id = orgs[0]["tenant_id"] if orgs else None
    users.update_one({"_id": user["_id"]}, {"$set": {"last_login_at": db.now()}})

    return {
        "token": new_session(user["_id"], tenant_id),
        **session_view(user, tenant_id),
    }


def logout(authorization):
    token = (authorization or "").removeprefix("Bearer ").strip()
    end_session(token)
    return {"ok": True}


def accept_invite_session(invite_id, user, session):
    _ensure_not_impersonating(session)
    tenant_id = accept_invite(invite_id, user["_id"])
    sessions.update_one({"_id": session["_id"]}, {"$set": {"tenant_id": tenant_id}})
    return session_view(user, tenant_id)


def decline_invite_session(invite_id, user, session):
    _ensure_not_impersonating(session)
    decline_invite(invite_id, user["_id"])
    return {"invites": invites_for(user["_id"])}


def start_two_factor_setup(user, session):
    from app.utils import twofa

    _ensure_not_impersonating(session)
    return twofa.start_setup(user)


def finish_two_factor_setup(user, session, email_code, totp_code):
    from app.utils import twofa

    _ensure_not_impersonating(session)
    twofa.finish_setup(user, session, email_code, totp_code)
    return {"ok": True}


def verify_two_factor(user, session, totp_code):
    from app.utils import twofa

    _ensure_not_impersonating(session)
    twofa.verify(user, session, totp_code)
    return {"ok": True}


def switch_tenant(user, session, tenant_id):
    _ensure_not_impersonating(
        session,
        "Stop viewing as this business first, then open another one from the platform admin.",
    )
    if not memberships.find_one({"tenant_id": tenant_id, "user_id": user["_id"]}):
        raise HTTPException(403, "You're not part of that business")

    sessions.update_one({"_id": session["_id"]}, {"$set": {"tenant_id": tenant_id}})
    return session_view(user, tenant_id)


def change_password(user, session, current_password, new_password):
    _ensure_not_impersonating(session, "You're viewing as this person: you can't change their password.")

    if not user.get("must_change_password") and not check_password(current_password, user.get("password_hash")):
        raise HTTPException(403, "Your current password isn't right")

    check_new_password(new_password)
    if check_password(new_password, user.get("password_hash")):
        raise HTTPException(422, "Choose a password you haven't used here before")

    users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {"password_hash": hash_password(new_password), "must_change_password": False},
            "$unset": {"password_reason": ""},
        },
    )
    # log out every other device so stolen sessions are invalidated
    ended = sessions.delete_many({"user_id": user["_id"], "_id": {"$ne": session["_id"]}}).deleted_count
    return {"ok": True, "other_sessions_ended": ended}


def verify_email_code(user, code):
    from app.utils import security

    if not security.limiter.allow(f"verify:{user['_id']}", 10):
        raise HTTPException(429, "Too many attempts. Try again in a minute.")

    check_email_code(user, code)
    return {"ok": True}


def resend_email_code(user, session, client_ip, background_tasks=None):
    from app.utils import security

    if email_verified(user):
        return {"ok": True, "already": True}

    allowed_user = security.limiter.allow(f"verify-send:{user['_id']}", 1)
    allowed_ip = security.limiter.allow(f"verify-send-ip:{client_ip}", 5)
    if not allowed_user or not allowed_ip:
        raise HTTPException(429, "Wait a minute before asking for another code.")

    send_email_code(user, session.get("tenant_id"), background_tasks=background_tasks)
    return {"ok": True}


def _send_reset_link(email):
    """If the email has an active account, replace any pending reset link and email the new one."""
    from app.services import notify
    from app.utils import email_template

    user = users.find_one({"email": email})
    if not user or user.get("disabled"):
        return

    token = secrets.token_urlsafe(32)
    password_resets.delete_many({"user_id": user["_id"]})
    password_resets.insert_one({
        "_id": _reset_hash(token),
        "user_id": user["_id"],
        "expires_at": db.now() + timedelta(minutes=RESET_MINUTES),
    })

    link = f"{config.PUBLIC_URL.rstrip('/')}/reset#{token}"
    orgs = orgs_for(user["_id"])
    tenant_id = orgs[0]["tenant_id"] if orgs else None
    first_name = (user.get("name") or "").split(" ")[0]
    greeting = f"Hi {first_name}," if first_name else "Hi,"
    body_text = (
        f"{greeting}\n\n"
        f"Someone (hopefully you) asked to reset the password for {user['email']}.\n"
        f"Choose a new password here (the link works once, for {RESET_MINUTES} minutes):\n\n"
        f"{link}\n\n"
        "If you didn't ask for this, you can ignore this email: your password stays the same.\n\n"
        f"{config.BRAND_NAME}"
    )
    html = email_template.password_reset(
        first_name,
        user["email"],
        link,
        RESET_MINUTES,
        number=customer_number(user),
    )

    notify.send(
        {"_id": tenant_id},
        "email",
        user["email"],
        f"Reset your {config.BRAND_NAME} password",
        body_text,
        html=html,
        kind="account",
    )


def request_password_reset(email_raw, client_ip, background_tasks):
    from app.utils import security

    email = normal_email(email_raw or "")
    if not security.unlimited(client_ip):
        if not security.limiter.allow(f"forgot:{client_ip}", 5):
            raise HTTPException(429, "Too many requests. Try again in a minute.")

        ip_wait = reset_slot(f"ip:{client_ip}", RESET_IP_LIMITS)
        if ip_wait:
            raise HTTPException(429, f"Too many reset requests from here. Try again in {_wait_words(ip_wait)}.")

        email_wait = reset_slot(reset_email_key(email), RESET_EMAIL_LIMITS)
        if email_wait:
            raise HTTPException(
                429,
                "A reset link was asked for this email a moment ago. If there's an account, check "
                f"its inbox and spam folder, or ask again in {_wait_words(email_wait)}.",
            )

    background_tasks.add_task(_send_reset_link, email)
    return {"ok": True}


def complete_password_reset(token, new_password, client_ip):
    from app.utils import login_guard, security

    if not security.limiter.allow(f"reset:{client_ip}", 10):
        raise HTTPException(429, "Too many attempts. Try again in a minute.")

    doc = password_resets.find_one_and_delete({"_id": _reset_hash(token)})
    if not doc or doc["expires_at"] < db.now():
        raise HTTPException(400, "This link has expired or was already used. Ask for a new one.")

    user = users.find_one({"_id": doc["user_id"]})
    if not user or user.get("disabled"):
        raise HTTPException(400, "This link has expired or was already used. Ask for a new one.")

    check_new_password(new_password)
    users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "password_hash": hash_password(new_password),
                "must_change_password": False,
                "last_login_at": db.now(),
                "email_verified": True,
            },
            "$unset": {"password_reason": ""},
        },
    )

    end_all_sessions(user["_id"])
    login_guard.cleared(login_guard.account_key(user["email"]))

    orgs = orgs_for(user["_id"])
    tenant_id = orgs[0]["tenant_id"] if orgs else None
    return {
        "token": new_session(user["_id"], tenant_id),
        **session_view(user, tenant_id),
    }


def set_owner_login(tenant, actor_role, email_raw, password, name=""):
    if actor_role != "owner":
        raise HTTPException(403, "Only the business owner can do this.")

    email = normal_email(email_raw)
    user = users.find_one({"email": email})
    if user:
        if not check_password(password, user.get("password_hash")):
            raise HTTPException(409, "That email already has an account. Enter its password to link it.")
    else:
        user = create_user(email, password, name=name)

    if not memberships.find_one({"tenant_id": tenant["_id"], "user_id": user["_id"]}):
        add_member(tenant["_id"], user["_id"], "owner")

    return {"ok": True, "email": email}


# ---------- team management ----------

_ROLE_ORDER = {"owner": 0, "manager": 1, "rep": 2}
_ROLE_DESCRIPTIONS = {
    "owner": "Everything, including deleting things, billing and the team",
    "manager": "Create and change things; can't delete",
    "rep": "Can add answers, try the assistant and work their leads; can't change settings or delete",
}


def team_view(tenant):
    from app.utils.common import out

    ms = list(memberships.find({"tenant_id": tenant["_id"]}))
    user_map = {
        u["_id"]: u
        for u in users.find({"_id": {"$in": [m["user_id"] for m in ms]}})
    }

    members = []
    for m in ms:
        u = user_map.get(m["user_id"])
        if not u:
            continue
        pending = bool(u.get("must_change_password")) and u.get("password_reason") != "leaked"
        members.append({
            "id": m["_id"],
            "user_id": m["user_id"],
            "email": u["email"],
            "name": u.get("name") or "",
            "role": m["role"],
            "joined_at": m["created_at"],
            "last_login_at": u.get("last_login_at"),
            "pending": pending,
        })
    members.sort(key=lambda x: (_ROLE_ORDER[x["role"]], x["email"]))

    inv_rows = list(invites.find({"tenant_id": tenant["_id"], "expires_at": {"$gt": db.now()}}))
    inv_users = {
        u["_id"]: u
        for u in users.find({"_id": {"$in": [i["user_id"] for i in inv_rows]}}, {"email": 1, "name": 1})
    }
    pending_invites = []
    for inv in inv_rows:
        u = inv_users.get(inv["user_id"])
        if not u:
            continue
        pending_invites.append({
            "id": inv["_id"],
            "email": u["email"],
            "name": u.get("name") or "",
            "role": inv["role"],
            "sent_at": inv["created_at"],
        })

    team = tenant.get("team") or {}
    return out({
        "multi_user": bool(team.get("multi_user")),
        "members": members,
        "invites": pending_invites,
        "limit": team.get("seat_limit"),
        "roles": _ROLE_DESCRIPTIONS,
    })


def update_team_settings(tenant, multi_user):
    db.tenants.update_one(
        {"_id": tenant["_id"]},
        {"$set": {"team.multi_user": bool(multi_user), "team.changed_at": db.now()}},
    )
    return team_view(db.tenants.find_one({"_id": tenant["_id"]}))


def invite_team_member(tenant, email_raw, name, role, invited_by):
    team = team_view(tenant)
    if not team["multi_user"]:
        raise HTTPException(409, "Turn on team members first")

    if team["limit"] and len(team["members"]) + len(team["invites"]) >= team["limit"]:
        raise HTTPException(402, f"Your plan includes {team['limit']} users. Upgrade to add more.")

    email = normal_email(email_raw)
    existing = users.find_one({"email": email})
    if existing:
        invite_existing(tenant["_id"], existing["_id"], role, invited_by=invited_by)
        return {
            **team_view(tenant),
            "temp_password": None,
            "email": email,
            "message": "They already have an account: they'll see your invitation when they log in, and join once they accept.",
        }

    created = create_user(email, None, name=name)
    temp_password = created.pop("temp_password", None)
    add_member(tenant["_id"], created["_id"], role, invited_by=invited_by)
    return {
        **team_view(tenant),
        "temp_password": temp_password,
        "email": email,
        "message": "Share the email and this one-time password with them. They'll choose their own when they log in.",
    }


def cancel_team_invite(tenant, invite_id):
    invites.delete_one({"_id": invite_id, "tenant_id": tenant["_id"]})
    return team_view(tenant)


def _membership_for_change(tenant, member_id, impersonated_by=None):
    member = memberships.find_one({"_id": member_id, "tenant_id": tenant["_id"]})
    if not member:
        raise HTTPException(404, "Not found")

    if impersonated_by and is_platform_owner(member["user_id"]) and not is_platform_owner(impersonated_by):
        raise HTTPException(403, "This is the main platform admin's account: only they can change it.")

    return member


def _ensure_not_last_owner(tenant_id, member):
    if member["role"] != "owner":
        return
    if memberships.count_documents({"tenant_id": tenant_id, "role": "owner"}) <= 1:
        raise HTTPException(409, "A business needs at least one owner")


def change_member_role(tenant, member_id, role, impersonated_by=None):
    member = _membership_for_change(tenant, member_id, impersonated_by)
    if role != "owner":
        _ensure_not_last_owner(tenant["_id"], member)

    memberships.update_one({"_id": member_id}, {"$set": {"role": role}})
    return team_view(tenant)


def remove_team_member(tenant, member_id, impersonated_by=None):
    member = _membership_for_change(tenant, member_id, impersonated_by)
    _ensure_not_last_owner(tenant["_id"], member)

    memberships.delete_one({"_id": member_id})
    sessions.delete_many({"user_id": member["user_id"], "tenant_id": tenant["_id"]})
    return team_view(tenant)

