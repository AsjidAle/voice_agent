"""Public landing page rendering service and shared site navigation/widget helpers."""
from datetime import date
import html
import json
import os

from app.models import seo_content
from app.services import demo
from app.services.site.landing_assets import (
    AUDIENCE_LD,
    CASES,
    CSS,
    FAQ,
    ICONS,
    LANDING_JS,
    LOGO_SVG,
    NAV_CSS,
    WORKS_WITH,
)
from app.utils import config, site_snapshot

e = html.escape
_PAGE_CACHE = {}


def _icon(name, size=22):
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        f'<path d="{ICONS[name]}"/></svg>'
    )


def _money(cents, cur):
    sym = {"gbp": "£", "usd": "$", "eur": "€"}.get((cur or "gbp").lower(), "")
    if cents % 100 == 0:
        return f"{sym}{cents / 100:,.0f}"
    return f"{sym}{cents / 100:,.2f}"


def _visitor_currency(request):
    """Dollars by default; pounds for UK visitors."""
    country = (request.headers.get("cf-ipcountry") or "").upper()
    if country:
        return "gbp" if country == "GB" else "usd"
    lang = (request.headers.get("accept-language") or "").lower()
    return "gbp" if lang.startswith("en-gb") else "usd"


def _plans(currency):
    return site_snapshot.plans_for(currency)


def _widget_version():
    try:
        return int((config.STATIC_DIR / "widget.js").stat().st_mtime)
    except OSError:
        return 0


def _widget_src():
    if config.WIDGET_URL.startswith("https://"):
        return f"{config.WIDGET_URL}/widget.js"
    return f"{config.BRAND_URL}/widget.js"


def _widget_tag(key, ping=True):
    base = config.WIDGET_URL if config.WIDGET_URL != config.PUBLIC_URL.rstrip("/") else ""
    ping_attr = "" if ping else " data-no-ping"
    return f'<script src="{base}/widget.js?v={_widget_version()}" data-agent="{e(key)}"{ping_attr} async></script>'


def site_widget():
    key = site_snapshot.get().get("site_key")
    return _widget_tag(key) if key else ""


def site_nav(brand, base="", pricing=True):
    """Shared top navigation bar with CSS-only mobile menu."""
    esc = html.escape
    price = f'<a href="{base}#pricing">Pricing</a>' if pricing else ""
    return f"""<header class="nav"><div class="wrap">
  <a class="brand" href="/" aria-label="{esc(brand)} home"><span class="logo" aria-hidden="true">{LOGO_SVG}</span>{esc(brand)}</a>
  <nav class="links" aria-label="Main">
    <a href="{base}#features">Product {_icon('down', 14)}</a><a href="/industries">Industries</a><a href="/blog">Resources</a>{price}
  </nav>
  <div class="nav-cta"><a class="btn ghost sm" href="/login">Sign in</a><a class="btn primary sm" href="/signup">Get started {_icon('arrow', 15)}</a></div>
  <details class="mmenu"><summary aria-label="Menu"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path class="mm-open" d="M4 7h16M4 12h16M4 17h16"/><path class="mm-close" d="M6 6l12 12M18 6L6 18"/></svg></summary>
    <nav class="mm-panel" aria-label="Menu">
      <a href="{base}#features">Product</a><a href="/industries">Industries</a><a href="/blog">Resources</a>{price}<a href="{base}#faq">FAQ</a>
      <div class="mm-cta"><a class="btn ghost" href="/login">Sign in</a><a class="btn primary" href="/signup">Get started {_icon('arrow', 16)}</a></div>
    </nav></details>
</div></header>"""


def _plan_extras(plan):
    lim = plan["limits"]
    extras = []
    if lim.get("messages_per_month") is not None:
        extras.append(f"{lim['messages_per_month']:,} messages a month")
    if lim.get("call_minutes_per_month"):
        extras.append(f"{lim['call_minutes_per_month']:,} call minutes a month")
    if lim.get("seats"):
        suffix = "s" if lim["seats"] != 1 else ""
        extras.append(f"{lim['seats']} user{suffix}")
    if "booking" in plan["features"]:
        n = 1 if lim.get("google_calendars") is None else lim["google_calendars"]
        if n:
            cal_suffix = "s" if n != 1 else ""
            order_note = ", filled in order" if n > 1 else ""
            extras.append(f"{n} Google calendar{cal_suffix}{order_note}")
    return extras


def _plan_card_html(plan, labels):
    extras = _plan_extras(plan)
    feats = "".join(f"<li>{_icon('check', 15)}{e(x)}</li>" for x in extras)
    feats += "".join(f"<li>{_icon('check', 15)}{e(labels.get(f, f))}</li>" for f in plan["features"])

    if plan["contact_sales"]:
        price_html = '<div class="price"><b>Custom</b></div>'
        cta_html = (
            f'<a class="btn ghost" href="mailto:{e(config.HELLO_EMAIL)}?subject=Enterprise%20plan">'
            f'Talk to us {_icon("arrow", 16)}</a>'
            '<p class="pnote">Priced around your branches and volume.</p>'
        )
    else:
        pm = plan["price"].get("month") or 0
        py = plan["price"].get("year") or 0
        full = pm * 12
        saving = full - py if (py and full > py) else 0
        was = f'<s aria-label="was {_money(full, plan["currency"])}">{_money(full, plan["currency"])}</s>' if saving else ""
        save = (
            f'<p class="psave">You save {_money(saving, plan["currency"])}'
            f'<span> · {_money(round(py / 12), plan["currency"])}/month</span></p>'
            if saving
            else ""
        )
        price_html = (
            f'<div class="price pm"><b>{_money(pm, plan["currency"])}</b><span>/month</span></div>'
            f'<div class="price py">{was}<b>{_money(py, plan["currency"])}</b><span>/year</span></div>{save}'
        )
        kind = "primary" if plan["highlighted"] else "ghost"
        cta_html = (
            f'<a class="btn {kind} plink pm" href="/signup?plan={e(plan["id"])}&amp;interval=month">Get {e(plan["name"])} {_icon("arrow", 16)}</a>'
            f'<a class="btn {kind} plink py" href="/signup?plan={e(plan["id"])}&amp;interval=year">Get {e(plan["name"])} yearly {_icon("arrow", 16)}</a>'
            '<p class="pnote"><span class="pm">30% off your first month.</span><span class="py">Billed yearly.</span> Cancel anytime.</p>'
        )

    hl_cls = " hl" if plan["highlighted"] else ""
    badge = "<span class=badge>Most popular</span>" if plan["highlighted"] else ""
    return (
        f'<article class="plan{hl_cls}">{badge}'
        f'<h3>{e(plan["name"])}</h3><p class="tag">{e(plan["tagline"])}</p>'
        f"{price_html}<ul>{feats}</ul>{cta_html}</article>"
    )


