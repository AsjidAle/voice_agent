"""HTML sections, SVG icons, navigation bar, and page assembly for the landing page."""
from datetime import date
import html
import json

from app.resources import render_template
from app.resources.css import landing_css

e = html.escape

LOGO_SVG = (
    '<svg viewBox="0 0 64 64" aria-hidden="true" focusable="false">'
    '<path fill="none" stroke="#fff" stroke-width="5.5" stroke-linecap="round" d="M47.45 27.86A16 16 0 1 1 36.14 16.55"/>'
    '<circle cx="32" cy="32" r="5" fill="#fff"/>'
    '<circle cx="43.31" cy="20.69" r="4.5" fill="#4ADE80"/></svg>'
)

ICONS = {
    "chat": "M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12",
    "lead": "M16 19v-1a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v1M9.5 10a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7M19 8v6M22 11h-6",
    "cal": "M4 6h16v15H4zM4 10h16M8 3v5M16 3v5",
    "alert": "M12 9v4M12 17h.01M10.3 3.9 2.4 18a2 2 0 0 0 1.7 3h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0",
    "phone": "M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2",
    "users": "M16 19v-1a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v1M9 10a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7M22 19v-1a4 4 0 0 0-3-3.9M16 3.1a3.5 3.5 0 0 1 0 6.8",
    "check": "M5 12.5l4.5 4.5L19 7.5",
    "shield": "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z",
    "lock": "M6 11h12v10H6zM8 11V7a4 4 0 0 1 8 0v4",
    "globe": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18",
    "arrow": "M5 12h14M13 6l6 6-6 6",
    "spark": "M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9zM19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z",
    "book": "M4 4.5A1.5 1.5 0 0 1 5.5 3H20v15H5.5A1.5 1.5 0 0 0 4 19.5zM4 19.5A1.5 1.5 0 0 0 5.5 21H20v-3",
    "code": "M8 8l-4 4 4 4M16 8l4 4-4 4M14 5l-4 14",
    "play": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18M10 8.5v7l5.5-3.5z",
    "mic": "M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3M5 11a7 7 0 0 0 14 0M12 18v3",
    "send": "M5 12l14-7-5 15-2.5-6z",
    "clock": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18M12 7v5l3 2",
    "bolt": "M13 3 5 13h6l-1 8 8-10h-6z",
    "window": "M3 5h18v14H3zM3 9h18M6 7h.01M8.5 7h.01",
    "more": "M12 5h.01M12 12h.01M12 19h.01",
    "chev": "M9 6l6 6-6 6",
    "moon": "M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5",
    "help": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6v.6M12 17h.01",
    "down": "M6 9l6 6 6-6",
    "chart": "M5 20V11M12 20V5M19 20v-6",
    "palette": "M12 3a9 9 0 0 0 0 18c1.2 0 2-.8 2-1.8 0-1-.8-1.5-.8-2.4 0-1 .8-1.8 1.8-1.8H17a4 4 0 0 0 4-4C21 6.6 17 3 12 3M7.5 11h.01M10 7h.01M15 7h.01",
    "puzzle": "M10 4a2 2 0 1 1 4 0v2h4v4h-2a2 2 0 1 0 0 4h2v4h-4v-2a2 2 0 1 0-4 0v2H6v-4h2a2 2 0 1 0 0-4H6V6h4z",
    "gift": "M4 11h16v9H4zM3 7h18v4H3zM12 7v13M12 7c-1-3-5-3-5-1s3 1 5 1c2 0 5 1 5-1s-4-2-5 1",
    "plus": "M12 5v14M5 12h14",
    "gear": "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6M19 12a7 7 0 0 0-.1-1.2l2-1.6-2-3.4-2.4 1a7 7 0 0 0-2-1.2L14 3h-4l-.5 2.6a7 7 0 0 0-2 1.2l-2.4-1-2 3.4 2 1.6a7 7 0 0 0 0 2.4l-2 1.6 2 3.4 2.4-1a7 7 0 0 0 2 1.2L10 21h4l.5-2.6a7 7 0 0 0 2-1.2l2.4 1 2-3.4-2-1.6c.1-.4.1-.8.1-1.2",
    "bot": "M12 4v3M7 8h10a3 3 0 0 1 3 3v5a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3v-5a3 3 0 0 1 3-3M9 13h.01M15 13h.01",
    "trend": "M3 17l6-6 4 4 8-8M15 7h6v6",
    "home": "M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z",
    "brush": "M14 4l6 6-8.5 8.5a3 3 0 0 1-4.2 0l-1.8-1.8a3 3 0 0 1 0-4.2zM4 20l3-3",
}


def icon_svg(name: str, size: int = 22) -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        f'<path d="{ICONS[name]}"/></svg>'
    )


def widget_tag_html(base: str, version: int, key: str, ping: bool = True) -> str:
    ping_attr = "" if ping else " data-no-ping"
    return f'<script src="{base}/widget.js?v={version}" data-agent="{e(key)}"{ping_attr} async></script>'


