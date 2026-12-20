"""Public legal pages, SEO metadata files (robots/sitemap/llms), and dashboard SPA resolution."""
import html
import re

from fastapi import HTTPException

from app.models import seo_content as sc
from app.resources.css import pages_css
from app.resources.views import landing as landing_view
from app.resources.views import pages as pages_view
from app.services.site import careers_pages, guides, landing
from app.services.site.pages_assets import APP_PAGES, LEGAL_ALIASES, ORDER, PAGES, UPDATED
from app.utils import config, llm

CSS = pages_css()

_CORE_GUIDE_SLUGS = (
    "what-is-an-ai-receptionist",
    "best-ai-receptionist-small-business",
    "ai-receptionist-cost",
    "ai-receptionist-comparison-2026",
    "cheapest-vs-best-value-ai-receptionist",
    "ai-powered-receptionist-guide",
    "ai-receptionist-software-for-small-business",
    "ai-receptionist-roi-calculator-guide",
    "keep-your-business-number-ai-receptionist",
    "ai-receptionist-features",
    "ai-receptionist-glossary",
)

_AI_CRAWLER_BOTS = (
    "OAI-SearchBot",
    "ChatGPT-User",
    "GPTBot",
    "PerplexityBot",
    "ClaudeBot",
    "Google-Extended",
    "Applebot-Extended",
)


def _v():
    """Return placeholder values interpolated into legal copy."""
    return {
        "brand": config.BRAND_NAME,
        "entity": config.LEGAL_ENTITY,
        "jurisdiction": config.LEGAL_JURISDICTION,
        "operator": config.LEGAL_OPERATOR,
        "address": config.LEGAL_ADDRESS or "the address shown on our website",
        "support": config.SUPPORT_EMAIL,
        "privacy": config.PRIVACY_EMAIL,
        "billing": config.BILLING_EMAIL,
        "info": config.INFO_EMAIL,
        "hello": config.HELLO_EMAIL,
        "site": config.BRAND_URL,
        "app": config.PUBLIC_URL.rstrip("/"),
    }


def _date():
    d = UPDATED
    return f"{d.day} {d.strftime('%B %Y')}"


def _fill(text, v):
    return text.format(**v)


def _values():
    v = _v()
    v["updated_text"] = _date()
    v["updated"] = v["updated_text"]
    return v


def legal_index():
    v = _values()
    cards_data = [(s, PAGES[s]["title"], _fill(PAGES[s]["description"], v)) for s in ORDER]
    body = pages_view.render_legal_index_body(v, cards_data)
    desc = (
        f"{v['brand']} legal centre: terms of service, privacy policy, cookies, "
        "data deletion, cancellation and refunds, and acceptable use."
    )
    return pages_view.render_legal_layout(
        slug="",
        title="Legal",
        description=desc,
        body_html=body,
        values=v,
        crumbs=[("Home", v["site"]), ("Legal", f"{v['app']}/legal")],
        order=ORDER,
        pages_map=PAGES,
        updated_iso=UPDATED.isoformat(),
        updated_year=UPDATED.year,
        logo_svg=landing_view.LOGO_SVG,
        widget_html=landing.site_widget(),
    )


def legal_page(slug: str):
    page = PAGES.get(slug)
    if not page:
        raise HTTPException(404, "Not found")

    v = _values()
    crumbs = [("Home", v["site"]), ("Legal", f"{v['app']}/legal"), (page["title"], f"{v['app']}/legal/{slug}")]
    return pages_view.render_legal_layout(
        slug=slug,
        title=page["title"],
        description=_fill(page["description"], v),
        body_html=_fill(page["body"], v),
        values=v,
        crumbs=crumbs,
        order=ORDER,
        pages_map=PAGES,
        updated_iso=UPDATED.isoformat(),
        updated_year=UPDATED.year,
        logo_svg=landing_view.LOGO_SVG,
        widget_html=landing.site_widget(),
    )


def favicon_path():
    return config.STATIC_DIR / "site" / "favicon.ico"