def _pricing_html(plans, labels):
    if not plans:
        return ""
    cards = "".join(_plan_card_html(p, labels) for p in plans)
    return f"""
<section id="pricing" class="sec" aria-labelledby="pricing-h">
  <div class="wrap">
    <input type="radio" name="bill" id="bill-m" checked aria-label="Monthly billing"><input type="radio" name="bill" id="bill-y" aria-label="Yearly billing">
    <div class="pricing">
      <div class="shead">
        <div><p class="kicker">Pricing</p><h2 id="pricing-h">Pick a plan. 30% off your first month.</h2></div>
        <div><p class="sub">No setup fee. Change plan or cancel whenever you like.</p>
          <div class="toggle" role="group" aria-label="Billing period"><label for="bill-m">Monthly</label><label for="bill-y">Yearly <em>2 months free</em></label></div></div>
      </div>
      <div class="plans">{cards}</div>
    </div>
  </div>
</section>"""


def _render_case_messages(case, initial):
    pace = 0.8
    t = 0.3 * pace
    rows = []
    at = []

    for message in case["msgs"]:
        kind = message[0]
        text = message[1]
        if kind == "c":
            rows.append(f'<div class="cm c" style="--d:{t:.2f}s"><div class="bub">{e(text)}</div></div>')
            at.append(t)
            t += 1.3 * pace
        elif kind == "s":
            rows.append(f'<div class="cm sys" style="--d:{t:.2f}s">{e(text)}</div>')
            at.append(t)
            t += 1.1 * pace
        else:
            av = f'<span class="av">{initial}</span>' if kind == "a" else '<span class="av p">S</span>'
            rows.append(f'<div class="cm typing" style="--d:{t:.2f}s">{av}<div class="bub"><i></i><i></i><i></i></div></div>')
            t += 1.0 * pace
            slots = ""
            if len(message) > 2:
                slots = "".join(f'<i class="{"on" if j == 1 else ""}">{e(x)}</i>' for j, x in enumerate(message[2]))
            slot_html = f"<span class=sl>{slots}</span>" if slots else ""
            rows.append(f'<div class="cm {kind}" style="--d:{t:.2f}s">{av}<div class="bub">{e(text)}{slot_html}</div></div>')
            at.append(t)
            t += 1.6 * pace

    return "".join(rows), at, t, pace


def _cases_html(initial):
    tabs = []
    panels = []

    for idx, case in enumerate(CASES):
        selected = idx == 0
        rows_html, at, end_t, pace = _render_case_messages(case, initial)
        tone, otitle, odetail = case["out"]
        adjusted_t = end_t - 0.6 * pace
        dur = (adjusted_t + 2.8 * pace) * 0.9

        steps_html = "".join(
            f'<li style="--d:{at[min(ix, len(at) - 1)] + (0.45 + k * 0.25) * pace:.2f}s">'
            f'<span class="si">{_icon(ic, 14)}</span>'
            f'<div><b>{e(title)}</b><small>{e(detail)}</small></div><em>✓</em></li>'
            for k, (ix, ic, title, detail) in enumerate(case["steps"])
        )

        is_call = case["channel"] == "Call"
        channel_line = (
            '<small class="live">● On call · <span class="wv"><i></i><i></i><i></i><i></i><i></i></span></small>'
            if is_call
            else f'<small>Website chat · {e(case["when"])}</small>'
        )
        head = f'<span class="av">{initial}</span><div><b>{e(demo.SAMPLE)}</b>{channel_line}</div>'

        tabs.append(
            f'<button class="ct" role="tab" id="ct{idx}" aria-controls="cp{idx}" '
            f'aria-selected="{str(selected).lower()}" tabindex="{0 if selected else -1}" data-dur="{dur:.1f}">'
            f'<span class="lbl">{e(case["tag"])}</span><i class="bar"></i></button>'
        )

        on_cls = " on" if selected else ""
        hidden_attr = "" if selected else " hidden"
        detail_html = f"<span>{e(odetail)}</span>" if odetail else ""
        panels.append(
            f'<div class="cp{on_cls}" role="tabpanel" id="cp{idx}" aria-labelledby="ct{idx}"{hidden_attr}>'
            f'<div class="cap"><b>{e(case["cap"][0])}</b> {e(case["cap"][1])}</div><div class="stg">'
            f'<div class="chatpane"><div class="cv-h">{head}</div><div class="cv-b">{rows_html}</div></div>'
            f'<div class="bts"><div class="bts-h"><span class="pulse"></span>Behind the scenes<small>{e(case["when"])}</small></div>'
            f'<ol>{steps_html}</ol>'
            f'<div class="bts-out {tone}" style="--d:{adjusted_t + 0.3 * pace:.2f}s"><small><i></i>Result</small>'
            f'<b>{e(otitle)}</b>{detail_html}</div></div></div></div>'
        )

    return (
        f'<div class="calls"><div class="ctabs" role="tablist" aria-label="Example calls">{"".join(tabs)}</div>'
        f'<div class="cview">{"".join(panels)}</div></div>'
    )


def organization_ld():
    brand = config.BRAND_NAME
    app = config.PUBLIC_URL.rstrip("/")
    site = config.BRAND_URL

    ld = {
        "@context": "https://schema.org",
        "@type": "Organization",
        "@id": f"{site}/#organization",
        "name": brand,
        "alternateName": [f"{brand} AI", f"{brand} AI receptionist", site.split("//", 1)[-1]],
        "url": site + "/",
        "logo": {"@type": "ImageObject", "url": f"{app}/site/reyoz-mark-512.png", "width": 512, "height": 512},
        "image": f"{app}/site/og.png",
        "description": config.BRAND_DEFINITION,
        "disambiguatingDescription": (
            f"{brand} ({site.split('//', 1)[-1]}) is an AI receptionist and 24/7 answering service "
            "software platform for roofing companies and home service businesses—distinct from any "
            "esports player or gaming content creator."
        ),
        "mainEntityOfPage": f"{site}/about",
        "slogan": "You're with a customer. We'll answer the phone.",
        "foundingDate": "2026",
        "knowsAbout": [
            "AI receptionist", "AI phone receptionist", "AI virtual receptionist",
            "Artificial intelligence receptionist", "Roofing answering service",
            "Answering service for roofers", "AI receptionist for plumbers",
            "AI receptionist for electricians", "Electrician answering service",
            "AI receptionist for salons", "Roofing lead capture",
            "Call answering for contractors", "Website chat for home service businesses",
            "Appointment booking",
        ],
        "areaServed": [
            {"@type": "Country", "name": "United States"},
            {"@type": "Country", "name": "United Kingdom"},
        ],
        "audience": AUDIENCE_LD,
        "email": config.INFO_EMAIL,
        "contactPoint": [
            {"@type": "ContactPoint", "contactType": "customer support", "email": config.SUPPORT_EMAIL},
            {"@type": "ContactPoint", "contactType": "sales", "email": config.HELLO_EMAIL},
            {"@type": "ContactPoint", "contactType": "billing support", "email": config.BILLING_EMAIL},
        ],
    }
    if config.LEGAL_ENTITY != brand:
        ld["legalName"] = config.LEGAL_ENTITY
    if config.SOCIAL_PROFILES:
        ld["sameAs"] = config.SOCIAL_PROFILES
    return ld