def site_nav(brand: str, base: str = "", pricing: bool = True) -> str:
    """Shared top navigation bar with CSS-only mobile menu."""
    esc = html.escape
    price = f'<a href="{base}#pricing">Pricing</a>' if pricing else ""
    return f"""<header class="nav"><div class="wrap">
  <a class="brand" href="/" aria-label="{esc(brand)} home"><span class="logo" aria-hidden="true">{LOGO_SVG}</span>{esc(brand)}</a>
  <nav class="links" aria-label="Main">
    <a href="{base}#features">Product</a><a href="/industries">Industries</a><a href="/blog">Resources</a>{price}<a href="/careers">Careers</a>
  </nav>
  <div class="nav-cta"><a class="btn ghost sm" href="/login">Sign in</a><a class="btn primary sm" href="/signup">Get started {icon_svg('arrow', 15)}</a></div>
  <details class="mmenu"><summary aria-label="Menu"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path class="mm-open" d="M4 7h16M4 12h16M4 17h16"/><path class="mm-close" d="M6 6l12 12M18 6L6 18"/></svg></summary>
    <nav class="mm-panel" aria-label="Menu">
      <a href="{base}#features">Product</a><a href="/industries">Industries</a><a href="/blog">Resources</a>{price}<a href="/careers">Careers</a><a href="{base}#faq">FAQ</a>
      <div class="mm-cta"><a class="btn ghost" href="/login">Sign in</a><a class="btn primary" href="/signup">Get started {icon_svg('arrow', 16)}</a></div>
    </nav></details>
</div></header>"""


def _plan_card_html(plan, labels, extras, money_fn, hello_email):
    feats = "".join(f"<li>{icon_svg('check', 15)}{e(x)}</li>" for x in extras)
    feats += "".join(f"<li>{icon_svg('check', 15)}{e(labels.get(f, f))}</li>" for f in plan["features"])

    if plan["contact_sales"]:
        price_html = '<div class="price"><b>Custom</b></div>'
        cta_html = (
            f'<a class="btn ghost" href="mailto:{e(hello_email)}?subject=Enterprise%20plan">'
            f'Talk to us {icon_svg("arrow", 16)}</a>'
            '<p class="pnote">Priced around your branches and volume.</p>'
        )
    else:
        pm = plan["price"].get("month") or 0
        py = plan["price"].get("year") or 0
        full = pm * 12
        saving = full - py if (py and full > py) else 0
        was = f'<s aria-label="was {money_fn(full, plan["currency"])}">{money_fn(full, plan["currency"])}</s>' if saving else ""
        save = (
            f'<p class="psave">You save {money_fn(saving, plan["currency"])}'
            f'<span> · {money_fn(round(py / 12), plan["currency"])}/month</span></p>'
            if saving
            else ""
        )
        price_html = (
            '<div class="plan-periods">'
            f'<div class="pm"><div class="price"><span class="price-amount"><b>{money_fn(pm, plan["currency"])}</b><span>/month</span></span></div></div>'
            f'<div class="py"><div class="price">{was}<span class="price-amount"><b>{money_fn(py, plan["currency"])}</b><span>/year</span></span></div>{save}</div>'
            '</div>'
        )
        kind = "primary" if plan["highlighted"] else "ghost"
        cta_html = (
            '<div class="plan-actions plan-periods">'
            f'<div class="pm"><a class="btn {kind}" href="/signup?plan={e(plan["id"])}&amp;interval=month">Get {e(plan["name"])} {icon_svg("arrow", 16)}</a>'
            '<p class="pnote">Billed monthly. Cancel anytime.</p></div>'
            f'<div class="py"><a class="btn {kind}" href="/signup?plan={e(plan["id"])}&amp;interval=year">Get {e(plan["name"])} yearly {icon_svg("arrow", 16)}</a>'
            '<p class="pnote">Billed yearly. Cancel anytime.</p></div></div>'
        )

    hl_cls = " hl" if plan["highlighted"] else ""
    badge = "<span class=badge>Most popular</span>" if plan["highlighted"] else ""
    return (
        f'<article class="plan{hl_cls}">{badge}'
        f'<h3>{e(plan["name"])}</h3><p class="tag">{e(plan["tagline"])}</p>'
        f"{price_html}<ul>{feats}</ul>{cta_html}</article>"
    )