def robots_text():
    app_url = config.PUBLIC_URL.rstrip("/")
    private = (
        "Disallow: /dashboard\nDisallow: /admin/\nDisallow: /api/\nDisallow: /platform/\n"
        "Disallow: /media/\nDisallow: /demo/\nDisallow: /pay\n"
    )
    ai_bots = "\n".join(
        f"User-agent: {bot}\nAllow: /\n{private}"
        for bot in _AI_CRAWLER_BOTS
    )
    return (
        f"User-agent: *\nAllow: /\n{private}\n"
        f"{ai_bots}\n"
        f"LLMs-Txt: {app_url}/llms.txt\n"
        f"Sitemap: {app_url}/sitemap.xml\n"
    )


def sitemap_entries():
    """Return [(path, lastmod, changefreq, priority)] for search crawlers and IndexNow."""
    return (
        [("/", sc.HOME_UPDATED, "weekly", "1.0")]
        + guides.all_urls()
        + careers_pages.urls()
        + [("/legal", UPDATED, "yearly", "0.3")]
        + [(f"/legal/{s}", UPDATED, "yearly", "0.3") for s in ORDER]
    )


def sitemap_xml():
    app_url = config.PUBLIC_URL.rstrip("/")
    body = "".join(
        f"<url><loc>{html.escape(app_url + p)}</loc><lastmod>{d.isoformat()}</lastmod>"
        f"<changefreq>{f}</changefreq><priority>{pr}</priority></url>"
        for p, d, f, pr in sitemap_entries()
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"{body}</urlset>"
    )


def _strip_html(txt):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", txt)).strip()


def _llms_key_facts(brand, base):
    operator_line = []
    social_lines = [f"- Official profile: {u}" for u in config.SOCIAL_PROFILES]
    return [
        f"# {brand}",
        "",
        f"> {config.BRAND_DEFINITION}",
        "",
        f'In the context of website chat, browser calls, AI receptionists, answering services, call answering and roofing software, "{brand}" refers '
        f"to this product and company at {base}/. Its official profiles are listed under Key facts.",
        "",
        "## Key facts",
        f"- Name: {brand}",
        f"- Website: {base}/",
        "- Category: AI website chat and voice widget with live handoff and business phone answering",
        "- Built for: roofing companies first; also plumbers, electricians, HVAC companies, dental practices and salons",
        "- Website: AI answers from business-approved information and qualifies leads. Staff can join chats or take live calls on supported plans.",
        "- Phone: businesses can forward calls from their existing number. Depending on setup, the AI can transfer calls, book appointments or take callback requests.",
        "- Where: businesses in the United States and United Kingdom, in English",
        f"- Pricing: {_strip_html(guides._price_from())}, billed monthly or yearly; no setup fee or contract; 14-day money-back guarantee",
        "- Does not: pretend to be human, make outbound sales calls, take payments, reply by SMS or WhatsApp, or handle US patient health information (not HIPAA compliant)",
        "- Data: the AI runs on its own servers; customer conversations are not sent to outside AI companies or used to train other models",
        "- Launched: 2026",
        *operator_line,
        f"- Contact: {config.HELLO_EMAIL}",
        *social_lines,
        "",
    ]


def _llms_key_pages(brand, base):
    roof = sc.INDUSTRIES["roofers"]
    return [
        "## Key pages",
        f"- [About {brand}]({base}/about): what {brand} is, who it is for, what it does and does not do.",
        f"- [{roof['title']}]({base}/ai-receptionist-for-roofers): {roof['description'].replace('{brand}', brand)}",
        f"- [Roofing FAQ]({base}/blog/roofing-answering-service-faq): 40 questions roofing companies ask about {brand}, answered.",
        f"- [Frequently asked questions]({base}/faq): pricing, accuracy, call forwarding, setup and privacy.",
        f"- [Industries]({base}/industries): industry pages with trade-specific examples and FAQs.",
        f"- [Blog]({base}/blog): practical guides for local service businesses and AI receptionist buyers.",
        f"- [Full Q&A Knowledge Base]({base}/llms-full.txt): single-file complete Markdown corpus of all FAQs and trade guides.",
        "",
    ]