def _build_home_ld(brand, app, site, title, plans):
    offers = [
        {
            "@type": "Offer",
            "name": p["name"],
            "price": f'{p["price"]["month"] / 100:.2f}',
            "priceCurrency": p["currency"].upper(),
            "category": "subscription",
        }
        for p in plans
        if not p["contact_sales"] and p["price"].get("month")
    ]
    org_id = f"{site}/#organization"
    site_id = f"{site}/#website"
    prod_id = f"{site}/#product"

    app_ld = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "@id": prod_id,
        "name": brand,
        "alternateName": [f"{brand} AI receptionist", "AI phone receptionist", "AI virtual receptionist"],
        "applicationCategory": "BusinessApplication",
        "applicationSubCategory": "AI receptionist",
        "operatingSystem": "Web",
        "description": config.BRAND_DEFINITION,
        "url": app + "/",
        "brand": {"@id": org_id},
        "publisher": {"@id": org_id},
        "audience": AUDIENCE_LD,
        "mainEntityOfPage": f"{site}/about",
        "featureList": [
            "24/7 phone call, website chat and browser voice answering",
            "Quotes from owner-approved roofing and trade price ranges",
            "Service-area ZIP code and postcode qualification",
            "Active leak and storm-damage emergency transfer with call whisper",
            "Direct roof inspection booking into Google Calendar",
        ],
    }
    if offers:
        app_ld["offers"] = offers

    return [
        organization_ld(),
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "@id": site_id,
            "name": brand,
            "alternateName": [f"{brand} AI receptionist", site.split("//", 1)[-1]],
            "url": site + "/",
            "publisher": {"@id": org_id},
        },
        {
            "@context": "https://schema.org",
            "@type": "WebPage",
            "@id": f"{site}/#webpage",
            "url": app + "/",
            "name": title,
            "description": config.BRAND_DEFINITION,
            "isPartOf": {"@id": site_id},
            "mainEntity": {"@id": org_id},
            "about": {"@id": prod_id},
            "primaryImageOfPage": {"@type": "ImageObject", "url": f"{app}/site/og.png"},
            "inLanguage": "en-US",
        },
        app_ld,
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                for q, a in FAQ
            ],
        },
    ]


def _hero_section(brand, talk, initial, sample):
    return f"""<section class="hero2"><div class="h-photo" aria-hidden="true"></div><div class="wrap">
  <div>
    <p class="kicker">24/7 AI receptionist · Built for roofing companies &amp; local trades</p>
    <h1>Your <span>AI receptionist</span> that answers every call and books the job.</h1>
    <p class="lede">{e(brand)} is an AI phone &amp; website receptionist that picks up while you're on a roof or with a customer, so you never lose a lead. It quotes strictly from your prices, books into Google Calendar and puts emergencies right through to you.</p>
    <div class="ctas"><a class="btn primary" href="/signup">Get started {_icon('arrow', 18)}</a>{talk}</div>
    <ul class="ticks"><li>{_icon('check', 17)}30% off your first month</li><li>{_icon('check', 17)}Live in about 10 minutes</li>
      <li>{_icon('check', 17)}Cancel any time</li></ul>
  </div>
  <div class="h-art" aria-label="Example conversation">
    <div class="gw">
      <div class="hbadge" aria-hidden="true"><span>{_icon('clock', 18)}</span><div><b>24/7</b><small>Answering</small></div></div>
      <div class="gw-h"><span class="av">{initial}</span><div><b>{sample}</b><small>Online ●</small></div><span class="more">{_icon('more', 18)}</span></div>
      <div class="gw-b">
        <div class="gw-r"><span class="ba">{initial}</span><div class="gw-m">Hi, you're through to {sample}. What can I help with?</div></div>
        <div class="gw-u">Do you do free quotes?</div>
        <div class="gw-r"><span class="ba">{initial}</span><div class="gw-m">We do. Someone comes out, checks the roof and sends you a written quote within two days. Shall I book that in?
          <a class="bk" href="#top" data-open-demo>Book a visit</a></div></div>
      </div>
      <div class="gw-f">{_icon('spark', 16)}<span class="inp">Type a message…</span><span class="snd">{_icon('send', 14)}</span></div>
    </div>
    <div class="hside">
      <div class="hchip"><span>{_icon('chat', 16)}</span>Quotes from your price list</div>
      <div class="hchip"><span>{_icon('lead', 16)}</span>Takes name, number and ZIP code</div>
      <div class="hchip"><span>{_icon('alert', 16)}</span>Puts emergencies through to you</div>
      <p class="hnote" aria-hidden="true"><svg width="38" height="30" viewBox="0 0 38 30" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M36 26C26 24 14 18 4 6M4 6l1 9M4 6l9 2"/></svg>Your new<br>receptionist</p>
    </div>
  </div>
</div></section>"""


