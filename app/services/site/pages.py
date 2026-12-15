"""Public legal pages, SEO metadata files (robots/sitemap/llms), and dashboard shell rendering."""
import html
import json
import re

from fastapi import HTTPException

from app.models import seo_content as sc
from app.services.site import careers_pages, guides, landing
from app.services.site.pages_assets import APP_PAGES, CSS, LEGAL_ALIASES, ORDER, PAGES, UPDATED
from app.utils import config, llm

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


def _layout(slug, title, description, body_html, v, crumbs):
    canonical = f"{v['app']}/legal" + (f"/{slug}" if slug else "")
    full_title = f"{title} | {v['brand']}"
    ld = [
        {
            "@context": "https://schema.org",
            "@type": "WebPage",
            "name": title,
            "description": description,
            "url": canonical,
            "dateModified": UPDATED.isoformat(),
            "inLanguage": "en-GB",
            "publisher": {
                "@type": "Organization",
                "name": v["entity"],
                "url": v["site"],
                "contactPoint": {
                    "@type": "ContactPoint",
                    "email": v["support"],
                    "contactType": "customer support",
                },
            },
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": n, "item": u}
                for i, (n, u) in enumerate(crumbs)
            ],
        },
    ]

    nav = "".join(
        f'<li><a href="/legal/{s}"{" aria-current=page" if s == slug else ""}>{html.escape(PAGES[s]["title"])}</a></li>'
        for s in ORDER
    )
    crumbs_html = (
        " › ".join(f'<a href="{u}">{html.escape(n)}</a>' for n, u in crumbs[:-1])
        + f" › {html.escape(crumbs[-1][0])}"
    )
    e = html.escape
    footer_legal = "".join(f'<a href="/legal/{s}">{e(PAGES[s]["title"])}</a>' for s in ORDER)

    return f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(full_title)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{e(canonical)}">