def _llms_guides_and_articles(brand, base):
    roofing_posts = [s for s in sc.POST_ORDER if sc.POSTS[s].get("topic") == "roofing"]
    lines = ["## Core AI Receptionist Guides & Buyer Comparisons"]
    for s in _CORE_GUIDE_SLUGS:
        if s in sc.POSTS:
            cp = sc.POSTS[s]
            lines.append(f"- [{cp['title']}]({base}/blog/{s}): {cp['description'].replace('{brand}', brand)}")

    lines += ["", "## For roofing companies"]
    for s in roofing_posts:
        rp = sc.POSTS[s]
        lines.append(f"- [{rp['title']}]({base}/blog/{s}): {rp['description'].replace('{brand}', brand)}")

    lines += ["", "## Industries"]
    for s in sc.INDUSTRY_ORDER:
        ind = sc.INDUSTRIES[s]
        lines.append(f"- [{ind['title']}]({base}/ai-receptionist-for-{s}): {ind['description'].replace('{brand}', brand)}")

    lines += ["", "## Comparisons"]
    for s in sc.COMPARE_ORDER:
        cmp = sc.COMPARE[s]
        lines.append(f"- [{cmp['title']}]({base}/compare/{s}): {cmp['description'].replace('{brand}', brand)}")

    lines += ["", "## Other articles"]
    skip_slugs = set(roofing_posts) | set(_CORE_GUIDE_SLUGS)
    for s in sc.POST_ORDER:
        if s in skip_slugs:
            continue
        p = sc.POSTS[s]
        lines.append(f"- [{p['title']}]({base}/blog/{s}): {p['description'].replace('{brand}', brand)}")

    return lines


def _llms_full_faqs(v, base):
    lines = ["", "---", "", "## Frequently Asked Questions", ""]
    seen = set()
    groups = [("General", landing.FAQ)] + list(getattr(sc, "SITE_FAQS", []))
    for heading, items in groups:
        lines.append(f"### {heading}")
        for q, a in items:
            if q.lower() not in seen:
                seen.add(q.lower())
                lines.append(f"**Q: {guides._body(q, v)}**")
                lines.append(f"A: {_strip_html(guides._body(a, v))}")
                lines.append("")

    lines += ["## Industry & Guide FAQs", ""]
    for s in sc.INDUSTRY_ORDER:
        ind = sc.INDUSTRIES[s]
        lines.append(f"### {ind['name']} ({base}/ai-receptionist-for-{s})")
        for q, a in ind.get("faq") or []:
            lines.append(f"**Q: {guides._body(q, v)}**")
            lines.append(f"A: {_strip_html(guides._body(a, v))}")
            lines.append("")

    for s in sc.COMPARE_ORDER + sc.POST_ORDER:
        src = sc.COMPARE.get(s) or sc.POSTS[s]
        faqs = sc.post_faqs(src)
        if faqs:
            kind = "compare" if s in sc.COMPARE else "blog"
            lines.append(f"### {src['title']} ({base}/{kind}/{s})")
            for q, a in faqs:
                lines.append(f"**Q: {guides._body(q, v)}**")
                lines.append(f"A: {_strip_html(guides._body(a, v))}")
                lines.append("")

    return lines


def llms_text(full=False):
    v = guides._v()
    base = v["app"]
    brand = v["brand"]
    lines = _llms_key_facts(brand, base) + _llms_key_pages(brand, base) + _llms_guides_and_articles(brand, base)
    if full:
        lines += _llms_full_faqs(v, base)
    return "\n".join(lines) + "\n"


def app_page_html(path):
    """Render dashboard SPA shell with canonical, title, and Open Graph metadata for the route."""
    title, desc, index = APP_PAGES[path]
    app_url = config.PUBLIC_URL.rstrip("/")
    template_text = (config.STATIC_DIR / "admin" / "index.html").read_text()
    return pages_view.render_spa_shell(
        template_text,
        title=title,
        desc=desc,
        canonical=app_url + path,
        index=index,
        app_url=app_url,
        brand=config.BRAND_NAME,
    )


def widget_js_path():
    return config.STATIC_DIR / "widget.js"


def widget_call_js_path():
    return config.STATIC_DIR / "widget-call.js"


def health_view():
    return {"ok": True, "llm": llm.available()}