def _pricing_section(plans, labels, extras_fn, money_fn, hello_email):
    if not plans:
        return ""
    cards = "".join(
        _plan_card_html(p, labels, extras_fn(p), money_fn, hello_email)
        for p in plans
    )
    return f"""
<section id="pricing" class="sec" aria-labelledby="pricing-h">
  <div class="wrap">
    <div class="pricing">
      <div class="shead">
        <div><p class="kicker">Pricing</p><h2 id="pricing-h">Pick a plan.</h2></div>
        <div><p class="sub">No setup fee. Change plan or cancel whenever you like.</p>
          <div class="toggle" role="group" aria-label="Billing period">
            <label for="bill-m"><input type="radio" name="bill" id="bill-m" checked>Monthly</label>
            <label for="bill-y"><input type="radio" name="bill" id="bill-y">Yearly <em>2 months free</em></label>
          </div></div>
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


def _cases_html(cases, initial, sample_name):
    tabs = []
    panels = []

    for idx, case in enumerate(cases):
        selected = idx == 0
        rows_html, at, end_t, pace = _render_case_messages(case, initial)
        tone, otitle, odetail = case["out"]
        adjusted_t = end_t - 0.6 * pace
        dur = (adjusted_t + 2.8 * pace) * 0.9

        steps_html = "".join(
            f'<li style="--d:{at[min(ix, len(at) - 1)] + (0.45 + k * 0.25) * pace:.2f}s">'
            f'<span class="si">{icon_svg(ic, 14)}</span>'
            f'<div><b>{e(title)}</b><small>{e(detail)}</small></div><em>✓</em></li>'
            for k, (ix, ic, title, detail) in enumerate(case["steps"])
        )

        is_call = case["channel"] == "Call"
        channel_line = (
            '<small class="live">● On call · <span class="wv"><i></i><i></i><i></i><i></i><i></i></span></small>'
            if is_call
            else f'<small>Website chat · {e(case["when"])}</small>'
        )
        head = f'<span class="av">{initial}</span><div><b>{e(sample_name)}</b>{channel_line}</div>'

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


def _hero_section(brand, talk, initial, sample):
    return f"""<section class="hero2"><div class="h-photo" aria-hidden="true"></div><div class="wrap">
  <div>
    <p class="kicker">AI chat &amp; calls for service businesses</p>
    <h1>Talk to visitors <span>before they leave.</span></h1>
    <p class="lede">Visitors can chat or call right from your website. {e(brand)}’s AI answers first, finds out what they need and can bring your receptionist or sales team into the conversation. Busy? It can book a visit or take a callback request.</p>
    <div class="ctas"><a class="btn primary" href="/signup">Get started {icon_svg('arrow', 18)}</a>{talk}</div>
    <ul class="ticks"><li>{icon_svg('check', 17)}Free setup &amp; testing</li><li>{icon_svg('check', 17)}Live in about 10 minutes</li>
      <li>{icon_svg('check', 17)}Cancel any time</li></ul>
  </div>
  <div class="h-art" aria-label="Example conversation">
    <div class="gw">
      <div class="hbadge" aria-hidden="true"><span>{icon_svg('clock', 18)}</span><div><b>24/7</b><small>Answering</small></div></div>
      <div class="gw-h"><span class="av">{initial}</span><div><b>{sample}</b><small>Online ●</small></div><span class="more">{icon_svg('more', 18)}</span></div>
      <div class="gw-b">
        <div class="gw-r"><span class="ba">{initial}</span><div class="gw-m">Hi, I’m {sample}’s AI assistant. How can I help?</div></div>
        <div class="gw-u">I need a new roof in 80211. Can I talk to someone?</div>
        <div class="gw-r"><span class="ba">{initial}</span><div class="gw-m">Yes, we cover 80211. I’ll ask Sam to join us.</div></div>
        <div class="gw-r"><span class="ba">S</span><div class="gw-m">Hi, Sam here. When would you like us to come out?</div></div>
      </div>
      <div class="gw-f">{icon_svg('spark', 16)}<span class="inp">Type a message…</span><span class="snd">{icon_svg('send', 14)}</span></div>
    </div>
    <div class="hside">
      <div class="hchip"><span>{icon_svg('chat', 16)}</span>Chat with your team</div>
      <div class="hchip"><span>{icon_svg('phone', 16)}</span>Call from the website</div>
      <div class="hchip"><span>{icon_svg('lead', 16)}</span>Book a visit</div>
      <p class="hnote" aria-hidden="true"><svg width="38" height="30" viewBox="0 0 38 30" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M36 26C26 24 14 18 4 6M4 6l1 9M4 6l9 2"/></svg>Your website<br>widget</p>
    </div>
  </div>
</div></section>"""


def _features_and_how_sections(brand, sample, sample_site, sample_key, works_with, widget_src):
    works = "".join(f"<li>{icon_svg('window', 20)}{e(n)}</li>" for n in works_with)
    return f"""<section class="logos" aria-label="Works with"><div class="wrap">
  <p>Works on the website you already have</p>
  <ul>{works}</ul>
</div></section>