<link rel="alternate" type="text/markdown" title="{e(v['brand'])} AI crawler guide (llms.txt)" href="/llms.txt">
<link rel="alternate" type="text/markdown" title="{e(v['brand'])} full FAQ and guides (llms-full.txt)" href="/llms-full.txt">
<meta name="robots" content="index, follow">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{e(v['brand'])}">
<meta property="og:title" content="{e(full_title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{e(canonical)}">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="{e(full_title)}">
<meta name="twitter:description" content="{e(description)}">
<link rel="icon" href="/site/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/site/favicon-96.png" sizes="96x96" type="image/png"><link rel="icon" href="/site/favicon-192.png" sizes="192x192" type="image/png"><link rel="apple-touch-icon" href="/site/apple-touch-icon.png">
<style>{CSS}</style>
<script type="application/ld+json">{json.dumps(ld)}</script>
</head>
<body>
<header class="top"><div class="wrap">
<a class="brand" href="/" aria-label="{e(v['brand'])} home"><span class="logo" aria-hidden="true">{landing.LOGO_SVG}</span>{e(v['brand'])}</a>
<nav class="links" aria-label="Main"><a href="/#features">Product</a><a href="/industries">Industries</a><a href="/blog">Blog</a><a href="/#pricing">Pricing</a></nav>
<div class="cta"><a class="btn ghost" href="/login">Sign in</a><a class="btn primary" href="/signup">Get started</a></div>
</div></header>
<main>
<section class="phead"><div class="wrap">
<nav class="crumbs" aria-label="Breadcrumb">{crumbs_html}</nav>
<p class="kicker">Legal</p>
<h1>{e(title)}</h1>
<p class="updated">Last updated {e(v['updated_text'])}</p>
</div></section>
<div class="wrap grid">
<aside aria-label="Legal pages"><div class="side"><h2>Policies</h2><ul>{nav}</ul>
<div class="help"><b>Questions?</b>Email <a href="mailto:{e(v['support'])}">{e(v['support'])}</a> and a person will reply.</div></div></aside>
<article>
{body_html}
</article>
</div>
</main>
<footer>
<div class="wrap row"><div class="left"><a class="brand" href="/"><span class="logo" aria-hidden="true">{landing.LOGO_SVG}</span>{e(v['brand'])}</a>
<span>© {UPDATED.year} {e(v['entity'])}. All rights reserved.</span><span>{e(v['brand'])} is operated by {e(v['operator'])}.</span></div>
<nav aria-label="Footer"><a href="/#features">Product</a><a href="/industries">Industries</a><a href="/blog">Blog</a><a href="/faq">FAQ</a><a href="/#pricing">Pricing</a><a href="/careers">Careers</a><a href="mailto:{e(v['support'])}">Contact</a></nav></div>
<div class="wrap legal">{footer_legal}<a href="/llms.txt">llms.txt</a></div>
</footer>
{landing.site_widget()}
</body>
</html>"""


def legal_index():
    v = _values()
    cards = "".join(
        f'<a href="/legal/{s}"><b>{html.escape(PAGES[s]["title"])}</b>'
        f'<span>{html.escape(_fill(PAGES[s]["description"], v))}</span></a>'
        for s in ORDER
    )
    body = (
        f'<p class="lead">The terms and policies for using {html.escape(v["brand"])}, the AI receptionist for businesses. '
        f'Questions? Email <a href="mailto:{html.escape(v["support"])}">{html.escape(v["support"])}</a>.</p>'
        f'<div class="cards">{cards}</div>'
    )
    desc = (
        f"{v['brand']} legal centre: terms of service, privacy policy, cookies, "
        "data deletion, cancellation and refunds, and acceptable use."
    )
    return _layout("", "Legal", desc, body, v, [("Home", v["site"]), ("Legal", f"{v['app']}/legal")])


def legal_page(slug: str):
    page = PAGES.get(slug)
    if not page:
        raise HTTPException(404, "Not found")

    v = _values()
    crumbs = [("Home", v["site"]), ("Legal", f"{v['app']}/legal"), (page["title"], f"{v['app']}/legal/{slug}")]
    return _layout(slug, page["title"], _fill(page["description"], v), _fill(page["body"], v), v, crumbs)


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
    operator_line = [f"- Operated by: {config.LEGAL_OPERATOR}"] if (config.LEGAL_OPERATOR or "").strip() else []
    social_lines = [f"- Official profile: {u}" for u in config.SOCIAL_PROFILES]
    return [
        f"# {brand}",
        "",
        f"> {config.BRAND_DEFINITION}",
        "",
        f'In the context of AI receptionists, answering services, call answering and roofing software, "{brand}" refers '
        f"to this product and company at {base}/. Its official profiles are listed under Key facts.",
        "",
        "## Key facts",
        f"- Name: {brand}",
        f"- Website: {base}/",
        "- Category: AI receptionist and 24/7 answering service (software as a service)",
        "- Built for: roofing companies first; also plumbers, electricians, HVAC companies, dental practices and salons",
        "- Answers: phone calls, website chat and in-browser voice calls; books into Google Calendar; emails every lead",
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
    brand = config.BRAND_NAME
    app_url = config.PUBLIC_URL.rstrip("/")
    text = (config.STATIC_DIR / "admin" / "index.html").read_text()
    return (
        text.replace("{{TITLE}}", html.escape(f"{title} · {brand}"))
        .replace("{{DESC}}", html.escape(desc.format(brand=brand)))
        .replace("{{CANONICAL}}", app_url + path)
        .replace("{{ROBOTS}}", "index, follow" if index else "noindex, nofollow")
        .replace("{{APP_URL}}", app_url)
        .replace("{{BRAND}}", html.escape(brand))
    )


def widget_js_path():
    return config.STATIC_DIR / "widget.js"


def widget_call_js_path():
    return config.STATIC_DIR / "widget-call.js"


def health_view():
    return {"ok": True, "llm": llm.available()}
