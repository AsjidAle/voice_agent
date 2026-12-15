"""SEO guide, industry, comparison, FAQ, about, and blog page rendering service."""
import html
import json
import re

from app.models import plans as plan_models
from app.models import seo_content as sc
from app.services.site import landing
from app.services.site.guides_assets import CORE_PILLAR_SLUGS, CSS
from app.utils import config, site_snapshot

e = html.escape


def _v():
    return {
        "brand": config.BRAND_NAME,
        "app": config.PUBLIC_URL.rstrip("/"),
        "site": config.BRAND_URL,
        "entity": config.LEGAL_ENTITY,
        "support": config.SUPPORT_EMAIL,
    }


def _t(text, v):
    return text.replace("{brand}", v["brand"])


def _plans():
    """Return listed USD and GBP plans from the landing snapshot without querying the DB."""
    return {cur: site_snapshot.plans_for(cur)[0] for cur in ("usd", "gbp")}


def _priced(plans):
    return [p for p in plans if not p.get("contact_sales") and (p.get("price") or {}).get("month")]


def _plans_table():
    ps = _plans()
    usd = _priced(ps["usd"])
    gbp = {p["id"]: p for p in _priced(ps["gbp"])}
    if not usd:
        return '<p>See the current prices in our <a href="/#pricing">pricing section</a>.</p>'

    rows = []
    for p in usd:
        lim = p.get("limits") or {}
        incl = [
            f"{lim['messages_per_month']:,} messages a month" if lim.get("messages_per_month") else "",
            f"{lim['call_minutes_per_month']:,} call minutes a month" if lim.get("call_minutes_per_month") else "",
        ]
        incl_text = (" (" + ", ".join(x for x in incl if x) + ")") if any(incl) else ""
        uk = gbp.get(p["id"])
        uk_price = landing._money(uk["price"]["month"], "gbp") + " a month" if uk else "–"
        us_price = f"{landing._money(p['price']['month'], 'usd')} a month"
        rows.append(
            f"<tr><td>{e(p['name'])}</td><td>{us_price}</td><td>{uk_price}</td>"
            f"<td>{e(p.get('tagline') or '')}{incl_text}</td></tr>"
        )

    if any(p.get("contact_sales") for p in ps["usd"]):
        rows.append(
            "<tr><td>Enterprise</td><td>Priced around your branches</td>"
            "<td>Priced around your branches</td><td>Several locations, custom limits, invoicing</td></tr>"
        )

    return (
        '<table class="cmp"><thead><tr><th>Plan</th><th>US</th><th>UK</th><th>What it\'s for</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table><p class="meta">Prices exclude sales tax and VAT. Current prices are '
        'always on our <a href="/#pricing">pricing section</a>.</p>'
    )


def _price_from():
    ps = _plans()
    usd = _priced(ps["usd"])
    gbp = _priced(ps["gbp"])
    if not usd:
        return 'a fixed monthly price (see <a href="/#pricing">pricing</a>)'

    lo = min(p["price"]["month"] for p in usd)
    uk = f" (£ prices in the UK, from {landing._money(min(p['price']['month'] for p in gbp), 'gbp')})" if gbp else ""
    return f"from {landing._money(lo, 'usd')} a month{uk}"


def _body(text, v):
    """Fill {brand} and dynamic pricing or intro-offer placeholders into article HTML."""
    out = _t(text, v)
    if "{plans_table}" in out:
        out = out.replace("{plans_table}", _plans_table())
    if "{price_from}" in out:
        out = out.replace("{price_from}", _price_from())
    if "{intro}" in out:
        out = out.replace("{intro}", str(plan_models.INTRO_OFFER.get("value") or 30))
    return out


def _nav_links():
    return (
        '<a href="/#features">Product</a><a href="/industries">Industries</a>'
        '<a href="/blog">Blog</a><a href="/#pricing">Pricing</a>'
    )


def _build_header(v, home_nav):
    if home_nav:
        return landing.site_nav(v["brand"], base="/")
    return (
        '<header class="top"><div class="wrap">\n'
        f'<a class="brand" href="/" aria-label="{e(v["brand"])} home">'
        f'<span class="logo" aria-hidden="true">{landing.LOGO_SVG}</span>{e(v["brand"])}</a>\n'
        f'<nav class="links" aria-label="Main">{_nav_links()}</nav>\n'
        '<div class="cta"><a class="btn ghost" href="/login">Sign in</a>'
        '<a class="btn primary" href="/signup">Get started</a></div>\n'
        '</div></header>'
    )