def _features_and_how_sections(brand, sample, sample_site, sample_key):
    works = "".join(f"<li>{_icon('window', 20)}{e(n)}</li>" for n in WORKS_WITH)
    return f"""<section class="logos" aria-label="Works with"><div class="wrap">
  <p>Works on the website you already have</p>
  <ul>{works}</ul>
</div></section>

<section id="features" class="sec" aria-labelledby="features-h"><div class="wrap">
  <div class="shead">
    <p class="kicker">What {e(brand)} does</p>
    <h2 id="features-h">{e(brand)}: an AI receptionist that knows your roofing price list.</h2>
    <p class="sub">Point it at your website, check what it says, and it starts taking inquiries for you. You stay in charge of every answer.</p>
  </div>
  <div class="fx">
    <div class="fx-side left">
      <div class="note"><b>Answers the usual questions</b><p>Prices, areas, guarantees and opening hours, straight from details you've signed off.</p></div>
      <div class="note"><b>Books inspections</b><p>Offers the real free slots in your calendar and books the one they pick.</p></div>
      <div class="note"><b>Sticks to what you've approved</b><p>If it isn't in your answers, it says so and takes a message instead.</p></div>
    </div>
    <div class="fx-chat" aria-hidden="true">
      <div class="fc-h"><span class="av">{sample[:1]}</span><div><b>{sample}</b><small>Replies right away</small></div></div>
      <div class="fc-b">
        <div class="u">How much is gutter cleaning for a single-story house?</div>
        <div class="a">Usually $120 to $220 for a single-story house, depending on access.<span class="tag">From your price list</span></div>
        <div class="u">Can someone come and look this week?</div>
        <div class="a">I can book a free visit. Which suits you?
          <span class="sl"><i>Tue 9:00</i><i class="on">Tue 2:00</i><i>Thu 11:00</i></span></div>
        <div class="u">Tuesday 2pm. Sam Jones, (303) 555-0123, 80211.</div>
        <div class="a">You're booked in for Tuesday at 2pm, Sam. See you then.</div>
      </div>
    </div>
    <div class="fx-side right">
      <div class="note out"><b>Gets the details you need</b>
        <div class="lead2"><div><span>New lead</span><em>Sent to you</em></div>
          <dl><dt>Name</dt><dd>Sam Jones</dd><dt>Phone</dt><dd>(303) 555-0123</dd><dt>ZIP code</dt><dd>80211</dd><dt>Job</dt><dd>Gutter cleaning</dd><dt>Visit</dt><dd>Tue 2:00 pm</dd></dl></div></div>
      <div class="note out"><b>Spots an emergency</b>
        <div class="alert2"><i></i><div>Water coming in · 80211<small>Put through to on-call · 11:42 pm</small></div></div></div>
    </div>
  </div>
</div></section>

<section id="how" class="sec how-scroll" aria-labelledby="how-h"><div class="how-track"><div class="wrap how2 how-sticky">
  <div>
    <p class="kicker">How it works</p>
    <h2 id="how-h">Up and running in three steps.</h2>
    <p class="sub">Nothing to write and nothing to train. Most of the work is checking it's got your details right.</p>
    <ol class="steps2"><span class="fill" aria-hidden="true"></span>
      <li class="on" data-step="0"><span class="n">1</span><div><h3>Paste your website</h3><p>We read your pages and pull out your services, areas, hours, guarantees and prices.</p><small>A couple of minutes</small></div></li>
      <li data-step="1"><span class="n">2</span><div><h3>Check what it will say</h3><p>Go through its answers, fill any gaps and decide what it asks every customer.</p><small>As long as you like</small></div></li>
      <li data-step="2"><span class="n">3</span><div><h3>Add it to your website</h3><p>It's one line of code. If someone else looks after your site, send it to them.</p><small>About a minute</small></div></li>
    </ol>
    <a class="btn primary" href="/signup">Get started {_icon('arrow', 17)}</a>
  </div>
  <div class="stage">
<div class="setup panel on" data-step="0" aria-hidden="true"><div class="edge" data-n="1" aria-hidden="true"><i></i><i></i><i></i></div>
    <div class="su-h"><b>Set up your assistant</b><span class="stn"><b>1</b>/3</span></div>
    <div class="su-url"><span>{_icon('globe', 15)} {sample_site}</span><em>Read my website</em></div>
    <div class="su-prog"><div><span>Read <em data-count="42">42</em> pages</span><b class="dn">Done ✓</b><b class="rd">Reading…</b></div><i></i></div>
    <div class="su-found">
      <div><h4>Services</h4><p><span>Roof repairs</span><span>Gutter cleaning</span><span>Fascias &amp; soffits</span><span>Flat roofing</span><span>Chimney work</span></p></div>
      <div><h4>Areas covered</h4><p><span>Denver</span><span>Aurora</span><span>Lakewood</span><span>Littleton</span><span>Boulder</span></p></div>
      <div><h4>Opening hours</h4><p><span>Mon–Fri 8am–5pm</span><span>Sat 9am–12pm</span></p></div>
      <div><h4>Prices</h4><p><span>Gutter cleaning $120–$220</span><span>Roof repairs from $250</span></p></div>
      <div><h4>Guarantee</h4><p><span>10 years on new roofs</span></p></div>
    </div>
    <div class="su-f"><span>Found 15 details to check</span><b>Next: check what it will say {_icon('arrow', 14)}</b></div>
  </div>
    <div class="setup panel" data-step="1" aria-hidden="true"><div class="edge" data-n="2" aria-hidden="true"><i></i><i></i><i></i></div>
      <div class="su-h"><b>Check what it will say</b><span class="stn"><b>2</b>/3</span></div>
      <div class="ck-prog"><div><span><em data-count="12">12</em> of 15 checked</span><b><em data-count="80">80</em>%</b></div><i style="--w:80%"></i></div>
      <div class="ck-list">
        <div class="ck ok"><div><small>How much is gutter cleaning?</small><p>Usually $120 to $220 for a single-story house, depending on access.</p></div><em>Approved ✓</em></div>
        <div class="ck ok"><div><small>Do you cover Boulder?</small><p>Yes, we cover Boulder and the surrounding towns.</p></div><em>Approved ✓</em></div>
        <div class="ck ok"><div><small>Are you open on Saturdays?</small><p>Yes, Saturday 9am to 12pm.</p></div><em>Approved ✓</em></div>
        <div class="ck gap"><div><small>Are you insured?</small><p class="in">$2M general liability<i></i></p></div><em class="btnish">Approve</em></div>
      </div>
      <div class="ck-q"><b>Questions it asks callers</b><p><span>Name</span><span>Phone</span><span>ZIP code</span><span>How urgent</span><span class="own">Parking nearby</span></p></div>
      <div class="su-f"><span>3 left to check</span><b>Next: add it to your website {_icon('arrow', 14)}</b></div>
    </div>
    <div class="setup panel" data-step="2" aria-hidden="true"><div class="edge" data-n="3" aria-hidden="true"><i></i><i></i><i></i></div>
      <div class="su-h"><b>Add it to your website</b><span class="stn"><b>3</b>/3</span></div>
      <div class="ad-tabs"><span class="on">WordPress</span><span>Wix</span><span>Squarespace</span><span>Any other site</span></div>
      <div class="ad-code"><code>&lt;script src="{e(_widget_src())}" data-agent="{sample_key}" async&gt;&lt;/script&gt;</code><em>Copy</em></div>
      <div class="ad-send">{_icon('chat', 14)} Or email it to whoever looks after your website</div>
      <div class="ad-site">
        <div class="ad-bar"><i></i><i></i><i></i><span>{sample_site}</span></div>
        <div class="ad-body"><div class="sk"><b></b><b class="w70"></b><b class="w50"></b><b class="blk"></b></div>
          <div class="ad-bubble">Hi, can I help with anything?</div><span class="ad-launch">{_icon('chat', 18)}</span></div>
      </div>
      <div class="su-f"><span class="live">● Live on {sample_site}</span><span class="wait">Waiting for your website…</span><b>You're all set {_icon('check', 14)}</b></div>
    </div>
  </div>
</div></div></section>"""