<section id="features" class="sec" aria-labelledby="features-h"><div class="wrap">
  <div class="shead">
    <p class="kicker">What {e(brand)} does</p>
    <h2 id="features-h">From “Do you cover my area?” to “See you Tuesday.”</h2>
    <p class="sub">A visitor comparing quotes may only need one answer to choose you. {e(brand)} answers from the details you approve and asks the questions you’d ask before taking a job.</p>
  </div>
  <div class="fx">
    <div class="fx-side left">
      <div class="note"><b>Answers the usual questions</b><p>Prices, areas, guarantees and opening hours, straight from details you've signed off.</p></div>
      <div class="note"><b>Books inspections</b><p>Offers the real free slots in your calendar and books the one they pick.</p></div>
      <div class="note"><b>Brings in a person</b><p>When someone asks for help, your team can join the same chat and read what’s already been said.</p></div>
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
    <p class="sub">Start with the information already on your website. You can add missing answers and update them whenever your business changes.</p>
    <ol class="steps2"><span class="fill" aria-hidden="true"></span>
      <li class="on" data-step="0"><span class="n">1</span><div><h3>Paste your website</h3><p>We read your pages and pull out your services, areas, hours, guarantees and prices.</p><small>A couple of minutes</small></div></li>
      <li data-step="1"><span class="n">2</span><div><h3>Check what it will say</h3><p>Go through its answers, fill any gaps and decide what it asks every customer.</p><small>As long as you like</small></div></li>
      <li data-step="2"><span class="n">3</span><div><h3>Add it to your website</h3><p>It's one line of code. If someone else looks after your site, send it to them.</p><small>About a minute</small></div></li>
    </ol>
    <a class="btn primary" href="/signup">Get started {icon_svg('arrow', 17)}</a>
  </div>
  <div class="stage">
<div class="setup panel on" data-step="0" aria-hidden="true"><div class="edge" data-n="1" aria-hidden="true"><i></i><i></i><i></i></div>
    <div class="su-h"><b>Set up your assistant</b><span class="stn"><b>1</b>/3</span></div>
    <div class="su-url"><span>{icon_svg('globe', 15)} {sample_site}</span><em>Read my website</em></div>
    <div class="su-prog"><div><span>Read <em data-count="42">42</em> pages</span><b class="dn">Done ✓</b><b class="rd">Reading…</b></div><i></i></div>
    <div class="su-found">
      <div><h4>Services</h4><p><span>Roof repairs</span><span>Gutter cleaning</span><span>Fascias &amp; soffits</span><span>Flat roofing</span><span>Chimney work</span></p></div>
      <div><h4>Areas covered</h4><p><span>Denver</span><span>Aurora</span><span>Lakewood</span><span>Littleton</span><span>Boulder</span></p></div>
      <div><h4>Opening hours</h4><p><span>Mon–Fri 8am–5pm</span><span>Sat 9am–12pm</span></p></div>
      <div><h4>Prices</h4><p><span>Gutter cleaning $120–$220</span><span>Roof repairs from $250</span></p></div>
      <div><h4>Guarantee</h4><p><span>10 years on new roofs</span></p></div>
    </div>
    <div class="su-f"><span>Found 15 details to check</span><b>Next: check what it will say {icon_svg('arrow', 14)}</b></div>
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
      <div class="su-f"><span>3 left to check</span><b>Next: add it to your website {icon_svg('arrow', 14)}</b></div>
    </div>
    <div class="setup panel" data-step="2" aria-hidden="true"><div class="edge" data-n="3" aria-hidden="true"><i></i><i></i><i></i></div>
      <div class="su-h"><b>Add it to your website</b><span class="stn"><b>3</b>/3</span></div>
      <div class="ad-tabs"><span class="on">WordPress</span><span>Wix</span><span>Squarespace</span><span>Any other site</span></div>
      <div class="ad-code"><code>&lt;script src="{e(widget_src)}" data-agent="{sample_key}" async&gt;&lt;/script&gt;</code><em>Copy</em></div>
      <div class="ad-send">{icon_svg('chat', 14)} Or email it to whoever looks after your website</div>
      <div class="ad-site">
        <div class="ad-bar"><i></i><i></i><i></i><span>{sample_site}</span></div>
        <div class="ad-body"><div class="sk"><b></b><b class="w70"></b><b class="w50"></b><b class="blk"></b></div>
          <div class="ad-bubble">Hi, can I help with anything?</div><span class="ad-launch">{icon_svg('chat', 18)}</span></div>
      </div>
      <div class="su-f"><span class="live">● Live on {sample_site}</span><span class="wait">Waiting for your website…</span><b>You're all set {icon_svg('check', 14)}</b></div>
    </div>
  </div>