def _build_head_index(url, v, status, index):
    if status != 200 or not index:
        return '<meta name="robots" content="noindex">'
    return (
        f'<link rel="canonical" href="{e(url)}">\n'
        f'<link rel="alternate" type="text/markdown" title="{e(v["brand"])} AI crawler guide (llms.txt)" href="/llms.txt">\n'
        f'<link rel="alternate" type="text/markdown" title="{e(v["brand"])} full FAQ and guides (llms-full.txt)" href="/llms-full.txt">\n'
        '<meta name="robots" content="index, follow, max-image-preview:large">'
    )


def render_layout(
    path,
    title,
    description,
    kicker,
    h1,
    sub,
    body,
    crumbs,
    ld_extra=(),
    updated=None,
    og_type="website",
    reading=False,
    status=200,
    minutes=None,
    index=True,
    plain=False,
    home_nav=True,
):
    """Render shared public page HTML with structured data, navigation, and widget."""
    v = _v()
    url = f"{v['app']}{path}"
    head_index = _build_head_index(url, v, status, index)
    full = title if v["brand"] in title else f"{title} | {v['brand']}"

    ld = [{
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": f"{v['app']}{u}"}
            for i, (n, u) in enumerate(crumbs)
        ],
    }]
    ld += list(ld_extra)

    crumbs_html = (
        " › ".join(f'<a href="{u}">{e(n)}</a>' for n, u in crumbs[:-1])
        + f" › {e(crumbs[-1][0])}"
    )
    acts = (
        '<div class="acts"><a class="btn primary" href="/signup">Get started</a>'
        '<a class="btn ghost" href="/#pricing">See pricing</a></div>'
    ) if sub is not None else ""
    min_text = f" · {minutes} min read" if minutes else ""
    meta = (
        f'<p class="meta">Updated {updated.day} {updated.strftime("%B %Y")}{min_text}</p>'
        if updated and sub is None
        else ""
    )
    sub_html = f'<p class="sub">{e(sub)}</p>' if sub else ""
    header = _build_header(v, home_nav)

    main_html = body if plain else (
        f'<section class="phead"><div class="wrap">\n'
        f'<nav class="crumbs" aria-label="Breadcrumb">{crumbs_html}</nav>\n'
        f'<p class="kicker">{e(kicker)}</p>\n<h1>{e(h1)}</h1>\n{sub_html}{acts}\n{meta}\n'
        f'</div></section>\n<div class="wrap page">\n{body}\n</div>'
    )

    body_cls = ' class="rd"' if reading else ""
    nav_css = landing.NAV_CSS if home_nav else ""
    nav_js = '<script src="/site/nav.js" defer></script>' if home_nav else ""
    footer_industries = "".join(
        f'<a href="/ai-receptionist-for-{s}">AI receptionist for {e(sc.INDUSTRIES[s]["name"].lower())}</a>'
        for s in sc.INDUSTRY_ORDER
    )

    html_doc = f"""<!doctype html>
<html lang="en-US">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(full)}</title>
<meta name="description" content="{e(description)}">
{head_index}
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{e(v['brand'])}">
<meta property="og:locale" content="en_US">
<meta property="og:title" content="{e(full)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{e(url)}">
<meta property="og:image" content="{e(v['app'])}/site/og.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{e(v['app'])}/site/og.png">
<meta name="theme-color" content="#060b1d">
<link rel="icon" href="/site/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/site/favicon-96.png" sizes="96x96" type="image/png"><link rel="icon" href="/site/favicon-192.png" sizes="192x192" type="image/png"><link rel="apple-touch-icon" href="/site/apple-touch-icon.png">
<style>{CSS}{nav_css}</style>
<script type="application/ld+json">{json.dumps(ld)}</script>
</head>
<body{body_cls}>
{header}
<main>
{main_html}
</main>
<footer>
<div class="wrap row"><div class="left"><a class="brand" href="/"><span class="logo" aria-hidden="true">{landing.LOGO_SVG}</span>{e(v['brand'])}</a>
<span>© {(updated or sc.HOME_UPDATED).year} {e(v['entity'])}. All rights reserved.</span></div>
<nav aria-label="Footer"><a href="/about">About</a>{_nav_links()}<a href="/compare/ai-receptionist-vs-answering-service">Compare</a><a href="/faq">FAQ</a><a href="/careers">Careers</a><a href="mailto:{e(v['support'])}">Contact</a></nav></div>
<div class="wrap legal">{footer_industries}<a href="/llms.txt">llms.txt</a><a href="/legal">Legal</a></div>
</footer>
{nav_js}
{landing.site_widget()}
</body>
</html>"""
    return html_doc, status