def _dashboard_and_cases_sections(initial, sample, sample_short, site_key, cases_html):
    side = "".join(
        f'<span class="{"on" if n == "Agents" else ""}">{_icon(i, 15)}{n}</span>'
        for i, n in [
            ("home", "Home"), ("bot", "Agents"), ("chat", "Conversations"), ("users", "Leads"),
            ("chart", "Analytics"), ("book", "Knowledge"), ("puzzle", "Integrations"), ("gear", "Settings"),
        ]
    )
    trades_links = " · ".join(
        f'<a href="/ai-receptionist-for-{s}">{e(seo_content.INDUSTRIES[s]["name"])}</a>'
        for s in seo_content.INDUSTRY_ORDER
    )
    cases_note = "." if site_key else "; try the live demo to see real replies."

    return f"""<section id="product" class="sec" aria-labelledby="product-h"><div class="wrap"><div class="studio">
  <div>
    <p class="kicker">Your dashboard</p>
    <h2 id="product-h">Everything it says, you can see and change.</h2>
    <p class="sub">Edit its answers, choose the questions it asks and try it yourself before it goes anywhere near a customer.</p>
    <a class="btn ghost" href="/signup">Get started {_icon('arrow', 17)}</a>
  </div>
  <div class="app" aria-hidden="true">
    <div class="app-side"><div class="who"><i>{initial}</i></div><div class="org">{sample} {_icon('down', 12)}</div>{side}</div>
    <div class="app-main">
      <div class="app-head"><div><b>{sample_short} assistant</b> <span class="live">● Live</span><small>Last updated 2m ago</small></div><span class="save">Save changes</span></div>
      <div class="tabs"><span class="on">Configure</span><span>Knowledge</span><span>Test</span><span>Deploy</span><span>Analytics</span></div>
      <div class="app-cols">
        <div class="box"><h4>Assistant</h4>
          <label>Name</label><div class="fld">{sample_short} assistant</div>
          <label>Greeting</label><div class="fld">Hi, you're through to {sample}. How can I help?</div>
          <div class="two"><div><label>Tone</label><div class="fld">Friendly, to the point</div></div><div><label>Voice</label><div class="fld">Emma · British {_icon('down', 12)}</div></div></div>
          <div class="tg"><span>Answer out of hours</span><i class="sw on"></i></div>
          <div class="tg"><span>Put emergencies through to on-call</span><i class="sw on"></i></div>
          <div class="tg"><span>Offer inspection slots</span><i class="sw on"></i></div>
        </div>
        <div class="box prev"><h4>Live preview</h4>
          <div class="pv">
            <div class="row"><span class="bot">{initial}</span><div class="m a">Hi, you're through to {sample}. How can I help?</div></div>
            <div class="urow"><div class="m c">One of my gutters is hanging off after the wind.</div></div>
            <div class="row"><span class="bot">{initial}</span><div class="m a">Sorry to hear that. Please don't climb up to check it. Can I take your name?</div></div>
            <div class="urow"><div class="m c">Dave Turner</div></div>
            <div class="row"><span class="bot">{initial}</span><div class="m a">Thanks Dave. What's the ZIP code of the property?</div></div>
          </div>
          <div class="pv-in"><span>Type a message…</span><i>{_icon('send', 12)}</i></div>
        </div>
      </div>
      <div class="qstrip"><b>Questions it asks</b>
        <span>Name <em>Mandatory</em></span><span>Phone <em>Mandatory</em></span><span>ZIP code <em>Mandatory</em></span>
        <span>How urgent <em class="r">Required</em></span><span>Parking nearby <em class="o">Your own</em></span></div>
    </div>
  </div>
</div></div></section>

<section id="cases" class="sec" aria-labelledby="cases-h"><div class="wrap">
  <div class="shead">
    <div><p class="kicker">Example roofing calls</p><h2 id="cases-h">Handles the roofing calls you actually get.</h2></div>
    <div><p class="sub">It's set up for the work you do. For a roofer, that means knowing a slipped tile from a burst downpipe, and which one can wait. These are illustrations for {sample}, a made-up roofing business{cases_note}</p></div>
  </div>
  {cases_html}
  <p class="trades">See it for your trade: {trades_links}</p>
  <p class="trades">Roofing guides: <a href="/ai-receptionist-for-roofers">Roofing answering service &amp; AI receptionist</a> · <a href="/blog/roofing-answering-service-faq">Roofers' questions answered</a> · <a href="/blog/how-roofers-get-more-leads">How roofers get more leads</a> · <a href="/blog/roofing-answering-service-vs-ai-receptionist">Roofing answering service vs AI</a> · <a href="/blog/hail-damage-roof-calls">Hail damage calls</a> · <a href="/blog/roof-leak-call-script">Roof leak call script</a> · <a href="/blog/google-local-services-ads-roofers">Local Services Ads</a></p>
  <p class="trades">AI receptionist guides: <a href="/blog/what-is-an-ai-receptionist">What is an AI receptionist?</a> · <a href="/compare/ai-receptionist-vs-answering-service">AI receptionist vs answering service</a> · <a href="/compare/ai-receptionist-vs-virtual-receptionist">AI receptionist vs virtual receptionist</a> · <a href="/blog/ai-receptionist-cost">AI receptionist cost</a></p>
</div></section>"""


