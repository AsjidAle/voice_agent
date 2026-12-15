"""SEO guide, industry, comparison, FAQ, about, and blog data preparation service."""
import re

from app.models import plans as plan_models
from app.models import seo_content as sc
from app.resources.css import guides_css
from app.resources.views import guides as guides_view
from app.services.site import landing
from app.utils import config, site_snapshot

CSS = guides_css()

CORE_PILLAR_SLUGS = {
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
}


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
    has_enterprise = any(p.get("contact_sales") for p in ps["usd"])
    return guides_view.render_plans_table(usd, gbp, has_enterprise, landing._money)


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
    ld = [{
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": f"{v['app']}{u}"}
            for i, (n, u) in enumerate(crumbs)
        ],
    }]
    ld += list(ld_extra)
    return guides_view.render_layout(
        v=v,
        path=path,
        title=title,
        description=description,
        kicker=kicker,
        h1=h1,
        sub=sub,
        body=body,
        crumbs=crumbs,
        ld=ld,
        updated=updated,
        home_updated_year=sc.HOME_UPDATED.year,
        industries=sc.INDUSTRIES,
        industry_order=sc.INDUSTRY_ORDER,
        widget_html=landing.site_widget(),
        og_type=og_type,
        reading=reading,
        status=status,
        minutes=minutes,
        index=index,
        plain=plain,
        home_nav=home_nav,
    )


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
    filled = [(_body(q, v), _body(a, v)) for q, a in items]
    return guides_view.render_faq_section(filled, heading=heading), _faq_ld(items, v)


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


def _related_items(v, exclude=None, refs=None):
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
    return items


def _words(html_text):
    return len(re.sub(r"<[^>]+>", " ", html_text).split())


def _minutes(html_text):
    return max(1, round(_words(html_text) / 220))


def industries_page():
    v = _v()
    cards_items = [
        (f"/ai-receptionist-for-{s}", sc.INDUSTRIES[s]["title"], _t(sc.INDUSTRIES[s]["description"], v))
        for s in sc.INDUSTRY_ORDER
    ]
    body = guides_view.render_industries_body(v["brand"], cards_items)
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
    plural = p["name"].lower()
    inner = guides_view.render_industry_inner(
        brand=v["brand"],
        plural=plural,
        missed_pairs=p["missed"],
        handles=[_t(x, v) for x in p["handles"]],
        convo=[(w, _t(x, v)) for w, x in p["convo"]],
        urgent=_t(p["urgent"], v),
        extra_html=_body(p.get("extra") or "", v),
        steps=sc.STEPS,
        faq_pairs=[(_body(q, v), _body(a, v)) for q, a in p["faq"]],
        guides_items=[_card(r, v) for r in (p.get("guides") or [])],
    )
    body = (
        guides_view.render_reading(inner, v["brand"])
        + guides_view.render_cta(v["brand"])
        + guides_view.render_related(_related_items(v, slug))
    )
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
    faq_html, faq_ld = _faq_section(p.get("faq") or [], v)
    inner = guides_view.render_compare_inner(
        lead=_t(p["lead"], v),
        left=left,
        right=right,
        rows_data=p["rows"],
        body_html=_body(p["body"], v),
        faq_html=faq_html,
    )
    body = (
        guides_view.render_reading(inner, v["brand"])
        + guides_view.render_cta(v["brand"])
        + guides_view.render_related(_related_items(v, refs=p.get("related")))
    )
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
    inner = guides_view.render_about_inner(
        brand=v["brand"],
        site_url=v["site"],
        definition=config.BRAND_DEFINITION,
        operator=(config.LEGAL_OPERATOR or "").strip(),
        hello_email=config.HELLO_EMAIL,
        social_profiles=config.SOCIAL_PROFILES,
    )
    body = guides_view.render_reading(inner, v["brand"]) + guides_view.render_cta(v["brand"])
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
    grouped_faqs = []

    groups = [("General questions", landing.FAQ)] + list(getattr(sc, "SITE_FAQS", []))
    for heading, items in groups:
        clean_items = []
        for q, a in items:
            if q.lower() not in seen_q:
                seen_q.add(q.lower())
                clean_items.append((_body(q, v), _body(a, v)))
                all_faqs.append((q, a))
        if clean_items:
            grouped_faqs.append((heading, clean_items))

    inner = guides_view.render_faq_inner(v["brand"], grouped_faqs)
    related_refs = [
        "blog/what-is-an-ai-receptionist",
        "industry/roofers",
        "blog/roofing-answering-service-faq",
        "blog/how-roofers-get-more-leads",
    ]
    body = (
        guides_view.render_reading(inner, v["brand"])
        + guides_view.render_cta(v["brand"])
        + guides_view.render_related(_related_items(v, refs=related_refs))
    )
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
    sections_data = []
    for key, heading in sc.TOPICS:
        items = [
            (f"/blog/{s}", sc.POSTS[s]["title"], _t(sc.POSTS[s]["description"], v))
            for s in sc.POST_ORDER
            if sc.POSTS[s].get("topic", "leads") == key
        ]
        if items:
            sections_data.append((heading, items))

    cmp_cards = [
        (f"/compare/{s}", sc.COMPARE[s]["title"], _t(sc.COMPARE[s]["description"], v))
        for s in sc.COMPARE_ORDER
    ]
    faq_card = (
        "/faq",
        "Frequently asked questions",
        "Direct answers on pricing, accuracy, call forwarding, setup and GDPR privacy.",
    )
    sections_data.append(("Comparisons & FAQ", cmp_cards + [faq_card]))
    body = guides_view.render_blog_body(v["brand"], sections_data)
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
    body = (
        guides_view.render_reading(inner, v["brand"])
        + guides_view.render_cta(v["brand"], roofing=p["topic"] == "roofing", here=f"/blog/{slug}")
        + guides_view.render_related(_related_items(v, refs=p.get("related")))
    )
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
    body = guides_view.render_not_found_body(items)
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