</div></div></section>"""


def _dashboard_and_cases_sections(initial, sample, sample_short, site_key, cases_html, industries, industry_order):
    side = "".join(
        f'<span class="{"on" if n == "Agents" else ""}">{icon_svg(i, 15)}{n}</span>'
        for i, n in [
            ("home", "Home"), ("bot", "Agents"), ("chat", "Conversations"), ("users", "Leads"),
            ("chart", "Analytics"), ("book", "Knowledge"), ("puzzle", "Integrations"), ("gear", "Settings"),
        ]
    )
    trades_links = " · ".join(
        f'<a href="/ai-receptionist-for-{s}">{e(industries[s]["name"])}</a>'
        for s in industry_order
    )
    cases_note = "." if site_key else "; try the live demo to see real replies."

    return f"""<section id="product" class="sec" aria-labelledby="product-h"><div class="wrap"><div class="studio">
  <div>
    <p class="kicker">Your dashboard</p>
    <h2 id="product-h">Everything it says, you can see and change.</h2>
    <p class="sub">Edit its answers, choose the questions it asks and try it yourself before it goes anywhere near a customer.</p>
    <a class="btn ghost" href="/signup">Get started {icon_svg('arrow', 17)}</a>
  </div>
  <div class="app" aria-hidden="true">
    <div class="app-side"><div class="who"><i>{initial}</i></div><div class="org">{sample} {icon_svg('down', 12)}</div>{side}</div>
    <div class="app-main">
      <div class="app-head"><div><b>{sample_short} assistant</b> <span class="live">● Live</span><small>Last updated 2m ago</small></div><span class="save">Save changes</span></div>
      <div class="tabs"><span class="on">Configure</span><span>Knowledge</span><span>Test</span><span>Deploy</span><span>Analytics</span></div>
      <div class="app-cols">
        <div class="box"><h4>Assistant</h4>
          <label>Name</label><div class="fld">{sample_short} assistant</div>
          <label>Greeting</label><div class="fld">Hi, you're through to {sample}. How can I help?</div>
          <div class="two"><div><label>Tone</label><div class="fld">Friendly, to the point</div></div><div><label>Voice</label><div class="fld">Emma · British {icon_svg('down', 12)}</div></div></div>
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
          <div class="pv-in"><span>Type a message…</span><i>{icon_svg('send', 12)}</i></div>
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
    <h2 id="voice-h">From website call to sales-team handoff.</h2>
    <p class="sub">A visitor taps the call button in your widget. {e(brand)} answers first, qualifies the opportunity and transfers the conversation to your receptionist or sales team when a person is needed.</p>
    <ul class="ticklist">
      <li><span>{icon_svg('mic', 18)}</span><div><b>Call from the widget</b><small>Visitors can speak to your AI assistant without dialing a number or downloading an app.</small></div></li>
      <li><span>{icon_svg('phone', 18)}</span><div><b>Keep your business number</b><small>Forward missed or after-hours calls to {e(brand)} so customers who dial your usual number get help too.</small></div></li>
      <li><span>{icon_svg('users', 18)}</span><div><b>Transfer qualified callers</b><small>When the lead is ready for a person, ring your receptionist or sales team. If nobody answers, take a callback request or book a slot.</small></div></li>
    </ul>
    <a class="btn ghost" href="#top" data-open-demo>{icon_svg('phone', 17)}Try the widget</a></div>
  <div class="callcard" aria-hidden="true">
    <div class="cc-top"><span>{icon_svg('phone', 13)} Call from your website</span><span>11:42 pm</span></div>
    <div class="ring">{icon_svg('phone', 34)}</div><b>{sample}</b><span class="st">● AI call in progress · 01:12</span>
    <div class="wave">{wave}</div>
    <div class="lines">
      <div class="me">Hi, one of my gutters is hanging off after the wind.</div>
      <div>Sorry to hear that. I can help. Is this for a repair or a replacement?</div>
      <div class="me">It's Dave Turner.</div>
      <div>Got it. What is the ZIP code, and would you like a quote this week?</div>
      <div class="me">80211.</div>
      <div class="me">Yes, this week.</div>
      <div class="handoff"><span class="handoff-dot"></span><b>Qualified lead</b><small>Connecting Dave to the sales team…</small></div>
      <span class="listen"><i></i><i></i><i></i> Sales team ringing…</span>
    </div>
    <div class="cc-lead">
      <div class="cc-lh"><b>AI qualification</b><span>Ready to transfer</span></div>
      <div class="cc-row"><span>Name</span><b>Dave Turner</b><em>✓</em></div>
      <div class="cc-row"><span>Job</span><b>Gutter hanging off</b><em>✓</em></div>
      <div class="cc-row"><span>ZIP code</span><b>80211</b><em>✓</em></div>
      <div class="cc-row"><span>Intent</span><b>Quote this week</b><em>✓</em></div>
      <div class="cc-row wait"><span>Handoff</span><b>Sales team ringing</b><em>↗</em></div>
    </div>
    <div class="callbtns"><span>{icon_svg('mic', 18)}</span><span>{icon_svg('window', 18)}</span><span>{icon_svg('chat', 18)}</span><span class="end">{icon_svg('phone', 18)}</span></div>
  </div>
</div></section>