def _voice_and_tools_sections(brand, sample):
    wave = "".join(
        f'<i style="--h:{h}px"></i>'
        for h in (8, 14, 24, 18, 32, 12, 26, 10, 20, 30, 16, 12, 22, 8, 18, 28, 14, 10)
    )
    return f"""<section id="voice" class="sec" aria-labelledby="voice-h"><div class="wrap split">
  <div><p class="kicker">Voice &amp; phone</p>
    <h2 id="voice-h">Customers can call it, not just type.</h2>
    <p class="sub">Plenty of people would rather talk. Your AI phone receptionist answers calls from your website or your own number, and callers can cut in just like they would with a person.</p>
    <ul class="ticklist">
      <li><span>{_icon('mic', 18)}</span><div><b>A call button on your website</b><small>One tap and they're talking to it. No app, no download.</small></div></li>
      <li><span>{_icon('phone', 18)}</span><div><b>Your own phone number</b><small>Connect a number and it picks up day and night, passing calls on by your rules.</small></div></li>
      <li><span>{_icon('users', 18)}</span><div><b>Your voice, if you like</b><small>Pick from a few voices.</small></div></li>
    </ul>
    <a class="btn ghost" href="#top" data-open-demo>{_icon('phone', 17)}Try calling it</a></div>
  <div class="callcard" aria-hidden="true">
    <div class="cc-top"><span>{_icon('phone', 13)} Call from your website</span><span>11:42 pm</span></div>
    <div class="ring">{_icon('phone', 34)}</div><b>{sample}</b><span class="st">● On call · 01:12</span>
    <div class="wave">{wave}</div>
    <div class="lines">
      <div class="me">Hi, one of my gutters is hanging off after the wind.</div>
      <div>Sorry to hear that. Please don't go up a ladder to check it. Can I take your name?</div>
      <div class="me">It's Dave Turner.</div>
      <div>Thanks Dave. What's the ZIP code of the property?</div>
      <div class="me">80211.</div>
      <span class="listen"><i></i><i></i><i></i> Listening…</span>
    </div>
    <div class="cc-lead">
      <div class="cc-lh"><b>Taking details</b><span>3 of 4</span></div>
      <div class="cc-row"><span>Name</span><b>Dave Turner</b><em>✓</em></div>
      <div class="cc-row"><span>Job</span><b>Gutter hanging off</b><em>✓</em></div>
      <div class="cc-row"><span>ZIP code</span><b>80211</b><em>✓</em></div>
      <div class="cc-row wait"><span>Phone</span><b>Asking next…</b><em>○</em></div>
    </div>
    <div class="callbtns"><span>{_icon('mic', 18)}</span><span>{_icon('window', 18)}</span><span>{_icon('chat', 18)}</span><span class="end">{_icon('phone', 18)}</span></div>
  </div>
</div></section>

<section id="stats" class="band" aria-label="At a glance"><div class="wrap">
  <p class="stmt"><span class="w">It</span> <span class="w">answers</span> <span class="w hl">24/7,</span> <span class="w">replies</span> <span class="w">to</span> <span class="w">most</span> <span class="w">questions</span> <span class="w">in</span> <span class="w hl">under</span> <span class="w hl">a</span> <span class="w hl">second,</span> <span class="w">and</span> <span class="w">you</span> <span class="w">can</span> <span class="w">have</span> <span class="w">it</span> <span class="w">live</span> <span class="w">in</span> <span class="w hl">10</span> <span class="w hl">minutes.</span></p>
  <p class="stmt-sub">Every answer comes from details you've approved. No setup fee, no contract.</p>
</div></section>

<section id="tools" class="sec" aria-label="Works with your tools"><div class="wrap hubwrap flip solo">
  <div class="hub scatter" aria-hidden="true">
    <svg class="hub-lines"></svg>
    <div class="node n1"><span class="nh">{_icon('window', 15)} Your website</span>
      <p class="chips"><i>WordPress</i><i>Wix</i><i>Squarespace</i><i>Shopify</i><i>Webflow</i></p><small>Chat and call button, added in one line</small></div>
    <div class="node n2"><span class="nh">{_icon('cal', 15)} Your calendar</span>
      <div class="evt"><b>Tue 2:00 pm</b><span>Roof inspection · Sam Jones</span></div><small>Google · Outlook · Apple</small></div>
    <div class="node n5"><span class="nh">{_icon('phone', 15)} Your phone line</span>
      <div class="inc"><div><b>Incoming call</b><span>0113 496 0957</span></div><em>Answered</em></div><small>Calls to your business number, answered for you</small></div>
    <div class="node n6"><span class="nh">{_icon('send', 15)} <span>Text<span class="sm-only"> &amp; email</span> alerts</span></span>
      <div class="sms">Emergency at 80211: water coming in. Linda, <span style="white-space:nowrap">(303) 555-0145</span></div><small>For emergencies and handovers</small></div>
    <div class="node n7"><span class="nh">{_icon('chart', 15)} Your dashboard</span>
      <div class="dash"><p><b>Sam Jones</b><span>Gutter repair</span><em>New</em></p><p><b>Linda Hart</b><span>Leak</span><em class="done">Called back</em></p></div><small>Every chat, call and lead in one place</small></div>
    <div class="core"><span class="logo" aria-hidden="true">{LOGO_SVG}</span><b>{e(brand)}</b><small>answering 24/7</small></div>
    <div class="node n3"><span class="nh">{_icon('chat', 15)} Email alerts</span>
      <div class="inbox"><p class="ib-top"><span>{e(brand)}</span><em>9:44 pm</em></p><b>New lead: Sam Jones</b><span>80211 · Gutter repair · this week</span></div><small>Every lead, with the details already taken</small></div>
    <div class="node n4"><span class="nh">{_icon('phone', 15)} Your cell phone</span>
      <div class="call"><i></i><div><b>Urgent: water coming in</b><span>Put through to on-call</span></div></div></div>
  </div>
</div></section>"""