def _faq_ld(items, v):
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": _body(q, v),
                "acceptedAnswer": {"@type": "Answer", "text": _body(a, v)},
            }
            for q, a in items
        ],
    }


def _faq_section(items, v, heading="Frequently asked questions"):
    if not items:
        return "", None
    rows = "".join(
        f"<details><summary>{e(_body(q, v))}</summary><p>{e(_body(a, v))}</p></details>"
        for q, a in items
    )
    return f"<h2>{e(heading)}</h2>{rows}", _faq_ld(items, v)


def _cta(v, roofing=False, here=""):
    if roofing:
        return (
            f'<section class="ctab"><div><h2>An AI receptionist for roofers</h2><p>{e(v["brand"])} answers your calls and '
            'website chats 24/7, quotes your prices, books inspections and puts active leaks through to you. '
            '<a href="/ai-receptionist-for-roofers">See how the AI receptionist and answering service for roofers works</a>.</p></div>'
            '<a class="btn primary" href="/signup">Get started</a></section>'
        )

    guide = "/blog/what-is-an-ai-receptionist"
    intro = (
        f' New to this? Read <a href="{guide}">what an AI receptionist is and how it works</a>.'
        if here != guide
        else ""
    )
    return (
        f'<section class="ctab"><div><h2>Never miss another inquiry</h2><p>Set {e(v["brand"])} up and test it free. '
        f'Go live with 30% off your first month. Cancel any time.{intro}</p></div>'
        '<a class="btn primary" href="/signup">Get started</a></section>'
    )


def _cards(items):
    cls = "cards c3" if len(items) % 3 == 0 and len(items) % 4 != 0 else "cards"
    links = "".join(f'<a href="{u}"><b>{e(t)}</b><span>{e(d)}</span></a>' for u, t, d in items)
    return f'<div class="{cls}">{links}</div>'


def _card(ref, v):
    kind, slug = ref.split("/", 1)
    if kind == "blog":
        p = sc.POSTS[slug]
        return f"/blog/{slug}", p["title"], _t(p["description"], v)
    if kind == "compare":
        p = sc.COMPARE[slug]
        return f"/compare/{slug}", p["title"], _t(p["description"], v)

    p = sc.INDUSTRIES[slug]
    return f"/ai-receptionist-for-{slug}", p["title"], _t(p["kicker"], v)


def _related(v, exclude=None, refs=None):
    items = [_card(r, v) for r in (refs or [])][:4]
    fill = [
        (f"/ai-receptionist-for-{s}", sc.INDUSTRIES[s]["title"], _t(sc.INDUSTRIES[s]["kicker"], v))
        for s in sc.INDUSTRY_ORDER
        if s != exclude
    ]
    fill.append((
        f"/compare/{sc.COMPARE_ORDER[0]}",
        sc.COMPARE[sc.COMPARE_ORDER[0]]["short"],
        "An honest comparison",
    ))

    for it in fill:
        if len(items) >= 4:
            break
        if all(it[0] != x[0] for x in items):
            items.append(it)

    return f'<section class="related"><h2>Keep reading</h2>{_cards(items)}</section>'


def _words(html_text):
    return len(re.sub(r"<[^>]+>", " ", html_text).split())


def _minutes(html_text):
    return max(1, round(_words(html_text) / 220))


def _anchor(text, used):
    cleaned = html.unescape(re.sub(r"<[^>]+>", "", text)).lower()
    base = re.sub(r"[^a-z0-9]+", "-", cleaned).strip("-")[:60].strip("-") or "section"
    candidate = base
    num = 2
    while candidate in used:
        candidate = f"{base}-{num}"
        num += 1
    used.add(candidate)
    return candidate