<section id="stats" class="band" aria-label="At a glance"><div class="wrap">
  <p class="stmt"><span class="w">It</span> <span class="w">answers</span> <span class="w hl">24/7,</span> <span class="w">replies</span> <span class="w">to</span> <span class="w">most</span> <span class="w">questions</span> <span class="w">in</span> <span class="w hl">under</span> <span class="w hl">a</span> <span class="w hl">second,</span> <span class="w">and</span> <span class="w">you</span> <span class="w">can</span> <span class="w">have</span> <span class="w">it</span> <span class="w">live</span> <span class="w">in</span> <span class="w hl">10</span> <span class="w hl">minutes.</span></p>
  <p class="stmt-sub">Every answer comes from details you've approved. No setup fee, no contract.</p>
</div></section>

<section id="tools" class="sec" aria-label="Works with your tools"><div class="wrap hubwrap flip solo">
  <div class="hub scatter" aria-hidden="true">
    <svg class="hub-lines"></svg>
    <div class="node n1"><span class="nh">{icon_svg('window', 15)} Your website</span>
      <p class="chips"><i>WordPress</i><i>Wix</i><i>Squarespace</i><i>Shopify</i><i>Webflow</i></p><small>Chat and call button, added in one line</small></div>
    <div class="node n2"><span class="nh">{icon_svg('cal', 15)} Your calendar</span>
      <div class="evt"><b>Tue 2:00 pm</b><span>Roof inspection · Sam Jones</span></div><small>Google · Outlook · Apple</small></div>
    <div class="node n5"><span class="nh">{icon_svg('phone', 15)} Your phone line</span>
      <div class="inc"><div><b>Incoming call</b><span>0113 496 0957</span></div><em>Answered</em></div><small>Calls to your business number, answered for you</small></div>
    <div class="node n6"><span class="nh">{icon_svg('send', 15)} <span>Text<span class="sm-only"> &amp; email</span> alerts</span></span>
      <div class="sms">Emergency at 80211: water coming in. Linda, <span style="white-space:nowrap">(303) 555-0145</span></div><small>For emergencies and handovers</small></div>
    <div class="node n7"><span class="nh">{icon_svg('chart', 15)} Your dashboard</span>
      <div class="dash"><p><b>Sam Jones</b><span>Gutter repair</span><em>New</em></p><p><b>Linda Hart</b><span>Leak</span><em class="done">Called back</em></p></div><small>Every chat, call and lead in one place</small></div>
    <div class="core"><span class="logo" aria-hidden="true">{LOGO_SVG}</span><b>{e(brand)}</b><small>answering 24/7</small></div>
    <div class="node n3"><span class="nh">{icon_svg('chat', 15)} Email alerts</span>
      <div class="inbox"><p class="ib-top"><span>{e(brand)}</span><em>9:44 pm</em></p><b>New lead: Sam Jones</b><span>80211 · Gutter repair · this week</span></div><small>Every lead, with the details already taken</small></div>
    <div class="node n4"><span class="nh">{icon_svg('phone', 15)} Your cell phone</span>
      <div class="call"><i></i><div><b>Urgent: water coming in</b><span>Put through to on-call</span></div></div></div>
  </div>
</div></section>"""


def _accuracy_and_security_sections(brand, initial, sample_site):
    return f"""<section id="accuracy" class="sec" aria-labelledby="acc-h"><div class="wrap split accwrap">
  <div><p class="kicker">No guesswork</p>
    <h2 id="acc-h">It won't promise what you don't offer.</h2>
    <p class="sub">Prices, guarantees and lead times only come from details you've approved. It can't go live until the basics are filled in, and anything it's unsure about gets passed to you.</p>
    <a class="more-link" href="/signup">Try it free {icon_svg('arrow', 17)}</a></div>
  <div class="vs"><table data-reveal>
    <colgroup><col style="width:34%"><col style="width:29%"><col style="width:37%"></colgroup>
    <thead><tr><th class="cap">When a customer calls</th><th class="vm"><b>Voicemail</b><small>What most callers get now</small></th><th class="us"><span class="uh"><span class="vs-logo">{initial}</span><span><b>{e(brand)}</b><small>Your assistant</small></span></span></th></tr></thead>
    <tbody>
      <tr style="--i:0"><th scope="row"><span class="rl"><i class="ri">{icon_svg('moon', 15)}</i>Answers at 10 pm</span></th><td class="vm"><span class="c"><i class="x">{icon_svg('plus', 12)}</i><span>Beep</span></span></td><td class="us"><span class="c"><i class="tk">{icon_svg('check', 12)}</i><span>Right away</span></span></td></tr>
      <tr style="--i:1"><th scope="row"><span class="rl"><i class="ri">{icon_svg('help', 15)}</i>Answers their question</span></th><td class="vm"><span class="c"><i class="x">{icon_svg('plus', 12)}</i><span>No</span></span></td><td class="us"><span class="c"><i class="tk">{icon_svg('check', 12)}</i><span>From your approved facts</span></span></td></tr>
      <tr style="--i:2"><th scope="row"><span class="rl"><i class="ri">{icon_svg('lead', 15)}</i>Takes their details</span></th><td class="vm"><span class="c"><i class="x">{icon_svg('plus', 12)}</i><span>Only if they leave one</span></span></td><td class="us"><span class="c"><i class="tk">{icon_svg('check', 12)}</i><span>Name, number, ZIP code, job</span></span></td></tr>
      <tr style="--i:3"><th scope="row"><span class="rl"><i class="ri">{icon_svg('alert', 15)}</i>Spots an emergency</span></th><td class="vm"><span class="c"><i class="x">{icon_svg('plus', 12)}</i><span>No</span></span></td><td class="us"><span class="c"><i class="tk">{icon_svg('check', 12)}</i><span>Puts it through to you</span></span></td></tr>
      <tr style="--i:4"><th scope="row"><span class="rl"><i class="ri">{icon_svg('cal', 15)}</i>Books an inspection</span></th><td class="vm"><span class="c"><i class="x">{icon_svg('plus', 12)}</i><span>No</span></span></td><td class="us"><span class="c"><i class="tk">{icon_svg('check', 12)}</i><span>Into your calendar</span></span></td></tr>
    </tbody></table></div>