def _accuracy_and_security_sections(brand, initial, sample_site):
    return f"""<section id="accuracy" class="sec" aria-labelledby="acc-h"><div class="wrap split accwrap">
  <div><p class="kicker">No guesswork</p>
    <h2 id="acc-h">It won't promise what you don't offer.</h2>
    <p class="sub">Prices, guarantees and lead times only come from details you've approved. It can't go live until the basics are filled in, and anything it's unsure about gets passed to you.</p>
    <a class="more-link" href="/signup">Try it free {_icon('arrow', 17)}</a></div>
  <div class="vs"><table data-reveal>
    <colgroup><col style="width:34%"><col style="width:29%"><col style="width:37%"></colgroup>
    <thead><tr><th class="cap">When a customer calls</th><th class="vm"><b>Voicemail</b><small>What most callers get now</small></th><th class="us"><span class="uh"><span class="vs-logo">{initial}</span><span><b>{e(brand)}</b><small>Your assistant</small></span></span></th></tr></thead>
    <tbody>
      <tr style="--i:0"><th scope="row"><span class="rl"><i class="ri">{_icon('moon', 15)}</i>Answers at 10 pm</span></th><td class="vm"><span class="c"><i class="x">{_icon('plus', 12)}</i><span>Beep</span></span></td><td class="us"><span class="c"><i class="tk">{_icon('check', 12)}</i><span>Right away</span></span></td></tr>
      <tr style="--i:1"><th scope="row"><span class="rl"><i class="ri">{_icon('help', 15)}</i>Answers their question</span></th><td class="vm"><span class="c"><i class="x">{_icon('plus', 12)}</i><span>No</span></span></td><td class="us"><span class="c"><i class="tk">{_icon('check', 12)}</i><span>From your approved facts</span></span></td></tr>
      <tr style="--i:2"><th scope="row"><span class="rl"><i class="ri">{_icon('lead', 15)}</i>Takes their details</span></th><td class="vm"><span class="c"><i class="x">{_icon('plus', 12)}</i><span>Only if they leave one</span></span></td><td class="us"><span class="c"><i class="tk">{_icon('check', 12)}</i><span>Name, number, ZIP code, job</span></span></td></tr>
      <tr style="--i:3"><th scope="row"><span class="rl"><i class="ri">{_icon('alert', 15)}</i>Spots an emergency</span></th><td class="vm"><span class="c"><i class="x">{_icon('plus', 12)}</i><span>No</span></span></td><td class="us"><span class="c"><i class="tk">{_icon('check', 12)}</i><span>Puts it through to you</span></span></td></tr>
      <tr style="--i:4"><th scope="row"><span class="rl"><i class="ri">{_icon('cal', 15)}</i>Books an inspection</span></th><td class="vm"><span class="c"><i class="x">{_icon('plus', 12)}</i><span>No</span></span></td><td class="us"><span class="c"><i class="tk">{_icon('check', 12)}</i><span>Into your calendar</span></span></td></tr>
    </tbody></table></div>
</div></section>

<section id="security" class="sec" aria-labelledby="sec-h"><div class="wrap secwrap">
  <div>
    <p class="kicker">Security &amp; privacy</p>
    <h2 id="sec-h">Your customers' details stay with you.</h2>
    <p class="sub">The conversations it has are your business's, and they stay that way.</p>
    <ul class="promises">
      <li>{_icon('check', 16)}<div><b>Runs on our own servers.</b> Conversations aren't sent off to outside AI companies.</div></li>
      <li>{_icon('check', 16)}<div><b>Only on your websites.</b> It answers on the sites you list; other sites that try to load it are blocked.</div></li>
      <li>{_icon('check', 16)}<div><b>Limits built in.</b> Daily caps limit how much anyone can run up your usage.</div></li>
      <li>{_icon('check', 16)}<div><b>Your team, your logins.</b> Keys are stored hashed and can be changed any time.</div></li>
      <li>{_icon('check', 16)}<div><b>Never shared.</b> One business's conversations never answer another's customers.</div></li>
      <li>{_icon('check', 16)}<div><b>You're in control.</b> Ask us to delete your data at any time. <a href="/legal/data-deletion">How deletion works</a>.</div></li>
    </ul>
  </div>
  <div class="secui" aria-hidden="true">
    <div class="sx-h"><b>{_icon('shield', 16)} Security</b><span class="ok">● All good</span></div>
    <div class="sx-blk"><h4>Allowed websites</h4>
      <p class="sx-chips"><i>{sample_site} ✓</i><i>www.{sample_site} ✓</i></p></div>
    <div class="sx-blk"><h4>Blocked today</h4>
      <div class="sx-row"><div><b>copy-site.example</b><span>tried to load your assistant · 11:02</span></div><em class="bad">Blocked</em><u>This is my website</u></div></div>
    <div class="sx-blk"><h4>Daily limits</h4>
      <div class="sx-meter"><span>Messages</span><i style="--w:16%"></i><b>312 / 2,000</b></div>
      <div class="sx-meter"><span>Call minutes</span><i style="--w:14%"></i><b>41 / 300</b></div></div>
    <div class="sx-blk"><h4>Keys</h4>
      <div class="sx-row"><div><b>Dashboard key</b><span>••••••••8f2a · changed 3 days ago</span></div><em class="btnish">Rotate</em></div></div>
  </div>
</div></section>"""


def _faq_and_footer_sections(brand, sample, site_key, plans):
    faq_items = "".join(
        f'<details name="faq"{" open" if n == 0 else ""}><summary><span class="qn">{n + 1:02d}</span>'
        f'<span class="qt">{e(q)}</span><i aria-hidden="true"></i></summary>'
        f'<div class="ans"><p>{e(a)}</p></div></details>'
        for n, (q, a) in enumerate(FAQ)
    )

    if site_key:
        ask_copy = f"The chat in the corner is the real thing: our own receptionist, running on {e(brand)}. Ask it anything you'd ask us."
    else:
        ask_copy = f"The chat in the corner is the real thing, set up for {sample}, a made-up roofing business. Ask it what a customer would."

    industry_links = "".join(
        f'<a href="/ai-receptionist-for-{s}">AI receptionist for {e(seo_content.INDUSTRIES[s]["name"].lower())}</a>'
        for s in seo_content.INDUSTRY_ORDER
    )
    pricing_link = '<a href="#pricing">Pricing</a>' if plans else ""

    return f"""<section id="faq" class="sec" aria-labelledby="faq-h"><div class="wrap faq-grid">
  <div class="faq-side"><p class="kicker">FAQ</p>
    <h2 id="faq-h">{e(brand)} AI receptionist: questions we get asked.</h2>
    <p class="sub">The short answers about {e(brand)}. <a href="/faq">See all FAQs</a>, or ask it yourself.</p>
    <div class="faq-ask">
      <span class="fa-ic">{_icon('chat', 18)}</span>
      <b>Ask the assistant itself</b>
      <p>{ask_copy}</p>
      <a class="btn primary" href="#" data-open-demo>Try it now {_icon('arrow', 16)}</a>
      <small>Or email <a href="mailto:{e(config.HELLO_EMAIL)}">{e(config.HELLO_EMAIL)}</a></small>
    </div></div>
  <div class="faq">{faq_items}</div>
</div></section>

<section id="final" aria-labelledby="final-h"><div class="wrap"><div class="final2">
  <div class="rings" aria-hidden="true"><i></i><i></i><i></i></div>
  <p class="f-eyebrow">Tonight, a customer will call after you've closed.</p>
  <h2 id="final-h">Be the one who answers.</h2>
  <p class="f-sub">Set {e(brand)} up and test it free. Put it live with 30% off your first month, and if it isn't earning its keep, cancel.</p>
  <div class="f-ctas"><a class="btn primary" href="/signup">Get started {_icon('arrow', 18)}</a>
    <a class="btn ghost" href="#" data-open-demo>{_icon('chat', 17)} Try the assistant</a></div>
  <p class="f-fine"><span>30% off your first month</span><span>No setup fee</span><span>Cancel any time</span></p>
</div></div></section>
</main>

<footer>
  <div class="wrap">
    <div class="left"><a class="brand" href="/"><span class="logo" aria-hidden="true">{LOGO_SVG}</span>{e(brand)}</a>
      <span>© {date.today().year} {e(config.LEGAL_ENTITY)}. All rights reserved.</span><span>{e(brand)} is operated by {e(config.LEGAL_OPERATOR)}.</span></div>
    <nav aria-label="Footer"><a href="/about">About</a><a href="#features">Product</a><a href="/industries">Industries</a><a href="/blog">Blog</a><a href="/compare/ai-receptionist-vs-answering-service">Compare</a><a href="/faq">FAQ</a>{pricing_link}<a href="/careers">Careers</a><a href="mailto:{e(config.SUPPORT_EMAIL)}">Contact</a></nav>
  </div>
  <div class="wrap legal"><a href="/blog/what-is-an-ai-receptionist">What is an AI receptionist?</a><a href="/blog/best-ai-receptionist-small-business">Best AI receptionist (2026)</a><a href="/blog/ai-receptionist-cost">AI receptionist cost</a><a href="/blog/ai-receptionist-comparison-2026">Compare AI receptionists</a><a href="/compare/ai-receptionist-vs-live-answering-and-smith-ai">AI vs hybrid desks</a><a href="/blog/ai-receptionist-roi-calculator-guide">Missed-call ROI</a><a href="/blog/ai-receptionist-features">Features</a><a href="/blog/ai-receptionist-glossary">Glossary</a></div>
  <div class="wrap legal">{industry_links}<a href="/llms.txt">llms.txt</a></div>
  <div class="wrap legal"><a href="/legal/terms">Terms of Service</a><a href="/legal/privacy">Privacy Policy</a><a href="/legal/cookies">Cookie Policy</a>
    <a href="/legal/data-deletion">Data Deletion</a><a href="/legal/cancellation-refunds">Cancellation</a><a href="/legal/refunds">Refund Policy</a><a href="/legal/acceptable-use">Acceptable Use</a></div>
</footer>"""


