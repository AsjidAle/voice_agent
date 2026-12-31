"""Settings, all from environment variables with local-dev defaults."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
MODELS_DIR = ROOT / "models"
# uploads, cloned voices, pre-recorded audio and backups. On a server, point it at a disk that outlives the machine
# (e.g. DATA_DIR=/srv/reyoz/data on its own volume)
DATA_DIR = Path(os.environ.get("DATA_DIR") or ROOT / "data")
STATIC_DIR = ROOT / "static"

MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.environ.get("MONGO_DB", "voice_agent")

PORT = int(os.environ.get("PORT", "3200"))
PUBLIC_URL = os.environ.get("PUBLIC_URL", f"http://localhost:{PORT}")
# Where websites load the chat widget from, and where everything it does goes (chat, voice, calls, its audio and logos):
# its own subdomain (https://agent.reyoz.com), so widget traffic is apart from the website and dashboard. On that
# address the app answers only the widget's routes (app/middleware.py, WidgetHostOnly). Unset: the app's own address.
# Snippets installed with the app's address keep working there.
WIDGET_URL = (os.environ.get("WIDGET_URL") or PUBLIC_URL).strip().rstrip("/")

# Platform brand and legal details: shown as "Powered by" in every widget and filled into the site and the legal pages
# (app/api/pages.py). Fixed here, not in .env: they're the same on every server, and a change is a code change that
# shows up in review (docs/email-routing.md lists where each address appears).
BRAND_NAME = "Reyoz"
BRAND_URL = "https://reyoz.com"                 # marketing site; the widget links here
SUPPORT_EMAIL = "support@reyoz.com"
PRIVACY_EMAIL = "support@reyoz.com"             # privacy and data requests
BILLING_EMAIL = "billing@reyoz.com"
INFO_EMAIL = "info@reyoz.com"
HELLO_EMAIL = "hello@reyoz.com"
LEGAL_ENTITY = "Reyoz"                          # registered company name
# The brand's own pages elsewhere (LinkedIn, X, YouTube, Crunchbase...), full https URLs. Listed as "sameAs" in the home
# page's structured data: how Google learns that the LinkedIn page and reyoz.com are the same Reyoz.
SOCIAL_PROFILES: list[str] = ["https://www.linkedin.com/company/reyoz", "https://www.linkedin.com/showcase/reyoz-official"]
# One sentence that says what the brand is, the same everywhere (home page, /about, structured data, /llms.txt), so search
# engines and AI answers read "Reyoz" as this product.
BRAND_DEFINITION = ("Reyoz lets visitors chat or call from your website. AI answers first, qualifies leads and can "
                    "connect them to your team, book a visit or take a message.")
LEGAL_ADDRESS = ""                              # registered office address
LEGAL_JURISDICTION = "England and Wales"
LEGAL_OPERATOR = "Asjid Ali, sole proprietor, Pakistan"   # who runs the brand; shown in the footer and legal pages
# Our own assistant on our public pages (home, industries, blog, legal): a business on the platform like any other,
# whose Install page gives both values. Public by design (they're in the page). The widget only loads while that
# business is in this database (app/site_snapshot.py), so development and tests show the demo instead. Set to ""
# for none; on the home page it takes the demo's place in the corner (widget.js runs once a page).
SITE_AGENT_KEY = os.environ.get("SITE_AGENT_KEY", "pk_dilinqgjyguOg2Q_gp9Y7uUi").strip()
SITE_VERIFY_TOKEN = os.environ.get("SITE_VERIFY_TOKEN", "va-verify-IFxTz7e0jQz5OENv").strip()   # its website check

# llama.cpp server (OpenAI-compatible). The agent works without it: strict mode never calls it,
# and ingestion falls back to rules-only extraction.
LLM_URL = os.environ.get("LLM_URL", "http://127.0.0.1:8081/v1")
LLM_MODEL = os.environ.get("LLM_MODEL", "qwen3-4b")
LLM_TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "30"))
# On a call, the local AI's pick of which known question an unmatched message is (questions.py route_by_llm) costs
# 3 to 4 seconds of silence on a CPU, most often to end in "I don't have that". So on calls it is only asked when
# something it knows is really close in meaning (ROUTE_MIN_CALL; chat asks from 0.72), and the roofing "restate the
# question" step (rethink) is skipped. LLM_ROUTE_ON_CALLS=1 makes calls behave like chat (a faster machine).
LLM_ROUTE_ON_CALLS = os.environ.get("LLM_ROUTE_ON_CALLS", "0") == "1"
ROUTE_MIN_CALL = float(os.environ.get("ROUTE_MIN_CALL", "0.79"))

EMBED_MODEL = os.environ.get("EMBED_MODEL", "BAAI/bge-small-en-v1.5")

# Retrieval thresholds (cosine similarity, bge-small). Tuned in Phase 0, see docs.
BANK_MATCH_MIN = float(os.environ.get("BANK_MATCH_MIN", "0.86"))   # Answer Bank: strong match
CHUNK_MATCH_MIN = float(os.environ.get("CHUNK_MATCH_MIN", "0.62"))  # below this, don't ask the LLM

# Read the whole site; this is only a safety cap so a huge site (or a link trap) can't crawl forever.
CRAWL_MAX_PAGES = int(os.environ.get("CRAWL_MAX_PAGES", "1000"))
CRAWL_DELAY_S = float(os.environ.get("CRAWL_DELAY_S", "0.5"))
CRAWL_USER_AGENT = os.environ.get("CRAWL_USER_AGENT", "VoiceAgentBot/0.1 (+site owner requested this crawl)")

KOKORO_MODEL = MODELS_DIR / "kokoro-v1.0.onnx"
KOKORO_VOICES = MODELS_DIR / "voices-v1.0.bin"
# English-only v2: more accurate on names and postcodes than multilingual v3, and never drifts into another
# language on noise. Set STT_MODEL=nemo-parakeet-tdt-0.6b-v3 for non-English businesses.
STT_MODEL = os.environ.get("STT_MODEL", "nemo-parakeet-tdt-0.6b-v2")

# Notifications. Unset means log-only (the message is stored in `outbox` and printed).
SMTP_URL = os.environ.get("SMTP_URL")          # smtp://user:pass@host:587 (encode @ in the login as %40)
BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "")   # xkeysib-...: send by HTTPS instead of SMTP
SMTP_FROM = os.environ.get("SMTP_FROM", "noreply@reyoz.com")    # verified sender address, e.g. noreply@reyoz.com
# Resend: a second mail service with its own allowance. Alerts (leads, call messages, hand-overs) go out through it
# as notify@reyoz.com, while sign-in codes go through Brevo; each falls back to the other.
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")   # re_...
RESEND_FROM = os.environ.get("RESEND_FROM", "notify@reyoz.com")   # an address on the domain verified in Resend
SMS_PROVIDER = os.environ.get("SMS_PROVIDER")  # e.g. "twilio"; not implemented yet, log-only

# Phone numbers (app/voice/twilio.py, docs/handover.md). Unset: no phone calls; everything else works.
TWILIO_ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN")
SIGNALWIRE_SPACE_URL = os.environ.get("SIGNALWIRE_SPACE_URL")
SIGNALWIRE_PROJECT_ID = os.environ.get("SIGNALWIRE_PROJECT_ID")
SIGNALWIRE_API_TOKEN = os.environ.get("SIGNALWIRE_API_TOKEN")
SIGNALWIRE_SIGNING_KEY = os.environ.get("SIGNALWIRE_SIGNING_KEY")

# Live calls are premium; while testing every plan gets them. Set to 0 to require plan == "premium".
CALL_FOR_ALL_PLANS = os.environ.get("CALL_FOR_ALL_PLANS", "1") == "1"

# Security (app/security.py)
DEV_MODE = os.environ.get("DEV_MODE", "1" if PUBLIC_URL.startswith("http://localhost") else "0") == "1"
ALLOW_LOCALHOST = os.environ.get("ALLOW_LOCALHOST", "1" if DEV_MODE else "0") == "1"  # widget on localhost pages
# testing on your own machine: no rate limits, daily caps or call-minute limits for requests from this computer
# (127.0.0.1 / ::1). Needs DEV_MODE too, so it can't switch the limits off for real visitors on a server.
LOCAL_TESTING = DEV_MODE and os.environ.get("LOCAL_TESTING", "0") == "1"
ALLOW_PRIVATE_FETCH = os.environ.get("ALLOW_PRIVATE_FETCH", "0") == "1"  # let the crawler reach private IPs (never in prod)
TRUST_PROXY = os.environ.get("TRUST_PROXY", "0") == "1"   # read the client IP from X-Forwarded-For (behind Caddy/nginx)
# behind a CDN that always sets its own client-IP header (Cloudflare: cf-connecting-ip), name it here; otherwise the
# rightmost X-Forwarded-For hop that isn't private or in TRUSTED_PROXIES (comma-separated CIDRs) is the client
CLIENT_IP_HEADER = os.environ.get("CLIENT_IP_HEADER", "").strip().lower()
TRUSTED_PROXIES = [x for x in os.environ.get("TRUSTED_PROXIES", "").split(",") if x.strip()]
SESSION_SECRET = os.environ.get("SESSION_SECRET")         # unset: random, kept in DATA_DIR/.session_secret
PUBLIC_SIGNUP = os.environ.get("PUBLIC_SIGNUP", "1" if DEV_MODE else "0") == "1"  # off: sign-up needs ADMIN_BOOTSTRAP_TOKEN

ADMIN_BOOTSTRAP_TOKEN = os.environ.get("ADMIN_BOOTSTRAP_TOKEN")  # required to create tenants when PUBLIC_SIGNUP is off

# Billing (app/billing). manual = no payments: plans activate straight away (local
# testing, enterprise invoicing). Keys are read here only and never logged or returned.
BILLING_PROVIDER = os.environ.get("BILLING_PROVIDER", "manual").strip().lower()   # stripe | paddle | polar | manual
STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY")
STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET")
PADDLE_API_KEY = os.environ.get("PADDLE_API_KEY")
PADDLE_WEBHOOK_SECRET = os.environ.get("PADDLE_WEBHOOK_SECRET")
PADDLE_CLIENT_TOKEN = os.environ.get("PADDLE_CLIENT_TOKEN")   # test_... / live_...: for Paddle.js on /pay (safe in a browser)
POLAR_ACCESS_TOKEN = os.environ.get("POLAR_ACCESS_TOKEN")        # organization access token (polar_oat_...)
POLAR_WEBHOOK_SECRET = os.environ.get("POLAR_WEBHOOK_SECRET")    # the webhook endpoint's secret (whsec_...)
# Sandbox or live isn't a setting: each provider's sandbox is a separate account with its own keys, and the keys say
# which one they belong to (Paddle by their prefix; Polar and Kelviq by which API accepts them, asked once:
# app/billing/providers/__init__.py key_env).
# Voice cloning (the owner's own voice): kept in the code for later, off until VOICE_CLONE_ENABLED=1. While off it isn't
# sold, shown or usable; businesses choose from the stock voices, and any business that had a cloned voice uses the default.
VOICE_CLONE_ENABLED = os.environ.get("VOICE_CLONE_ENABLED", "0").strip().lower() in ("1", "true", "yes", "on")
KELVIQ_API_KEY = os.environ.get("KELVIQ_API_KEY")                # the server API key (sandbox and production keys differ)
KELVIQ_WEBHOOK_SECRET = os.environ.get("KELVIQ_WEBHOOK_SECRET")  # the webhook endpoint's signing secret (kq_whsec_...)

# Google Calendar integration (OAuth 2.0, app/google_calendar.py)
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()

# Google Places API (Text Search) key for finding businesses to add to call campaigns. The platform admin can also
# save one in Call campaigns; a saved key wins over this one.
GOOGLE_PLACES_API_KEY = os.environ.get("GOOGLE_PLACES_API_KEY", "").strip()

DATA_DIR.mkdir(parents=True, exist_ok=True)