</div></section>

<section id="security" class="sec" aria-labelledby="sec-h"><div class="wrap secwrap">
  <div>
    <p class="kicker">Security &amp; privacy</p>
    <h2 id="sec-h">Your customers' details stay with you.</h2>
    <p class="sub">The conversations it has are your business's, and they stay that way.</p>
    <ul class="promises">
      <li>{icon_svg('check', 16)}<div><b>Runs on our own servers.</b> Conversations aren't sent off to outside AI companies.</div></li>
      <li>{icon_svg('check', 16)}<div><b>Only on your websites.</b> It answers on the sites you list; other sites that try to load it are blocked.</div></li>
      <li>{icon_svg('check', 16)}<div><b>Limits built in.</b> Daily caps limit how much anyone can run up your usage.</div></li>
      <li>{icon_svg('check', 16)}<div><b>Your team, your logins.</b> Keys are stored hashed and can be changed any time.</div></li>
      <li>{icon_svg('check', 16)}<div><b>Never shared.</b> One business's conversations never answer another's customers.</div></li>
      <li>{icon_svg('check', 16)}<div><b>You're in control.</b> Ask us to delete your data at any time. <a href="/legal/data-deletion">How deletion works</a>.</div></li>
    </ul>
  </div>
  <div class="secui" aria-hidden="true">
    <div class="sx-h"><b>{icon_svg('shield', 16)} Security</b><span class="ok">● All good</span></div>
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


def _faq_and_footer_sections(
    brand,
    sample,
    site_key,
    plans,
    faq,
    industries,
    industry_order,
    hello_email,
    support_email,
    legal_entity,
    legal_operator,
):
    faq_items = "".join(
        f'<details name="faq"{" open" if n == 0 else ""}><summary><span class="qn">{n + 1:02d}</span>'
        f'<span class="qt">{e(q)}</span><i aria-hidden="true"></i></summary>'
        f'<div class="ans"><p>{e(a)}</p></div></details>'
        for n, (q, a) in enumerate(faq)
    )

    if site_key:
        ask_copy = f"The chat in the corner is the real thing: our own receptionist, running on {e(brand)}. Ask it anything you'd ask us."
    else:
        ask_copy = f"The chat in the corner is the real thing, set up for {sample}, a made-up roofing business. Ask it what a customer would."

    industry_links = "".join(
        f'<a href="/ai-receptionist-for-{s}">AI receptionist for {e(industries[s]["name"].lower())}</a>'
        for s in industry_order
    )
    pricing_link = '<a href="#pricing">Pricing</a>' if plans else ""

    return f"""<section id="faq" class="sec" aria-labelledby="faq-h"><div class="wrap faq-grid">
  <div class="faq-side"><p class="kicker">FAQ</p>
    <h2 id="faq-h">Questions about chat, calls and bookings</h2>
    <p class="sub">The short answers about {e(brand)}. <a href="/faq">See all FAQs</a>, or ask it yourself.</p>
    <div class="faq-ask">
      <span class="fa-ic">{icon_svg('chat', 18)}</span>
      <b>Ask the assistant itself</b>
      <p>{ask_copy}</p>
      <a class="btn primary" href="#" data-open-demo>Try it now {icon_svg('arrow', 16)}</a>
      <small>Or email <a href="mailto:{e(hello_email)}">{e(hello_email)}</a></small>
    </div></div>
  <div class="faq">{faq_items}</div>
</div></section>

<section id="final" aria-labelledby="final-h"><div class="wrap"><div class="final2">
  <div class="rings" aria-hidden="true"><i></i><i></i><i></i></div>
  <p class="f-eyebrow">What would a customer ask you first?</p>
  <h2 id="final-h">Try it with your own website.</h2>
  <p class="f-sub">Give {e(brand)} your website address, review the answers and test a conversation for free before you go live.</p>
  <div class="f-ctas"><a class="btn primary" href="/signup">Get started {icon_svg('arrow', 18)}</a>
    <a class="btn ghost" href="#" data-open-demo>{icon_svg('chat', 17)} Try the assistant</a></div>
  <p class="f-fine"><span>Free setup &amp; testing</span><span>No setup fee</span><span>Cancel any time</span></p>
</div></div></section>
</main>

<footer>
  <div class="wrap">
    <div class="left"><a class="brand" href="/"><span class="logo" aria-hidden="true">{LOGO_SVG}</span>{e(brand)}</a>
      <span>© {date.today().year} {e(legal_entity)}. All rights reserved.</span></div>
    <nav aria-label="Footer"><a href="/about">About</a><a href="#features">Product</a><a href="/industries">Industries</a><a href="/blog">Blog</a><a href="/compare/ai-receptionist-vs-answering-service">Compare</a><a href="/faq">FAQ</a>{pricing_link}<a href="/careers">Careers</a><a href="mailto:{e(support_email)}">Contact</a></nav>
  </div>
  <div class="wrap legal seo-links"><a href="/blog/what-is-an-ai-receptionist">What is an AI receptionist?</a><a href="/blog/best-ai-receptionist-small-business">Best AI receptionist (2026)</a><a href="/blog/ai-receptionist-cost">AI receptionist cost</a><a href="/blog/ai-receptionist-comparison-2026">Compare AI receptionists</a><a href="/compare/ai-receptionist-vs-live-answering-and-smith-ai">AI vs hybrid desks</a><a href="/blog/ai-receptionist-roi-calculator-guide">Missed-call ROI</a><a href="/blog/ai-receptionist-features">Features</a><a href="/blog/ai-receptionist-glossary">Glossary</a></div>
  <div class="wrap legal">{industry_links}<a href="/llms.txt">llms.txt</a></div>
  <div class="wrap legal"><a href="/legal/terms">Terms of Service</a><a href="/legal/privacy">Privacy Policy</a><a href="/legal/cookies">Cookie Policy</a>
    <a href="/legal/data-deletion">Data Deletion</a><a href="/legal/cancellation-refunds">Cancellation</a><a href="/legal/refunds">Refund Policy</a><a href="/legal/acceptable-use">Acceptable Use</a></div>
</footer>"""