def _labelled(match):
    """Attach data-label attributes to comparison table cells for mobile card layout."""
    table_html = match.group(0)
    heads = [
        re.sub(r"<[^>]+>", "", h).strip()
        for h in re.findall(r"<th[^>]*>(.*?)</th>", table_html, re.S)
    ]

    def label_row(row_match):
        col_iter = iter(range(len(heads) or 99))

        def replace_td(_cell_match):
            col_idx = next(col_iter)
            if col_idx < len(heads) and heads[col_idx]:
                return f'<td data-label="{e(heads[col_idx])}">'
            return "<td>"

        return re.sub(r"<td>", replace_td, row_match.group(0))

    return re.sub(r"<tr>.*?</tr>", label_row, table_html, flags=re.S)


def _reading(inner, v):
    used = set()
    toc = []

    def add_heading_id(match):
        heading_inner = match.group(1)
        anchor_id = _anchor(heading_inner, used)
        toc.append((anchor_id, re.sub(r"<[^>]+>", "", heading_inner)))
        return f'<h2 id="{anchor_id}">{heading_inner}</h2>'

    inner = re.sub(r"<h2>(.*?)</h2>", add_heading_id, inner, flags=re.S)
    inner = re.sub(r'<table class="cmp">.*?</table>', _labelled, inner, flags=re.S)

    items = "".join(f'<li><a href="#{a}">{t}</a></li>' for a, t in toc)
    has_toc = len(toc) > 2
    mobile = f'<details class="tocm"><summary>On this page</summary><ol>{items}</ol></details>' if has_toc else ""
    toc_nav = f'<nav class="toc" aria-label="On this page"><h2>On this page</h2><ol>{items}</ol></nav>' if has_toc else ""
    side = toc_nav + (
        f'<div class="sidecta"><b>Never miss another inquiry</b><p>{e(v["brand"])} answers your calls and website chats from '
        'your own prices, books the job and sends you every lead. Set it up and test it free.</p>'
        '<a class="btn primary" href="/signup">Get started</a></div>'
    )
    left = (
        f'<aside class="rtoc" aria-label="On this page"><div class="in">'
        f'<nav class="toc"><h2>On this page</h2><ol>{items}</ol></nav></div></aside>'
    ) if has_toc else ""
    grid_cls = "rdg" if left else "rdg notoc"

    return (
        f'<div class="{grid_cls}">{left}<article>{mobile}{inner}</article>'
        f'<aside class="rside" aria-label="On this page and sign up"><div class="in">{side}</div></aside></div>'
    )


def _guides_for(v, refs):
    if not refs:
        return ""
    return f'<h2>Guides for you</h2>{_cards([_card(r, v) for r in refs])}'


def industries_page():
    v = _v()
    cards = _cards([
        (f"/ai-receptionist-for-{s}", sc.INDUSTRIES[s]["title"], _t(sc.INDUSTRIES[s]["description"], v))
        for s in sc.INDUSTRY_ORDER
    ])
    body = (
        f'<article><p class="lead">{e(v["brand"])} answers calls and website chats for local businesses. '
        f'Pick your trade to see what it handles for you.</p>{cards}</article>{_cta(v)}'
    )
    return render_layout(
        "/industries",
        f"AI receptionist by industry | {v['brand']}",
        f"How {v['brand']}'s AI receptionist and 24/7 answering service works for roofers, plumbers, electricians, "
        "HVAC companies, dental practices and salons.",
        "Industries",
        "An AI receptionist for your trade",
        None,
        body,
        [("Home", "/"), ("Industries", "/industries")],
        updated=sc.HOME_UPDATED,
    )