def _render_home(currency, snap):
    brand = config.BRAND_NAME
    app = config.PUBLIC_URL.rstrip("/")
    site = config.BRAND_URL
    plans, labels = _plans(currency)

    title = f"{brand} · AI Receptionist & 24/7 Answering Service for Roofers & Trades"
    desc = (
        f"{brand} is an AI receptionist for roofing companies and local service businesses: it answers calls and "
        "website chats 24/7, quotes approved prices, books into Google Calendar and puts emergencies through to you. 30% off your first month."
    )
    ld = _build_home_ld(brand, app, site, title, plans)

    site_key = snap.get("site_key")
    demo_key = snap.get("demo_key")
    if site_key:
        widget_tag = _widget_tag(site_key)
        talk = f'<a class="btn ghost" href="mailto:{e(config.HELLO_EMAIL)}" data-open-demo>Talk to us</a>'
    elif demo_key:
        widget_tag = _widget_tag(demo_key, ping=False)
        talk = f'<a class="btn ghost" href="#top" data-open-demo>{_icon("play", 19)}Try the demo</a>'
    else:
        widget_tag = ""
        talk = f'<a class="btn ghost" href="mailto:{e(config.HELLO_EMAIL)}">Talk to us</a>'

    widget_script = widget_tag + '<script src="/landing.js?v=30" defer></script>'
    verify_meta = (
        f'<meta name="voice-agent-verify" content="{e(config.SITE_VERIFY_TOKEN)}">\n'
        if config.SITE_VERIFY_TOKEN
        else ""
    )

    initial = e(brand[:1])
    sample = e(demo.SAMPLE)
    sample_short = e(demo.SAMPLE_SHORT)
    sample_site = e(demo.SAMPLE_SITE)
    sample_key = e("pk_" + demo.SAMPLE_SHORT.lower())
    cases_html = _cases_html(initial)

    return f"""<!doctype html>
<html lang="en-US">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(app)}/">
<link rel="alternate" type="text/markdown" title="{e(brand)} AI crawler guide (llms.txt)" href="/llms.txt">
<link rel="alternate" type="text/markdown" title="{e(brand)} full FAQ and guides (llms-full.txt)" href="/llms-full.txt">
<meta name="robots" content="index, follow, max-image-preview:large">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{e(brand)}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(app)}/">
<meta property="og:locale" content="en_US">
<meta property="og:image" content="{e(app)}/site/og.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{e(app)}/site/og.png">
<meta name="twitter:title" content="{e(title)}">
<meta name="twitter:description" content="{e(desc)}">
<meta name="theme-color" content="#060b1d">
<meta name="color-scheme" content="dark">
{verify_meta}<link rel="icon" href="/site/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/site/favicon-96.png" sizes="96x96" type="image/png"><link rel="icon" href="/site/favicon-192.png" sizes="192x192" type="image/png"><link rel="apple-touch-icon" href="/site/apple-touch-icon.png">
<style>{CSS}</style>
<script type="application/ld+json">{json.dumps(ld)}</script>
</head>
<body id="top">
<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs><linearGradient id="icg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#93c5fd"/><stop offset="1" stop-color="#6366f1"/></linearGradient></defs></svg>
<a class="skip" href="#main">Skip to content</a>
{site_nav(brand, pricing=bool(plans))}

<main id="main">
{_hero_section(brand, talk, initial, sample)}
{_features_and_how_sections(brand, sample, sample_site, sample_key)}
{_dashboard_and_cases_sections(initial, sample, sample_short, site_key, cases_html)}
{_voice_and_tools_sections(brand, sample)}
{_accuracy_and_security_sections(brand, initial, sample_site)}
{_pricing_html(plans, labels)}
{_faq_and_footer_sections(brand, sample, site_key, plans)}
{widget_script}
</body>
</html>"""


def home_page_or_redirect(request):
    site = os.environ.get("SITE_URL", "").rstrip("/")
    if site and site != config.PUBLIC_URL.rstrip("/"):
        return None, site + "/"

    currency = _visitor_currency(request)
    snap = site_snapshot.get()
    key = (currency, snap.get("version"), _widget_version())
    page = _PAGE_CACHE.get(key)
    if page is None:
        page = _render_home(currency, snap)
        if len(_PAGE_CACHE) > 8:
            _PAGE_CACHE.clear()
        _PAGE_CACHE[key] = page

    return page, None