def render_home_html(
    *,
    brand: str,
    app_url: str,
    title: str,
    desc: str,
    ld: list,
    verify_token: str,
    site_key: str | None,
    demo_key: str | None,
    hello_email: str,
    support_email: str,
    legal_entity: str,
    legal_operator: str,
    sample_name: str,
    sample_short: str,
    sample_site: str,
    sample_key: str,
    widget_base: str,
    widget_version: int,
    widget_src: str,
    plans: list,
    labels: dict,
    extras_fn,
    money_fn,
    cases: list,
    works_with: list,
    faq: list,
    industries: dict,
    industry_order: list,
) -> str:
    if site_key:
        widget_tag = widget_tag_html(widget_base, widget_version, site_key)
        talk = f'<a class="btn ghost" href="mailto:{e(hello_email)}" data-open-demo>Try the widget</a>'
    elif demo_key:
        widget_tag = widget_tag_html(widget_base, widget_version, demo_key, ping=False)
        talk = f'<a class="btn ghost" href="#top" data-open-demo>{icon_svg("play", 19)}Try the demo</a>'
    else:
        widget_tag = ""
        talk = f'<a class="btn ghost" href="mailto:{e(hello_email)}">Talk to us</a>'

    widget_script = widget_tag + '<script src="/landing.js?v=30" defer></script>'
    verify_meta = f'<meta name="voice-agent-verify" content="{e(verify_token)}">\n' if verify_token else ""

    initial = e(brand[:1])
    sample = e(sample_name)
    cases_html = _cases_html(cases, initial, sample_name)
    sections = "\n".join([
        _hero_section(brand, talk, initial, sample),
        _features_and_how_sections(brand, sample, e(sample_site), e(sample_key), works_with, widget_src),
        _dashboard_and_cases_sections(initial, sample, e(sample_short), site_key, cases_html, industries, industry_order),
        _voice_and_tools_sections(brand, sample),
        _accuracy_and_security_sections(brand, initial, e(sample_site)),
        _pricing_section(plans, labels, extras_fn, money_fn, hello_email),
        _faq_and_footer_sections(
            brand,
            sample,
            site_key,
            plans,
            faq,
            industries,
            industry_order,
            hello_email,
            support_email,
            legal_entity,
            legal_operator,
        ),
    ])

    return render_template(
        "landing.html",
        {
            "TITLE": e(title),
            "DESC": e(desc),
            "APP": e(app_url),
            "BRAND": e(brand),
            "VERIFY_META": verify_meta,
            "CSS": landing_css(),
            "LD_JSON": json.dumps(ld),
            "SITE_NAV": site_nav(brand, pricing=bool(plans)),
            "SECTIONS": sections,
            "WIDGET_SCRIPT": widget_script,
        },
    ).rstrip("\n")