def industry_page(slug: str):
    p = sc.INDUSTRIES.get(slug)
    if not p:
        return None

    v = _v()
    missed = "".join(f'<div class="it"><b>{e(t)}</b>{e(d)}</div>' for t, d in p["missed"])
    handles = "".join(f"<li>{e(_t(x, v))}</li>" for x in p["handles"])
    convo = "".join(f'<p class="{w}">{e(_t(x, v))}</p>' for w, x in p["convo"])
    steps = "".join(f"<li><b>{e(t)}.</b> {e(d)}</li>" for t, d in sc.STEPS)
    faq = "".join(f"<details><summary>{e(_body(q, v))}</summary><p>{e(_body(a, v))}</p></details>" for q, a in p["faq"])
    plural = p["name"].lower()

    inner = f"""
<h2>The calls {e(plural)} miss</h2><div class="two">{missed}</div>
<h2>What {e(v['brand'])} handles for {e(plural)}</h2><ul class="ticks">{handles}</ul>
<h2>What it sounds like</h2><div class="convo" aria-label="Example conversation">{convo}</div>
<h2>Urgent jobs reach you right away</h2><p>{e(_t(p['urgent'], v))}</p>
{_body(p.get("extra") or "", v)}
<h2>Live in about ten minutes</h2><ol class="steps">{steps}</ol>
<h2>Questions {e(plural)} ask us</h2>{faq}
{_guides_for(v, p.get("guides"))}"""

    body = _reading(inner, v) + _cta(v) + _related(v, slug)
    ld = [
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": _body(q, v), "acceptedAnswer": {"@type": "Answer", "text": _body(a, v)}}
                for q, a in p["faq"]
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "Service",
            "name": p["title"],
            "serviceType": "AI receptionist",
            "provider": {"@type": "Organization", "@id": f"{v['site']}/#organization", "name": v["brand"], "url": v["site"]},
            "audience": {"@type": "BusinessAudience", "audienceType": _t(p["kicker"], v)},
            "areaServed": ["GB", "US"],
            "description": _t(p["description"], v),
            "url": f"{v['app']}/ai-receptionist-for-{slug}",
        },
    ]
    suffix = " · 24/7 answering" if len(p["title"]) <= 36 else ""
    return render_layout(
        f"/ai-receptionist-for-{slug}",
        f"{p.get('seo_title') or p['title'] + suffix} | {v['brand']}",
        _t(p["description"], v),
        _t(p["kicker"], v),
        p["title"],
        _t(p["lead"], v),
        body,
        [("Home", "/"), ("Industries", "/industries"), (p["name"], f"/ai-receptionist-for-{slug}")],
        ld,
        p["updated"],
        reading=True,
    )


def compare_page(slug: str):
    p = sc.COMPARE.get(slug)
    if not p:
        return None

    v = _v()
    left, right = p["short"].split(" vs ")
    rows = "".join(f"<tr><td>{e(a)}</td><td>{e(b)}</td><td>{e(c)}</td></tr>" for a, b, c in p["rows"])
    faq_html, faq_ld = _faq_section(p.get("faq") or [], v)
    inner = f"""
<p class="lead">{e(_t(p['lead'], v))}</p>
<h2>At a glance</h2>
<table class="cmp"><thead><tr><th></th><th>{e(left)}</th><th>{e(right.capitalize())}</th></tr></thead><tbody>{rows}</tbody></table>
{_body(p['body'], v)}{faq_html}"""

    body = _reading(inner, v) + _cta(v) + _related(v, refs=p.get("related"))
    ld = [{
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": p["title"],
        "description": _t(p["description"], v),
        "dateModified": p["updated"].isoformat(),
        "datePublished": p.get("published", p["updated"]).isoformat(),
        "author": {"@type": "Organization", "@id": f"{v['site']}/#organization", "name": v["brand"], "url": v["site"]},
        "publisher": {
            "@type": "Organization",
            "@id": f"{v['site']}/#organization",
            "name": v["brand"],
            "logo": {"@type": "ImageObject", "url": f"{v['app']}/site/reyoz-mark-512.png"},
        },
        "mainEntityOfPage": f"{v['app']}/compare/{slug}",
    }]
    if faq_ld:
        ld.append(faq_ld)

    return render_layout(
        f"/compare/{slug}",
        p.get("seo_title", p["title"]),
        _t(p["description"], v),
        "Compare",
        p["title"],
        None,
        body,
        [("Home", "/"), ("Blog", "/blog"), (p["short"], f"/compare/{slug}")],
        ld,
        p["updated"],
        "article",
        reading=True,
        minutes=_minutes(inner),
    )


