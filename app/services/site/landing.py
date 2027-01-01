"""Public home page ("/") assembly, JSON-LD, and shared widget helpers."""
import os

from fastapi import Request

from app.models import seo_content as sc
from app.resources.css import nav_css
from app.resources.js import landing_js
from app.resources.views import landing as landing_view
from app.services import demo
from app.services.site.landing_assets import AUDIENCE_LD, CASES, FAQ, WORKS_WITH
from app.utils import config, security, site_snapshot

LANDING_JS = landing_js()
LOGO_SVG = landing_view.LOGO_SVG
NAV_CSS = nav_css()
site_nav = landing_view.site_nav

_WIDGET_VERSION = 31
_CURRENCY_SYMBOLS = {"gbp": "£", "usd": "$"}


def _money(cents: int, currency: str) -> str:
    sym = _CURRENCY_SYMBOLS.get((currency or "usd").lower(), "$")
    return f"{sym}{cents / 100:,.0f}" if cents % 100 == 0 else f"{sym}{cents / 100:,.2f}"


def _widget_base() -> str:
    w = (config.WIDGET_URL or "").strip().rstrip("/")
    p = (config.PUBLIC_URL or "").strip().rstrip("/")
    return "" if not w or w == p else w


def _widget_src() -> str:
    base = _widget_base() or (config.PUBLIC_URL or "").strip().rstrip("/")
    return f"{base}/widget.js"


def _widget_tag(key: str, ping: bool = True) -> str:
    return landing_view.widget_tag_html(_widget_base(), _WIDGET_VERSION, key, ping=ping)


def site_widget() -> str:
    key = site_snapshot.get().get("site_key")
    return _widget_tag(key) if key else ""


def organization_ld() -> dict:
    site = config.BRAND_URL.rstrip("/")
    app_url = config.PUBLIC_URL.rstrip("/")
    ld = {
        "@context": "https://schema.org",
        "@type": "Organization",
        "@id": f"{site}/#organization",
        "name": config.BRAND_NAME,
        "url": site,
        "logo": {"@type": "ImageObject", "url": f"{app_url}/site/reyoz-mark-512.png"},
        "description": config.BRAND_DEFINITION,
        "disambiguatingDescription": f"{config.BRAND_NAME} is website chat and call software that connects visitors to a "
                                     "business's own team. It isn't a staffed answering service or call centre.",
        "email": config.HELLO_EMAIL,
    }
    if config.SOCIAL_PROFILES:
        ld["sameAs"] = list(config.SOCIAL_PROFILES)
    return ld


def _plan_extras(plan: dict) -> list[str]:
    lim = plan.get("limits") or {}
    out = []
    if lim.get("messages_per_month"):
        out.append(f"{lim['messages_per_month']:,} messages a month")
    if lim.get("call_minutes_per_month"):
        out.append(f"{lim['call_minutes_per_month']:,} call minutes a month")
    if (lim.get("seats") or 0) > 1:
        out.append(f"Up to {lim['seats']} team members")
    if (lim.get("websites") or 0) > 1:
        out.append(f"Up to {lim['websites']} websites")
    return out


def _currency_for_request(request: Request) -> str:
    country = security.client_country(request)
    if country == "GB":
        return "gbp"
    if country is None and "en-gb" in (request.headers.get("accept-language") or "").lower():
        return "gbp"
    return "usd"


def _home_ld() -> list[dict]:
    app_url = config.PUBLIC_URL.rstrip("/")
    site = config.BRAND_URL.rstrip("/")
    org = organization_ld()
    return [
        org,
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "@id": f"{site}/#website",
            "name": config.BRAND_NAME,
            "url": f"{app_url}/",
            "publisher": {"@id": org["@id"]},
        },
        {
            "@context": "https://schema.org",
            "@type": "WebPage",
            "@id": f"{app_url}/#webpage",
            "name": config.BRAND_NAME,
            "url": f"{app_url}/",
            "isPartOf": {"@id": f"{site}/#website"},
            "mainEntity": {"@id": org["@id"]},
        },
        {
            "@context": "https://schema.org",
            "@type": "SoftwareApplication",
            "name": f"{config.BRAND_NAME} AI Receptionist",
            "applicationCategory": "BusinessApplication",
            "operatingSystem": "Web",
            "description": config.BRAND_DEFINITION,
            "audience": AUDIENCE_LD,
            "provider": {"@id": org["@id"]},
            "brand": {"@id": org["@id"]},
            "url": f"{app_url}/",
        },
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": q,
                    "acceptedAnswer": {"@type": "Answer", "text": a},
                }
                for q, a in FAQ
            ],
        },
    ]


def home_page_or_redirect(request: Request) -> tuple[str | None, str | None]:
    site_url = os.environ.get("SITE_URL", "").strip().rstrip("/")
    if site_url:
        return None, f"{site_url}/"

    snap = site_snapshot.get()
    cur = _currency_for_request(request)
    plans, labels = site_snapshot.plans_for(cur)

    page = landing_view.render_home_html(
        brand=config.BRAND_NAME,
        app_url=config.PUBLIC_URL.rstrip("/"),
        title=f"{config.BRAND_NAME} — AI Website Chat, Browser Calls & Live Handoff",
        desc=config.BRAND_DEFINITION,
        ld=_home_ld(),
        verify_token=config.SITE_VERIFY_TOKEN,
        site_key=snap.get("site_key"),
        demo_key=snap.get("demo_key"),
        hello_email=config.HELLO_EMAIL,
        support_email=config.SUPPORT_EMAIL,
        legal_entity=config.LEGAL_ENTITY,
        legal_operator=config.LEGAL_OPERATOR,
        sample_name=demo.SAMPLE,
        sample_short=demo.SAMPLE_SHORT,
        sample_site=demo.SAMPLE_SITE,
        sample_key="pk_demo_tileford",
        widget_base=_widget_base(),
        widget_version=_WIDGET_VERSION,
        widget_src=_widget_src(),
        plans=plans,
        labels=labels,
        extras_fn=_plan_extras,
        money_fn=_money,
        cases=CASES,
        works_with=WORKS_WITH,
        faq=FAQ,
        industries=sc.INDUSTRIES,
        industry_order=sc.INDUSTRY_ORDER,
    )
    return page, None