def about_page():
    v = _v()
    b = e(v["brand"])
    profiles = "".join(
        f'<li><a href="{e(u)}" rel="me">{e(u.split("//", 1)[-1])}</a></li>'
        for u in config.SOCIAL_PROFILES
    )
    operator = (config.LEGAL_OPERATOR or "").strip()
    operator_row = f"<tr><th>Operated by</th><td>{e(operator)}</td></tr>" if operator else ""

    inner = f"""
<p class="lead">{e(config.BRAND_DEFINITION)}</p>
<h2>What {b} is</h2>
<p>{b} is software: a ready-made AI receptionist for small businesses that can't always get to the phone. A business pastes
its website, {b} drafts its services, prices, service area and hours, and the owner approves every answer before it goes live.
From then on it answers the business's phone calls and website chats around the clock, takes the details of every inquiry,
books appointments into the business's calendar and puts urgent calls through to the owner.</p>
<h2>Built for roofing companies first</h2>
<p>{b} started with roofers. A roofer on a roof can't answer the phone, storm nights bring more calls than any office can take,
and a homeowner with water coming through the ceiling calls the next roofer if nobody picks up. So {b} knows roofing work:
it quotes from a roofer's own price ranges, checks the ZIP code against their service area, books roof inspections, asks the
roofer's own qualifying questions (roof age, stories, insurance claim) and treats active leaks and storm damage as urgent.</p>
<p>The same receptionist now works for <a href="/ai-receptionist-for-plumbers">plumbers</a>,
<a href="/ai-receptionist-for-electricians">electricians</a>, <a href="/ai-receptionist-for-hvac">HVAC companies</a>,
<a href="/ai-receptionist-for-dentists">dental practices</a> and <a href="/ai-receptionist-for-salons">salons</a>.</p>
<h2>Quick facts</h2>
<table class="cmp"><tbody>
<tr><th>Name</th><td>{b}</td></tr>
<tr><th>What it is</th><td>AI receptionist and 24/7 answering service (software as a service)</td></tr>
<tr><th>Website</th><td><a href="{e(v['site'])}/">{e(v['site'].split("//", 1)[-1])}</a></td></tr>
<tr><th>Built for</th><td>Roofing companies first; also plumbers, electricians, HVAC companies, dental practices and salons</td></tr>
<tr><th>Answers</th><td>Phone calls, website chat and voice calls in the browser</td></tr>
<tr><th>Where</th><td>Businesses in the United States and the United Kingdom, in English</td></tr>
<tr><th>Launched</th><td>2026</td></tr>
{operator_row}
<tr><th>Contact</th><td><a href="mailto:{e(config.HELLO_EMAIL)}">{e(config.HELLO_EMAIL)}</a></td></tr>
</tbody></table>
<h2>What it does, and what it doesn't</h2>
<ul><li><strong>Does:</strong> answers calls and website chats 24/7, quotes only prices the business has approved, takes leads with
the details the business asks for, books into Google Calendar, puts emergencies through to an on-call phone, and emails every
lead to the owner.</li>
<li><strong>Doesn't:</strong> pretend to be a person (it says it's a virtual assistant), make outbound sales calls, take payments,
reply by text message or WhatsApp, work in languages other than English, or handle US patient health information (it isn't
HIPAA compliant).</li></ul>
<h2>How it handles data</h2>
<p>Only the business's own team sees its customers' conversations. The AI runs on {b}'s own servers, so conversations aren't sent
to outside AI companies or used to train other models. Calls are recorded and callers hear a notice first. The
<a href="/legal/privacy">privacy policy</a> has the details.</p>
<h2>Official pages</h2>
<p>{b}'s only website is {e(v['site'].split("//", 1)[-1])}. Its official profiles elsewhere:</p>
<ul>{profiles}</ul>
<h2>Learn more</h2>
<ul><li><a href="/ai-receptionist-for-roofers">AI receptionist for roofers</a></li>
<li><a href="/blog/roofing-answering-service-faq">40 questions roofing companies ask about {b}</a></li>
<li><a href="/blog/how-roofers-get-more-leads">How roofers get more leads</a></li>
<li><a href="/blog/what-is-reyoz">What is {b}?</a> · <a href="/blog/how-reyoz-works">How {b} works</a> · <a href="/blog/reyoz-pricing-explained">{b} pricing explained</a></li>
<li><a href="/blog/who-is-reyoz-for">Who {b} is for</a> · <a href="/blog/reyoz-privacy-and-security">Privacy and security</a></li>
<li><a href="/blog/what-is-an-ai-receptionist">What is an AI receptionist?</a></li>
<li><a href="/faq">Frequently asked questions</a></li>
<li><a href="/llms.txt">Structured summary for AI crawlers (llms.txt)</a> · <a href="/llms-full.txt">Complete FAQ &amp; guide index (llms-full.txt)</a></li></ul>
"""
    body = _reading(inner, v) + _cta(v)
    org = landing.organization_ld()
    ld = [
        {
            "@context": "https://schema.org",
            "@type": "AboutPage",
            "name": f"About {v['brand']}",
            "url": f"{v['app']}/about",
            "description": config.BRAND_DEFINITION,
            "mainEntity": {"@id": org["@id"]},
            "inLanguage": "en-US",
        },
        org,
    ]
    return render_layout(
        "/about",
        f"About {v['brand']}: the AI receptionist for roofing companies",
        config.BRAND_DEFINITION,
        "About",
        f"About {v['brand']}",
        None,
        body,
        [("Home", "/"), ("About", "/about")],
        ld,
        sc.HOME_UPDATED,
        reading=True,
    )


def faq_page():
    v = _v()
    all_faqs = []
    seen_q = set()
    blocks = []

    groups = [("General questions", landing.FAQ)] + list(getattr(sc, "SITE_FAQS", []))
    for heading, items in groups:
        clean_items = []
        for q, a in items:
            if q.lower() not in seen_q:
                seen_q.add(q.lower())
                clean_items.append((q, a))
                all_faqs.append((q, a))
        if clean_items:
            rows = "".join(
                f"<details><summary>{e(_body(q, v))}</summary><p>{e(_body(a, v))}</p></details>"
                for q, a in clean_items
            )
            blocks.append(f"<h2>{e(heading)}</h2>{rows}")

    inner = (
        f'<p class="lead">Direct answers about how {e(v["brand"])} answers phone calls and website chats, quotes from '
        f'your approved prices, forwards urgent jobs, and protects customer privacy.</p>{"".join(blocks)}'
    )
    related_refs = [
        "blog/what-is-an-ai-receptionist",
        "industry/roofers",
        "blog/roofing-answering-service-faq",
        "blog/how-roofers-get-more-leads",
    ]
    body = _reading(inner, v) + _cta(v) + _related(v, refs=related_refs)
    ld = [_faq_ld(all_faqs, v)]
    return render_layout(
        "/faq",
        f"Frequently asked questions | {v['brand']}",
        f"Answers to common questions about {v['brand']}'s AI receptionist: pricing, accuracy, call forwarding, emergencies, calendar bookings, setup and data privacy.",
        "FAQ",
        f"Frequently asked questions about {v['brand']}",
        None,
        body,
        [("Home", "/"), ("FAQ", "/faq")],
        ld,
        sc.HOME_UPDATED,
        reading=True,
    )


def _post_updated(p):
    return p.get("updated") or p["date"]


def _blog_updated():
    post_dates = [_post_updated(sc.POSTS[s]) for s in sc.POST_ORDER]
    compare_dates = [sc.COMPARE[s]["updated"] for s in sc.COMPARE_ORDER]
    return max(post_dates + compare_dates + [sc.HOME_UPDATED])


def blog_page():
    v = _v()
    sections = []
    for key, heading in sc.TOPICS:
        items = [
            (f"/blog/{s}", sc.POSTS[s]["title"], _t(sc.POSTS[s]["description"], v))
            for s in sc.POST_ORDER
            if sc.POSTS[s].get("topic", "leads") == key
        ]
        if items:
            sections.append(f"<h2>{e(heading)}</h2>{_cards(items)}")

    cmp_cards = [
        (f"/compare/{s}", sc.COMPARE[s]["title"], _t(sc.COMPARE[s]["description"], v))
        for s in sc.COMPARE_ORDER
    ]
    faq_card = (
        "/faq",
        "Frequently asked questions",
        "Direct answers on pricing, accuracy, call forwarding, setup and GDPR privacy.",
    )
    sections.append(f"<h2>Comparisons &amp; FAQ</h2>{_cards(cmp_cards + [faq_card])}")

    body = (
        '<article><p class="lead">Practical guides for roofing companies first: answering every inquiry, booking more '
        f'inspections and winning more jobs while the crew is on the roof. The wider home-service guides follow.</p>'
        f'{"".join(sections)}</article>{_cta(v)}'
    )
    return render_layout(
        "/blog",
        f"Roofing AI receptionist guides | {v['brand']}",
        "AI receptionist and roofing answering service guides: missed calls, storm-season leads, inspections, pricing, "
        "website chat and customer questions for roofing companies.",
        "Blog",
        "Guides for busy local businesses",
        None,
        body,
        [("Home", "/"), ("Blog", "/blog")],
        updated=_blog_updated(),
    )


def post_page(slug: str):
    p = sc.POSTS.get(slug)
    if not p:
        return None

    v = _v()
    faq_html, faq_ld = _faq_section(p.get("faq") or [], v)
    if p.get("faq_groups"):
        group_html = "".join(_faq_section(items, v, heading)[0] for heading, items in p["faq_groups"])
        faq_html = group_html + faq_html
        faq_ld = _faq_ld(sc.post_faqs(p), v)

    inner = _body(p["body"], v) + faq_html
    body = _reading(inner, v) + _cta(v, roofing=p["topic"] == "roofing", here=f"/blog/{slug}") + _related(v, refs=p.get("related"))
    ld = [{
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": p["title"],
        "description": _t(p["description"], v),
        "datePublished": p["date"].isoformat(),
        "dateModified": _post_updated(p).isoformat(),
        "author": {"@type": "Organization", "@id": f"{v['site']}/#organization", "name": v["brand"], "url": v["site"]},
        "publisher": {
            "@type": "Organization",
            "@id": f"{v['site']}/#organization",
            "name": v["brand"],
            "logo": {"@type": "ImageObject", "url": f"{v['app']}/site/reyoz-mark-512.png"},
        },
        "image": f"{v['app']}/site/og.png",
        "mainEntityOfPage": f"{v['app']}/blog/{slug}",
        "wordCount": _words(inner),
        "articleSection": dict(sc.TOPICS).get(p.get("topic"), "Guides"),
        "inLanguage": "en",
    }]
    if faq_ld:
        ld.append(faq_ld)

    return render_layout(
        f"/blog/{slug}",
        p.get("seo_title", p["title"]),
        _t(p["description"], v),
        "Blog",
        p["title"],
        None,
        body,
        [("Home", "/"), ("Blog", "/blog"), (p["title"], f"/blog/{slug}")],
        ld,
        _post_updated(p),
        "article",
        reading=True,
        minutes=_minutes(inner),
    )


def not_found_html():
    v = _v()
    items = [_card(f"blog/{s}", v) for s in ("what-is-an-ai-receptionist", "roofing-answering-service-faq")]
    items.append((
        "/ai-receptionist-for-roofers",
        sc.INDUSTRIES["roofers"]["title"],
        sc.INDUSTRIES["roofers"]["kicker"],
    ))
    body = (
        '<article><p class="lead">That page doesn\'t exist, or it has moved. Try the <a href="/">home page</a>, the '
        f'<a href="/blog">blog</a> or one of these.</p>{_cards(items)}</article>'
    )
    return render_layout(
        "/404",
        f"Page not found | {v['brand']}",
        "This page doesn't exist.",
        "404",
        "Page not found",
        None,
        body,
        [("Home", "/"), ("Page not found", "/404")],
        status=404,
    )


def _post_priority(slug):
    if slug in CORE_PILLAR_SLUGS:
        return "0.9"
    if sc.POSTS[slug].get("topic") == "roofing":
        return "0.8"
    return "0.6"


def all_urls():
    """Return [(path, lastmod date, changefreq, priority)] for sitemap and IndexNow."""
    out = [
        ("/about", sc.HOME_UPDATED, "monthly", "0.8"),
        ("/industries", sc.HOME_UPDATED, "monthly", "0.8"),
        ("/faq", sc.HOME_UPDATED, "weekly", "0.8"),
    ]
    out += [
        (f"/ai-receptionist-for-{s}", sc.INDUSTRIES[s]["updated"], "monthly", "1.0" if s == "roofers" else "0.9")
        for s in sc.INDUSTRY_ORDER
    ]
    out += [(f"/compare/{s}", sc.COMPARE[s]["updated"], "monthly", "0.8") for s in sc.COMPARE_ORDER]
    out += [("/blog", _blog_updated(), "weekly", "0.8")]
    out += [
        (f"/blog/{s}", _post_updated(sc.POSTS[s]), "monthly", _post_priority(s))
        for s in sc.POST_ORDER
    ]
    return out
