"""The public home page ("/"): a server-rendered, search-friendly landing page for the platform.

No JavaScript is needed to read it (pricing switches monthly/yearly with CSS). Visitors can try the real thing in the
corner: our own assistant (config.SITE_AGENT_KEY, a business on the platform), or the demo assistant (app/demo.py,
created automatically) where ours isn't set up. One of them, never both: widget.js runs once a page.
Prices come from the live plans (app/billing), so the page never disagrees with checkout.
"""
import os
import html
import json
from datetime import date

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from .. import config, demo, seo_content

router = APIRouter()
e = html.escape

FEATURES = [
    ("chat", "Answers the usual questions", "Prices, areas, guarantees, opening hours. All from details you've signed off."),
    ("lead", "Gets the details you need", "Name, number, ZIP code and what they need, so you can call back ready to help."),
    ("cal", "Books appointments", "Offers the free slots in your calendar and books the visit, inspection or appointment the customer picks."),
    ("alert", "Spots an emergency", "Something urgent at midnight, like a roof leak, gets calm safety advice and is flagged to you at once, or put through to your on-call phone when a phone number is connected."),
    ("palette", "Looks like your business", "Your colors, your logo and your name on the chat. You pick the voice it speaks in too."),
    ("shield", "Sticks to what you've approved", "Prices, guarantees and promises only come from details you've approved. If it isn't sure, it says so and takes a message instead."),
]
WORKS_WITH = ["WordPress", "Wix", "Squarespace", "Shopify", "Webflow", "Google Tag Manager"]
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
FAQ = [
    (f"What is {config.BRAND_NAME}?",
     config.BRAND_DEFINITION + " It was built first for roofers, who can't answer the phone from a roof, and it also "
     "works for plumbers, electricians, HVAC companies, dental practices and salons in the US and UK."),
    ("Will it make up prices or promises?",
     "It's built not to. Prices, guarantees and promises only ever come from your approved answers and business profile, and it "
     "won't agree discounts or take on work you don't do. If it doesn't know, it says so and offers to have your team call back, and "
     "the question lands in your dashboard so you can add the answer once. Like any assistant it can sometimes misread a question, "
     "so every conversation is there for you to check."),
    ("How long does it take to set up?",
     "About ten minutes. Paste your website, check the business profile and starter answers it writes, then add one line of code "
     "to your site (or send it to whoever looks after your website)."),
    ("Does it work with my website?",
     "Yes. It works on WordPress, Wix, Squarespace, Shopify and any site where you can add a script tag. Your colors and logo are "
     "picked up automatically, and it looks right on phones."),
    ("Can customers talk to a real person?",
     "Yes, whenever they ask. You see it right away in your dashboard and can take over the chat yourself. With a phone number "
     "connected, calls are put through to your phone using your own forwarding rules; otherwise it takes a message and you call them back."),
    ("What happens with emergencies at night?",
     "It recognizes what counts as urgent in your line of work, like a leak or storm damage for a roofer, gives simple safety advice, takes the details and marks it urgent. You get an "
     "instant email, and with a phone number connected the call is put straight through to your on-call phone."),
    ("Who can see our customers' conversations?",
     "Only your team. The AI runs on our own servers, so conversations aren't sent to outside AI companies, and we never use one "
     "business's conversations to answer another's customers."),
    ("Is there a contract?",
     "No. Set up your assistant and test it on your own business for free. When you're happy, choose a plan to put it live: "
     "your first month is 30% off. After that you pay monthly or yearly and can cancel any time from your dashboard."),
]


# the Reyoz mark: an always-on ring with a green live dot (static/site/reyoz-mark.svg); the tile is .logo's background
LOGO_SVG = '<svg viewBox="0 0 64 64" aria-hidden="true" focusable="false"><path fill="none" stroke="#fff" stroke-width="5.5" stroke-linecap="round" d="M47.45 27.86A16 16 0 1 1 36.14 16.55"/><circle cx="32" cy="32" r="5" fill="#fff"/><circle cx="43.31" cy="20.69" r="4.5" fill="#4ADE80"/></svg>'


def _icon(name, size=22):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="{ICONS[name]}"/></svg>')


def _money(cents, cur):
    sym = {"gbp": "£", "usd": "$", "eur": "€"}.get((cur or "gbp").lower(), "")
    return f"{sym}{cents / 100:,.0f}" if cents % 100 == 0 else f"{sym}{cents / 100:,.2f}"


def _visitor_currency(request):
    """Dollars by default; pounds for UK visitors (Cloudflare's country header, else a UK browser language)."""
    country = (request.headers.get("cf-ipcountry") or "").upper()
    if country:
        return "gbp" if country == "GB" else "usd"
    lang = (request.headers.get("accept-language") or "").lower()
    return "gbp" if lang.startswith("en-gb") else "usd"


def _plans(currency):
    """Plans from the landing snapshot (app/site_snapshot.py): memory/file, never a database query per visit."""
    from .. import site_snapshot
    return site_snapshot.plans_for(currency)


_PAGE_CACHE = {}   # (currency, snapshot version, widget version) -> rendered HTML; a few entries at most


def _widget_version():
    """Changes whenever static/widget.js does, so the page's ?v= makes browsers fetch the new widget at once."""
    try:
        return int((config.STATIC_DIR / "widget.js").stat().st_mtime)
    except OSError:
        return 0


def _widget_src():
    """The widget's address as shown to visitors in the install example: the widget's own address when it's public."""
    return f"{config.WIDGET_URL if config.WIDGET_URL.startswith('https://') else config.BRAND_URL}/widget.js"


def _widget_tag(key, ping=True):
    """The install snippet, as businesses get it: from the widget's own address when it has one
    (https://agent.reyoz.com/widget.js), else from ours. ping=False: don't record an install (the demo's)."""
    base = config.WIDGET_URL if config.WIDGET_URL != config.PUBLIC_URL.rstrip("/") else ""
    return (f'<script src="{base}/widget.js?v={_widget_version()}" data-agent="{e(key)}"{"" if ping else " data-no-ping"}'
            ' async></script>')


def site_widget():
    """Our own assistant for a public page (the industry, blog and legal pages), or "" where it isn't set up."""
    from .. import site_snapshot
    key = site_snapshot.get().get("site_key")
    return _widget_tag(key) if key else ""


def _pricing_html(plans, labels):
    if not plans:
        return ""
    cards = []
    for p in plans:
        feats = "".join(f"<li>{_icon('check', 15)}{e(labels.get(f, f))}</li>" for f in p["features"])
        lim = p["limits"]
        extras = []
        if lim.get("messages_per_month") is not None:
            extras.append(f"{lim['messages_per_month']:,} messages a month")
        if lim.get("call_minutes_per_month"):
            extras.append(f"{lim['call_minutes_per_month']:,} call minutes a month")
        if lim.get("seats"):
            extras.append(f"{lim['seats']} user" + ("s" if lim["seats"] != 1 else ""))
        if "booking" in p["features"]:
            n = 1 if lim.get("google_calendars") is None else lim["google_calendars"]
            if n:
                extras.append(f"{n} Google calendar" + ("s" if n != 1 else "") + (", filled in order" if n > 1 else ""))
        feats = "".join(f"<li>{_icon('check', 15)}{e(x)}</li>" for x in extras) + feats
        if p["contact_sales"]:
            price = '<div class="price"><b>Custom</b></div>'
            cta = (f'<a class="btn ghost" href="mailto:{e(config.HELLO_EMAIL)}?subject=Enterprise%20plan">Talk to us {_icon("arrow", 16)}</a>'
                   '<p class="pnote">Priced around your branches and volume.</p>')
        else:
            pm, py = p["price"].get("month") or 0, p["price"].get("year") or 0
            full = pm * 12
            saving = full - py if py and full > py else 0
            was = f'<s aria-label="was {_money(full, p["currency"])}">{_money(full, p["currency"])}</s>' if saving else ""
            save = (f'<p class="psave">You save {_money(saving, p["currency"])}'
                    f'<span> · {_money(round(py / 12), p["currency"])}/month</span></p>' if saving else "")
            price = (f'<div class="price pm"><b>{_money(pm, p["currency"])}</b><span>/month</span></div>'
                     f'<div class="price py">{was}<b>{_money(py, p["currency"])}</b><span>/year</span></div>{save}')
            kind = "primary" if p["highlighted"] else "ghost"     # one link per billing period: the choice survives sign-up
            cta = (f'<a class="btn {kind} plink pm" href="/signup?plan={e(p["id"])}&amp;interval=month">Get {e(p["name"])} {_icon("arrow", 16)}</a>'
                   f'<a class="btn {kind} plink py" href="/signup?plan={e(p["id"])}&amp;interval=year">Get {e(p["name"])} yearly {_icon("arrow", 16)}</a><p class="pnote"><span class="pm">30% off your first month.</span><span class="py">Billed yearly.</span> Cancel anytime.</p>')
        cards.append(f'<article class="plan{" hl" if p["highlighted"] else ""}">'
                     f'{"<span class=badge>Most popular</span>" if p["highlighted"] else ""}'
                     f'<h3>{e(p["name"])}</h3><p class="tag">{e(p["tagline"])}</p>{price}<ul>{feats}</ul>{cta}</article>')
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
      <div class="plans">{"".join(cards)}</div>
    </div>
  </div>
</section>"""


NAV_CSS = """
/* nav */
.nav{position:sticky;top:0;z-index:20;background:rgba(6,11,29,.72);backdrop-filter:saturate(1.4) blur(12px);border-bottom:1px solid var(--line)}
.nav .wrap{display:flex;align-items:center;justify-content:space-between;height:70px;gap:20px}
.brand{display:flex;align-items:center;gap:10px;font-weight:750;font-size:21px;color:#fff;text-decoration:none;letter-spacing:-.02em}
.logo{width:32px;height:32px;border-radius:8px;background:linear-gradient(135deg,#60a5fa,#2563eb 55%,#4f46e5);color:#fff;display:grid;place-items:center;box-shadow:0 6px 18px -6px var(--glow)}.logo svg{width:100%;height:100%;display:block}
.links{display:flex;align-items:center;gap:34px}.links a{color:var(--ink2);text-decoration:none;font-size:14.5px;font-weight:500}.links a:hover{color:#fff}
.nav-cta{display:flex;gap:10px}
/* phone-sized screens: the links and Sign in move into a menu (no script needed: <details>) */
.mmenu{display:none;position:relative}.mmenu>summary{list-style:none;display:grid;place-items:center;width:42px;height:42px;border-radius:10px;border:1px solid var(--line2);color:#fff;cursor:pointer}.mmenu>summary::-webkit-details-marker{display:none}
.mmenu .mm-close{display:none}.mmenu[open] .mm-close{display:inline}.mmenu[open] .mm-open{display:none}
.mm-panel{position:fixed;left:16px;right:16px;top:78px;display:flex;flex-direction:column;padding:10px;border-radius:16px;background:#0b1230;border:1px solid var(--line2);box-shadow:0 30px 60px -20px rgba(0,0,0,.6);box-sizing:border-box}
.mmenu:not([open]) .mm-panel{display:none}
.mmenu[open] .mm-panel{display:flex}
.mm-panel>a{padding:14px 12px;border-radius:10px;color:#e6ebf7;text-decoration:none;font-size:16px;font-weight:500}.mm-panel>a:hover{background:rgba(255,255,255,.05)}
.mm-cta{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:8px;padding-top:12px;border-top:1px solid var(--line)}.mm-cta .btn{justify-content:center}
@media (max-width:960px){.mmenu{display:block}}
@media (max-width:360px){.nav-cta{display:none}}
.btn.sm{padding:8px 18px;font-size:13.5px}
@media (max-width:960px){.links{display:none}.nav-cta{margin-left:auto}.nav .wrap{gap:10px}}
@media (max-width:620px){.nav-cta .ghost{display:none}}
.nav .mmenu{border:0;padding:0}.nav .mmenu>summary::after{content:none}   /* pages that style every <details> (FAQs) */
"""


def site_nav(brand, base="", pricing=True):
    """The site header: the home page's, also used by pages that share it (careers). base="/" on other pages, so
    Product, Pricing and FAQ go to the home page's sections. Styles: NAV_CSS. The phone menu is a <details>, so it
    opens without a script."""
    e = html.escape
    price = f'<a href="{base}#pricing">Pricing</a>' if pricing else ""
    return f"""<header class="nav"><div class="wrap">
  <a class="brand" href="/" aria-label="{e(brand)} home"><span class="logo" aria-hidden="true">{LOGO_SVG}</span>{e(brand)}</a>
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


CSS = """
:root{--bg:#060b1d;--bg2:#0a1129;--card:#0e1631;--card2:#111b3a;--line:rgba(255,255,255,.08);--line2:rgba(255,255,255,.14);--ink:#eef2fb;--ink2:#b9c3dc;--mut:#8792b0;--p:#3b82f6;--p2:#2563eb;--v:#6366f1;--glow:rgba(59,130,246,.45)}
*{box-sizing:border-box}html{scroll-behavior:smooth;background:var(--bg)}body{margin:0;font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;color:var(--ink);background:var(--bg);-webkit-font-smoothing:antialiased;overflow-x:clip}   /* clip, not hidden: hidden breaks the sticky header */
a{color:#7fb0ff}img,svg{display:block}h1,h2,h3{text-wrap:balance}
.wrap{max-width:none;margin:0 auto;padding:0 clamp(16px,3.5vw,72px)}
main .wrap{padding-left:clamp(16px,6vw,128px);padding-right:clamp(16px,6vw,128px)}   /* header and footer stay full width */
.skip{position:absolute;left:-999px}.skip:focus{left:12px;top:12px;background:#fff;color:#000;padding:8px 12px;z-index:9}
""" + NAV_CSS + """.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;font:inherit;font-weight:650;font-size:15px;padding:11px 22px;border-radius:999px;text-decoration:none;border:1px solid transparent;cursor:pointer;transition:background .15s,border-color .15s,color .15s,box-shadow .15s,transform .15s;white-space:nowrap}
.btn.primary{background:linear-gradient(135deg,#4f8dff,#2563eb);color:#fff;box-shadow:0 10px 30px -10px var(--glow),inset 0 1px 0 rgba(255,255,255,.25)}.btn.primary:hover{box-shadow:0 14px 36px -10px rgba(59,130,246,.7),inset 0 1px 0 rgba(255,255,255,.25);transform:translateY(-1px)}
.btn.ghost{background:rgba(255,255,255,.03);color:#fff;border-color:var(--line2)}.btn.ghost:hover{background:rgba(255,255,255,.08)}
.btn.sm{padding:8px 18px;font-size:13.5px}
.pill{display:inline-flex;align-items:center;gap:7px;font-size:12.5px;font-weight:600;color:var(--ink);background:rgba(255,255,255,.05);border:1px solid var(--line2);padding:5px 12px;border-radius:999px;margin:0 0 18px}
.pill svg{color:#7fb0ff}
/* hero */
.hero{position:relative;padding:72px 0 88px;min-height:clamp(680px,calc(100vh - 70px),920px);display:flex;align-items:center;overflow:hidden;background:
 radial-gradient(700px 420px at 82% 35%,rgba(59,130,246,.22),rgba(59,130,246,0) 70%),
 radial-gradient(600px 380px at 10% 0,rgba(99,102,241,.16),rgba(99,102,241,0) 70%),
 linear-gradient(180deg,#0a1230 0,#070d22 70%,var(--bg) 100%)}
.hero::after{content:"";position:absolute;inset:auto 0 0 0;height:1px;background:linear-gradient(90deg,transparent,rgba(127,176,255,.35),transparent)}
.hero .wrap{position:relative;display:grid;grid-template-columns:1.3fr .7fr;gap:32px;align-items:center}
.hero .wrap>*,.feat-grid>*,.studio>*,.pricing>*,.faq-grid>*,.stats>*{min-width:0}
h1{font-size:clamp(36px,3.9vw,58px);line-height:1.07;letter-spacing:-.035em;margin:0 0 20px;font-weight:700;color:#fff}
h1 span{background:linear-gradient(90deg,#60a5fa,#3b82f6 50%,#818cf8);-webkit-background-clip:text;background-clip:text;color:transparent}
.lede{font-size:19px;color:var(--ink2);max-width:580px;margin:0 0 36px}
.ctas{display:flex;gap:14px;flex-wrap:wrap}.ctas .btn{padding:13px 26px;font-size:15px}
.ticks{display:flex;gap:28px;flex-wrap:wrap;margin:30px 0 0;padding:0;list-style:none;color:var(--ink2);font-size:13.5px}
.ticks li{display:flex;gap:8px;align-items:center}.ticks svg{color:#7fb0ff;background:rgba(59,130,246,.15);border-radius:50%;padding:3px}
.hero>.wrap{width:100%}
.art{position:relative;min-height:520px;display:flex;align-items:center;justify-content:flex-end}
.arc{position:absolute;left:-10%;top:42%;width:70%;pointer-events:none;opacity:.9}
.desk{display:none;position:absolute;right:-6%;bottom:-8%;width:62%;height:44%;border-radius:18px;background:linear-gradient(160deg,rgba(255,255,255,.07),rgba(255,255,255,0) 60%),linear-gradient(180deg,#131c3d,#0b1229);border:1px solid var(--line);transform:perspective(900px) rotateX(18deg) rotateZ(-4deg);box-shadow:0 40px 80px -30px #000;pointer-events:none}
.scene{position:absolute;inset:0;pointer-events:none}
.scene svg{position:absolute;right:0;top:0;height:100%;width:72%}
.scene.photo{background-position:right center;background-size:cover;-webkit-mask-image:linear-gradient(90deg,transparent 0,#000 45%);mask-image:linear-gradient(90deg,transparent 0,#000 45%);opacity:.85}
.links a{display:inline-flex;align-items:center;gap:4px}.links a svg{opacity:.7}
/* hero v2: photo + glass assistant (static/site/hero-woman.jpg) */
.hero2{position:relative;min-height:clamp(680px,calc(100vh - 70px),940px);display:flex;align-items:center;overflow:hidden;padding:64px 0 72px;
 background:radial-gradient(800px 500px at 70% 30%,rgba(37,99,235,.18),rgba(37,99,235,0) 70%),linear-gradient(180deg,#071026,#050a1a)}
.hero2::after{content:"";position:absolute;inset:auto 0 0 0;height:1px;background:linear-gradient(90deg,transparent,rgba(127,176,255,.3),transparent)}
.hero2>.wrap{position:relative;z-index:1;width:100%;display:grid;grid-template-columns:.82fr 1.18fr;gap:24px;align-items:center}
.h-photo{position:absolute;left:24%;width:50%;top:0;bottom:0;background:url(/site/hero-woman.jpg) 55% 18%/cover no-repeat;pointer-events:none;-webkit-mask-image:linear-gradient(90deg,transparent 0,#000 26%,#000 68%,transparent 100%),linear-gradient(0deg,transparent 0,#000 34%,#000 82%,transparent 100%);-webkit-mask-composite:source-in;mask-image:linear-gradient(90deg,transparent 0,#000 26%,#000 68%,transparent 100%),linear-gradient(0deg,transparent 0,#000 34%,#000 82%,transparent 100%);mask-composite:intersect}
.h-photo::after{content:"";position:absolute;inset:0;background:linear-gradient(0deg,rgba(30,64,175,.14),rgba(30,64,175,.14))}
.eyebrow2{font-size:12.5px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:#60a5fa;margin:0 0 18px}
.hero2 h1{font-size:clamp(38px,3.9vw,60px);line-height:1.06;margin:0 0 22px}
.hero2 h1 span{background:linear-gradient(90deg,#3b82f6,#60a5fa);-webkit-background-clip:text;background-clip:text;color:transparent}
.hero2 .lede{font-size:17.5px;max-width:470px;margin:0 0 32px}
.hero2 .btn{border-radius:10px}.hero2 .ctas .btn{padding:13px 24px}
.hero2 .btn.ghost{background:rgba(5,10,26,.4);border-color:rgba(255,255,255,.28)}
.h-art{position:relative;display:flex;justify-content:flex-end;align-items:center;gap:16px;min-height:560px}
.gw{position:relative;width:min(300px,52%);border-radius:20px;background:rgba(10,17,40,.72);backdrop-filter:blur(16px) saturate(1.3);-webkit-backdrop-filter:blur(16px) saturate(1.3);
 border:1px solid rgba(255,255,255,.14);box-shadow:0 30px 80px -30px rgba(0,0,0,.8),0 0 60px -20px rgba(59,130,246,.45);color:#e8eefc;font-size:12.5px}
.gw-h{display:flex;align-items:center;gap:10px;padding:14px 14px 12px;border-bottom:1px solid rgba(255,255,255,.08)}
.gw-h .av{width:30px;height:30px;border-radius:50%;background:#fff;color:#2563eb;display:grid;place-items:center;font-weight:800;font-style:italic;flex:none}
.gw-h b{display:block;font-size:13.5px}.gw-h small{color:#86efac;font-size:11px}.gw-h .more{margin-left:auto;color:#8792b0}
.gw-b{padding:14px 12px;display:flex;flex-direction:column;gap:12px}
.gw-r{display:flex;gap:8px;align-items:flex-start}.gw-r .ba{width:24px;height:24px;border-radius:50%;flex:none;background:linear-gradient(135deg,#4f8dff,#2563eb);color:#fff;display:grid;place-items:center;font-size:10.5px;font-weight:800;font-style:italic}
.gw-m{padding:9px 11px;border-radius:12px;line-height:1.45;background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.06)}
.gw-u{align-self:flex-end;padding:8px 12px;border-radius:12px;background:#2563eb;color:#fff}
.gw-m .bk{display:table;margin-top:9px;padding:5px 12px;border-radius:999px;border:1px solid rgba(255,255,255,.25);font-size:11.5px;color:#fff;text-decoration:none}
.gw-f{display:flex;align-items:center;gap:8px;padding:10px 12px 12px}
.gw-f span.inp{flex:1;padding:8px 12px;border-radius:999px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.08);color:#8792b0;font-size:11.5px}
.gw-f .snd{width:30px;height:30px;border-radius:50%;background:#2563eb;color:#fff;display:grid;place-items:center;flex:none}
.gw-f>svg{color:#8792b0}
.hbadge{position:absolute;top:-30px;right:-58px;display:flex;align-items:center;gap:10px;padding:10px 14px;border-radius:14px;background:rgba(10,17,40,.8);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);border:1px solid rgba(255,255,255,.14);box-shadow:0 16px 40px -16px rgba(0,0,0,.7)}
.hbadge>span{width:32px;height:32px;border-radius:9px;display:grid;place-items:center;background:rgba(59,130,246,.18);color:#7fb0ff}
.hbadge b{display:block;font-size:17px;line-height:1.1;color:#fff}.hbadge small{color:#8792b0;font-size:11px}
.hside{position:relative;display:flex;flex-direction:column;gap:12px;width:min(190px,32%)}
.hchip{display:flex;align-items:center;gap:11px;padding:12px 13px;border-radius:12px;background:rgba(10,17,40,.7);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);border:1px solid rgba(255,255,255,.12);font-size:12.5px;line-height:1.3;color:#e8eefc}
.hchip>span{width:30px;height:30px;border-radius:8px;display:grid;place-items:center;flex:none;background:rgba(255,255,255,.07);color:#cfe0ff}
.hnote{margin:22px 0 0;font:500 15px/1.3 "Segoe Print","Bradley Hand","Comic Sans MS",cursive;color:#c9d5f2;transform:rotate(-6deg);text-align:right}
.hnote svg{position:absolute;left:-6px;margin-top:-34px;color:#c9d5f2}
@media (max-width:1180px){.hside{display:none}.gw{width:min(320px,70%)}.hbadge{right:-10px}}
@media (max-width:960px){.hero2{min-height:0;padding:28px 0 44px}.hero2>.wrap{grid-template-columns:1fr}
 .h-photo{left:0;width:100%;height:560px;bottom:auto;opacity:.5;background-position:60% 15%;-webkit-mask-image:linear-gradient(0deg,transparent 0,#000 40%);mask-image:linear-gradient(0deg,transparent 0,#000 40%)}
 .h-art{min-height:0;justify-content:center;padding-top:50px}.gw{width:min(380px,100%)}.hbadge{right:12px;top:-44px}}
/* widget (light, like the real one) */
.widget{position:relative;z-index:2;width:min(440px,92%);background:#fff;color:#0d1530;border-radius:20px;box-shadow:0 0 0 1px rgba(255,255,255,.08),0 40px 90px -30px rgba(0,0,0,.8),0 0 80px -20px var(--glow);overflow:hidden}
.w-h{display:flex;align-items:center;gap:11px;padding:15px 18px;background:#fff;border-bottom:1px solid #e8ecf5}
.w-h .av{width:36px;height:36px;border-radius:50%;background:linear-gradient(135deg,#4f8dff,#2563eb);color:#fff;display:grid;place-items:center;flex:none;font-weight:800;font-style:italic}
.w-h b{display:block;font-size:14.5px;line-height:1.2}.w-h small{font-size:12px;color:#6c7590;display:flex;align-items:center;gap:5px}
.w-h small i{width:7px;height:7px;border-radius:50%;background:#22c55e}.w-h .more{margin-left:auto;color:#6c7590}
.w-b{padding:18px 16px;display:flex;flex-direction:column;gap:14px;background:#f7f9fd}
.m{max-width:84%;padding:10px 14px;border-radius:14px;font-size:13.5px;line-height:1.45}
.urow{display:flex;gap:8px;align-items:flex-end;justify-content:flex-end}
.urow .me{width:28px;height:28px;border-radius:50%;background:#ffd9c2;color:#8a4a22;font-size:11px;font-weight:700;display:grid;place-items:center;flex:none}
.m.c{background:#dbe7ff;color:#0d1530;border-bottom-right-radius:4px}
.row{display:flex;gap:9px;align-items:flex-start}.row .bot{font-weight:800;font-style:italic;font-size:13px;width:28px;height:28px;border-radius:8px;background:linear-gradient(135deg,#4f8dff,#2563eb);color:#fff;display:grid;place-items:center;flex:none}
.m.a{background:#fff;color:#0d1530;border-bottom-left-radius:4px;max-width:none;border:1px solid #e3e8f2}
.bookd{display:flex;align-items:center;gap:12px;margin-left:37px;background:#fff;border:1px solid #e3e8f2;border-radius:12px;padding:11px 13px;box-shadow:0 8px 20px -14px rgba(16,42,110,.35)}
.bookd .ic{width:34px;height:34px;border-radius:9px;background:#e9f0ff;color:#2563eb;display:grid;place-items:center;flex:none;margin:0;border:0}
.bookd b{display:block;font-size:13.5px}.bookd small{color:#6c7590;font-size:12px}.bookd>svg{margin-left:auto;color:#0d1530}
.w-f{display:flex;align-items:center;gap:8px;padding:12px 14px;border-top:1px solid #e8ecf5;color:#6c7590;background:#fff}
.w-f .plus{width:30px;height:30px;border-radius:50%;border:1px solid #e3e8f2;display:grid;place-items:center;flex:none}
.w-f span.inp{flex:1;font-size:12.5px;border:1px solid #e3e8f2;border-radius:999px;padding:8px 13px}
.w-f .send{width:36px;height:36px;border-radius:50%;background:linear-gradient(135deg,#4f8dff,#2563eb);color:#fff;display:grid;place-items:center;flex:none}
/* works with */
.logos{border-bottom:1px solid var(--line)}
.logos .wrap{display:flex;align-items:center;gap:36px;padding-top:30px;padding-bottom:30px}
.logos p{margin:0;color:var(--ink2);font-size:14px;padding-right:36px;border-right:1px solid var(--line2);flex:none}
.logos ul{list-style:none;margin:0;padding:0;display:flex;justify-content:space-between;flex-wrap:wrap;gap:16px 30px;flex:1}
.logos li{display:flex;align-items:center;gap:9px;color:#97a2bf;font-weight:650;font-size:17px;letter-spacing:-.01em}
/* sections */
.sec{padding:76px 0}.sec.tight{padding:20px 0}
h2{font-size:clamp(28px,3vw,40px);line-height:1.15;letter-spacing:-.03em;margin:0 0 16px;font-weight:700;color:#fff}
.sub{font-size:16px;color:var(--ink2);margin:0 0 24px;max-width:560px}
.more-link{display:inline-flex;align-items:center;gap:8px;font-weight:650;text-decoration:none;color:#7fb0ff}
.feat-grid{display:grid;grid-template-columns:.9fr 2fr;gap:48px;align-items:center}
.feats{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
.feat{background:linear-gradient(180deg,rgba(255,255,255,.04),rgba(255,255,255,.015));border:1px solid var(--line);border-radius:14px;padding:22px;transition:border-color .15s,transform .15s}
.feat:hover{border-color:rgba(127,176,255,.35);transform:translateY(-2px)}
.ic{width:36px;height:36px;display:grid;place-items:center;margin-bottom:14px;color:#7fb0ff;filter:drop-shadow(0 0 10px rgba(96,165,250,.55))}
.ic svg{width:26px;height:26px;stroke:url(#icg)}
.feat h3{font-size:16px;margin:0 0 6px;color:#fff}.feat p{margin:0;color:var(--mut);font-size:14px;line-height:1.55}
/* agent studio */
.studio{position:relative;overflow:hidden;background:radial-gradient(500px 300px at 15% 110%,rgba(99,102,241,.45),rgba(99,102,241,0) 70%),linear-gradient(135deg,#0d1636,#0a1129);border:1px solid var(--line2);border-radius:22px;padding:40px 0 40px 40px;display:grid;grid-template-columns:.75fr 1.6fr;gap:36px;align-items:center;box-shadow:0 0 0 1px rgba(127,176,255,.05),0 30px 80px -40px rgba(59,130,246,.5)}
.studio .swoosh{position:absolute;left:-60px;bottom:-90px;width:340px;pointer-events:none;opacity:.55;z-index:0}
.studio>div{position:relative;z-index:1}
.studio .sub{font-size:15.5px}
.app{background:#fff;color:#0d1530;border-radius:14px 0 0 14px;box-shadow:0 30px 70px -30px rgba(0,0,0,.7);display:grid;grid-template-columns:170px 1fr;overflow:hidden;font-size:12.5px}
.app-side{border-right:1px solid #e8ecf5;padding:16px 10px;display:flex;flex-direction:column;gap:3px;background:#f5f7fc}
.app-side .who{display:flex;align-items:center;gap:8px;font-weight:700;font-size:13px;padding:0 6px 12px}
.app-side .who i{width:22px;height:22px;border-radius:6px;background:#2563eb;color:#fff;display:grid;place-items:center;font-size:11px}
.app-side span{display:flex;align-items:center;gap:8px;padding:6px 8px;border-radius:7px;color:#3d4763}
.app-side span.on{background:#e3ecff;color:#2563eb;font-weight:650}
.app-side .org{display:flex;justify-content:space-between;align-items:center;border:1px solid #e3e8f2;border-radius:8px;padding:6px 8px;margin:0 4px 10px;color:#3d4763}
.app-head small{display:block;color:#6c7590;font-size:11px;font-weight:400}
.typing{display:flex;gap:6px;margin-left:34px}.typing span{width:34px;height:20px;border-radius:10px;background:#e9eefb;display:grid;place-items:center;color:#8aa0d0;font-size:13px;letter-spacing:1px}
.app-main{padding:16px 18px;min-width:0}
.crumb{color:#6c7590;font-size:11.5px;margin-bottom:8px}
.app-head{display:flex;align-items:center;gap:10px;margin-bottom:12px}
.app-head b{font-size:16px}.app-head .live{font-size:11px;font-weight:700;color:#178a4c;background:#e6f6ec;padding:2px 8px;border-radius:999px;white-space:nowrap}
.app-head .save{margin-left:auto;background:#2563eb;color:#fff;font-weight:650;font-size:11.5px;padding:6px 12px;border-radius:7px}
.tabs{display:flex;gap:20px;border-bottom:1px solid #e8ecf5;margin-bottom:14px;color:#6c7590;overflow:hidden}
.tabs span{padding:0 0 8px;white-space:nowrap}.tabs span.on{color:#2563eb;font-weight:650;border-bottom:2px solid #2563eb}
.app-cols{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.box{border:1px solid #e8ecf5;border-radius:12px;padding:14px;background:#fff}
.box h4{margin:0 0 10px;font-size:13px}
.box label{display:block;color:#6c7590;font-size:11.5px;margin:8px 0 4px}
.box .fld{border:1px solid #e3e8f2;border-radius:8px;padding:7px 10px;color:#3d4763}
.qrow{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:6px 0;border-top:1px solid #eef1f7;color:#3d4763}
.qrow em{font-style:normal;font-size:10.5px;font-weight:700;color:#2563eb;background:#e9f0ff;padding:1px 7px;border-radius:999px}
.mini{border-radius:12px;overflow:hidden;border:1px solid #e3e8f2}
.mini .w-h{padding:10px 12px}.mini .w-h .av{width:26px;height:26px;font-size:12px}.mini .w-h b{font-size:12.5px}
.mini .w-b{padding:12px;gap:9px}.mini .m{font-size:12px;padding:7px 10px}
/* stats */
.stats{display:grid;grid-template-columns:repeat(3,1fr)}
.stat{display:flex;gap:16px;align-items:center;justify-content:center;padding:6px 20px}
.stat+.stat{border-left:1px solid var(--line)}
.stat svg{color:#7fb0ff;flex:none}
.stat b{display:block;font-size:26px;letter-spacing:-.02em;color:#fff;line-height:1.1}.stat span{color:var(--mut);font-size:13.5px}
/* pricing (CSS-only monthly/yearly) */
#bill-m,#bill-y{position:absolute;opacity:0;pointer-events:none}
.pricing{display:grid;grid-template-columns:.8fr 2.6fr;gap:40px;align-items:start}
.toggle{display:inline-flex;gap:4px;padding:4px;border-radius:999px;background:rgba(255,255,255,.04);border:1px solid var(--line2)}
.toggle label{padding:7px 16px;border-radius:999px;cursor:pointer;font-weight:600;font-size:13.5px;color:var(--ink2)}
.toggle em{font-style:normal;font-size:12px;color:#7fb0ff;font-weight:700;margin-left:6px}
#bill-m:checked~.pricing label[for=bill-m],#bill-y:checked~.pricing label[for=bill-y]{background:#e8efff;color:#0d1530}
#bill-y:checked~.pricing label[for=bill-y] em{color:#2563eb}
#bill-m:focus-visible~.pricing label[for=bill-m],#bill-y:focus-visible~.pricing label[for=bill-y]{outline:3px solid var(--p);outline-offset:2px}
.price.py{display:none}#bill-y:checked~.pricing .price.py{display:flex}#bill-y:checked~.pricing .price.pm{display:none}
.plink.py{display:none}#bill-y:checked~.pricing .plink.py{display:inline-flex}#bill-y:checked~.pricing .plink.pm{display:none}
.plans{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px}
.plan{position:relative;background:linear-gradient(180deg,rgba(255,255,255,.04),rgba(255,255,255,.015));border:1px solid var(--line);border-radius:16px;padding:22px;display:flex;flex-direction:column}
.plan.hl{border:1px solid rgba(96,165,250,.7);background:linear-gradient(180deg,rgba(59,130,246,.14),rgba(59,130,246,.03));box-shadow:0 0 0 1px rgba(96,165,250,.25),0 30px 60px -30px var(--glow)}
.plan .badge{position:absolute;top:-11px;left:18px;background:linear-gradient(135deg,#4f8dff,#2563eb);color:#fff;font-size:11.5px;font-weight:700;padding:3px 11px;border-radius:999px}
.plan h3{font-size:17px;margin:0;color:#fff}.plan .tag{color:var(--mut);font-size:13px;min-height:38px;margin:4px 0 10px;line-height:1.45}
.price{display:flex;align-items:baseline;gap:4px;padding-bottom:14px}.price b{font-size:32px;letter-spacing:-.03em;color:#fff}.price span{color:var(--mut);font-size:13.5px}
.plan ul{list-style:none;margin:6px 0 22px;padding:0;display:flex;flex-direction:column;gap:8px;font-size:13.5px;color:var(--ink2)}
.plan li{display:flex;gap:8px;align-items:flex-start}.plan li svg{color:#7fb0ff;margin-top:3px;flex:none}
.plan .btn{margin-top:auto;width:100%}
/* faq */
.faq-grid{display:grid;grid-template-columns:.8fr 1.6fr;gap:44px;align-items:start}
.faq details{border-bottom:1px solid var(--line)}
.faq summary{cursor:pointer;list-style:none;display:flex;justify-content:space-between;align-items:center;gap:16px;padding:15px 0;font-weight:600;font-size:16px;color:#fff}
.faq summary::-webkit-details-marker{display:none}
.faq summary::after{content:"+";font-size:22px;font-weight:400;color:#7fb0ff;transition:transform .2s}
.faq details[open] summary::after{transform:rotate(45deg)}
.faq details p{margin:0 0 18px;color:var(--ink2);max-width:680px}
/* section heads */
.head{max-width:720px;margin:0 0 36px}.head.center{margin:0 auto 40px;text-align:center}.head.center .sub{margin-left:auto;margin-right:auto}
/* how it works */
.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:18px;counter-reset:st}
.step{position:relative;background:linear-gradient(180deg,rgba(255,255,255,.04),rgba(255,255,255,.01));border:1px solid var(--line);border-radius:16px;padding:26px 24px}
.step::before{counter-increment:st;content:"0" counter(st);display:block;font-size:13px;font-weight:700;letter-spacing:.12em;color:#7fb0ff;margin-bottom:14px}
.step h3{margin:0 0 6px;font-size:18px;color:#fff}.step p{margin:0;color:var(--mut);font-size:14.5px}
.step .shot{margin-top:18px;border:1px solid var(--line);border-radius:12px;background:rgba(0,0,0,.25);padding:12px 14px;font-size:12.5px;color:var(--ink2);display:flex;flex-direction:column;gap:8px}
.shot .bar{height:8px;border-radius:4px;background:linear-gradient(90deg,#3b82f6,#6366f1);width:var(--w,70%)}
.shot .ln{display:flex;justify-content:space-between;gap:8px}.shot .ok{color:#4ade80}.shot code{font-family:ui-monospace,Menlo,monospace;color:#9ec5ff;font-size:11.5px;word-break:break-all}
/* use cases */
.cases{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
.case{border:1px solid var(--line);border-radius:16px;padding:22px;background:rgba(255,255,255,.02)}
.case .tag{display:inline-block;font-size:11.5px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;padding:3px 10px;border-radius:999px;margin-bottom:12px;background:rgba(59,130,246,.15);color:#9ec5ff}
.case .tag.red{background:rgba(239,68,68,.15);color:#fca5a5}.case .tag.green{background:rgba(34,197,94,.15);color:#86efac}.case .tag.amber{background:rgba(245,158,11,.15);color:#fcd34d}
.case q{display:block;color:#fff;font-weight:600;margin-bottom:10px;quotes:"“" "”"}
.case p{margin:0;color:var(--mut);font-size:14px}
/* voice */
.split{display:grid;grid-template-columns:1fr 1fr;gap:48px;align-items:center}
.ticklist{list-style:none;margin:0 0 28px;padding:0;display:flex;flex-direction:column;gap:16px}
.ticklist li{display:flex;gap:14px}.ticklist li>span{flex:none;width:36px;height:36px;border-radius:10px;display:grid;place-items:center;background:rgba(59,130,246,.14);color:#7fb0ff}
.ticklist b{display:block;color:#fff;font-size:15.5px}.ticklist small{color:var(--mut);font-size:14px}
.callcard{position:relative;max-width:420px;margin:0 auto;border-radius:24px;padding:28px;background:radial-gradient(300px 200px at 50% 0,rgba(59,130,246,.35),rgba(59,130,246,0) 70%),linear-gradient(180deg,#101a3c,#0a1129);border:1px solid var(--line2);box-shadow:0 40px 90px -40px var(--glow);text-align:center}
.callcard .ring{width:96px;height:96px;margin:6px auto 14px;border-radius:50%;display:grid;place-items:center;background:linear-gradient(135deg,#4f8dff,#4f46e5);box-shadow:0 0 0 10px rgba(59,130,246,.12),0 0 0 22px rgba(59,130,246,.06);color:#fff}
.callcard b{display:block;color:#fff;font-size:17px}.callcard .st{color:#86efac;font-size:13px}
.wave{display:flex;align-items:center;justify-content:center;gap:4px;height:40px;margin:16px 0}
.wave i{width:4px;border-radius:2px;background:linear-gradient(#93c5fd,#6366f1);height:var(--h)}
.lines{text-align:left;display:flex;flex-direction:column;gap:8px;font-size:13.5px}
.lines div{padding:9px 12px;border-radius:12px;background:rgba(255,255,255,.05);color:var(--ink2)}.lines div.me{background:rgba(59,130,246,.18);color:#e3ecff;margin-left:30px}
.callbtns{display:flex;justify-content:center;gap:14px;margin-top:18px}.callbtns span{width:44px;height:44px;border-radius:50%;display:grid;place-items:center;background:rgba(255,255,255,.08);color:#fff}.callbtns span.end{background:#ef4444}
/* accuracy + comparison */
.compare{border:1px solid var(--line2);border-radius:18px;overflow:hidden;background:rgba(255,255,255,.02)}
.compare table{width:100%;border-collapse:collapse;font-size:14.5px}
.compare th,.compare td{padding:14px 18px;text-align:left;border-bottom:1px solid var(--line)}
.compare th{font-size:13px;color:var(--mut);font-weight:600;background:rgba(255,255,255,.03)}.compare th.us{color:#9ec5ff}
.compare td{color:var(--ink2)}.compare td.us{color:#fff;background:rgba(59,130,246,.07)}.compare tr:last-child td{border-bottom:0}
.compare .no{color:#f87171;margin-right:6px}.compare .yes{color:#4ade80;margin-right:6px}
/* tools */
.tools{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
.tool{display:flex;align-items:center;gap:12px;border:1px solid var(--line);border-radius:14px;padding:16px 18px;background:rgba(255,255,255,.02)}
.tool>span{flex:none;width:40px;height:40px;border-radius:10px;display:grid;place-items:center;background:rgba(255,255,255,.06);color:#9ec5ff}
.tool b{display:block;color:#fff;font-size:15px}.tool small{color:var(--mut);font-size:13px}
/* security */
.sec-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
.sec-item{border:1px solid var(--line);border-radius:14px;padding:20px;background:linear-gradient(180deg,rgba(255,255,255,.03),rgba(255,255,255,0))}
.sec-item svg{color:#7fb0ff;margin-bottom:12px}.sec-item b{display:block;color:#fff;margin-bottom:4px}.sec-item p{margin:0;color:var(--mut);font-size:14px}
/* final cta */
.final{position:relative;overflow:hidden;background:linear-gradient(110deg,#0b1430,#101d45);border:1px solid var(--line2);border-radius:22px;padding:40px 48px 40px clamp(48px,30%,380px);display:flex;align-items:center;justify-content:space-between;gap:30px;flex-wrap:wrap;min-height:170px}
.final .swoosh{position:absolute;left:-30px;top:-40px;width:clamp(240px,28%,360px);pointer-events:none}
.final>div{position:relative;z-index:1;flex:1 1 320px}.final h2{margin:0 0 6px;font-size:clamp(24px,2.3vw,32px);max-width:560px}.final p{color:var(--ink2);margin:0}
.final .ctas{position:relative;z-index:1;flex:0 0 auto}
/* footer */
footer{border-top:1px solid var(--line);margin-top:56px;color:var(--mut);font-size:13.5px}
footer .wrap{display:flex;align-items:center;justify-content:space-between;gap:24px;flex-wrap:wrap;padding-top:26px;padding-bottom:16px}
footer .left{display:flex;align-items:center;gap:22px;flex-wrap:wrap}
footer nav{display:flex;gap:30px;flex-wrap:wrap}footer a{color:var(--ink2);text-decoration:none}footer a:hover{color:#fff}
.trades{margin:28px 0 0;color:var(--mut);font-size:15px}.trades a{color:#7fb0ff;text-decoration:none}.trades a:hover{text-decoration:underline}
footer .wrap.legal{display:flex;justify-content:flex-start;gap:22px;flex-wrap:wrap;padding-top:0;padding-bottom:26px;font-size:12.5px}footer .legal a{color:var(--mut)}
:focus-visible{outline:3px solid #7fb0ff;outline-offset:2px}
@media (max-width:1100px){.cases,.sec-grid{grid-template-columns:1fr 1fr}.tools{grid-template-columns:1fr 1fr}.feats{grid-template-columns:1fr 1fr}.studio{grid-template-columns:1fr;padding:32px}.app{border-radius:14px;grid-template-columns:150px 1fr}}
@media (max-width:1180px){.hero .wrap{grid-template-columns:1.1fr .9fr}}
@media (max-width:960px){.steps,.split{grid-template-columns:1fr}.compare{overflow-x:auto}.compare table{min-width:560px}
.hero .wrap,.feat-grid,.pricing,.faq-grid{grid-template-columns:1fr}.links{display:none}
.stats{grid-template-columns:1fr;gap:16px}.stat{justify-content:flex-start;padding:0}.stat+.stat{border-left:0}
.logos .wrap{flex-direction:column;align-items:flex-start;gap:16px}.logos p{border:0;padding:0}
.hero{min-height:0}.art{min-height:0;justify-content:center;padding:20px 0}.desk{display:none}.final{padding:150px 28px 32px}}
@media (max-width:620px){.cases,.sec-grid,.tools{grid-template-columns:1fr}.hero{padding:28px 0 40px}.feats{grid-template-columns:1fr}.sec{padding:52px 0}
.studio{padding:24px 16px;border-radius:18px}.app{grid-template-columns:1fr}.app-side{display:none}.app-cols{grid-template-columns:1fr}.app-head .save{display:none}
.nav-cta .ghost{display:none}.widget{width:100%}.final{border-radius:18px}.lede{font-size:17px}}
@media (max-width:380px){.ctas{flex-direction:column;width:100%}.ctas .btn{width:100%;justify-content:center;text-align:center}}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}.feat,.btn{transition:none}}

/* ===== premium layer: one rhythm, one header system, quiet details ===== */
body{font-feature-settings:"ss01","cv11"}
body::after{content:"";position:fixed;inset:0;pointer-events:none;z-index:60;opacity:.035;mix-blend-mode:overlay;
 background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>")}
.sec,.sec.tight{position:relative;padding:clamp(96px,9vw,136px) 0}
.sec::before{content:"";position:absolute;top:0;left:50%;transform:translateX(-50%);width:min(1240px,88%);height:1px;background:linear-gradient(90deg,transparent,rgba(255,255,255,.09),transparent)}
.band{padding:56px 0}
h2{font-size:clamp(32px,3.3vw,50px);line-height:1.08;letter-spacing:-.038em;font-weight:650;margin:0 0 18px}
.sub{font-size:17px;line-height:1.65;color:#a9b4cf}
.kicker{display:flex;align-items:center;gap:12px;margin:0 0 22px;font-size:12px;font-weight:600;letter-spacing:.18em;text-transform:uppercase;color:#8fa0c4}
.kicker b{color:#7fb0ff;font-weight:600;letter-spacing:.08em}
.kicker i{display:block;width:32px;height:1px;background:linear-gradient(90deg,rgba(127,176,255,.9),rgba(127,176,255,0))}
.shead{display:grid;grid-template-columns:1.15fr .85fr;gap:56px;align-items:end;margin:0 0 56px}
.shead h2{margin:0;max-width:640px}.shead .sub{margin:0 0 16px;max-width:500px}.shead .more-link{margin-top:2px}
.more-link{font-weight:600;font-size:15px;color:#cfe0ff;border-bottom:1px solid rgba(207,224,255,.25);padding-bottom:3px;gap:10px}
.more-link:hover{border-color:#cfe0ff}
/* cards: one style everywhere */
.feats,.cases,.sec-grid{grid-auto-rows:1fr}
.feats{grid-template-columns:repeat(3,1fr);gap:18px}
.feat,.case,.sec-item,.step,.tool{background:linear-gradient(180deg,rgba(255,255,255,.035),rgba(255,255,255,.008));border:1px solid rgba(255,255,255,.07);border-radius:18px;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.05);transition:border-color .25s,background .25s,transform .25s}
.feat:hover,.case:hover,.sec-item:hover,.step:hover{border-color:rgba(255,255,255,.16);background:linear-gradient(180deg,rgba(255,255,255,.055),rgba(255,255,255,.012));transform:none}
.feat{padding:32px 30px;display:flex;flex-direction:column}
.feat h3{font-size:18px;font-weight:600;letter-spacing:-.01em;margin:0 0 10px}.feat p{font-size:15px;line-height:1.6;color:#94a0bd}
.ic{width:46px;height:46px;margin:0 0 26px;border-radius:13px;border:1px solid rgba(255,255,255,.12);background:rgba(255,255,255,.03);color:#dbe6ff;filter:none}
.ic svg{width:21px;height:21px;stroke:currentColor}
/* steps */
.steps{gap:18px;align-items:stretch}
.step{display:flex;flex-direction:column;padding:32px 30px}
.step::before{font-size:12px;letter-spacing:.18em;color:#7fb0ff;margin-bottom:22px}
.step h3{font-size:20px;font-weight:600;letter-spacing:-.015em;margin-bottom:10px}.step p{font-size:15px;line-height:1.6;color:#94a0bd}
.step .shot{margin-top:auto;padding-top:14px;transform:translateY(0);border-color:rgba(255,255,255,.08);background:rgba(3,7,20,.55)}
.step>p{margin-bottom:26px}
/* real calls */
.cases{gap:18px}
.case{padding:30px 28px;display:flex;flex-direction:column}
.case .tag{align-self:flex-start;display:inline-flex;align-items:center;gap:8px;background:none;border:1px solid rgba(255,255,255,.12);color:#c6d2ee;letter-spacing:.12em;font-size:11px;padding:5px 11px;margin-bottom:22px}
.case .tag::before{content:"";width:6px;height:6px;border-radius:50%;background:#60a5fa}
.case .tag.red,.case .tag.green,.case .tag.amber{background:none;color:#c6d2ee}
.case .tag.red::before{background:#f87171}.case .tag.green::before{background:#4ade80}.case .tag.amber::before{background:#fbbf24}
.case q{font-size:19px;line-height:1.4;font-weight:500;letter-spacing:-.01em;margin-bottom:14px}
.case p{font-size:15px;line-height:1.6;color:#94a0bd;margin-top:auto}
/* tools + security */
.tools{gap:18px}.tool{padding:22px 22px}.sec-grid{gap:18px}.sec-item{padding:30px 28px}
.sec-item svg{color:#dbe6ff;margin-bottom:22px}
/* studio + voice keep their art, same rhythm */
.studio{padding:56px 0 56px 56px;border-radius:24px}
.studio .swoosh{opacity:.35}
/* pricing: header row + full-width plans */
.pricing{display:block}
.plans{grid-template-columns:repeat(4,1fr);gap:18px}
.plan{padding:30px 26px;border-radius:18px}
.toggle{margin-top:4px}
/* hero: portrait as the backdrop, calmer chrome */
.hero2 .kicker{margin-bottom:26px}
.hero2 h1{font-weight:650;letter-spacing:-.04em;font-size:clamp(40px,4.2vw,66px)}
.h-photo{left:20%;width:58%}
.h-photo::after{background:radial-gradient(70% 70% at 55% 35%,rgba(5,10,26,0),rgba(5,10,26,.55)),linear-gradient(0deg,rgba(30,64,175,.12),rgba(30,64,175,.12))}
.hchip,.hbadge,.gw{border-color:rgba(255,255,255,.12)}
.studio{background:radial-gradient(600px 360px at 0% 100%,rgba(59,130,246,.16),rgba(59,130,246,0) 70%),linear-gradient(135deg,#0c1534,#091028)}
.final{padding:56px;background:radial-gradient(520px 260px at 100% 0,rgba(59,130,246,.28),rgba(59,130,246,0) 70%),radial-gradient(420px 240px at 0 100%,rgba(99,102,241,.18),rgba(99,102,241,0) 70%),linear-gradient(120deg,#0b1430,#0e1a40)}
.final h2{font-size:clamp(28px,2.8vw,40px)}
.sec-item>svg,.tool>span,.ticklist li>span{box-sizing:border-box;border:1px solid rgba(255,255,255,.12);background:rgba(255,255,255,.03);color:#dbe6ff;border-radius:13px}
.sec-item>svg{width:46px;height:46px;padding:12px;margin-bottom:24px}
.tool>span,.ticklist li>span{width:46px;height:46px}
.tool{padding:22px}
@media (max-width:960px){.final{padding:40px 28px}}
/* ===== hand-made pass: plain labels, stacked headers, bento, timeline ===== */
main .wrap{max-width:1360px;margin-left:auto;margin-right:auto}
.sec,.sec.tight{padding:clamp(80px,8vw,120px) 0}
.kicker{display:block;font-size:14px;font-weight:500;letter-spacing:0;text-transform:none;color:#7fb0ff;margin:0 0 14px}
.shead{display:block;max-width:680px;margin:0 0 48px}
.shead>div{display:contents}
.shead h2{margin:0 0 16px}.shead .sub{margin:0}.shead .more-link{display:inline-flex;margin-top:18px}
.shead .toggle{margin-top:22px}
.logos .wrap{gap:28px}.logos p{padding-right:28px;font-size:13.5px}.logos ul{flex-wrap:nowrap;gap:24px}.logos li{font-size:16px;white-space:nowrap}
@media (max-width:1180px){.logos ul{flex-wrap:wrap}}
/* bento */
.bento{display:grid;grid-template-columns:repeat(12,1fr);gap:16px}
.bx{grid-column:span 4;display:flex;flex-direction:column;padding:28px;border-radius:16px;background:#0b1328;border:1px solid rgba(255,255,255,.07)}
.bx.wide{grid-column:span 8}.bento .bx:nth-child(2){grid-column:span 4}
.bx h3{margin:0 0 6px;font-size:17px;font-weight:600;color:#fff;letter-spacing:-.01em}
.bx>p{margin:0 0 22px;color:#94a0bd;font-size:15px;line-height:1.55;max-width:420px}
.bx>div{margin-top:auto}
.qa{display:flex;flex-direction:column;gap:10px;font-size:14px;line-height:1.5}
.qa-c{align-self:flex-end;max-width:78%;padding:10px 14px;border-radius:14px 14px 4px 14px;background:#2563eb;color:#fff}
.qa-a{max-width:84%;padding:10px 14px;border-radius:14px 14px 14px 4px;background:rgba(255,255,255,.06);color:#dfe6f6}
.qa .src{align-self:flex-start;font-size:12px;color:#86efac}
.qa.small{font-size:13px}
.leadc{border-radius:12px;background:#f7f9fd;color:#0d1530;padding:14px 16px;font-size:13px}
.lc-top{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px}.lc-top span{font-size:11.5px;color:#2563eb;background:#e9f0ff;padding:2px 8px;border-radius:999px}
.leadc dl{display:grid;grid-template-columns:auto 1fr;gap:4px 14px;margin:0}.leadc dt{color:#6c7590}.leadc dd{margin:0;font-weight:600}
.slots2{display:flex;flex-wrap:wrap;gap:8px}
.slots2 span{padding:8px 12px;border-radius:10px;border:1px solid rgba(255,255,255,.12);font-size:13.5px;color:#cbd5ee}
.slots2 span.on{background:#2563eb;border-color:#2563eb;color:#fff}
.alertc{display:flex;gap:12px;align-items:flex-start;padding:12px 14px;border-radius:12px;background:rgba(239,68,68,.08);border:1px solid rgba(239,68,68,.25)}
.alertc i{width:8px;height:8px;margin-top:6px;border-radius:50%;background:#f87171;box-shadow:0 0 0 4px rgba(248,113,113,.18);flex:none}
.alertc b{display:block;font-size:14px;color:#fff}.alertc small{color:#f3b4b4;font-size:12.5px}
/* timeline */
.tl{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(3,1fr);gap:40px;position:relative}
.tl::before{content:"";position:absolute;left:18px;right:18px;top:17px;height:1px;background:rgba(255,255,255,.12)}
.tl li{position:relative}
.tl .dot{position:relative;display:grid;place-items:center;width:36px;height:36px;border-radius:50%;background:#060b1d;border:1px solid rgba(255,255,255,.2);color:#fff;font-size:14px;font-weight:600;margin-bottom:24px}
.tl li:first-child .dot{background:#2563eb;border-color:#2563eb}
.tl h3{margin:0 0 8px;font-size:19px;font-weight:600;color:#fff;letter-spacing:-.01em}
.tl p{margin:0 0 14px;color:#94a0bd;font-size:15px;line-height:1.6;max-width:360px}
.tl small{font-size:13px;color:#7fb0ff}
@media (max-width:1000px){.bx,.bx.wide,.bento .bx:nth-child(2){grid-column:span 6}.bx.wide{grid-column:span 12}}
@media (max-width:760px){.bento{grid-template-columns:1fr}.bx,.bx.wide,.bento .bx:nth-child(2){grid-column:auto}
 .tl{grid-template-columns:1fr;gap:28px}.tl::before{left:17px;right:auto;top:18px;bottom:18px;width:1px;height:auto}
 .tl li{padding-left:56px}.tl .dot{position:absolute;left:0;top:0;margin:0}}
/* hero keeps full width; dashboard panel: taller, fuller */
main .hero2>.wrap{max-width:none}
/* big monitors: keep the header, hero and footer one centred composition instead of pinned to the screen edges */
@media (min-width:1800px){.nav .wrap,footer .wrap,main .hero2>.wrap,.logos .wrap{max-width:1680px;margin-left:auto;margin-right:auto}.hero2 h1{font-size:clamp(60px,3vw,70px)}.hero2 .lede{font-size:19px;max-width:540px}}
.studio{padding:48px 0 48px 48px;grid-template-columns:minmax(300px,.55fr) 1.45fr;gap:44px}
.app{min-height:0;font-size:13px;grid-template-columns:160px 1fr}
.app-cols{grid-template-columns:1.05fr .95fr}
.pv .m{max-width:88%}
.app-main{padding:22px 24px}
.app-cols{gap:16px}
.box{padding:18px}.box h4{font-size:13.5px;margin-bottom:12px}
.box .two{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.box .fld{display:flex;align-items:center;justify-content:space-between;gap:6px}
.tg{display:flex;justify-content:space-between;align-items:center;padding:10px 0 0;margin-top:10px;border-top:1px solid #eef1f7;color:#3d4763}
.sw{width:30px;height:17px;border-radius:999px;background:#d5dceb;position:relative;flex:none}
.sw::after{content:"";position:absolute;top:2px;left:2px;width:13px;height:13px;border-radius:50%;background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.2)}
.sw.on{background:#2563eb}.sw.on::after{left:15px}
.box.prev{display:flex;flex-direction:column;background:#f7f9fd}
.pv{display:flex;flex-direction:column;gap:10px;flex:1}
.pv .m{font-size:12.5px;padding:8px 11px}.pv .m.a{background:#fff;border:1px solid #e3e8f2;color:#0d1530}.pv .m.c{background:#2563eb;color:#fff}
.pv .row .bot{width:24px;height:24px;font-size:11px}
.pv-in{display:flex;align-items:center;gap:8px;margin-top:14px;padding:7px 7px 7px 12px;border:1px solid #e3e8f2;border-radius:999px;background:#fff;color:#8a93ab}
.pv-in span{flex:1}.pv-in i{width:26px;height:26px;border-radius:50%;background:#2563eb;color:#fff;display:grid;place-items:center}
.qstrip{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-top:16px;padding:14px 16px;border:1px solid #e8ecf5;border-radius:12px;color:#3d4763}
.qstrip b{margin-right:6px;font-size:13px;color:#0d1530}
.qstrip span{display:inline-flex;align-items:center;gap:6px;padding:5px 10px;border-radius:999px;background:#f3f6fc}
.qstrip em{font-style:normal;font-size:10.5px;font-weight:700;color:#2563eb}.qstrip em.r{color:#b45309}.qstrip em.o{color:#047857}
.studio{grid-template-columns:minmax(300px,.42fr) 1fr;gap:56px;align-items:center}.app{border-radius:14px}
@media (max-width:1360px){.studio{grid-template-columns:1fr;gap:32px}.studio>div:first-of-type{max-width:620px}}
@media (max-width:620px){.studio{padding:24px 16px}.box .two{grid-template-columns:1fr}}
@media (max-width:1100px){.feats,.cases,.sec-grid{grid-template-columns:1fr 1fr}.plans{grid-template-columns:1fr 1fr}.tools{grid-template-columns:1fr 1fr}}
@media (max-width:960px){.shead{grid-template-columns:1fr;gap:18px;margin-bottom:40px}.studio{padding:32px}}
@media (max-width:620px){.feats,.cases,.sec-grid,.plans,.tools{grid-template-columns:1fr}.feats,.cases,.sec-grid{grid-auto-rows:auto}
 .sec,.sec.tight{padding:72px 0}.studio{padding:24px 16px}.feat,.case,.sec-item,.step{padding:26px 22px}}

/* full-width sections: no width cap, modest side margins, tighter vertical rhythm */
main .wrap{max-width:none;padding-left:clamp(16px,4vw,64px);padding-right:clamp(16px,4vw,64px)}
.sec,.sec.tight{padding:clamp(64px,6vw,96px) 0}
.sec::before{width:calc(100% - 2*clamp(16px,4vw,64px))}
.shead{margin-bottom:40px}
.studio{padding:56px}
.band{padding:40px 0}
.logos .wrap{padding-top:22px;padding-bottom:22px}
.logos ul{justify-content:space-between}
@media (max-width:620px){.sec,.sec.tight{padding:56px 0}.studio{padding:20px 14px}}

/* call card: taller, a real call in progress */
.callcard{max-width:460px;padding:22px 26px 26px;min-height:720px;display:flex;flex-direction:column}
.cc-top{display:flex;justify-content:space-between;align-items:center;font-size:12px;color:#8fa0c4;margin-bottom:18px}
.cc-top span:first-child{display:inline-flex;align-items:center;gap:6px}
.callcard .ring{width:84px;height:84px;margin:4px auto 12px}
.callcard .wave{margin:14px 0 18px}
.lines{gap:9px;font-size:13.5px;line-height:1.45}
.lines div{max-width:86%}
.lines div.me{align-self:flex-end;margin-left:0}
.listen{align-self:flex-end;display:inline-flex;align-items:center;gap:4px;font-size:12px;color:#93c5fd;margin-top:2px}
.listen i{width:5px;height:5px;border-radius:50%;background:#93c5fd;opacity:.5}
.listen i:nth-child(2){opacity:.75}.listen i:nth-child(3){opacity:1;margin-right:4px}
.cc-lead{margin-top:18px;padding:14px 16px;border-radius:14px;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.09);text-align:left;font-size:13px}
.cc-lh{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}.cc-lh b{color:#fff;font-size:13.5px}.cc-lh span{font-size:11.5px;color:#93c5fd}
.cc-row{display:grid;grid-template-columns:80px 1fr auto;gap:8px;padding:7px 0;border-top:1px solid rgba(255,255,255,.06);color:#8fa0c4}
.callcard .cc-row b{display:block;color:#e8eefc;font-weight:500;font-size:13.5px}.callcard .cc-lh b{display:inline;font-size:13.5px}.cc-row{align-items:center}.cc-row em{font-style:normal;color:#4ade80}
.cc-row.wait b{color:#8fa0c4;font-style:italic}.cc-row.wait em{color:#8fa0c4}
.callcard .callbtns{margin-top:auto;padding-top:20px;gap:16px}
.callcard .callbtns span{width:48px;height:48px}
.split{align-items:center}
@media (max-width:620px){.callcard{min-height:0;padding:20px 18px}}

/* how it works: steps on the left, the real setup screen on the right */
.how2{display:grid;grid-template-columns:minmax(0,.9fr) minmax(0,1.1fr);gap:64px;align-items:center}
.how2 .sub{max-width:520px}
.steps2{list-style:none;margin:32px 0 32px;padding:0;display:flex;flex-direction:column}
.steps2 li{display:flex;gap:18px;padding:18px 0 18px 20px;border-left:2px solid rgba(255,255,255,.08);opacity:.6}
.steps2 li.on{border-left-color:#3b82f6;opacity:1}
.steps2 .n{flex:none;width:30px;height:30px;border-radius:50%;display:grid;place-items:center;font-size:13px;font-weight:600;color:#fff;border:1px solid rgba(255,255,255,.2)}
.steps2 li.on .n{background:#2563eb;border-color:#2563eb}
.steps2 h3{margin:3px 0 6px;font-size:18px;font-weight:600;color:#fff}
.steps2 p{margin:0 0 6px;color:#94a0bd;font-size:15px;line-height:1.55;max-width:460px}
.steps2 small{font-size:13px;color:#7fb0ff}
.setup{background:#fff;color:#0d1530;border-radius:18px;padding:26px;box-shadow:0 40px 90px -40px rgba(0,0,0,.8),0 0 0 1px rgba(255,255,255,.06);font-size:13.5px}
.su-h{display:flex;justify-content:space-between;align-items:center;margin-bottom:18px}.su-h b{font-size:16px}.su-h span{font-size:12px;color:#2563eb;background:#e9f0ff;padding:3px 10px;border-radius:999px}
.su-url{display:flex;gap:10px;align-items:center;margin-bottom:16px}
.su-url span{flex:1;display:flex;align-items:center;gap:8px;padding:11px 14px;border:1px solid #dfe5f1;border-radius:10px;color:#3d4763}
.su-url em{font-style:normal;padding:11px 16px;border-radius:10px;background:#2563eb;color:#fff;font-weight:600;white-space:nowrap}
.su-prog{margin-bottom:20px}.su-prog div{display:flex;justify-content:space-between;color:#6c7590;margin-bottom:8px}.su-prog b{color:#15803d;font-weight:600}
.su-prog i{display:block;height:6px;border-radius:3px;background:linear-gradient(90deg,#2563eb,#3b82f6)}
.su-found{display:flex;flex-direction:column;border:1px solid #e8ecf5;border-radius:12px}
.su-found>div{display:grid;grid-template-columns:120px 1fr;gap:12px;align-items:start;padding:12px 14px;border-top:1px solid #eef1f7}
.su-found>div:first-child{border-top:0}
.su-found h4{margin:5px 0 0;font-size:12.5px;color:#6c7590;font-weight:500}
.su-found p{margin:0;display:flex;flex-wrap:wrap;gap:6px}
.su-found p span{padding:4px 10px;border-radius:999px;background:#f2f5fb;border:1px solid #e6ebf4;font-size:12.5px;color:#22304f}
.su-f{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-top:18px;color:#6c7590}
.su-f b{display:inline-flex;align-items:center;gap:6px;color:#2563eb;font-weight:600}
@media (max-width:1100px){.how2{grid-template-columns:minmax(0,1fr);gap:40px}.how2>*{min-width:0}.steps2 li,.steps2 li>div{min-width:0}}
@media (max-width:620px){.setup{padding:18px}.su-found>div{grid-template-columns:1fr;gap:6px}.su-url{flex-direction:column;align-items:stretch}.su-f{flex-direction:column;align-items:flex-start}}

/* builder strip: centred group with room on both sides, even spacing */
main .logos .wrap{justify-content:center;gap:36px;padding-left:clamp(24px,7vw,200px);padding-right:clamp(24px,7vw,200px);padding-top:26px;padding-bottom:26px}
.logos p{padding-right:36px;flex:none}
.logos ul{flex:0 1 auto;justify-content:center;flex-wrap:nowrap;gap:16px 40px}
@media (max-width:1280px){.logos ul{flex-wrap:wrap;gap:14px 32px}}
@media (max-width:960px){main .logos .wrap{align-items:center;text-align:center}.logos ul{justify-content:center;gap:14px 28px}}
/* the platforms strip: measured on one line; scrolls like a ticker when it doesn't fit (landing.js ticker()) */
.logos ul.tk-measure{flex-wrap:nowrap!important;max-width:100%;min-width:0;overflow:hidden;justify-content:flex-start}
main .logos .wrap:has(ul.tk){min-width:0}
.logos ul.tk{display:block;flex:1 1 auto;min-width:0;max-width:100%;width:100%;overflow:hidden;
  -webkit-mask-image:linear-gradient(90deg,transparent,#000 9%,#000 91%,transparent);mask-image:linear-gradient(90deg,transparent,#000 9%,#000 91%,transparent)}
.logos ul.tk .tk-track{display:flex;width:max-content;animation:tk-run var(--tk-dur,24s) linear infinite}
.logos ul.tk:hover .tk-track{animation-play-state:paused}
.logos ul.tk .tk-g{display:flex;flex-wrap:nowrap;align-items:center;gap:0 32px;padding-right:32px}
.logos ul.tk li{flex:none;white-space:nowrap}
.logos ul.tk-still{overflow-x:auto;scrollbar-width:none;display:flex;flex-wrap:nowrap!important;justify-content:flex-start;-webkit-mask-image:none;mask-image:none}
.logos ul.tk-still::-webkit-scrollbar{display:none}
@keyframes tk-run{to{transform:translateX(-50%)}}
.logos.tk-on .wrap>p{display:none}
main .logos.tk-on .wrap{display:block}
.logos ul .tk-lead{color:var(--ink2);font-weight:400;font-size:14px;letter-spacing:0;padding-right:32px;border-right:1px solid var(--line2)}
@media (max-width:960px){.logos ul.tk{width:100vw;max-width:100vw;margin-left:calc(50% - 50vw);margin-right:calc(50% - 50vw)}}

/* what it does: one real conversation with notes around it */
.fx{display:grid;grid-template-columns:minmax(0,1fr) minmax(360px,440px) minmax(0,1fr);gap:56px;align-items:center}
.fx-side{display:flex;flex-direction:column;gap:44px}
.note{position:relative}
.note b{display:block;color:#fff;font-size:17px;font-weight:600;letter-spacing:-.01em;margin-bottom:6px}
.note p{margin:0;color:#94a0bd;font-size:15px;line-height:1.6;max-width:340px}
.fx-side.left .note{text-align:right}.fx-side.left .note p{margin-left:auto}
.fx-side .note::after{content:"";position:absolute;top:11px;width:40px;height:1px;background:linear-gradient(90deg,rgba(127,176,255,0),rgba(127,176,255,.6))}
.fx-side.left .note::after{right:-52px}
.fx-side.right .note::after{left:-52px;transform:scaleX(-1)}
.fx-side .note::before{content:"";position:absolute;top:8px;width:7px;height:7px;border-radius:50%;background:#60a5fa}
.fx-side.left .note::before{right:-60px}.fx-side.right .note::before{left:-60px}
.fx-chat{border-radius:22px;background:linear-gradient(180deg,#101a3a,#0b1330);border:1px solid rgba(255,255,255,.1);box-shadow:0 50px 100px -40px rgba(0,0,0,.9),0 0 90px -30px rgba(59,130,246,.45);overflow:hidden}
.fc-h{display:flex;align-items:center;gap:11px;padding:16px 18px;border-bottom:1px solid rgba(255,255,255,.07)}
.fc-h .av{width:34px;height:34px;border-radius:50%;background:#fff;color:#2563eb;display:grid;place-items:center;font-weight:800}
.fc-h b{display:block;color:#fff;font-size:14.5px}.fc-h small{color:#86efac;font-size:12px}
.fc-b{padding:18px;display:flex;flex-direction:column;gap:10px;font-size:14px;line-height:1.5}
.fc-b .u{align-self:flex-end;max-width:82%;padding:10px 14px;border-radius:16px 16px 4px 16px;background:#2563eb;color:#fff}
.fc-b .a{align-self:flex-start;max-width:86%;padding:10px 14px;border-radius:16px 16px 16px 4px;background:rgba(255,255,255,.07);color:#e3e9f8}
.fc-b .tag{display:block;margin-top:6px;font-size:11.5px;color:#86efac}
.fc-b .sl{display:flex;gap:6px;margin-top:9px;flex-wrap:wrap}
.fc-b .sl i{font-style:normal;font-size:12.5px;padding:5px 10px;border-radius:8px;border:1px solid rgba(255,255,255,.18);color:#cbd5ee}
.fc-b .sl i.on{background:#fff;color:#0d1530;border-color:#fff;font-weight:600}
.lead2{margin-top:12px;max-width:340px;border-radius:14px;background:#f7f9fd;color:#0d1530;padding:14px 16px;font-size:13px}
.lead2>div{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}.lead2 span{font-weight:700}.lead2 em{font-style:normal;font-size:11.5px;color:#15803d;background:#e6f6ec;padding:2px 8px;border-radius:999px}
.lead2 dl{display:grid;grid-template-columns:auto 1fr;gap:4px 16px;margin:0}.lead2 dt{color:#6c7590}.lead2 dd{margin:0;font-weight:600}
.alert2{display:flex;gap:12px;align-items:flex-start;margin-top:12px;max-width:340px;padding:12px 14px;border-radius:12px;background:rgba(239,68,68,.08);border:1px solid rgba(239,68,68,.28);color:#fff;font-size:14px;font-weight:500}
.alert2 i{width:8px;height:8px;margin-top:6px;border-radius:50%;background:#f87171;box-shadow:0 0 0 4px rgba(248,113,113,.2);flex:none}
.alert2 small{display:block;color:#f3b4b4;font-size:12.5px;font-weight:400;margin-top:2px}
/* small laptops and tablets (720-1180px): the same three columns as on a laptop, scaled down, connectors kept */
@media (min-width:720px) and (max-width:1180px){
 #features .wrap{padding-left:24px;padding-right:24px}
 .fx{grid-template-columns:minmax(0,1fr) minmax(290px,340px) minmax(0,1fr);gap:30px}
 .fx-side{gap:30px}
 .note b{font-size:14.5px;margin-bottom:4px}.note p{font-size:12.5px;line-height:1.55}
 .fx-side .note::after{width:14px;top:9px}.fx-side.left .note::after{right:-24px}.fx-side.right .note::after{left:-24px}
 .fx-side .note::before{top:6px}.fx-side.left .note::before{right:-33px}.fx-side.right .note::before{left:-33px}
 .fx-chat{border-radius:18px}.fc-h{padding:12px 14px;gap:9px}.fc-h .av{width:28px;height:28px;font-size:13px}.fc-h b{font-size:13px}.fc-h small{font-size:11px}
 .fc-b{padding:13px;gap:8px;font-size:12px}.fc-b .u,.fc-b .a{padding:7px 11px}.fc-b .tag{font-size:10.5px}.fc-b .sl i{font-size:11px;padding:4px 8px}
 .lead2{max-width:100%;padding:10px 12px;font-size:11.5px}.lead2 em{font-size:10px;padding:2px 6px}.lead2 dl{gap:3px 10px}
 .alert2{max-width:100%;padding:10px 12px;font-size:12px;gap:9px}.alert2 small{font-size:11px}}
/* tablets in portrait (720-800px, e.g. 768x1024): a narrower chat column and tighter connectors, so the sides fit */
@media (min-width:720px) and (max-width:800px){
 .fx{grid-template-columns:minmax(0,1fr) clamp(280px,38vw,304px) minmax(0,1fr);gap:22px}
 .fx-side{gap:26px}
 .note b{font-size:13.5px}.note p{font-size:12px;line-height:1.5}
 .fx-side .note::after{width:9px}.fx-side.left .note::after{right:-17px}.fx-side.right .note::after{left:-17px}
 .fx-side.left .note::before{right:-25px}.fx-side.right .note::before{left:-25px}
 .fx-side.right .note b{font-size:13px}
 .lead2{padding:9px 10px;font-size:11px}.lead2>div{margin-bottom:6px}.lead2 dl{gap:3px 8px}.lead2 em{font-size:9.5px}
 .alert2{padding:9px 10px;font-size:11.5px;gap:8px}.alert2 small{font-size:10.5px}
 .fx-chat .fc-b .u{max-width:74%;padding:7px 11px}.fx-chat .fc-b .a{max-width:78%;padding:7px 11px}}
/* phones (below 720px): one tidy centred column - the chat, then each point with a blue dot, then the lead and emergency cards */
@media (max-width:719px){
 .fx{grid-template-columns:minmax(0,1fr);gap:36px;justify-items:center}
 .fx-chat{grid-row:1;width:100%;max-width:360px}
 .fx-side{width:100%;max-width:400px;gap:26px}
 .fx-side.left .note,.fx-side.right .note{text-align:left;padding-left:20px}
 .fx-side.left .note p{margin-left:0}
 .note b{font-size:16px}.note p{font-size:14px;max-width:none}
 .fx-side .note::after{display:none}
 .fx-side .note::before{display:block;left:0!important;right:auto!important;top:8px}
 .lead2,.alert2{max-width:100%}
 .fx-chat .fc-h{padding:13px 15px}.fx-chat .fc-b{font-size:13px}
 .fx-chat .fc-b .u{max-width:74%;padding:8px 12px}.fx-chat .fc-b .a{max-width:78%;padding:8px 12px}}
@media (max-width:420px){.fx-chat{max-width:92%}.fx-side{max-width:92%}}

#features .shead{margin:0 auto 56px;text-align:center}#features .shead .sub{margin-left:auto;margin-right:auto}

/* how it works: pinned while you scroll through the three steps */
.stage{display:flex;flex-direction:column;gap:24px}
.steps2{position:relative}
.steps2 .fill{display:none}
.steps2 li{cursor:default}
.steps2 li.done .n{background:rgba(37,99,235,.25);border-color:#2563eb;color:#93c5fd}
.ck-prog{margin-bottom:18px}.ck-prog div{display:flex;justify-content:space-between;color:#6c7590;margin-bottom:8px}.ck-prog b{color:#2563eb}
.ck-prog i{display:block;height:6px;border-radius:3px;background:#e8edf7;position:relative;overflow:hidden}
.ck-prog i::after{content:"";position:absolute;inset:0;width:var(--w);border-radius:3px;background:linear-gradient(90deg,#2563eb,#3b82f6)}
.ck-list{border:1px solid #e8ecf5;border-radius:12px}
.ck{display:flex;justify-content:space-between;align-items:center;gap:14px;padding:12px 14px;border-top:1px solid #eef1f7}.ck:first-child{border-top:0}
.ck small{display:block;color:#6c7590;font-size:12px;margin-bottom:2px}.ck p{margin:0;color:#0d1530}
.ck em{font-style:normal;font-size:12px;font-weight:600;color:#15803d;white-space:nowrap}
.ck.gap{background:#fffbeb}.ck .in{display:inline-flex;align-items:center;gap:2px;padding:6px 10px;border:1px solid #f0c36a;border-radius:8px;background:#fff}
.ck .in i{width:1px;height:14px;background:#0d1530;animation:blink 1s steps(1) infinite}
.ck em.btnish{color:#fff;background:#2563eb;padding:7px 12px;border-radius:8px}
@keyframes blink{50%{opacity:0}}
.ck-q{margin-top:14px;padding:12px 14px;border:1px solid #e8ecf5;border-radius:12px}.ck-q b{font-size:12.5px}
.ck-q p{margin:8px 0 0;display:flex;flex-wrap:wrap;gap:6px}.ck-q span{padding:4px 10px;border-radius:999px;background:#eef3ff;color:#1e40af;font-size:12px}
.ck-q span.own{background:#ecfdf5;color:#047857}
.ad-tabs{display:flex;gap:6px;margin-bottom:12px;flex-wrap:wrap}.ad-tabs span{padding:6px 12px;border-radius:8px;font-size:12.5px;color:#6c7590;border:1px solid #e8ecf5}
.ad-tabs span.on{background:#0d1530;color:#fff;border-color:#0d1530}
.ad-code{display:flex;align-items:center;gap:10px;padding:12px 14px;border-radius:10px;background:#0b1328;color:#9ec5ff}
.ad-code code{flex:1;font:12px/1.5 ui-monospace,Menlo,monospace;word-break:break-all}
.ad-code em{font-style:normal;font-size:12px;font-weight:600;color:#fff;background:rgba(255,255,255,.12);padding:6px 10px;border-radius:7px}
.ad-send{display:flex;align-items:center;gap:8px;margin:10px 0 16px;color:#2563eb;font-size:13px}
.ad-site{border:1px solid #e3e8f2;border-radius:12px;overflow:hidden}
.ad-bar{display:flex;align-items:center;gap:6px;padding:8px 12px;background:#f3f6fc;border-bottom:1px solid #e3e8f2}
.ad-bar i{width:8px;height:8px;border-radius:50%;background:#f87171}.ad-bar i:nth-child(2){background:#fbbf24}.ad-bar i:nth-child(3){background:#4ade80}
.ad-bar span{margin-left:10px;font-size:11.5px;color:#6c7590;background:#fff;padding:3px 10px;border-radius:6px}
.ad-body{position:relative;height:150px;padding:16px}
.ad-body .sk{display:flex;flex-direction:column;gap:9px}.ad-body .sk b{display:block;height:9px;border-radius:5px;background:#eef1f7;width:85%}
.ad-body .sk b.w70{width:60%}.ad-body .sk b.w50{width:40%}.ad-body .sk b.blk{height:40px;width:55%;border-radius:8px;background:#f2f5fb}
.ad-bubble{position:absolute;right:62px;bottom:24px;padding:8px 12px;border-radius:12px 12px 4px 12px;background:#fff;border:1px solid #e3e8f2;box-shadow:0 8px 20px -10px rgba(16,42,110,.35);font-size:12px}
.ad-launch{position:absolute;right:14px;bottom:14px;width:40px;height:40px;border-radius:50%;background:#2563eb;color:#fff;display:grid;place-items:center;box-shadow:0 8px 18px -6px rgba(37,99,235,.6)}
.su-f .live{color:#15803d;font-weight:600}
/* scroll-driven mode (added by landing.js on large screens) */
.how-scroll.js{padding:0}
.how-scroll.js .how-track{height:300vh;position:relative}
.how-scroll.js .how-sticky{position:sticky;top:70px;height:calc(100vh - 70px);align-items:center;padding-top:24px;padding-bottom:24px}
.how-scroll.js .stage{display:grid}
.how-scroll.js .panel{grid-area:1/1;opacity:0;transform:translateY(28px) scale(.98);transition:opacity .5s ease,transform .6s cubic-bezier(.2,.7,.2,1);pointer-events:none}
.how-scroll.js .panel.on{opacity:1;transform:none}
.how-scroll.js .panel{align-self:center}
.how-scroll.js .steps2{margin:24px 0}
.how-scroll.js .steps2 li{padding:12px 0 12px 20px;opacity:.45;transition:opacity .35s;cursor:pointer}
.how-scroll.js .steps2 li.on{opacity:1}
.how-scroll.js .steps2 li{border-left-color:rgba(255,255,255,.08)}
.how-scroll.js .steps2 .fill{display:block;position:absolute;left:0;top:0;width:2px;height:0;background:linear-gradient(#3b82f6,#60a5fa);transition:height .12s linear}
.how-scroll.js .steps2 li p{transition:max-height .4s ease,opacity .3s;max-height:80px;overflow:hidden}
.how-scroll.js .steps2 li:not(.on) p,.how-scroll.js .steps2 li:not(.on) small{max-height:0;opacity:0;margin:0}
@media (prefers-reduced-motion:reduce){.how-scroll.js .panel{transition:opacity .2s;transform:none}}

/* scroll story, smoother: slower crossfade with direction, staggered contents, filling bars */
.su-prog em,.ck-prog em{font-style:normal}
.su-prog .rd,.su-f .wait{display:none}
.how-scroll.js .how-track{height:420vh}
.how-scroll.js .panel{opacity:0;transform:translateY(46px) scale(.985);filter:blur(6px);
 transition:opacity .75s ease,transform 1s cubic-bezier(.16,1,.3,1),filter .75s ease;transition-delay:0s}
.how-scroll.js .panel.out-up{transform:translateY(-46px) scale(.985)}
.how-scroll.js .panel.on{opacity:1;transform:none;filter:none;transition-delay:.22s}
.how-scroll.js .steps2 li{transition:opacity .5s ease}
.how-scroll.js .steps2 li p,.how-scroll.js .steps2 li small{transition:max-height .6s cubic-bezier(.16,1,.3,1),opacity .45s ease .1s,margin .6s}
.how-scroll.js .steps2 .n{transition:background .4s,border-color .4s,color .4s}
.how-scroll.js .steps2 .fill{transition:none}
/* contents of the incoming screen arrive one after another */
@keyframes rise{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}
.how-scroll.js .panel.on .su-url,.how-scroll.js .panel.on .su-prog,.how-scroll.js .panel.on .su-found>div,
.how-scroll.js .panel.on .ck-prog,.how-scroll.js .panel.on .ck,.how-scroll.js .panel.on .ck-q,
.how-scroll.js .panel.on .ad-tabs,.how-scroll.js .panel.on .ad-code,.how-scroll.js .panel.on .ad-send,.how-scroll.js .panel.on .ad-site,
.how-scroll.js .panel.on .su-f{animation:rise .7s cubic-bezier(.16,1,.3,1) both}
.how-scroll.js .panel.on .su-url,.how-scroll.js .panel.on .ck-prog,.how-scroll.js .panel.on .ad-tabs{animation-delay:.35s}
.how-scroll.js .panel.on .su-prog,.how-scroll.js .panel.on .ad-code{animation-delay:.45s}
.how-scroll.js .panel.on .ad-send{animation-delay:.52s}
.how-scroll.js .panel.on .su-found>div:nth-child(1),.how-scroll.js .panel.on .ck:nth-child(1),.how-scroll.js .panel.on .ad-site{animation-delay:.55s}
.how-scroll.js .panel.on .su-found>div:nth-child(2),.how-scroll.js .panel.on .ck:nth-child(2){animation-delay:.63s}
.how-scroll.js .panel.on .su-found>div:nth-child(3),.how-scroll.js .panel.on .ck:nth-child(3){animation-delay:.71s}
.how-scroll.js .panel.on .su-found>div:nth-child(4),.how-scroll.js .panel.on .ck:nth-child(4){animation-delay:.79s}
.how-scroll.js .panel.on .su-found>div:nth-child(5),.how-scroll.js .panel.on .ck-q{animation-delay:.87s}
.how-scroll.js .panel.on .su-f{animation-delay:.95s}
/* bars and states follow the scroll inside each step (--lp: 0..1, set by landing.js; 1 without it) */
.how-scroll.js .su-prog i{width:calc(min(1, var(--lp, 1) * 1.6) * 100%);transition:width .25s ease-out}
.how-scroll.js .ck-prog i::after{width:calc(min(.8, var(--lp, 1) * 1.1) * 100%);transition:width .25s ease-out}
.how-scroll.js .panel:not(.ready) .su-prog .dn{display:none}
.how-scroll.js .panel:not(.ready) .su-prog .rd{display:inline;color:#2563eb;font-weight:600}
.how-scroll.js .panel[data-step="2"]:not(.ready) .su-f .live{display:none}
.how-scroll.js .panel[data-step="2"]:not(.ready) .su-f .wait{display:inline;color:#6c7590}
.how-scroll.js .panel[data-step="2"]:not(.ready) .ad-bubble,.how-scroll.js .panel[data-step="2"]:not(.ready) .ad-launch{opacity:0;transform:translateY(8px)}
.how-scroll.js .ad-bubble,.how-scroll.js .ad-launch{transition:opacity .5s ease,transform .6s cubic-bezier(.16,1,.3,1)}
@media (prefers-reduced-motion:reduce){.how-scroll.js .panel{filter:none;transform:none!important;transition:opacity .3s}
 .how-scroll.js .panel.on *{animation:none!important}}

/* step indicator: segments + gradient label */
.su-h .stp{display:inline-flex;align-items:center;gap:4px;padding:6px 12px 6px 10px;border-radius:999px;color:inherit;
 background:linear-gradient(180deg,#ffffff,#f4f7ff);border:1px solid #e1e8f7;box-shadow:inset 0 1px 0 #fff,0 1px 2px rgba(16,42,110,.06),0 6px 16px -10px rgba(37,99,235,.35)}
.su-h .stp i{width:14px;height:4px;border-radius:3px;background:#e2e8f3}
.su-h .stp[data-n="1"] i:nth-child(-n+1),.su-h .stp[data-n="2"] i:nth-child(-n+2),.su-h .stp[data-n="3"] i:nth-child(-n+3){background:linear-gradient(90deg,#2563eb,#7c3aed)}
.su-h .stp[data-n="1"] i:nth-child(1),.su-h .stp[data-n="2"] i:nth-child(2),.su-h .stp[data-n="3"] i:nth-child(3){width:22px;box-shadow:0 0 0 3px rgba(99,102,241,.14),0 0 10px rgba(99,102,241,.45)}
.su-h .stp em{font-style:normal;font-size:11.5px;font-weight:650;letter-spacing:.03em;margin-left:8px;
 background:linear-gradient(90deg,#1d4ed8,#7c3aed);-webkit-background-clip:text;background-clip:text;color:transparent}
/* panels follow the scroll (landing.js sets opacity/transform each frame): no timed transitions, no blur */
.how-scroll.js .panel{filter:none!important;backface-visibility:hidden}
.how-scroll.js .panel .su-url,.how-scroll.js .panel .su-prog,.how-scroll.js .panel .su-found>div,.how-scroll.js .panel .ck-prog,
.how-scroll.js .panel .ck,.how-scroll.js .panel .ck-q,.how-scroll.js .panel .ad-tabs,.how-scroll.js .panel .ad-code,
.how-scroll.js .panel .ad-send,.how-scroll.js .panel .ad-site,.how-scroll.js .panel .su-f{animation:none!important}

/* stacking cards: the covered card darkens under the next one */
.how-scroll.js .stage{position:relative}
.how-scroll.js .panel{position:relative;transform-origin:50% 0}
.how-scroll.js .panel::after{content:"";position:absolute;inset:0;border-radius:inherit;background:#050a1a;opacity:var(--dim,0);pointer-events:none}
.how-scroll.js .panel{box-shadow:0 -18px 50px -24px rgba(0,0,0,.65),0 40px 90px -40px rgba(0,0,0,.8),0 0 0 1px rgba(255,255,255,.06)}

/* yearly: struck-through full price and the saving, like the billing screen */
.price.py s{font-size:17px;color:#7d89a8;text-decoration-thickness:1.5px;margin-right:6px;align-self:center}
.psave{display:none;margin:-6px 0 6px;font-size:13px;font-weight:600;color:#4ade80}
.psave span{font-weight:400;color:#94a0bd}
#bill-y:checked~.pricing .psave{display:block}


/* ===== how it works: a deck of cards (white screens stand apart from the page) ===== */
.how-scroll.js .stage{align-items:stretch;margin-bottom:46px}
.how-scroll.js .panel{align-self:stretch;display:flex;flex-direction:column;transform-origin:50% 100%;
 opacity:0;will-change:transform,opacity;
 transition:transform 1s cubic-bezier(.19,1,.22,1),opacity .7s cubic-bezier(.4,0,.2,1)}
.how-scroll.js .panel .su-f{margin-top:auto;padding-top:14px}
.how-scroll.js .panel .ad-site{flex:1;display:flex;flex-direction:column}.how-scroll.js .panel .ad-body{flex:1}
.how-scroll.js .panel::after{transition:opacity .8s ease}
.how-scroll.js .panel[data-d="0"]{opacity:1;transform:translate3d(0,0,0) scale(1);z-index:3;--dim:0;transition-delay:0s}
.how-scroll.js .panel[data-d="1"]{opacity:1;transform:translate3d(0,24px,0) scale(.95);z-index:2;--dim:.38}
.how-scroll.js .panel[data-d="2"]{opacity:1;transform:translate3d(0,46px,0) scale(.90);z-index:1;--dim:.62}
.how-scroll.js .panel[data-d="-1"]{opacity:0;transform:translate3d(0,-64px,0) scale(.97);z-index:0;--dim:.3;
 transition:transform 1s cubic-bezier(.19,1,.22,1),opacity .5s cubic-bezier(.4,0,.2,1)}
.how-scroll.js .panel[data-d="-2"]{opacity:0;transform:translate3d(0,-80px,0) scale(.95);z-index:0}
.how-scroll.js .panel[data-d="1"] *,.how-scroll.js .panel[data-d="2"] *{pointer-events:none}
@media (prefers-reduced-motion:reduce){.how-scroll.js .panel{transition:opacity .3s ease!important}
 .how-scroll.js .panel[data-d="-1"],.how-scroll.js .panel[data-d="-2"]{transform:none}}


/* ===== how it works below laptop size (or on short screens): the same story as tabs =====
   The desktop version is a pinned scroll story. Where that can't run, the three steps become tabs over one
   screen at a time; it plays the same way (cards stacked behind, contents arriving, bars filling), moves on by
   itself every few seconds while it's on screen, and a tap picks a step. landing.js scrollStory() adds .tabs. */
.how-scroll.tabs .how2{display:flex;flex-direction:column;align-items:stretch;gap:0}
.how-scroll.tabs .how2>div:first-child{display:contents}
.how-scroll.tabs .how2>div:first-child>.kicker{order:1;text-align:center}
.how-scroll.tabs .how2>div:first-child>h2{order:2;text-align:center;margin-left:auto;margin-right:auto}
.how-scroll.tabs .how2>div:first-child>.sub{order:3;text-align:center;margin-left:auto;margin-right:auto;max-width:560px}
.how-scroll.tabs .steps2{order:4;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:30px auto 28px;width:100%;max-width:760px}
.how-scroll.tabs .stage{order:5;width:100%;max-width:760px;margin:0 auto 46px;display:grid}
.how-scroll.tabs .how2>div:first-child>.btn{order:6;align-self:center;margin-top:6px}
.how-scroll.tabs .steps2 .fill{display:none}
.how-scroll.tabs .steps2 li{position:relative;overflow:hidden;display:flex;align-items:center;gap:11px;padding:13px 14px;cursor:pointer;
 border:1px solid rgba(255,255,255,.1);border-radius:14px;background:rgba(255,255,255,.03);opacity:.62;transition:opacity .3s,background .3s,border-color .3s}
.how-scroll.tabs .steps2 li:hover{opacity:.85}
.how-scroll.tabs .steps2 li.on{opacity:1;background:rgba(37,99,235,.13);border-color:rgba(96,165,250,.5)}
.how-scroll.tabs .steps2 li:focus-visible{outline:2px solid #60a5fa;outline-offset:2px}
.how-scroll.tabs .steps2 li h3{margin:0;font-size:14.5px;line-height:1.3}
.how-scroll.tabs .steps2 li p,.how-scroll.tabs .steps2 li small{display:none}
.how-scroll.tabs .steps2 .n{width:28px;height:28px;font-size:12.5px}
.how-scroll.tabs .steps2 li::after{content:"";position:absolute;left:0;bottom:0;height:2px;width:0;background:linear-gradient(90deg,#3b82f6,#60a5fa)}
.how-scroll.tabs .steps2 li.run::after{animation:tab-fill var(--tab-ms,7s) linear forwards}
.how-scroll.tabs .steps2 li.done .n{background:rgba(37,99,235,.25);border-color:#2563eb;color:#93c5fd}
@keyframes tab-fill{to{width:100%}}
.how-scroll.tabs .panel{grid-area:1/1;align-self:stretch;display:flex;flex-direction:column;transform-origin:50% 100%;opacity:0;pointer-events:none;
 transition:transform .9s cubic-bezier(.19,1,.22,1),opacity .6s cubic-bezier(.4,0,.2,1)}
.how-scroll.tabs .panel[data-d="0"]{pointer-events:auto}
.how-scroll.tabs .panel .su-f{margin-top:auto;padding-top:14px}
.how-scroll.tabs .panel .ad-site{flex:1;display:flex;flex-direction:column}.how-scroll.tabs .panel .ad-body{flex:1}
@media (max-width:620px){
 .how-scroll.tabs .steps2{gap:7px;margin:24px auto 24px}
 .how-scroll.tabs .steps2 li{flex-direction:column;align-items:flex-start;gap:8px;padding:11px 11px 12px}
 .how-scroll.tabs .steps2 li h3{font-size:12.5px}
 .how-scroll.tabs .steps2 .n{width:24px;height:24px;font-size:11.5px}
 .how-scroll.tabs .stage{margin-bottom:38px;transition:height .45s cubic-bezier(.16,1,.3,1)}
 /* phones: each card at its own height (landing.js sizes the stage to it), no cards peeking behind */
 .how-scroll.tabs .panel{align-self:start}
 .how-scroll.tabs .panel .ad-site,.how-scroll.tabs .panel .ad-body{flex:none}
 .how-scroll.tabs .panel[data-d="1"],.how-scroll.tabs .panel[data-d="2"]{opacity:0}}
@media (prefers-reduced-motion:reduce){.how-scroll.tabs .panel{transition:opacity .3s ease!important;transform:none!important}
 .how-scroll.tabs .panel *{animation:none!important}}
.how-scroll.tabs .panel.on .su-url,.how-scroll.tabs .panel.on .su-prog,.how-scroll.tabs .panel.on .su-found>div,
.how-scroll.tabs .panel.on .ck-prog,.how-scroll.tabs .panel.on .ck,.how-scroll.tabs .panel.on .ck-q,
.how-scroll.tabs .panel.on .ad-tabs,.how-scroll.tabs .panel.on .ad-code,.how-scroll.tabs .panel.on .ad-send,.how-scroll.tabs .panel.on .ad-site,
.how-scroll.tabs .panel.on .su-f{animation:rise .7s cubic-bezier(.16,1,.3,1) both}
.how-scroll.tabs .panel.on .su-url,.how-scroll.tabs .panel.on .ck-prog,.how-scroll.tabs .panel.on .ad-tabs{animation-delay:.35s}
.how-scroll.tabs .panel.on .su-prog,.how-scroll.tabs .panel.on .ad-code{animation-delay:.45s}
.how-scroll.tabs .panel.on .ad-send{animation-delay:.52s}
.how-scroll.tabs .panel.on .su-found>div:nth-child(1),.how-scroll.tabs .panel.on .ck:nth-child(1),.how-scroll.tabs .panel.on .ad-site{animation-delay:.55s}
.how-scroll.tabs .panel.on .su-found>div:nth-child(2),.how-scroll.tabs .panel.on .ck:nth-child(2){animation-delay:.63s}
.how-scroll.tabs .panel.on .su-found>div:nth-child(3),.how-scroll.tabs .panel.on .ck:nth-child(3){animation-delay:.71s}
.how-scroll.tabs .panel.on .su-found>div:nth-child(4),.how-scroll.tabs .panel.on .ck:nth-child(4){animation-delay:.79s}
.how-scroll.tabs .panel.on .su-found>div:nth-child(5),.how-scroll.tabs .panel.on .ck-q{animation-delay:.87s}
.how-scroll.tabs .panel.on .su-f{animation-delay:.95s}
/* bars and states follow the scroll inside each step (--lp: 0..1, set by landing.js; 1 without it) */
.how-scroll.tabs .su-prog i{width:calc(min(1, var(--lp, 1) * 1.6) * 100%);transition:width .25s ease-out}
.how-scroll.tabs .ck-prog i::after{width:calc(min(.8, var(--lp, 1) * 1.1) * 100%);transition:width .25s ease-out}
.how-scroll.tabs .panel:not(.ready) .su-prog .dn{display:none}
.how-scroll.tabs .panel:not(.ready) .su-prog .rd{display:inline;color:#2563eb;font-weight:600}
.how-scroll.tabs .panel[data-step="2"]:not(.ready) .su-f .live{display:none}
.how-scroll.tabs .panel[data-step="2"]:not(.ready) .su-f .wait{display:inline;color:#6c7590}
.how-scroll.tabs .panel[data-step="2"]:not(.ready) .ad-bubble,.how-scroll.tabs .panel[data-step="2"]:not(.ready) .ad-launch{opacity:0;transform:translateY(8px)}
.how-scroll.tabs .ad-bubble,.how-scroll.tabs .ad-launch{transition:opacity .5s ease,transform .6s cubic-bezier(.16,1,.3,1)}
.how-scroll.tabs .panel::after{content:"";position:absolute;inset:0;border-radius:inherit;background:#050a1a;opacity:var(--dim,0);pointer-events:none}
.how-scroll.tabs .panel{box-shadow:0 -18px 50px -24px rgba(0,0,0,.65),0 40px 90px -40px rgba(0,0,0,.8),0 0 0 1px rgba(255,255,255,.06)}
.how-scroll.tabs .panel::after{transition:opacity .8s ease}
.how-scroll.tabs .panel[data-d="0"]{opacity:1;transform:translate3d(0,0,0) scale(1);z-index:3;--dim:0;transition-delay:0s}
.how-scroll.tabs .panel[data-d="1"]{opacity:1;transform:translate3d(0,24px,0) scale(.95);z-index:2;--dim:.38}
.how-scroll.tabs .panel[data-d="2"]{opacity:1;transform:translate3d(0,46px,0) scale(.90);z-index:1;--dim:.62}
.how-scroll.tabs .panel[data-d="-1"]{opacity:0;transform:translate3d(0,-64px,0) scale(.97);z-index:0;--dim:.3;
 transition:transform 1s cubic-bezier(.19,1,.22,1),opacity .5s cubic-bezier(.4,0,.2,1)}
.how-scroll.tabs .panel[data-d="-2"]{opacity:0;transform:translate3d(0,-80px,0) scale(.95);z-index:0}
.how-scroll.tabs .panel[data-d="1"] *,.how-scroll.tabs .panel[data-d="2"] *{pointer-events:none}

/* step marker inside the cards: a hairline strip on the top edge + a quiet count */
.setup{position:relative;overflow:hidden}
.setup .edge{position:absolute;left:0;right:0;top:0;height:3px;display:grid;grid-template-columns:repeat(3,1fr);gap:3px;z-index:1}
.setup .edge i{background:#e9edf5}
.setup .edge[data-n="1"] i:nth-child(-n+1),.setup .edge[data-n="2"] i:nth-child(-n+2),.setup .edge[data-n="3"] i:nth-child(-n+3){background:linear-gradient(90deg,#2563eb,#6366f1)}
.su-h .stn{font-size:12.5px;color:#9aa3b8;font-variant-numeric:tabular-nums;letter-spacing:.06em;background:none;padding:0;border-radius:0}
.su-h .stn b{color:#0d1530;font-weight:650}
/* FAQ: separate rows, one open at a time, smooth open/close */
.faq details{border:1px solid rgba(255,255,255,.08);border-radius:14px;margin:0 0 10px;background:rgba(255,255,255,.015);transition:background .3s,border-color .3s}
.faq details:hover{border-color:rgba(255,255,255,.14)}
.faq details[open]{background:rgba(255,255,255,.04);border-color:rgba(127,176,255,.28)}
.faq summary{padding:18px 22px;font-size:16.5px}
.faq summary::after{content:none}
.faq summary i{position:relative;flex:none;width:28px;height:28px;border-radius:50%;border:1px solid rgba(255,255,255,.16);transition:transform .35s cubic-bezier(.2,.8,.2,1),background .3s,border-color .3s}
.faq summary i::before,.faq summary i::after{content:"";position:absolute;left:50%;top:50%;width:11px;height:1.5px;margin:-.75px 0 0 -5.5px;background:#cfe0ff;border-radius:1px}
.faq summary i::after{transform:rotate(90deg)}
.faq details[open] summary i{transform:rotate(45deg);background:#2563eb;border-color:#2563eb}
.faq .ans{overflow:hidden}
.faq .ans p{margin:0;padding:0 22px 22px;max-width:760px;color:#a9b4cf}

/* works with your tools: hub diagram */
.hubwrap{display:grid;grid-template-columns:minmax(0,.8fr) minmax(0,1.2fr);gap:64px;align-items:center}
.hub{position:relative;display:grid;grid-template-columns:1fr minmax(150px,.7fr) 1fr;grid-template-rows:auto auto auto;gap:22px 28px;align-items:center}
.hub-lines{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;overflow:visible}
.hub-lines path{fill:none;stroke:rgba(127,176,255,.45);stroke-width:1.4;vector-effect:non-scaling-stroke;stroke-dasharray:4 6;animation:flow 1.6s linear infinite}
@keyframes flow{to{stroke-dashoffset:-20}}
.node{position:relative;z-index:1;padding:16px 18px;border-radius:16px;background:linear-gradient(180deg,rgba(22,33,68,.95),rgba(12,19,42,.95));border:1px solid rgba(255,255,255,.1);
 box-shadow:inset 0 1px 0 rgba(255,255,255,.06),0 24px 50px -30px rgba(0,0,0,.8)}
.n1{grid-column:1;grid-row:1}.n2{grid-column:3;grid-row:1}.n3{grid-column:1;grid-row:3}.n4{grid-column:3;grid-row:3}
.nh{display:flex;align-items:center;gap:8px;font-size:13px;font-weight:600;color:#fff;margin-bottom:12px}.nh svg{color:#7fb0ff}
.node .chips{display:flex;flex-wrap:wrap;gap:6px;margin:0}.node .chips i{font-style:normal;font-size:12px;padding:4px 9px;border-radius:999px;background:rgba(255,255,255,.06);color:#cfd8ee}
.evt{padding:10px 12px;border-radius:10px;background:rgba(37,99,235,.18);border-left:3px solid #3b82f6}
.evt b{display:block;color:#fff;font-size:13.5px}.evt span{font-size:12.5px;color:#c6d4f5}
.node small{display:block;margin-top:9px;font-size:12px;color:#8792b0}
.mail{padding:10px 12px;border-radius:10px;background:#fff;color:#0d1530}.mail b{display:block;font-size:13.5px}.mail span{font-size:12.5px;color:#6c7590}
.call{display:flex;gap:10px;align-items:flex-start;padding:10px 12px;border-radius:10px;background:rgba(239,68,68,.1);border:1px solid rgba(239,68,68,.28)}
.call i{width:8px;height:8px;margin-top:6px;border-radius:50%;background:#f87171;box-shadow:0 0 0 4px rgba(248,113,113,.2);flex:none}
.call b{display:block;color:#fff;font-size:13.5px}.call span{font-size:12.5px;color:#f3b4b4}
.core{grid-column:2;grid-row:2;position:relative;z-index:1;justify-self:center;display:flex;flex-direction:column;align-items:center;gap:6px;padding:22px 26px;border-radius:22px;
 background:radial-gradient(120px 80px at 50% 0,rgba(59,130,246,.35),rgba(59,130,246,0) 70%),#0d1736;border:1px solid rgba(127,176,255,.35);box-shadow:0 0 60px -10px rgba(59,130,246,.55)}
.core .logo{width:44px;height:44px;font-size:21px;border-radius:12px}.core b{color:#fff;font-size:16px}.core small{font-size:12px;color:#86efac}
/* security: commitments + a preview of the real Security screen */
.secwrap{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:64px;align-items:center}
.promises{list-style:none;margin:28px 0 0;padding:0;display:flex;flex-direction:column;gap:14px}
.promises li{display:flex;gap:12px;align-items:flex-start;color:#a9b4cf;font-size:15px;line-height:1.55}
.promises li>svg{flex:none;margin-top:3px;color:#4ade80}.promises b{color:#fff;font-weight:600}
.secui{background:#fff;color:#0d1530;border-radius:18px;padding:24px;font-size:13.5px;box-shadow:0 40px 90px -40px rgba(0,0,0,.85),0 0 0 1px rgba(255,255,255,.06)}
.sx-h{display:flex;justify-content:space-between;align-items:center;margin-bottom:16px}.sx-h b{display:flex;align-items:center;gap:8px;font-size:16px}
.sx-h .ok{font-size:12px;font-weight:600;color:#15803d;background:#e6f6ec;padding:3px 10px;border-radius:999px}
.sx-blk{padding:14px 0;border-top:1px solid #eef1f7}.sx-blk h4{margin:0 0 9px;font-size:12px;font-weight:600;color:#6c7590;letter-spacing:.04em;text-transform:uppercase}
.sx-chips{display:flex;flex-wrap:wrap;gap:6px;margin:0}.sx-chips i{font-style:normal;padding:5px 10px;border-radius:999px;background:#ecfdf5;color:#047857;font-size:12.5px}
.sx-row{display:flex;align-items:center;gap:12px}.sx-row>div{flex:1}.sx-row b{display:block;font-size:13.5px}.sx-row span{font-size:12.5px;color:#6c7590}
.sx-row em{font-style:normal;font-size:12px;font-weight:600;padding:5px 10px;border-radius:8px}
.sx-row em.bad{background:#fdecec;color:#b91c1c}.sx-row em.btnish{background:#0d1530;color:#fff}
.sx-row u{text-decoration:none;font-size:12.5px;color:#2563eb;font-weight:600;white-space:nowrap}
.sx-meter{display:grid;grid-template-columns:100px 1fr auto;align-items:center;gap:12px;margin:7px 0}.sx-meter span{color:#3d4763}
.sx-meter i{height:6px;border-radius:3px;background:#eef1f7;position:relative;overflow:hidden}
.sx-meter i::after{content:"";position:absolute;inset:0;width:var(--w);background:linear-gradient(90deg,#2563eb,#6366f1);border-radius:3px}
.sx-meter b{font-size:12.5px;font-variant-numeric:tabular-nums;color:#3d4763}
@media (max-width:1100px){.hubwrap,.secwrap{grid-template-columns:1fr;gap:40px}}
@media (max-width:720px){.hub{grid-template-columns:1fr;gap:14px}.hub-lines{display:none}.n1,.n2,.n3,.n4,.core{grid-column:auto;grid-row:auto}.core{justify-self:stretch}
 .sx-row{flex-wrap:wrap}.sx-meter{grid-template-columns:90px 1fr auto}}
@media (prefers-reduced-motion:reduce){.hub-lines path{animation:none}}

/* real calls: pick a situation, watch the conversation */
.calls{display:grid;grid-template-columns:minmax(0,.85fr) minmax(0,1.15fr);gap:40px;align-items:start}
.ctabs{display:flex;flex-direction:column;gap:8px}
.ct{position:relative;display:flex;gap:14px;align-items:flex-start;text-align:left;width:100%;padding:16px 18px;border-radius:14px;cursor:pointer;
 font:inherit;color:inherit;background:transparent;border:1px solid transparent;overflow:hidden;transition:background .25s,border-color .25s}
.ct:hover{background:rgba(255,255,255,.03)}
.ct[aria-selected=true]{background:rgba(255,255,255,.045);border-color:rgba(255,255,255,.12)}
.ct .dot{flex:none;width:8px;height:8px;border-radius:50%;margin-top:8px;background:#60a5fa}
.dot.red,.tag.red{--c:#f87171}.dot.blue,.tag.blue{--c:#60a5fa}.dot.green,.tag.green{--c:#4ade80}.dot.amber,.tag.amber{--c:#fbbf24}
.ct .dot{background:var(--c);box-shadow:0 0 0 4px color-mix(in srgb,var(--c) 18%,transparent)}
.ctx b{display:block;font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:#8fa0c4;font-weight:600;margin-bottom:4px}
.ctx span{display:block;font-size:16.5px;color:#cbd5ee;line-height:1.4}
.ct[aria-selected=true] .ctx span{color:#fff}
.ct .bar{position:absolute;left:18px;right:18px;bottom:0;height:2px;background:rgba(255,255,255,.06);border-radius:2px;opacity:0}
.ct[aria-selected=true] .bar{opacity:1}
.ct .bar::after{content:"";position:absolute;inset:0;width:0;background:linear-gradient(90deg,#3b82f6,#818cf8);border-radius:2px}
.calls.playing .ct[aria-selected=true] .bar::after{animation:fillbar var(--dur,6500ms) linear forwards}
.calls.paused .ct[aria-selected=true] .bar::after{animation-play-state:paused}
@keyframes fillbar{to{width:100%}}
.cview{position:relative;min-height:470px;background:#fff;color:#0d1530;border-radius:20px;overflow:hidden;
 box-shadow:0 40px 90px -40px rgba(0,0,0,.85),0 0 0 1px rgba(255,255,255,.06),0 0 80px -30px rgba(59,130,246,.35)}
.cp{display:flex;flex-direction:column;height:100%}.cp[hidden]{display:none}
.cv-h{display:flex;align-items:center;gap:11px;padding:16px 20px;border-bottom:1px solid #eef1f7}
.cv-h b{display:block;font-size:14.5px}.cv-h small{font-size:12px;color:#6c7590}
.cv-h .tag{margin-left:auto;font-size:11px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;padding:4px 10px;border-radius:999px;
 color:color-mix(in srgb,var(--c) 70%,#0d1530);background:color-mix(in srgb,var(--c) 14%,#fff)}
.av{width:30px;height:30px;border-radius:50%;flex:none;display:grid;place-items:center;background:linear-gradient(135deg,#4f8dff,#2563eb);color:#fff;font-weight:800;font-style:italic;font-size:13px}
.av.p{background:#0d1530;font-style:normal}
.cv-b{padding:20px;display:flex;flex-direction:column;gap:12px;font-size:14.5px;line-height:1.5}
.cm{display:flex;gap:9px;align-items:flex-end}
.cm .bub{max-width:80%;padding:10px 14px;border-radius:16px 16px 16px 4px;background:#f2f5fb}
.cm.c{justify-content:flex-end}.cm.c .bub{border-radius:16px 16px 4px 16px;background:#2563eb;color:#fff}
.cm.p .bub{background:#eef2ff;border:1px solid #dfe6ff}
.cm.sys{align-self:center;font-size:12px;color:#6c7590;padding:4px 12px;border-radius:999px;background:#f3f5f9}
.cm .sl{display:flex;gap:6px;margin-top:9px;flex-wrap:wrap}.cm .sl i{font-style:normal;font-size:12.5px;padding:5px 10px;border-radius:8px;border:1px solid #d9e0ee;background:#fff}
.cm .sl i.on{background:#0d1530;color:#fff;border-color:#0d1530}
.cm.out{align-self:flex-start;align-items:center;gap:8px;margin-top:6px;padding:9px 14px;border-radius:12px;font-size:13px;--c:#4ade80;
 background:color-mix(in srgb,var(--c) 12%,#fff);border:1px solid color-mix(in srgb,var(--c) 35%,#fff)}
.cm.out.red{--c:#ef4444}.cm.out.blue{--c:#3b82f6}.cm.out.green{--c:#22c55e}.cm.out.amber{--c:#f59e0b}.cm.out.violet{--c:#8b5cf6}
.cm.out .od{width:8px;height:8px;border-radius:50%;background:var(--c)}
.cm.out b{color:color-mix(in srgb,var(--c) 60%,#0d1530)}.cm.out span{color:#6c7590}
/* messages arrive one by one when a situation plays */
@keyframes msgin{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
.calls.js .cp.on .cm{animation:msgin .5s cubic-bezier(.2,.8,.2,1) both}
.calls.js .cp.on .cm:nth-child(1){animation-delay:.1s}.calls.js .cp.on .cm:nth-child(2){animation-delay:.9s}
.calls.js .cp.on .cm:nth-child(3){animation-delay:1.9s}.calls.js .cp.on .cm:nth-child(4){animation-delay:2.7s}
.calls.js .cp.on .cm:nth-child(5){animation-delay:3.6s}
@media (prefers-reduced-motion:reduce){.calls.js .cp.on .cm{animation:none}.calls.playing .ct .bar::after{animation:none}}
@media (max-width:1000px){.calls{grid-template-columns:1fr}.ctabs{flex-direction:row;overflow-x:auto;scrollbar-width:none}
 .ct{flex:0 0 240px}.ctx span{font-size:14.5px}.cview{min-height:440px}}

/* ===== real calls v2: chat + live behind-the-scenes log ===== */
.calls{grid-template-columns:minmax(0,.62fr) minmax(0,1.38fr);gap:36px;align-items:stretch}
.ctx b{display:flex;align-items:center;gap:8px}
.ctx b em{font-style:normal;font-size:10.5px;letter-spacing:.08em;padding:2px 7px;border-radius:999px;border:1px solid rgba(255,255,255,.14);color:#9fb0d6}
.ct[aria-selected=true]{background:linear-gradient(90deg,rgba(59,130,246,.12),rgba(255,255,255,.03));border-color:rgba(127,176,255,.28);box-shadow:inset 3px 0 0 #3b82f6}
.cview{min-height:520px;padding:10px;background:linear-gradient(180deg,rgba(22,33,68,.9),rgba(11,18,40,.95));border-radius:24px;
 border:1px solid rgba(255,255,255,.1);box-shadow:0 50px 100px -40px rgba(0,0,0,.9),0 0 100px -30px rgba(59,130,246,.4);color:inherit}
.cp{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,.85fr);gap:10px;height:100%;min-height:500px}
.chatpane{display:flex;flex-direction:column;background:#fff;color:#0d1530;border-radius:16px;overflow:hidden}
.cv-h .live{color:#16a34a;display:flex;align-items:center;gap:5px}
.wv{display:inline-flex;align-items:center;gap:2px;height:10px}.wv i{width:2px;border-radius:1px;background:#16a34a;height:4px;animation:wv 1s ease-in-out infinite}
.wv i:nth-child(2){animation-delay:.15s}.wv i:nth-child(3){animation-delay:.3s}.wv i:nth-child(4){animation-delay:.45s}.wv i:nth-child(5){animation-delay:.6s}
@keyframes wv{50%{height:10px}}
.cv-b{gap:0;flex:1}
.cv-b .cm{margin-top:12px}.cv-b .cm:first-child{margin-top:0}
.cm.typing .bub{display:flex;gap:4px;align-items:center;padding:12px 14px}
.cm.typing .bub i{width:6px;height:6px;border-radius:50%;background:#9aa6c2;animation:tdot 1s ease-in-out infinite}
.cm.typing .bub i:nth-child(2){animation-delay:.15s}.cm.typing .bub i:nth-child(3){animation-delay:.3s}
@keyframes tdot{0%,60%,100%{transform:translateY(0);opacity:.5}30%{transform:translateY(-3px);opacity:1}}
.cm.typing{display:none}
.bts{display:flex;flex-direction:column;padding:18px 18px 16px;border-radius:16px;background:rgba(3,7,20,.55);border:1px solid rgba(255,255,255,.06)}
.bts-h{display:flex;align-items:center;gap:8px;font-size:12px;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:#9fb0d6;margin-bottom:16px}
.bts-h small{margin-left:auto;letter-spacing:0;text-transform:none;font-weight:500;color:#6f7c9c}
.pulse{width:8px;height:8px;border-radius:50%;background:#4ade80;box-shadow:0 0 0 0 rgba(74,222,128,.6);animation:pulse 1.6s infinite}
@keyframes pulse{70%{box-shadow:0 0 0 8px rgba(74,222,128,0)}100%{box-shadow:0 0 0 0 rgba(74,222,128,0)}}
.bts ol{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:4px;position:relative}
.bts ol::before{content:"";position:absolute;left:15px;top:16px;bottom:16px;width:1px;background:rgba(255,255,255,.08)}
.bts li{position:relative;display:flex;gap:12px;align-items:flex-start;padding:9px 0}
.bts .si{position:relative;z-index:1;flex:none;width:31px;height:31px;border-radius:10px;display:grid;place-items:center;background:#111b3a;border:1px solid rgba(255,255,255,.12);color:#9ec5ff}
.bts b{display:block;font-size:13.5px;color:#fff;font-weight:600;line-height:1.35}.bts small{display:block;font-size:12.5px;color:#8f9bba;margin-top:2px}
.bts li em{margin-left:auto;font-style:normal;font-size:12px;color:#4ade80;font-weight:700;padding-top:2px}
/* timing (JS adds .js to .calls): everything arrives at its --d */
.calls.js .cp.on .cm{opacity:0;animation:msgin .5s cubic-bezier(.2,.8,.2,1) var(--d) both}
.calls.js .cp.on .cm.typing{display:flex;max-height:0;margin-top:0;animation:typing .8s ease var(--d) both}
@keyframes typing{0%{opacity:0;max-height:0;margin-top:0}12%{opacity:1;max-height:52px;margin-top:12px}82%{opacity:1;max-height:52px;margin-top:12px}100%{opacity:0;max-height:0;margin-top:0}}
.calls.js .cp.on .bts li{opacity:0;animation:stepin .55s cubic-bezier(.2,.8,.2,1) var(--d) both}
.calls.js .cp.on .bts li .si{animation:siglow 1.2s ease var(--d) both}
@keyframes stepin{from{opacity:0;transform:translateX(-8px)}to{opacity:1;transform:none}}
@keyframes siglow{0%{box-shadow:0 0 0 0 rgba(59,130,246,.0)}30%{box-shadow:0 0 0 6px rgba(59,130,246,.25);border-color:#3b82f6}100%{box-shadow:0 0 0 0 rgba(59,130,246,0)}}
.calls.js .cp.on .cm:nth-child(n){animation-delay:var(--d)}
@media (prefers-reduced-motion:reduce){.calls.js .cp.on .cm,.calls.js .cp.on .bts li{opacity:1;animation:none}.calls.js .cp.on .cm.typing{display:none}.wv i,.pulse{animation:none}}
@media (max-width:1200px){.calls{grid-template-columns:1fr}.ctabs{flex-direction:row;overflow-x:auto;scrollbar-width:none}.ct{flex:0 0 250px}}
@media (max-width:760px){.cp{grid-template-columns:1fr}.cview{min-height:0}}

.bts-out{margin-top:auto;padding:14px 16px;border-radius:12px;--c:#4ade80;background:color-mix(in srgb,var(--c) 12%,transparent);border:1px solid color-mix(in srgb,var(--c) 40%,transparent)}
.bts-out.red{--c:#f87171}.bts-out.blue{--c:#60a5fa}.bts-out.green{--c:#4ade80}.bts-out.amber{--c:#fbbf24}.bts-out.violet{--c:#a78bfa}
.bts-out small{display:block;font-size:11px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:var(--c);margin-bottom:4px}
.bts-out b{display:block;color:#fff;font-size:15px}.bts-out span{display:block;font-size:13px;color:#b9c3dc;margin-top:2px}
.calls.js .cp.on .bts-out{opacity:0;animation:stepin .6s cubic-bezier(.2,.8,.2,1) var(--d) both}
@media (prefers-reduced-motion:reduce){.calls.js .cp.on .bts-out{opacity:1;animation:none}}

/* ===== real calls v3: centred, editorial, restrained ===== */
#cases .shead{margin:0 auto 36px;text-align:center}#cases .shead .sub{margin-left:auto;margin-right:auto}
.calls{display:block;max-width:1180px;margin:0 auto}
.ctabs{flex-direction:row;justify-content:center;gap:2px;width:max-content;max-width:100%;margin:0 auto 30px;padding:5px;overflow-x:auto;scrollbar-width:none;
 border-radius:999px;border:1px solid rgba(255,255,255,.08);background:rgba(255,255,255,.02)}
.ct{flex:none;width:auto;padding:10px 20px;border-radius:999px;border:0;background:transparent;box-shadow:none!important;align-items:center}
.ct:hover{background:rgba(255,255,255,.03)}
.ct[aria-selected=true]{background:rgba(255,255,255,.08);border:0}
.ct .lbl{font-size:14.5px;font-weight:500;color:#8f9bba;transition:color .25s;white-space:nowrap}
.ct[aria-selected=true] .lbl,.ct:hover .lbl{color:#fff}
.ct .bar{left:20px;right:20px;bottom:5px;height:1.5px;background:rgba(255,255,255,.08)}
.ct .bar::after{background:linear-gradient(90deg,rgba(255,255,255,.9),#93c5fd)}
.ct .dot,.ct .ctx{display:none}
.cview{min-height:0;padding:0;background:none;border:0;box-shadow:none;border-radius:0;overflow:visible}
.cp{display:block;min-height:0}
.cap{max-width:760px;margin:0 auto 26px;text-align:center;font-size:clamp(18px,1.7vw,22px);line-height:1.45;color:#8f9bba;letter-spacing:-.01em}
.cap b{color:#fff;font-weight:600}
.stg{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,.85fr);gap:10px;min-height:500px;padding:10px;border-radius:24px;
 background:linear-gradient(180deg,rgba(22,33,68,.85),rgba(11,18,40,.92));border:1px solid rgba(255,255,255,.09);
 box-shadow:inset 0 1px 0 rgba(255,255,255,.06),0 50px 100px -40px rgba(0,0,0,.9),0 0 120px -40px rgba(59,130,246,.35)}
.bts-out{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1)}
.bts-out small{display:flex;align-items:center;gap:8px;color:#9fb0d6}
.bts-out small i{width:7px;height:7px;border-radius:50%;background:var(--c)}
.bts .si{color:#cfe0ff}
.calls.js .cp.on .cap{animation:msgin .6s cubic-bezier(.2,.8,.2,1) both}
@media (max-width:1200px){.calls{grid-template-columns:none}.ctabs{flex-direction:row}.ct{flex:none}}
@media (max-width:760px){.stg{grid-template-columns:1fr;min-height:0}.ctabs{justify-content:flex-start;width:100%}.cap{text-align:left}}

/* real calls: pause the scroll here for a moment (landing.js adds .pin on large screens) */
#cases.pin::after{content:"";display:block;height:75vh}   /* scroll room to pin within (padding would not count) */
#cases.pin>.wrap{position:sticky;top:var(--pin-top,70px)}

/* real calls, scroll-driven: the spacer gives one stretch of scrolling per scenario */
#cases.pin::after{height:calc(var(--segs,6) * 39.6vh)}
.calls.scrolly .cp.on .cm,.calls.scrolly .cp.on .bts li,.calls.scrolly .cp.on .bts-out{animation:none!important;opacity:0;transform:translateY(10px);
 transition:opacity .45s cubic-bezier(.2,.8,.2,1),transform .55s cubic-bezier(.2,.8,.2,1)}
.calls.scrolly .cp.on .cm.shown,.calls.scrolly .cp.on .bts li.shown,.calls.scrolly .cp.on .bts-out.shown{opacity:1;transform:none}
.calls.scrolly .cp.on .cm.typing{display:flex;max-height:0;margin-top:0;transition:max-height .3s ease,margin .3s ease,opacity .25s ease}
.calls.scrolly .cp.on .cm.typing.shown{max-height:52px;margin-top:12px}
.calls.scrolly .cp.on .bts li .si{animation:none}
.calls.scrolly .cp.on .bts li.shown .si{border-color:#3b82f6;box-shadow:0 0 0 4px rgba(59,130,246,.18);transition:box-shadow .6s,border-color .6s}
.calls.scrolly .ct .bar{opacity:1}
.calls.scrolly .ct .bar::after{animation:none!important;width:var(--p,0%);transition:width .2s linear}
.calls.scrolly .ct{cursor:pointer}

.bts ol::before{transition:opacity .4s}.calls.scrolly .bts ol:not(:has(li.shown))::before{opacity:0}

/* at a glance: editorial figures */
.band{padding:clamp(56px,6vw,88px) 0}
.figs{display:grid;grid-template-columns:repeat(3,1fr);gap:clamp(24px,4vw,64px)}
.fig{position:relative;padding-top:28px}
.fig::before{content:"";position:absolute;left:0;right:0;top:0;height:1px;background:linear-gradient(90deg,rgba(147,197,253,.7),rgba(255,255,255,.08) 45%,rgba(255,255,255,.04))}
.fig b{display:block;font-size:clamp(46px,5vw,72px);line-height:1;font-weight:500;letter-spacing:-.045em;
 background:linear-gradient(180deg,#fff 30%,#a9c7ff);-webkit-background-clip:text;background-clip:text;color:transparent}
.fig span{display:block;margin:18px 0 8px;font-size:12px;font-weight:600;letter-spacing:.16em;text-transform:uppercase;color:#7fb0ff}
.fig p{margin:0;max-width:300px;color:#94a0bd;font-size:15px;line-height:1.6}
@keyframes figin{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:none}}
.figs.in .fig{animation:figin .8s cubic-bezier(.2,.8,.2,1) both}
.figs.in .fig:nth-child(2){animation-delay:.12s}.figs.in .fig:nth-child(3){animation-delay:.24s}
.figs.js:not(.in) .fig{opacity:0}
@media (max-width:760px){.figs{grid-template-columns:1fr;gap:36px}}
@media (prefers-reduced-motion:reduce){.figs .fig{animation:none!important;opacity:1!important}}

/* at a glance v2: one framed panel, padded columns */
.figs{gap:0;padding:clamp(8px,1vw,12px);border-radius:26px;background:linear-gradient(180deg,rgba(255,255,255,.035),rgba(255,255,255,.01));
 border:1px solid rgba(255,255,255,.08);box-shadow:inset 0 1px 0 rgba(255,255,255,.05),0 40px 90px -50px rgba(0,0,0,.8)}
main .wrap.figs{margin-left:clamp(16px,4vw,64px);margin-right:clamp(16px,4vw,64px);padding:clamp(8px,1vw,12px)}
.fig{padding:clamp(28px,3.2vw,48px) clamp(24px,3.2vw,48px);border-radius:18px}
.fig::before{display:none}
.fig+.fig{border-left:1px solid rgba(255,255,255,.07)}
.fig span{margin:0 0 18px;font-size:11.5px;letter-spacing:.18em;color:#8fa0c4}
.fig b{font-size:clamp(48px,5vw,76px);font-weight:500}
.fig p{margin:16px 0 22px;max-width:320px}
.fig em{display:inline-flex;align-items:center;gap:8px;font-style:normal;font-size:12.5px;font-weight:500;color:#cfd8ee;padding:6px 12px;border-radius:999px;
 background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.09)}
.fig em.live i{width:7px;height:7px;border-radius:50%;background:#4ade80;box-shadow:0 0 0 0 rgba(74,222,128,.6);animation:pulse 1.8s infinite}
@media (max-width:760px){.fig+.fig{border-left:0;border-top:1px solid rgba(255,255,255,.07)}}

/* at a glance v3: one editorial statement whose words light up as you scroll */
#stats{padding:clamp(88px,10vw,150px) 0}
.stmt{max-width:1120px;margin:0 auto;text-align:center;font-size:clamp(30px,3.7vw,58px);line-height:1.18;letter-spacing:-.035em;font-weight:500;color:#fff}
.stmt .w{opacity:var(--o,1);transition:opacity .25s linear}
.stmt .hl{background:linear-gradient(180deg,#fff 25%,#9cc1ff);-webkit-background-clip:text;background-clip:text;color:transparent;font-weight:600}
.stmt-sub{max-width:620px;margin:28px auto 0;text-align:center;font-size:17px;line-height:1.6;color:#8f9bba}

/* staggered reveal (the comparison table) */
[data-reveal] [style*="--i"]{opacity:0;transform:translateY(14px);transition:opacity .7s cubic-bezier(.2,.7,.2,1),transform .7s cubic-bezier(.2,.7,.2,1);transition-delay:calc(var(--i)*140ms)}
[data-reveal].in [style*="--i"]{opacity:1;transform:none}
@media (prefers-reduced-motion:reduce){[data-reveal] [style*="--i"]{opacity:1;transform:none;transition:none}}

/* tools: original section flipped (diagram left, words right) */
.hubwrap.flip{grid-template-columns:minmax(0,1.3fr) minmax(0,.7fr);gap:72px}
.flip .hub{grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);gap:20px 44px;align-items:stretch}
.flip .node{display:flex;flex-direction:column;padding:20px 22px}
.flip .node small{margin-top:10px}
.flip .n2 .evt{margin-top:0}
.flip .core{align-self:center;padding:24px 30px}
.flip .mail span{white-space:nowrap}
@media (max-width:1100px){.hubwrap.flip{grid-template-columns:1fr}.hubwrap.flip .hubtext{order:-1}}

/* no guesswork: voicemail vs us, with our column lifted out as one card */
.accwrap{grid-template-columns:minmax(0,.8fr) minmax(0,1.2fr);gap:72px;align-items:center}
#accuracy h2{max-width:560px}
.vs{position:relative;padding:14px 0}
.vs::before{content:"";position:absolute;top:0;bottom:0;right:0;width:40%;border-radius:20px;
 background:linear-gradient(180deg,rgba(59,130,246,.2),rgba(37,99,235,.07) 60%,rgba(37,99,235,.12));border:1px solid rgba(127,176,255,.35);
 box-shadow:0 0 0 6px rgba(59,130,246,.05),0 40px 80px -40px rgba(37,99,235,.7)}
.vs table{position:relative;width:100%;border-collapse:collapse;table-layout:fixed;font-size:15px}
.vs th,.vs td{padding:18px 22px;text-align:left;border-bottom:1px solid var(--line);vertical-align:middle}
.vs tbody tr:last-child>*{border-bottom:0}
.vs thead th{padding-top:12px;padding-bottom:20px;font-size:13px;font-weight:600;color:#7d88a6}
.vs thead th.us{display:flex;align-items:center;gap:10px;font-size:16px;color:#fff;border-bottom-color:rgba(127,176,255,.2)}
.vs-logo{width:26px;height:26px;display:grid;place-items:center;border-radius:8px;font-size:13px;font-weight:800;font-style:italic;color:#fff;background:linear-gradient(135deg,#3b82f6,#4f46e5)}
.vs tbody th{font-weight:500;color:#c6d0e6;padding-left:0}
.vs thead th:first-child{padding-left:0}
.vs td.vm{color:#6f7a98}
.vs td.us{color:#fff;font-weight:500;border-bottom-color:rgba(127,176,255,.14)}
.vs .c{display:flex;align-items:center;gap:12px}
.vs .x,.vs .tk{flex:none;display:grid;place-items:center;width:22px;height:22px;border-radius:50%}
.vs .x svg,.vs .tk svg{width:12px;height:12px;display:block}
.vs .x{background:rgba(255,255,255,.05);color:#5d6784}.vs .x svg{transform:rotate(45deg)}
.vs .tk{background:#2563eb;color:#fff}
@media (max-width:1100px){.accwrap{grid-template-columns:1fr;gap:40px}}
@media (max-width:640px){.vs{overflow-x:auto}.vs table{min-width:560px}.vs::before{display:none}.vs td.us{background:rgba(59,130,246,.08)}}

/* tools: diagram only, centred */
.hubwrap.flip.solo{grid-template-columns:minmax(0,1fr);justify-items:center}
.solo .hub{width:100%;max-width:1040px}

/* the diagram continues the statement above it: no divider between them */
#tools::before{display:none}
#tools{padding-top:0}

/* diagram: two more cards beside the centre */
.n5{grid-column:1;grid-row:2}.n6{grid-column:3;grid-row:2}
.num{padding:10px 12px;border-radius:10px;background:rgba(255,255,255,.05);border:1px solid var(--line)}
.num b{display:block;font-size:16px;letter-spacing:.02em;color:#fff;font-variant-numeric:tabular-nums}.num span{font-size:12.5px;color:#a9b4cf}
.sms{padding:10px 13px;border-radius:14px 14px 14px 4px;background:rgba(255,255,255,.09);font-size:13px;line-height:1.45;color:#e3e9f7}
@media (max-width:720px){.n5,.n6,.n7{grid-column:auto;grid-row:auto}}
.dash p{display:grid;grid-template-columns:auto 1fr auto;gap:10px;align-items:center;margin:0;padding:8px 0;border-bottom:1px solid var(--line);font-size:12.5px}
.dash p:first-child{padding-top:0}.dash b{color:#fff;font-size:13px}.dash span{color:#8f9bba}
.dash em{font-style:normal;font-size:11.5px;font-weight:600;padding:3px 8px;border-radius:999px;background:rgba(59,130,246,.18);color:#bcd4ff}
.dash em.done{background:rgba(255,255,255,.06);color:#a9b4cf}

/* diagram v3: cards placed loosely around the centre, lines drawn to wherever they sit */
.solo .hub.scatter{display:block;position:relative;height:800px;max-width:1120px}
.scatter .node{position:absolute;margin:0;animation:drift 9s ease-in-out infinite alternate}
.scatter .n1{left:1%;top:3%;width:30%;animation-delay:-2s}
.scatter .n5{left:-9%;top:36%;width:27%;animation-delay:-5s}
.scatter .n3{left:2%;top:72%;width:31%;animation-delay:-1s}
.scatter .n2{left:49%;top:0;width:30%;animation-delay:-4s}
.scatter .n6{left:77%;top:51%;width:29%;animation-delay:-7s}
.scatter .n4{left:45%;top:77%;width:32%;animation-delay:-3s}
.scatter .n7{left:81%;top:24%;width:27%;animation-delay:-6s}
.scatter .core{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);margin:0}
@keyframes drift{from{transform:translateY(-4px)}to{transform:translateY(5px)}}
.scatter .hub-lines path{stroke-dasharray:4 6}
.inc{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;border-radius:10px;background:rgba(255,255,255,.05);border:1px solid var(--line)}
.inc b{display:block;font-size:13.5px;color:#fff}.inc span{font-size:12.5px;color:#a9b4cf;font-variant-numeric:tabular-nums}
.inc em{font-style:normal;font-size:12px;font-weight:600;color:#bcd4ff;background:rgba(59,130,246,.18);padding:4px 10px;border-radius:999px}
@media (max-width:1000px){.solo .hub.scatter{display:grid;grid-template-columns:1fr 1fr;height:auto;gap:16px}
 .scatter .node,.scatter .core{position:static;width:auto;transform:none;animation:none}.scatter .core{grid-column:1/-1;justify-self:center;order:-1}.scatter .hub-lines{display:none}}
@media (max-width:640px){.solo .hub.scatter{grid-template-columns:1fr}}
@media (prefers-reduced-motion:reduce){.scatter .node{animation:none}}

/* email card: a dark inbox row instead of the white block */
.inbox{padding:11px 13px;border-radius:10px;background:rgba(255,255,255,.05);border:1px solid var(--line);border-left:2px solid #7fb0ff}
.ib-top{display:flex;justify-content:space-between;margin:0 0 4px;font-size:11.5px;color:#8fa0c4}.ib-top em{font-style:normal}
.inbox b{display:block;font-size:13.5px;color:#fff}.inbox>span{font-size:12.5px;color:#a9b4cf}

/* statement flows straight into the diagram */
#stats{padding-bottom:clamp(28px,3vw,48px)}

/* outer cards reach past the diagram's edge on wide screens; pull them back in on narrower ones */
#tools{overflow-x:clip}
@media (min-width:1001px) and (max-width:1300px){.scatter .n5{left:-2%}.scatter .n6{left:71%}.scatter .n7{left:73%}}
/* laptops (e.g. 1440x900): phone line, dashboard and the two bottom cards sit lower, clear of the top row */
@media (min-width:1001px) and (max-width:1599px){
 .solo .hub.scatter{height:860px}
 .scatter .n5{top:43%}.scatter .n7{top:31%}.scatter .n6{top:58%}
 .scatter .n3{top:79%}.scatter .n4{top:84%}
}

/* no guesswork v2: the comparison sits in one framed panel; our column is lifted out of it */
.vs{padding:0;border-radius:22px;background:linear-gradient(180deg,rgba(255,255,255,.035),rgba(255,255,255,.012));border:1px solid var(--line);margin:22px 0}
.vs::before{top:-22px;bottom:-22px;right:-1px;border-radius:22px}
.vs table{margin:0}
.vs thead th{padding:26px 22px 22px;vertical-align:bottom}
.vs thead th.cap{padding-left:28px;font-size:11.5px;font-weight:600;letter-spacing:.1em;text-transform:uppercase;color:#6f7a98}
.vs thead th b{display:block;font-size:15px;font-weight:600;color:#a9b4cf}
.vs thead th small{display:block;margin-top:3px;font-size:12px;font-weight:400;color:#6f7a98}
.vs thead th.us{display:flex;align-items:center;gap:12px;padding-top:4px;padding-bottom:22px}
.vs thead th.us b{font-size:17px;color:#fff}.vs thead th.us small{color:#9cb4e0}
.vs-logo{width:34px;height:34px;border-radius:10px;font-size:15px;flex:none;box-shadow:0 8px 20px -6px rgba(59,130,246,.7)}
.vs tbody th{padding-left:28px}
.vs .rl{display:flex;align-items:center;gap:12px}
.vs .ri{flex:none;width:30px;height:30px;display:grid;place-items:center;border-radius:9px;background:rgba(127,176,255,.07);border:1px solid rgba(127,176,255,.14);color:#8fb4f5}
.vs .ri svg{width:15px;height:15px;display:block}
.vs td.vm span span{text-decoration:line-through;text-decoration-color:rgba(255,255,255,.18)}
.vs tbody td.us{padding-left:26px}
@media (max-width:640px){.vs{margin:0}.vs::before{display:none}}

.accwrap{grid-template-columns:minmax(0,.72fr) minmax(0,1.28fr);gap:64px}
.vs::before{width:37%}
.vs thead th.us{display:table-cell;padding-top:26px}
.vs .uh{display:flex;align-items:center;gap:12px}
.vs td.vm span span{text-decoration:none}
.vs .rl{white-space:nowrap}

/* Reyoz column sits inside the panel: same edges, no overhang */
.vs{overflow:hidden;margin:0;box-shadow:0 50px 100px -50px #000}
.vs::before{top:0;bottom:0;right:0;width:37%;border:0;border-left:1px solid rgba(127,176,255,.3);border-radius:0;
 background:linear-gradient(180deg,rgba(59,130,246,.2),rgba(37,99,235,.08) 55%,rgba(37,99,235,.14));box-shadow:none}
.vs thead th{border-bottom-color:var(--line2)}
.vs td.us{border-bottom-color:rgba(127,176,255,.12)}

/* FAQ v3: an editorial numbered list beside a sticky "ask it yourself" card */
.faq-grid{grid-template-columns:minmax(0,.75fr) minmax(0,1.25fr);gap:88px}
.faq-side{position:sticky;top:110px}
.faq-ask{margin-top:36px;padding:26px;border-radius:20px;background:linear-gradient(180deg,rgba(59,130,246,.14),rgba(59,130,246,.04));border:1px solid rgba(127,176,255,.22)}
.fa-ic{display:grid;place-items:center;width:40px;height:40px;border-radius:12px;background:rgba(127,176,255,.12);color:#9cc1ff;margin-bottom:16px}
.faq-ask b{display:block;font-size:17px;color:#fff;margin-bottom:6px}
.faq-ask p{margin:0 0 20px;font-size:14.5px;line-height:1.6;color:#a9b4cf}
.faq-ask .btn{display:inline-flex;align-items:center;gap:8px}
.faq-ask small{display:block;margin-top:16px;font-size:13px;color:#8792b0}.faq-ask small a{color:#bcd4ff}
.faq details{border:0;border-top:1px solid var(--line);border-radius:0;margin:0;background:none;transition:none}
.faq details:last-child{border-bottom:1px solid var(--line)}
.faq details:hover{border-color:var(--line)}
.faq details[open]{background:none;border-color:var(--line)}
.faq summary{padding:26px 0;gap:22px;font-size:19px;font-weight:500;letter-spacing:-.01em;color:#c6d0e6;justify-content:flex-start;transition:color .25s}
.faq summary:hover,.faq details[open] summary{color:#fff}
.faq .qn{flex:none;width:30px;font:500 13px/1 ui-monospace,SFMono-Regular,Menlo,monospace;color:#5d6784;transition:color .25s}
.faq details[open] .qn{color:#7fb0ff}
.faq .qt{flex:1}
.faq summary i{width:32px;height:32px;border-color:rgba(255,255,255,.12)}
.faq .ans p{padding:0 60px 28px 52px;font-size:16px;line-height:1.7;max-width:none}
@media (max-width:1100px){.faq-grid{grid-template-columns:1fr;gap:40px}.faq-side{position:static}}
@media (max-width:640px){.faq summary{font-size:17px;gap:14px}.faq .ans p{padding:0 0 22px 44px}}

/* closing call to action: centred, with slow rings spreading out like a phone ringing */
.final2{position:relative;overflow:hidden;isolation:isolate;text-align:center;padding:clamp(72px,8vw,120px) 24px;border-radius:28px;border:1px solid rgba(127,176,255,.2);
 background:radial-gradient(60% 70% at 50% 110%,rgba(59,130,246,.38),rgba(59,130,246,0) 70%),radial-gradient(40% 50% at 50% 0,rgba(99,102,241,.14),rgba(99,102,241,0) 70%),linear-gradient(180deg,#0a1230,#0b1536)}
.rings{position:absolute;left:50%;top:50%;width:0;height:0;z-index:-1}
.rings i{position:absolute;left:0;top:0;width:900px;height:900px;margin:-450px 0 0 -450px;border-radius:50%;border:1px solid rgba(127,176,255,.22);opacity:0;transform:scale(.25);animation:ring 9s cubic-bezier(.2,.6,.3,1) infinite}
.rings i:nth-child(2){animation-delay:3s}.rings i:nth-child(3){animation-delay:6s}
@keyframes ring{0%{opacity:0;transform:scale(.25)}15%{opacity:1}100%{opacity:0;transform:scale(1.15)}}
.f-eyebrow{margin:0 0 18px;font-size:15px;color:#9cb4e0}
.final2 h2{margin:0 auto;max-width:900px;font-size:clamp(40px,5.2vw,76px);line-height:1.02;letter-spacing:-.045em;font-weight:650;
 background:linear-gradient(180deg,#fff 40%,#a9c6ff);-webkit-background-clip:text;background-clip:text;color:transparent}
.f-sub{margin:22px auto 0;max-width:560px;font-size:17px;line-height:1.6;color:#a9b4cf}
.f-ctas{display:flex;justify-content:center;flex-wrap:wrap;gap:12px;margin-top:36px}
.f-ctas .btn{display:inline-flex;align-items:center;gap:9px;padding:15px 26px;font-size:16px}
.f-fine{display:flex;justify-content:center;flex-wrap:wrap;gap:8px 28px;margin:30px 0 0;font-size:13.5px;color:#8792b0}
.f-fine span{display:inline-flex;align-items:center;gap:8px}
.f-fine span::before{content:"";width:14px;height:1px;background:rgba(127,176,255,.5)}
@media (prefers-reduced-motion:reduce){.rings i{animation:none;opacity:.5}.rings i:nth-child(1){transform:scale(.4)}.rings i:nth-child(2){transform:scale(.65)}.rings i:nth-child(3){transform:scale(.9)}}

/* plan card call to action: name the plan, put the first-month offer in quiet small print */
.plan .btn{gap:8px}
.pnote{margin:10px 0 0;text-align:center;font-size:12.5px;color:var(--mut)}
.pnote .py{display:none}
#bill-y:checked ~ .pricing .pnote .pm{display:none}#bill-y:checked ~ .pricing .pnote .py{display:inline}

/* ===== tablets and phones: these come last so they win over the desktop rules above ===== */
/* top bar: logo left, Sign in / Get started / menu together on the right */
@media (max-width:960px){.nav-cta{margin-left:auto}.nav .wrap{gap:10px}}
/* dashboard preview: no sidebar below 1000px, one column on phones */
@media (max-width:1000px){.studio{padding:40px 32px}.app{grid-template-columns:minmax(0,1fr);border-radius:14px}.app-side{display:none}}
@media (max-width:680px){.studio{padding:24px 14px}.app-cols{grid-template-columns:minmax(0,1fr)}.app-main{padding:16px}
 .app-head .save{display:none}.app .tabs{overflow-x:auto;white-space:nowrap;scrollbar-width:none}.app .tabs::-webkit-scrollbar{display:none}
 .box .two{grid-template-columns:1fr 1fr}.pv .m{max-width:82%}}
/* "No guesswork": text above the comparison, which gets the full width */
@media (max-width:1100px){.accwrap{grid-template-columns:minmax(0,1fr);gap:36px}.accwrap>div:first-child{max-width:640px}.vs .rl{white-space:normal}}
/* phones: each comparison row becomes a card: what happens, then voicemail vs us side by side */
@media (max-width:640px){
 .vs{overflow:hidden;margin:0;border-radius:18px}.vs::before{display:none}
 .vs table,.vs thead,.vs tbody{display:block;width:100%;min-width:0}.vs colgroup{display:none}
 .vs tr{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
 .vs thead th.cap{display:none}
 .vs thead th,.vs thead th.us{display:block;padding:16px 16px 14px;border-bottom:1px solid var(--line)}
 .vs thead th.us{background:rgba(59,130,246,.1)}
 .vs thead th b{font-size:14px}.vs thead th.us b{font-size:15px}
 .vs .uh{gap:8px}
 .vs tbody th{grid-column:1/-1;padding:16px 16px 6px;border-bottom:0;color:#fff}
 .vs tbody td{padding:6px 16px 16px;font-size:14px}
 .vs tbody td.us{padding-left:16px;background:rgba(59,130,246,.08)}
 .vs tbody tr{border-bottom:1px solid var(--line)}.vs tbody tr:last-child{border-bottom:0}
 .vs tbody tr>*{border-bottom:0}
 .vs .c{gap:8px}
}
/* connections diagram: a tidy grid of cards around the logo, no overlaps */
@media (max-width:1000px){.solo .hub.scatter{grid-template-columns:repeat(2,minmax(0,1fr));align-items:stretch}
 .scatter .node,.scatter .core{grid-column:auto;grid-row:auto}.scatter .core{grid-column:1/-1;margin:0 auto 8px}}
@media (max-width:640px){.solo .hub.scatter{grid-template-columns:minmax(0,1fr)}}
/* hero on tablets: clean composition, balanced copy and chat preview, woman photo on the upper right without text clash */
@media (min-width:621px) and (max-width:960px){
  .hero2{min-height:0;padding:20px 0 28px}
  .hero2>.wrap{grid-template-columns:1fr;gap:18px}
  .hero2 .wrap>div:first-child{max-width:480px;position:relative;z-index:2}
  .hero2 .kicker{margin-bottom:10px;font-size:12px}
  .hero2 h1{font-size:clamp(32px,4.2vw,40px);line-height:1.08;margin:0 0 12px;letter-spacing:-.03em}
  .hero2 .lede{font-size:14.5px;line-height:1.45;margin:0 0 16px;max-width:460px;color:#9cb0d9}
  .hero2 .ctas .btn{padding:10px 20px;font-size:14px}
  .hero2 .ticks{margin:12px 0 0;gap:14px;font-size:12px}
  .h-photo{left:auto;right:0;width:52%;max-width:400px;height:380px;top:0;bottom:auto;opacity:.55;background-position:45% 12%;
    -webkit-mask-image:linear-gradient(270deg,#000 20%,transparent 95%),linear-gradient(0deg,transparent 0,#000 40%);
    mask-image:linear-gradient(270deg,#000 20%,transparent 95%),linear-gradient(0deg,transparent 0,#000 40%);
    -webkit-mask-composite:source-in;mask-composite:intersect}
  .h-art{display:grid;grid-template-columns:minmax(270px,320px) minmax(180px,210px);gap:16px;justify-content:center;align-items:center;max-width:550px;margin:0 auto;padding-top:22px;min-height:0}
  .gw{width:100%;max-width:320px;font-size:12px}
  .hbadge{position:absolute;right:12px;top:-18px;padding:5px 11px;gap:7px;border-radius:10px}
  .hbadge>span{width:24px;height:24px;border-radius:6px}
  .hbadge b{font-size:13px;line-height:1.1}
  .hbadge small{font-size:9.5px}
  .gw-h{padding:10px 12px 8px;font-size:12px}
  .gw-h .av{width:26px;height:26px;font-size:11px}
  .gw-b{padding:10px;gap:8px}
  .gw-m{padding:6px 9px;font-size:11.5px;line-height:1.35;max-width:88%}
  .gw-u{padding:5px 9px;font-size:11.5px;line-height:1.35}
  .gw-r .ba{width:22px;height:22px;font-size:10.5px}
  .gw .bk{padding:5px 10px;font-size:10.5px;margin-top:5px}
  .gw-f{padding:6px 9px 8px;gap:6px}
  .gw-f span.inp{padding:5px 9px;font-size:11px}
  .gw-f .snd{width:24px;height:24px}
  .hside{display:flex;flex-direction:column;width:auto;gap:8px}
  .hchip{padding:9px 11px;font-size:11.5px;line-height:1.28;gap:8px;border-radius:10px}
  .hchip>span{width:24px;height:24px;border-radius:6px}
  .hnote{display:none}
}
/* tablets: 'What it does' columns start level; 'How it works' steps all readable when the section isn't pinned */
@media (max-width:719px){.fx{align-items:start}.fx-side{justify-content:flex-start}}
.how-scroll:not(.js) .steps2 li{opacity:1;border-left-color:rgba(59,130,246,.35)}
.how-scroll:not(.js) .steps2 .n{background:#2563eb;border-color:#2563eb}
@media (max-width:960px){.stg{grid-template-columns:minmax(0,1fr);min-height:0}.chatpane{min-height:380px}.bts{min-height:0}}
/* connections grid: an odd last card spans the row instead of sitting alone */
@media (min-width:641px) and (max-width:1000px){.solo .hub.scatter>.node.n4{grid-column:1/-1}}
/* "Works with your tools" below 1000px: the same picture as on a laptop - cards around the logo, joined by dashed
   lines - with 5 cards instead of 7 (phone line covers the mobile card; text and email alerts share a card) */
.sm-only{display:none}
@media (max-width:1000px){
 .sm-only{display:inline}
 .scatter .node.n3,.scatter .node.n4{display:none}
 .scatter .hub-lines{display:block}
}
@media (min-width:641px) and (max-width:1000px){
 .solo .hub.scatter{display:block;position:relative;height:640px;max-width:860px;margin:0 auto}
 .scatter .node,.scatter .core{position:absolute;margin:0}
 .scatter .node{animation:drift 9s ease-in-out infinite alternate;padding:16px 17px}
 .scatter .node .nh{font-size:13.5px}.scatter .node small{font-size:11.5px}
 .scatter .n1{left:0;top:0;width:41%;animation-delay:-2s}
 .scatter .n2{left:57%;top:3%;width:43%;animation-delay:-4s}
 .scatter .n5{left:0;top:40%;width:37%;animation-delay:-5s}
 .scatter .n7{left:63%;top:39%;width:37%;animation-delay:-6s}
 .scatter .n6{left:28%;top:74%;width:44%;animation-delay:-7s}
 .scatter .core{left:50%;top:50%;transform:translate(-50%,-50%);grid-column:auto;order:0}
}
/* phones: the logo on top, the cards under it, the dashed lines fanning out from the logo to each card */
@media (max-width:640px){
 .solo .hub.scatter{display:flex;flex-direction:column;align-items:stretch;gap:18px;height:auto;position:relative}
 .scatter .node,.scatter .core{position:relative;left:auto!important;top:auto!important;right:auto;width:auto!important;transform:none;animation:none}
 .scatter .core{align-self:center;margin:0 0 14px;order:-1}
}
/* narrow tablets: cards are taller, so the picture is too */
@media (min-width:641px) and (max-width:760px){
 .solo .hub.scatter{height:780px}
 .scatter .n5{top:37%}.scatter .n7{top:37%}.scatter .n6{top:73%}
}
/* plan cards keep their own height on tablets; buttons still line up at the bottom of each card */
/* pricing on tablets: cards in a row share a height so their buttons line up */
/* short screens (e.g. 1024x768): a lower call stage so the pinned tabs stay clear of the top bar */
@media (max-height:860px) and (min-width:1001px){.stg{min-height:400px}#cases .shead{margin-bottom:24px}.ctabs{margin-bottom:18px}.cap{margin-bottom:16px}}
/* ---- hero up to 800px wide (wider screens keep their own layout) ----
   A narrow screen can't put the copy beside the face, so it's stacked and centred: the photo is a band at the
   top with her whole face in view, fading out where the copy begins (the copy never sits over her face); the
   copy centred under it; then the chat preview at full size with the same space above and below it. */
@media (max-width:800px){
  .hero2{display:block;min-height:0;padding:0 0 104px}
  .h-photo{position:relative;inset:auto;left:auto;right:auto;top:auto;bottom:auto;width:100%;max-width:none;
    height:clamp(290px,52vw,420px);opacity:1;transform:none;background-size:cover;background-position:50% 4%;
    -webkit-mask-image:linear-gradient(0deg,transparent 0,#000 40%),linear-gradient(90deg,transparent 0,#000 16%,#000 84%,transparent 100%);
    mask-image:linear-gradient(0deg,transparent 0,#000 40%),linear-gradient(90deg,transparent 0,#000 16%,#000 84%,transparent 100%);
    -webkit-mask-composite:source-in;mask-composite:intersect}
  .hero2>.wrap{display:block;margin-top:clamp(42px,7.5vw,66px)}
  .hero2 .wrap>div:first-child{position:relative;z-index:2;max-width:600px;margin:0 auto;text-align:center}
  .hero2 .kicker{margin-bottom:14px;font-size:13px}
  .hero2 h1{font-size:clamp(31px,5.6vw,44px);line-height:1.08;margin:0 auto 18px;letter-spacing:-.032em;max-width:560px}
  .hero2 .lede{font-size:clamp(15px,2.1vw,16.5px);line-height:1.62;margin:0 auto 28px;max-width:540px;color:#b4c2e2}
  .hero2 .ctas{justify-content:center}
  .hero2 .ctas .btn{padding:13px 24px;font-size:15px}
  .hero2 .ticks{margin:34px auto 0;gap:10px 20px;font-size:13px;justify-content:center}
  /* the chat preview at its desktop size, 104px above it and 104px below it (84px each on phones) */
  .h-art{display:flex;flex-direction:row;justify-content:center;align-items:center;gap:20px;max-width:none;margin:0;padding:104px 0 0;min-height:0}
  .gw{width:380px;max-width:100%;font-size:13px}
  .gw-h{padding:14px 14px 12px;font-size:inherit}.gw-h .av{width:32px;height:32px;font-size:13px}.gw-h b{font-size:14.5px}.gw-h small{font-size:12px}
  .gw-b{padding:16px 14px;gap:12px}
  .gw-m{padding:10px 12px;font-size:13px;line-height:1.5;max-width:none}
  .gw-u{padding:9px 13px;font-size:13px;line-height:1.45}
  .gw-r .ba{width:26px;height:26px;font-size:11px}
  .gw .bk{padding:6px 13px;font-size:12px;margin-top:10px}
  .gw-f{padding:10px 14px 14px;gap:9px}.gw-f span.inp{padding:9px 13px;font-size:12px}.gw-f .snd{width:32px;height:32px}
  /* a taller card with more room around the messages, and narrower bubbles on both sides */
  .gw-h{padding:18px 16px 16px}
  .gw-b{padding:24px 16px 22px;gap:18px}
  .gw-f{padding:14px 16px 18px}
  .gw-r{gap:10px}
  .gw-r .gw-m{max-width:76%}
  .gw-u{max-width:66%}
  .hbadge{top:-20px;right:16px;padding:8px 13px;gap:9px;border-radius:12px}
  .hbadge>span{width:30px;height:30px;border-radius:8px}.hbadge b{font-size:16px}.hbadge small{font-size:11px}
  .gw-h .more{visibility:hidden}
  .hside{display:flex;flex-direction:column;gap:12px;width:220px}
  .hchip{flex-direction:row;align-items:center;padding:13px 14px;font-size:13px;line-height:1.35;gap:11px;border-radius:13px}
  .hchip>span{width:32px;height:32px;border-radius:9px}
  .hnote{display:none}
}
/* too narrow for the chat and the feature cards side by side: the cards go under the chat */
@media (max-width:700px){
  .h-art{flex-direction:column;gap:14px}
  .gw{width:100%;max-width:400px}
  .hside{width:100%;max-width:400px;gap:10px}
}
/* up to 800px: no chat preview and no feature cards here (bigger screens keep both); the hero ends with the copy */
@media (max-width:800px){.hero2 .h-art{display:none!important}}
@media (max-width:620px){
  .hero2{padding-bottom:84px}
  .h-photo{height:clamp(270px,76vw,380px);background-position:52% 0}
  .hero2>.wrap{margin-top:40px}
  .hero2 h1{font-size:clamp(29px,8.4vw,38px)}
  .hero2 .lede{font-size:15.5px}
  .hero2 .h-art{padding-top:52px}
}
"""

SCENE = """<div class="scene" aria-hidden="true"><svg viewBox="0 0 1000 620" preserveAspectRatio="xMaxYMid slice">
<defs>
<radialGradient id="sky" cx=".7" cy=".35" r=".8"><stop offset="0" stop-color="#1b2d63"/><stop offset=".55" stop-color="#0c1638"/><stop offset="1" stop-color="#060b1d" stop-opacity="0"/></radialGradient>
<linearGradient id="fade" x1="0" x2="1"><stop offset="0" stop-color="#060b1d"/><stop offset=".35" stop-color="#060b1d" stop-opacity="0"/></linearGradient>
<linearGradient id="deskg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1a2549"/><stop offset="1" stop-color="#070c20"/></linearGradient>
<linearGradient id="lid" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2a3558"/><stop offset=".5" stop-color="#151d3a"/><stop offset="1" stop-color="#0b1129"/></linearGradient>
<linearGradient id="base" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3a4570"/><stop offset="1" stop-color="#111936"/></linearGradient>
<filter id="b8"><feGaussianBlur stdDeviation="8"/></filter><filter id="b16"><feGaussianBlur stdDeviation="16"/></filter><filter id="b3"><feGaussianBlur stdDeviation="3"/></filter>
</defs>
<rect width="1000" height="620" fill="url(#sky)"/>
<g opacity=".55" stroke="#22356f" stroke-width="3"><path d="M420 40v430M600 40v430M780 40v430M960 40v430M420 40h580M420 250h580"/></g>
<g filter="url(#b8)">
<circle cx="480" cy="300" r="14" fill="#f5b971" opacity=".55"/><circle cx="530" cy="330" r="9" fill="#ffd9a0" opacity=".5"/><circle cx="640" cy="290" r="18" fill="#7fb0ff" opacity=".45"/>
<circle cx="700" cy="340" r="11" fill="#f5b971" opacity=".45"/><circle cx="760" cy="300" r="22" fill="#4f8dff" opacity=".35"/><circle cx="830" cy="350" r="10" fill="#ffd9a0" opacity=".5"/>
<circle cx="880" cy="290" r="16" fill="#9ec5ff" opacity=".4"/><circle cx="940" cy="330" r="12" fill="#f5b971" opacity=".45"/><circle cx="560" cy="380" r="7" fill="#9ec5ff" opacity=".5"/>
<circle cx="720" cy="390" r="8" fill="#ffcf8a" opacity=".45"/><circle cx="900" cy="395" r="9" fill="#7fb0ff" opacity=".45"/><circle cx="610" cy="200" r="10" fill="#9ec5ff" opacity=".3"/>
<circle cx="850" cy="190" r="14" fill="#7fb0ff" opacity=".3"/><circle cx="500" cy="160" r="8" fill="#f5b971" opacity=".3"/></g>
<rect x="380" y="430" width="660" height="200" fill="url(#deskg)"/>
<path d="M380 432h660" stroke="#3b5aa8" stroke-opacity=".5" stroke-width="2"/>
<ellipse cx="850" cy="470" rx="190" ry="26" fill="#000" opacity=".45" filter="url(#b16)"/>
<path d="M735 455l220-6 30 20-245 8z" fill="url(#base)"/>
<path d="M745 455l40-210c2-8 8-12 16-12l160 3c8 0 12 6 10 13l-26 200z" fill="url(#lid)"/>
<path d="M752 452l38-200" stroke="#5470b8" stroke-opacity=".5" stroke-width="2" filter="url(#b3)"/>
<path d="M640 410c40-70 120-120 220-130" stroke="#3b82f6" stroke-opacity=".35" stroke-width="1.5" fill="none"/>
<rect width="1000" height="620" fill="url(#fade)"/>
</svg></div>"""


ARC = """<svg class="arc" viewBox="0 0 600 200" fill="none" aria-hidden="true"><defs><linearGradient id="ar" x1="0" x2="1">
<stop offset="0" stop-color="#3b82f6" stop-opacity="0"/><stop offset=".6" stop-color="#60a5fa"/><stop offset="1" stop-color="#818cf8" stop-opacity="0"/></linearGradient></defs>
<path d="M0 190C150 40 380 0 600 40" stroke="url(#ar)" stroke-width="1.5"/></svg><div class="desk" aria-hidden="true"></div>"""


def _swoosh(uid):
    return (f'<svg class="swoosh" viewBox="0 0 400 300" aria-hidden="true"><defs>'
            f'<linearGradient id="{uid}a" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="#1e3a8a"/><stop offset=".5" stop-color="#4f46e5"/><stop offset="1" stop-color="#93c5fd"/></linearGradient>'
            f'<linearGradient id="{uid}b" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#60a5fa"/><stop offset="1" stop-color="#312e81" stop-opacity="0"/></linearGradient></defs>'
            f'<path d="M20 300C40 170 140 60 300 40c60-8 90 20 60 40-90 10-200 80-250 220z" fill="url(#{uid}a)"/>'
            f'<path d="M120 300c30-110 110-190 230-210-80 40-150 110-170 210z" fill="url(#{uid}b)" opacity=".8"/></svg>')


def _widget(name, initial, body, footer_hint="Type a message…", cls="widget", sub="Typically replies in seconds"):
    return (f'<div class="{cls}"><div class="w-h"><span class="av">{e(initial)}</span>'
            f'<div><b>{e(name)}</b><small><i></i>{e(sub)}</small></div><span class="more">{_icon("more", 20)}</span></div>'
            f'<div class="w-b">{body}</div>'
            f'<div class="w-f"><span class="plus">{_icon("plus", 15)}</span><span class="inp">{e(footer_hint)}</span>'
            f'<span class="send">{_icon("send", 16)}</span></div></div>')


# "Handles the calls you actually get": each scenario is a short real exchange, what the assistant did behind the
# scenes (each step appears just after the message at its index), and the result.
CASES = [
    dict(dot="red", tag="Emergency", cap=('A leak at 11:42 pm.', 'Calmed, checked, and put through to your on-call roofer (with a phone number connected).'), channel="Call", when="11:42 pm", quote="Water's coming through the bedroom ceiling.",
         msgs=[("c", "Water's coming through the bedroom ceiling."),
               ("a", "I'm sorry, that sounds stressful. Keep away from any wet outlets or wiring and put a bucket under the drip. What's your ZIP code?"),
               ("c", "80211."),
               ("a", "Thanks. I'm putting you through to our on-call roofer now.")],
         steps=[(0, "alert", "Recognized an emergency", "Water coming in · marked urgent"),
                (1, "shield", "Safety advice given", "From your approved wording"),
                (2, "globe", "80211 is in your area", "Denver · covered"),
                (3, "phone", "Calling your on-call phone", "Connected")],
         out=("red", "Put through to on-call", "11:42 pm")),
    dict(dot="blue", tag="Quote", cap=('A price question at lunchtime.', 'Answered from your price list, then turned into a quote request.'), channel="Chat", when="2:15 pm", quote="How much to replace my gutters?",
         msgs=[("c", "How much to replace my gutters?"),
               ("a", "As a guide, new gutters on a typical single-story home are $1,000 to $2,000. The final price is confirmed after a free visit."),
               ("c", "Can someone come and quote?"),
               ("a", "Of course. Can I take your name and the ZIP code of the property?")],
         steps=[(1, "book", "Matched your price list", "Gutter replacement · $1,000–$2,000"),
                (3, "lead", "Started a quote request", "Taking name, ZIP code and job"),
                (3, "chat", "Lead emailed to you", "As soon as the details are in")],
         out=("blue", "Lead sent to you", "Gutter replacement")),
    dict(dot="green", tag="Booking", cap=('Someone wants a roofer next week.', "Booked into a free slot in your calendar while they're still on the page."), channel="Chat", when="9:08 am", quote="Can someone look at my roof next week?",
         msgs=[("c", "Can someone look at my roof next week?"),
               ("a", "I can book a free inspection. Which suits you?", ["Tue 9:00", "Tue 2:00", "Thu 11:00"]),
               ("c", "Tuesday at 2."),
               ("a", "You're booked in for Tuesday at 2pm. The team will see you then.")],
         steps=[(1, "cal", "Checked your calendar", "3 free slots next week"),
                (3, "check", "Booked Tue 2:00 pm", "Added to your calendar"),
                (3, "chat", "Booking emailed to you", "With the customer's details")],
         out=("green", "Booked", "Tue 2:00 pm · in your calendar")),
    dict(dot="amber", tag="After hours", cap=('Sunday night. Office closed.', 'Answered anyway, and the lead is waiting for you on Monday morning.'), channel="Chat", when="Sun 10:14 pm", quote="Are you open on Saturdays?",
         msgs=[("c", "Are you open on Saturdays?"),
               ("a", "Yes, Saturday 9am to 12pm. We're closed right now, but I can take your details and the team will call you first thing."),
               ("c", "Yes please, it's about my chimney."),
               ("a", "No problem. Can I take your name?")],
         steps=[(1, "clock", "Answered from your hours", "Sat 9am–12pm"),
                (1, "moon", "Office closed right now", "Offered a call back"),
                (3, "lead", "Lead saved for the morning", "Chimney · call back Monday")],
         out=("amber", "Lead taken out of hours", "Called back Monday")),
    dict(dot="blue", tag="Not sure", cap=("A question you haven't answered yet.", 'No guessing. It takes a message and asks you once.'), channel="Chat", when="4:30 pm", quote="Do you fit solar panels?",
         msgs=[("c", "Do you fit solar panels?"),
               ("a", "That's not something I can answer, but I can get the team to call you back about it."),
               ("c", "Sure, that's fine.")],
         steps=[(1, "book", "No approved answer found", "Solar panels"),
                (1, "shield", "Didn't guess", "Offered a call back instead"),
                (2, "lead", "Passed to your team", "They call back about it")],
         out=("violet", "Message taken", "Your team calls back")),
    dict(dot="green", tag="A person", cap=('They want to talk to a human.', 'Your team is alerted and takes over the conversation.'), channel="Chat", when="11:20 am", quote="Can I speak to someone?",
         msgs=[("c", "Can I speak to someone?"),
               ("a", "Of course. I've let the team know and someone will pick this up in a moment."),
               ("s", f"Sam from {demo.SAMPLE_SHORT} joined the chat"),
               ("p", "Hi, it's Sam. How can I help?")],
         steps=[(0, "users", "Asked for a person", "Handover requested"),
                (1, "alert", "Your team was alerted", "Live in your dashboard"),
                (2, "check", "Sam took over the chat", "The assistant steps back")],
         out=("green", "Handed over to Sam", "")),
]


def _cases_html(initial):
    """The conversation player: tabs on the left, a stage with the chat and a live 'behind the scenes' log."""
    e = html.escape
    tabs, panels = [], []
    for i, c in enumerate(CASES):
        sel = i == 0
        # timeline (seconds): customer lines, then a typing bubble before each reply; P sets the pace (0.8 = 20% faster)
        P = 0.8
        t, rows, at = 0.3 * P, [], []
        for m in c["msgs"]:
            kind, text = m[0], m[1]
            if kind == "c":
                rows.append(f'<div class="cm c" style="--d:{t:.2f}s"><div class="bub">{e(text)}</div></div>')
                at.append(t); t += 1.3 * P
            elif kind == "s":
                rows.append(f'<div class="cm sys" style="--d:{t:.2f}s">{e(text)}</div>')
                at.append(t); t += 1.1 * P
            else:
                av = f'<span class="av">{initial}</span>' if kind == "a" else '<span class="av p">S</span>'
                rows.append(f'<div class="cm typing" style="--d:{t:.2f}s">{av}<div class="bub"><i></i><i></i><i></i></div></div>')
                t += 1.0 * P
                slots = "".join(f'<i class="{"on" if j == 1 else ""}">{e(x)}</i>' for j, x in enumerate(m[2])) if len(m) > 2 else ""
                rows.append(f'<div class="cm {kind}" style="--d:{t:.2f}s">{av}<div class="bub">{e(text)}'
                            f'{f"<span class=sl>{slots}</span>" if slots else ""}</div></div>')
                at.append(t); t += 1.6 * P
        otone, otitle, odetail = c["out"]
        t -= 0.6 * P
        dur = (t + 2.8 * P) * 0.9      # the last 10% was just waiting after the result: cut, the conversation itself unchanged
        steps = "".join(f'<li style="--d:{at[min(ix, len(at) - 1)] + (0.45 + k * 0.25) * P:.2f}s"><span class="si">{_icon(ic, 14)}</span>'
                        f'<div><b>{e(title)}</b><small>{e(detail)}</small></div><em>✓</em></li>'
                        for k, (ix, ic, title, detail) in enumerate(c["steps"]))
        call = c["channel"] == "Call"
        head = (f'<span class="av">{initial}</span><div><b>{e(demo.SAMPLE)}</b>'
                + (f'<small class="live">● On call · <span class="wv"><i></i><i></i><i></i><i></i><i></i></span></small>' if call
                   else f'<small>Website chat · {e(c["when"])}</small>') + '</div>')
        tabs.append(f'<button class="ct" role="tab" id="ct{i}" aria-controls="cp{i}" aria-selected="{str(sel).lower()}" tabindex="{0 if sel else -1}" data-dur="{dur:.1f}">'
                    f'<span class="lbl">{e(c["tag"])}</span><i class="bar"></i></button>')
        panels.append(f'<div class="cp{" on" if sel else ""}" role="tabpanel" id="cp{i}" aria-labelledby="ct{i}"{"" if sel else " hidden"}>'
                      f'<div class="cap"><b>{e(c["cap"][0])}</b> {e(c["cap"][1])}</div><div class="stg">'
                      f'<div class="chatpane"><div class="cv-h">{head}</div>'
                      f'<div class="cv-b">{"".join(rows)}</div></div>'
                      f'<div class="bts"><div class="bts-h"><span class="pulse"></span>Behind the scenes<small>{e(c["when"])}</small></div>'
                      f'<ol>{steps}</ol>'
                      f'<div class="bts-out {otone}" style="--d:{t + 0.3 * P:.2f}s"><small><i></i>Result</small><b>{e(otitle)}</b>'
                      + (f'<span>{e(odetail)}</span>' if odetail else "") + '</div></div></div></div>')
    return (f'<div class="calls"><div class="ctabs" role="tablist" aria-label="Example calls">{"".join(tabs)}</div>'
            f'<div class="cview">{"".join(panels)}</div></div>')


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
def home(request: Request):
    """Served from memory: the page only changes when the snapshot does, so it's rendered once per currency
    per snapshot version. No database access per request (see app/site_snapshot.py)."""
    site = os.environ.get("SITE_URL", "").rstrip("/")
    if site and site != config.PUBLIC_URL.rstrip("/"):     # app on its own address (app.reyoz.com): the site lives elsewhere
        from fastapi.responses import RedirectResponse
        return RedirectResponse(site + "/", status_code=302)
    from .. import site_snapshot
    currency = _visitor_currency(request)
    snap = site_snapshot.get()
    key = (currency, snap.get("version"), _widget_version())
    page = _PAGE_CACHE.get(key)
    if page is None:
        page = _render_home(currency, snap)
        if len(_PAGE_CACHE) > 8:
            _PAGE_CACHE.clear()
        _PAGE_CACHE[key] = page
    return HTMLResponse(page, headers={"Vary": "Accept-Language, CF-IPCountry",      # prices differ by country
                                       "Cache-Control": "public, max-age=60, stale-while-revalidate=600"})


AUDIENCE_LD = {"@type": "BusinessAudience", "audienceType": "Roofing companies and home service businesses"}


def organization_ld():
    """The brand as one entity (same @id on every page that names it): what it is, its logo, and its own pages elsewhere
    (sameAs), which is how search engines and AI answers tie a search for the name to this business and not another."""
    brand, app, site = config.BRAND_NAME, config.PUBLIC_URL.rstrip("/"), config.BRAND_URL
    return {"@context": "https://schema.org", "@type": "Organization", "@id": f"{site}/#organization", "name": brand,
            "alternateName": [f"{brand} AI", f"{brand} AI receptionist", site.split("//", 1)[-1]],
            **({"legalName": config.LEGAL_ENTITY} if config.LEGAL_ENTITY != brand else {}),
            "url": site + "/", "logo": {"@type": "ImageObject", "url": f"{app}/site/reyoz-mark-512.png", "width": 512, "height": 512},
            "image": f"{app}/site/og.png", "description": config.BRAND_DEFINITION,
            "disambiguatingDescription": (f"{brand} ({site.split('//', 1)[-1]}) is an AI receptionist and 24/7 answering service "
                                          "software platform for roofing companies and home service businesses—distinct from any "
                                          "esports player or gaming content creator."),
            "mainEntityOfPage": f"{site}/about",
            "slogan": "You're with a customer. We'll answer the phone.", "foundingDate": "2026",
            "knowsAbout": ["AI receptionist", "AI phone receptionist", "AI virtual receptionist",
                           "Artificial intelligence receptionist", "Roofing answering service",
                           "Answering service for roofers", "AI receptionist for plumbers",
                           "AI receptionist for electricians", "Electrician answering service",
                           "AI receptionist for salons", "Roofing lead capture",
                           "Call answering for contractors", "Website chat for home service businesses",
                           "Appointment booking"],
            "areaServed": [{"@type": "Country", "name": "United States"}, {"@type": "Country", "name": "United Kingdom"}],
            "audience": AUDIENCE_LD, "email": config.INFO_EMAIL,
            **({"sameAs": config.SOCIAL_PROFILES} if config.SOCIAL_PROFILES else {}),
            "contactPoint": [{"@type": "ContactPoint", "contactType": "customer support", "email": config.SUPPORT_EMAIL},
                             {"@type": "ContactPoint", "contactType": "sales", "email": config.HELLO_EMAIL},
                             {"@type": "ContactPoint", "contactType": "billing support", "email": config.BILLING_EMAIL}]}


def _render_home(currency, snap):
    brand, app, site = config.BRAND_NAME, config.PUBLIC_URL.rstrip("/"), config.BRAND_URL
    plans, labels = _plans(currency)
    title = f"{brand} · AI Receptionist & 24/7 Answering Service for Roofers & Trades"
    desc = (f"{brand} is an AI receptionist for roofing companies and local service businesses: it answers calls and "
            "website chats 24/7, quotes approved prices, books into Google Calendar and puts emergencies through to you. 30% off your first month.")
    offers = [{"@type": "Offer", "name": p["name"], "price": f'{p["price"]["month"] / 100:.2f}',
               "priceCurrency": p["currency"].upper(), "category": "subscription"}
              for p in plans if not p["contact_sales"] and p["price"].get("month")]
    # One Organization (the brand) that the site and the product point to by @id: this, with the logo and sameAs links to
    # the brand's other pages, is what lets Google tie a search for the name to this site (and show its name and logo).
    org_id, site_id, prod_id = f"{site}/#organization", f"{site}/#website", f"{site}/#product"
    ld = [
        organization_ld(),
        {"@context": "https://schema.org", "@type": "WebSite", "@id": site_id, "name": brand,
         "alternateName": [f"{brand} AI receptionist", site.split("//", 1)[-1]], "url": site + "/",
         "publisher": {"@id": org_id}},
        {"@context": "https://schema.org", "@type": "WebPage", "@id": f"{site}/#webpage", "url": app + "/",
         "name": title, "description": config.BRAND_DEFINITION, "isPartOf": {"@id": site_id},
         "mainEntity": {"@id": org_id}, "about": {"@id": prod_id},
         "primaryImageOfPage": {"@type": "ImageObject", "url": f"{app}/site/og.png"}, "inLanguage": "en-US"},
        {"@context": "https://schema.org", "@type": "SoftwareApplication", "@id": prod_id, "name": brand,
         "alternateName": [f"{brand} AI receptionist", "AI phone receptionist", "AI virtual receptionist"],
         "applicationCategory": "BusinessApplication",
         "applicationSubCategory": "AI receptionist", "operatingSystem": "Web", "description": config.BRAND_DEFINITION,
         "url": app + "/", "brand": {"@id": org_id}, "publisher": {"@id": org_id}, "audience": AUDIENCE_LD,
         "mainEntityOfPage": f"{site}/about",
         "featureList": [
             "24/7 phone call, website chat and browser voice answering",
             "Quotes from owner-approved roofing and trade price ranges",
             "Service-area ZIP code and postcode qualification",
             "Active leak and storm-damage emergency transfer with call whisper",
             "Direct roof inspection booking into Google Calendar",
         ],
         **({"offers": offers} if offers else {})},
        {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in FAQ]},
    ]
    faq = "".join(f'<details name="faq"{" open" if n == 0 else ""}><summary><span class="qn">{n + 1:02d}</span><span class="qt">{e(q)}</span>'
                  f'<i aria-hidden="true"></i></summary><div class="ans"><p>{e(a)}</p></div></details>'
                  for n, (q, a) in enumerate(FAQ))
    feats = "".join(f'<article class="feat"><div class="ic">{_icon(i, 19)}</div><h3>{e(t)}</h3><p>{e(d)}</p></article>'
                    for i, t, d in FEATURES)
    works = "".join(f"<li>{_icon('window', 20)}{e(n)}</li>" for n in WORKS_WITH)
    # the chat in the corner: our own assistant where it's set up, else the demo (one only: widget.js runs once a page)
    site_key, demo_key = snap.get("site_key"), snap.get("demo_key")
    widget_script = ((_widget_tag(site_key) if site_key else _widget_tag(demo_key, ping=False) if demo_key else "")
                     + '<script src="/landing.js?v=30" defer></script>')
    if site_key:      # opens our assistant; the email is the fallback while it loads, or if it can't
        talk = f'<a class="btn ghost" href="mailto:{e(config.HELLO_EMAIL)}" data-open-demo>Talk to us</a>'
    elif demo_key:
        talk = f'<a class="btn ghost" href="#top" data-open-demo>{_icon("play", 19)}Try the demo</a>'
    else:
        talk = f'<a class="btn ghost" href="mailto:{e(config.HELLO_EMAIL)}">Talk to us</a>'
    verify_meta = (f'<meta name="voice-agent-verify" content="{e(config.SITE_VERIFY_TOKEN)}">\n'   # our business's website check
                   if config.SITE_VERIFY_TOKEN else "")
    initial = e(brand[:1])
    # the made-up business in the pictures (app/demo.py): never a real company's name or website
    sample, sample_short, sample_site = e(demo.SAMPLE), e(demo.SAMPLE_SHORT), e(demo.SAMPLE_SITE)
    sample_key = e("pk_" + demo.SAMPLE_SHORT.lower())
    cases_html = _cases_html(initial)
    photo = next((n for n in ("hero.jpg", "hero.webp", "hero.png") if (config.STATIC_DIR / "site" / n).exists()), None)
    scene = (f'<div class="scene photo" aria-hidden="true" style="background-image:url(/site/{photo})"></div>' if photo else SCENE)

    hero_chat = _widget(f"{brand} Assistant", brand[:1], (
        '<div class="urow"><div class="m c">Can I try it before I pay?</div><span class="me" aria-hidden="true">SJ</span></div>'
        f'<div class="row"><span class="bot">{initial}</span><div class="m a">Yes! Set it up and test it on your own business for free. '
        'When you put it live, your first month is 30% off. Cancel any time.</div></div>'
        f'<a class="bookd" href="/signup" style="text-decoration:none;color:inherit"><span class="ic">{_icon("gift", 18)}</span>'
        f'<div><b>Get started</b><small>30% off your first month</small></div>{_icon("arrow", 16)}</a>'))
    preview = (f'<div class="row"><span class="bot">{initial}</span><div class="m a">Hi, you\'re through to {sample}. How can I help?</div></div>'
               '<div class="typing"><span>••</span><span>•••</span></div>')
    side = "".join(f'<span class="{"on" if n == "Agents" else ""}">{_icon(i, 15)}{n}</span>' for i, n in [
        ("home", "Home"), ("bot", "Agents"), ("chat", "Conversations"), ("users", "Leads"), ("chart", "Analytics"),
        ("book", "Knowledge"), ("puzzle", "Integrations"), ("gear", "Settings")])

    page = f"""<!doctype html>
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
<section class="hero2"><div class="h-photo" aria-hidden="true"></div><div class="wrap">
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
</div></section>

<section class="logos" aria-label="Works with"><div class="wrap">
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
</div></div></section>

<section id="product" class="sec" aria-labelledby="product-h"><div class="wrap"><div class="studio">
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
    <div><p class="sub">It's set up for the work you do. For a roofer, that means knowing a slipped tile from a burst downpipe, and which one can wait. These are illustrations for {sample}, a made-up roofing business{"." if site_key else "; try the live demo to see real replies."}</p></div>
  </div>
  {cases_html}
  <p class="trades">See it for your trade: {" · ".join(f'<a href="/ai-receptionist-for-{s}">{e(seo_content.INDUSTRIES[s]["name"])}</a>' for s in seo_content.INDUSTRY_ORDER)}</p>
  <p class="trades">Roofing guides: <a href="/ai-receptionist-for-roofers">Roofing answering service &amp; AI receptionist</a> · <a href="/blog/roofing-answering-service-faq">Roofers' questions answered</a> · <a href="/blog/how-roofers-get-more-leads">How roofers get more leads</a> · <a href="/blog/roofing-answering-service-vs-ai-receptionist">Roofing answering service vs AI</a> · <a href="/blog/hail-damage-roof-calls">Hail damage calls</a> · <a href="/blog/roof-leak-call-script">Roof leak call script</a> · <a href="/blog/google-local-services-ads-roofers">Local Services Ads</a></p>
  <p class="trades">AI receptionist guides: <a href="/blog/what-is-an-ai-receptionist">What is an AI receptionist?</a> · <a href="/compare/ai-receptionist-vs-answering-service">AI receptionist vs answering service</a> · <a href="/compare/ai-receptionist-vs-virtual-receptionist">AI receptionist vs virtual receptionist</a> · <a href="/blog/ai-receptionist-cost">AI receptionist cost</a></p>
</div></section>

<section id="voice" class="sec" aria-labelledby="voice-h"><div class="wrap split">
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
    <div class="wave">{''.join(f'<i style="--h:{h}px"></i>' for h in (8, 14, 24, 18, 32, 12, 26, 10, 20, 30, 16, 12, 22, 8, 18, 28, 14, 10))}</div>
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
</div></section>

<section id="accuracy" class="sec" aria-labelledby="acc-h"><div class="wrap split accwrap">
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
</div></section>

{_pricing_html(plans, labels)}

<section id="faq" class="sec" aria-labelledby="faq-h"><div class="wrap faq-grid">
  <div class="faq-side"><p class="kicker">FAQ</p>
    <h2 id="faq-h">{e(brand)} AI receptionist: questions we get asked.</h2>
    <p class="sub">The short answers about {e(brand)}. <a href="/faq">See all FAQs</a>, or ask it yourself.</p>
    <div class="faq-ask">
      <span class="fa-ic">{_icon('chat', 18)}</span>
      <b>Ask the assistant itself</b>
      <p>{f"The chat in the corner is the real thing: our own receptionist, running on {e(brand)}. Ask it anything you'd ask us." if site_key
          else f"The chat in the corner is the real thing, set up for {sample}, a made-up roofing business. Ask it what a customer would."}</p>
      <a class="btn primary" href="#" data-open-demo>Try it now {_icon('arrow', 16)}</a>
      <small>Or email <a href="mailto:{e(config.HELLO_EMAIL)}">{e(config.HELLO_EMAIL)}</a></small>
    </div></div>
  <div class="faq">{faq}</div>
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
    <nav aria-label="Footer"><a href="/about">About</a><a href="#features">Product</a><a href="/industries">Industries</a><a href="/blog">Blog</a><a href="/compare/ai-receptionist-vs-answering-service">Compare</a><a href="/faq">FAQ</a>{'<a href="#pricing">Pricing</a>' if plans else ''}<a href="/careers">Careers</a><a href="mailto:{e(config.SUPPORT_EMAIL)}">Contact</a></nav>
  </div>
  <div class="wrap legal"><a href="/blog/what-is-an-ai-receptionist">What is an AI receptionist?</a><a href="/blog/best-ai-receptionist-small-business">Best AI receptionist (2026)</a><a href="/blog/ai-receptionist-cost">AI receptionist cost</a><a href="/blog/ai-receptionist-comparison-2026">Compare AI receptionists</a><a href="/compare/ai-receptionist-vs-live-answering-and-smith-ai">AI vs hybrid desks</a><a href="/blog/ai-receptionist-roi-calculator-guide">Missed-call ROI</a><a href="/blog/ai-receptionist-features">Features</a><a href="/blog/ai-receptionist-glossary">Glossary</a></div>
  <div class="wrap legal">{"".join(f'<a href="/ai-receptionist-for-{s}">AI receptionist for {e(seo_content.INDUSTRIES[s]["name"].lower())}</a>' for s in seo_content.INDUSTRY_ORDER)}<a href="/llms.txt">llms.txt</a></div>
  <div class="wrap legal"><a href="/legal/terms">Terms of Service</a><a href="/legal/privacy">Privacy Policy</a><a href="/legal/cookies">Cookie Policy</a>
    <a href="/legal/data-deletion">Data Deletion</a><a href="/legal/cancellation-refunds">Cancellation</a><a href="/legal/refunds">Refund Policy</a><a href="/legal/acceptable-use">Acceptable Use</a></div>
</footer>
{widget_script}
</body>
</html>"""
    return page


LANDING_JS = """(function () {
  function bindDemo() {
    document.querySelectorAll("[data-open-demo]").forEach(function (b) {
      b.addEventListener("click", function (e) {
        if (window.VoiceAgent && window.VoiceAgent.open) { e.preventDefault(); window.VoiceAgent.open(); }
      });
    });
  }
  // "How it works": pinned while you scroll; the step and the screen follow the scroll position, both ways.
  // The rail eases towards the scroll position, a step only changes once you're clearly past its boundary and
  // never twice within DWELL ms, and each screen's bars and counters fill as you scroll through its step.
  function scrollStory() {
    var sec = document.querySelector(".how-scroll");
    if (!sec || !window.matchMedia) return;
    var track = sec.querySelector(".how-track"), fill = sec.querySelector(".steps2 .fill");
    var steps = sec.querySelectorAll(".steps2 li"), panels = sec.querySelectorAll(".stage .panel");
    var mq = window.matchMedia("(min-width: 1101px) and (min-height: 720px)");
    var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var N = steps.length, DWELL = 520, MARGIN = 0.06;
    var cur = 0, shownAt = 0, target = 0, eased = 0, raf = 0, pending = null;
    function show(i, now) {            // left-hand steps: discrete, with hysteresis
      if (i === cur) return;
      cur = i; shownAt = now;
      steps.forEach(function (li, k) { li.classList.toggle("on", k === i); li.classList.toggle("done", k < i); });
      stack(i);
    }
    function stack(i) {                // right-hand screens: compositor-only CSS transitions between states
      panels.forEach(function (p, k) {
        p.setAttribute("data-d", String(Math.max(-2, Math.min(2, k - i))));   // 0 front, 1-2 behind, <0 lifted away
        p.classList.toggle("on", k === i);
      });
    }
    function local(i, raw) {        // progress through step i, 0..1, eased
      var t = Math.min(1, Math.max(0, raw - i));
      return 1 - Math.pow(1 - t, 2);
    }
    function paint(raw) {
      panels.forEach(function (p, k) {
        var lp = local(k, raw), v = lp.toFixed(3);
        if (p._lp !== v) { p._lp = v; p.style.setProperty("--lp", v); }
        var ready = lp > 0.62;
        if (p._ready !== ready) { p._ready = ready; p.classList.toggle("ready", ready); }
        (p._counters || (p._counters = Array.prototype.slice.call(p.querySelectorAll("[data-count]")))).forEach(function (el) {
          var t = String(Math.round(+el.getAttribute("data-count") * Math.min(1, lp * 1.6)));
          if (el.textContent !== t) el.textContent = t;
        });
      });
    }
    function frame(now) {
      raf = 0;
      if (!sec.classList.contains("js")) return;
      eased += (target - eased) * (reduce ? 1 : 0.16);
      if (Math.abs(target - eased) < 0.0005) eased = target;
      fill.style.height = (eased * 100).toFixed(2) + "%";
      var raw = target * N, want = Math.min(N - 1, Math.floor(raw));
      // hysteresis: only move on once clearly past the boundary
      if (want > cur && raw < cur + 1 + MARGIN) want = cur;
      if (want < cur && raw > cur - MARGIN) want = cur;
      if (want !== cur) {
        if (now - shownAt >= DWELL) show(want > cur ? cur + 1 : cur - 1, now);   // one step at a time
        else if (!pending) pending = setTimeout(function () { pending = null; kick(); }, DWELL - (now - shownAt) + 10);
      }
      paint(eased * N);
      if (eased !== target || want !== cur) kick();
    }
    function kick() { if (!raf) raf = requestAnimationFrame(frame); }
    function measure() {
      var r = track.getBoundingClientRect(), total = r.height - window.innerHeight;
      target = Math.min(1, Math.max(0, -r.top / (total || 1)));
      kick();
    }
    /* below laptop size (or on short screens): the steps are tabs over one screen at a time, which plays the same
       way and moves on by itself every few seconds while it's on screen; a tap picks a step */
    var TAB_MS = 5250, PLAY_MS = 2400, tabI = 0, tabTimer = 0, tabRaf = 0, tabFrom = 0, seen = false, inView = false;
    function tabShow(i) {
      tabI = i;
      steps.forEach(function (li, k) {
        li.classList.toggle("on", k === i); li.classList.toggle("done", k < i); li.classList.remove("run");
        li.setAttribute("aria-selected", String(k === i));
      });
      void sec.offsetWidth;                                   // restart the progress line on the active tab
      if (!reduce && inView) steps[i].classList.add("run");
      stack(i);
      panels.forEach(function (p) { p._lp = p._ready = undefined; });
      fitStage();
      tabFrom = performance.now();
      cancelAnimationFrame(tabRaf);
      (function tick(now) {
        var t = reduce ? 1 : Math.min(1, (now - tabFrom) / PLAY_MS);
        paint(i + t);
        if (t < 1 && sec.classList.contains("tabs")) tabRaf = requestAnimationFrame(tick);
      })(tabFrom);
      clearTimeout(tabTimer);
      if (!reduce) tabTimer = setTimeout(function () { if (sec.classList.contains("tabs") && inView) tabShow((tabI + 1) % N); }, TAB_MS);
    }
    var stage = sec.querySelector(".stage"), phone = window.matchMedia("(max-width: 620px)");
    function fitStage() {                // phones: the stage is as tall as the card on show, not the tallest card
      if (!stage) return;
      if (sec.classList.contains("tabs") && phone.matches) stage.style.height = panels[tabI].offsetHeight + "px";
      else stage.style.removeProperty("height");
    }
    window.addEventListener("resize", fitStage);
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (es) {
        inView = es[0].isIntersecting;
        if (!sec.classList.contains("tabs")) return;
        if (inView) tabShow(seen ? tabI : 0);                // start (or carry on) when it comes into view
        else { clearTimeout(tabTimer); steps.forEach(function (li) { li.classList.remove("run"); }); }
        seen = seen || inView;
      }, { threshold: 0.3 }).observe(sec.querySelector(".stage") || sec);
    } else inView = true;
    sec.style.setProperty("--tab-ms", TAB_MS + "ms");
    function apply() {
      sec.classList.toggle("js", mq.matches);
      sec.classList.toggle("tabs", !mq.matches);
      steps.forEach(function (li) {
        if (mq.matches) { li.removeAttribute("role"); li.removeAttribute("tabindex"); li.removeAttribute("aria-selected"); }
        else { li.setAttribute("role", "tab"); li.setAttribute("tabindex", "0"); }
      });
      if (!mq.matches) {
        panels.forEach(function (p) { p.classList.remove("on"); p.style.removeProperty("--lp"); });
        tabShow(tabI);
        return;
      }
      clearTimeout(tabTimer); cancelAnimationFrame(tabRaf); fitStage();
      steps.forEach(function (li) { li.classList.remove("run"); });
      stack(cur); measure(); eased = target; kick();
    }
    steps.forEach(function (li, k) {
      li.addEventListener("keydown", function (e) {
        if (sec.classList.contains("tabs") && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); tabShow(k); }
      });
      li.addEventListener("click", function () {
        if (sec.classList.contains("tabs")) { tabShow(k); return; }
        if (!sec.classList.contains("js")) return;
        var top = track.getBoundingClientRect().top + window.scrollY, total = track.offsetHeight - window.innerHeight;
        window.scrollTo({ top: top + total * (k + 0.55) / N, behavior: reduce ? "auto" : "smooth" });
      });
    });
    window.addEventListener("scroll", measure, { passive: true });
    window.addEventListener("resize", measure);
    if (mq.addEventListener) mq.addEventListener("change", apply); else mq.addListener(apply);
    apply();
  }
  // FAQ: one answer open at a time, opening and closing smoothly
  function faq() {
    var items = Array.prototype.slice.call(document.querySelectorAll(".faq details"));
    if (!items.length) return;
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    items.forEach(function (d) { d.removeAttribute("name"); });   // JS handles exclusivity, so the animation isn't cut short
    function anim(el, from, to, ms, done) {
      if (reduce || !el.animate) { done && done(); return; }
      var a = el.animate([{ height: from + "px", opacity: from ? 1 : 0 }, { height: to + "px", opacity: to ? 1 : 0 }],
                         { duration: ms, easing: "cubic-bezier(.2,.8,.2,1)" });
      a.onfinish = function () { done && done(); };
    }
    function close(d) {
      var b = d.querySelector(".ans");
      if (d._busy) return; d._busy = true;
      anim(b, b.scrollHeight, 0, 280, function () { d.open = false; d._busy = false; });
      if (reduce || !b.animate) { d.open = false; d._busy = false; }
    }
    function open(d) {
      var b = d.querySelector(".ans");
      d.open = true;
      anim(b, 0, b.scrollHeight, 360);
    }
    items.forEach(function (d) {
      d.querySelector("summary").addEventListener("click", function (e) {
        e.preventDefault();
        if (d.open) { close(d); return; }
        items.forEach(function (o) { if (o !== d && o.open) close(o); });
        open(d);
      });
    });
  }
  // "Handles the calls you actually get": tabs play each conversation; auto-advances while on screen, pauses on hover
  function calls() {
    var box = document.querySelector(".calls"), sec = document.getElementById("cases");
    if (!box || !sec) return;
    var tabs = Array.prototype.slice.call(box.querySelectorAll(".ct")), panels = Array.prototype.slice.call(box.querySelectorAll(".cp"));
    var N = tabs.length, mm = function (q) { return window.matchMedia ? window.matchMedia(q) : { matches: false }; };
    var reduce = mm("(prefers-reduced-motion: reduce)").matches, wide = mm("(min-width: 1001px) and (min-height: 700px)");
    var cur = 0, visible = false, hovering = false, timer = null, DUR = 6500, scrolly = false, ticking = false;
    box.classList.add("js");
    // per panel: every timed element with its moment (seconds), and when the scene is complete
    var scenes = panels.map(function (p) {
      var els = Array.prototype.slice.call(p.querySelectorAll(".cm, .bts li, .bts-out")).map(function (el) {
        return { el: el, d: parseFloat(el.style.getPropertyValue("--d")) || 0, typing: el.classList.contains("typing") };
      });
      return { els: els, end: Math.max.apply(null, els.map(function (x) { return x.d; })) + 0.4 };
    });
    function showPanel(i) {
      if (i === cur && panels[i].classList.contains("on")) return;
      cur = i;
      tabs.forEach(function (t, k) { t.setAttribute("aria-selected", String(k === cur)); t.tabIndex = k === cur ? 0 : -1; });
      panels.forEach(function (p, k) { var on = k === cur; p.hidden = !on; p.classList.remove("on"); if (on) { void p.offsetWidth; p.classList.add("on"); } });
    }
    // ----- time-driven (phones, short screens): auto-play, pause on hover -----
    function select(i, focus) {
      showPanel((i + N) % N);
      DUR = Math.round((+tabs[cur].getAttribute("data-dur") || 6.5) * 1000);
      box.style.setProperty("--dur", DUR + "ms");
      box.classList.remove("playing"); void box.offsetWidth;
      if (focus) tabs[cur].focus();
      schedule();
    }
    function schedule() {
      clearTimeout(timer);
      var run = !scrolly && visible && !hovering && !reduce;
      box.classList.toggle("playing", run); box.classList.toggle("paused", !run);
      if (run) timer = setTimeout(function () { select(cur + 1); }, DUR);
    }
    // ----- scroll-driven (large screens): pinned; scrolling plays each conversation, scrolling back rewinds -----
    function pinTop() { return Math.min(70, window.innerHeight - sec.querySelector(".wrap").offsetHeight - 12); }
    function progress() {
      var spacer = sec.offsetHeight - sec.querySelector(".wrap").offsetHeight - parseFloat(getComputedStyle(sec).paddingTop)
        - parseFloat(getComputedStyle(sec).paddingBottom);
      var start = sec.getBoundingClientRect().top + parseFloat(getComputedStyle(sec).paddingTop);
      return Math.min(1, Math.max(0, (pinTop() - start) / (spacer || 1)));
    }
    function paint() {
      ticking = false;
      if (!scrolly) return;
      var g = progress() * N, i = Math.min(N - 1, Math.floor(g)), local = Math.min(1, (g - i) / 0.911);   // the conversation plays over the same scroll as before; the idle end of each call is 10% shorter
      showPanel(i);
      var sc = scenes[i], now = local * sc.end;
      sc.els.forEach(function (x) {
        var on = x.typing ? (now >= x.d && now < x.d + 0.8) : now >= x.d;
        if (x.el.classList.contains("shown") !== on) x.el.classList.toggle("shown", on);
      });
      tabs.forEach(function (t, k) { t.style.setProperty("--p", (k < i ? 100 : k > i ? 0 : Math.round(local * 100)) + "%"); });
    }
    function onScroll() { if (scrolly && !ticking) { ticking = true; requestAnimationFrame(paint); } }
    function mode() {
      scrolly = wide.matches;
      sec.classList.toggle("pin", scrolly); box.classList.toggle("scrolly", scrolly);
      sec.style.setProperty("--segs", N);
      if (scrolly) { sec.style.setProperty("--pin-top", pinTop() + "px"); clearTimeout(timer); box.classList.remove("playing"); paint(); }
      else { scenes.forEach(function (sc) { sc.els.forEach(function (x) { x.el.classList.remove("shown"); }); }); select(cur); }
    }
    tabs.forEach(function (t, k) {
      t.addEventListener("click", function () {
        if (!scrolly) return select(k);
        var spacer = sec.offsetHeight - sec.querySelector(".wrap").offsetHeight - parseFloat(getComputedStyle(sec).paddingTop) - parseFloat(getComputedStyle(sec).paddingBottom);
        var start = sec.getBoundingClientRect().top + window.scrollY + parseFloat(getComputedStyle(sec).paddingTop) - pinTop();
        window.scrollTo({ top: start + spacer * (k + 0.7) / N, behavior: reduce ? "auto" : "smooth" });
      });
      t.addEventListener("keydown", function (e) {
        var d = e.key === "ArrowDown" || e.key === "ArrowRight" ? 1 : e.key === "ArrowUp" || e.key === "ArrowLeft" ? -1 : 0;
        if (d) { e.preventDefault(); tabs[(cur + d + N) % N].click(); tabs[(cur + d + N) % N].focus(); }
      });
    });
    // only a real mouse resting on it pauses the calls; a tap (phones, tablets, device emulation) fires a mouse
    // "enter" with no "leave", which used to pause them for good
    box.addEventListener("pointerenter", function (e) { if (e.pointerType === "mouse") { hovering = true; schedule(); } });
    box.addEventListener("pointerleave", function (e) { if (e.pointerType === "mouse" && hovering) { hovering = false; schedule(); } });
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", mode);
    if (wide.addEventListener) wide.addEventListener("change", mode);
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (es) { visible = es[0].isIntersecting; if (!scrolly) { if (visible) select(cur); else schedule(); } }, { threshold: 0.35 }).observe(box);
    } else visible = true;
    mode();
  }
  // the statement's words brighten one by one as it scrolls through the screen (and dim again going back up)
  function statement() {
    var el = document.querySelector(".stmt");
    if (!el) return;
    var words = Array.prototype.slice.call(el.querySelectorAll(".w")), n = words.length, ticking = false;
    if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    function paint() {
      ticking = false;
      var r = el.getBoundingClientRect(), vh = window.innerHeight;
      var p = Math.min(1, Math.max(0, (vh * 0.88 - r.top) / (vh * 0.55)));   // 0 as it enters, 1 by mid-screen
      words.forEach(function (w, i) {
        var o = 0.16 + 0.84 * Math.min(1, Math.max(0, p * (n + 2) - i));
        w.style.setProperty("--o", o.toFixed(3));
      });
    }
    function onScroll() { if (!ticking) { ticking = true; requestAnimationFrame(paint); } }
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    paint();
  }
  // review options: fade the pieces in once they come into view
  function reveal() {
    var els = document.querySelectorAll("[data-reveal]");
    if (!("IntersectionObserver" in window)) { els.forEach(function (el) { el.classList.add("in"); }); return; }
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); } });
    }, { threshold: 0.3 });
    els.forEach(function (el) { io.observe(el); });
  }
  // diagram: draw a line from each card to the centre, wherever the cards sit
  function hubLines() {
    var hub = document.querySelector(".hub.scatter");
    if (!hub) return;
    var svg = hub.querySelector(".hub-lines"), core = hub.querySelector(".core");
    function draw() {
      var h = hub.getBoundingClientRect();
      if (!h.width) return;
      svg.setAttribute("viewBox", "0 0 " + h.width + " " + h.height);
      var c = core.getBoundingClientRect(), cx = c.left + c.width / 2 - h.left, cy = c.top + c.height / 2 - h.top, d = "";
      hub.querySelectorAll(".node").forEach(function (n) {
        var r = n.getBoundingClientRect();
        if (!r.width || getComputedStyle(n).display === "none") return;
        d += '<path d="M' + (r.left + r.width / 2 - h.left).toFixed(1) + " " + (r.top + r.height / 2 - h.top).toFixed(1) + " L" + cx.toFixed(1) + " " + cy.toFixed(1) + '"/>';
      });
      svg.innerHTML = d;
    }
    draw();
    window.addEventListener("resize", draw);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(draw);
  }
  // phone menu: close it after a tap on one of its links, on Escape, or on a tap outside
  function menu() {
    var m = document.querySelector(".mmenu");
    if (!m) return;
    var sum = m.querySelector("summary");
    function sync() { sum.setAttribute("aria-expanded", String(m.open)); }
    m.addEventListener("toggle", sync); sync();
    m.querySelectorAll(".mm-panel a").forEach(function (a) { a.addEventListener("click", function () { m.open = false; }); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && m.open) { m.open = false; sum.focus(); } });
    document.addEventListener("click", function (e) { if (m.open && !m.contains(e.target)) m.open = false; });
  }
  // sync auth: if visitor is logged in, show "Dashboard" instead of "Sign in"
  function syncAuth() {
    try {
      var t = sessionStorage.getItem("va_imp_token") || localStorage.getItem("va_admin_token");
      var loggedIn = !!(t && (t.indexOf("us_") === 0 || t.indexOf("sk_") === 0));
      document.querySelectorAll("a[href='/login'], a[data-auth-login]").forEach(function (a) {
        a.setAttribute("data-auth-login", "1");
        a.textContent = loggedIn ? "Dashboard" : "Sign in";
        a.href = loggedIn ? "/dashboard" : "/login";
        if (loggedIn) {
          a.classList.remove("ghost");
          a.classList.add("primary");
        } else {
          a.classList.remove("primary");
          a.classList.add("ghost");
        }
      });
      document.querySelectorAll(".nav-cta a[href*='/signup'], .mm-cta a[href*='/signup']").forEach(function (a) {
        a.style.display = loggedIn ? "none" : "";
      });
    } catch (e) {}
  }
  /* "Works on the website you already have": still when every platform fits on one line; when it would
     wrap, one line that runs right to left like a news ticker (two copies, so the loop is seamless). */
  function ticker() {
    var ul = document.querySelector(".logos ul"), sec = document.querySelector(".logos"), lead = sec && sec.querySelector("p");
    if (!ul) return;
    var items = ul.innerHTML, still = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    // when it runs, the line starts with "Works on the website you already have" instead of a row of its own
    var head = lead ? '<li class="tk-lead">' + lead.innerHTML + "</li>" : "";
    function fits() {
      sec.classList.remove("tk-on");
      ul.className = ""; ul.innerHTML = items; ul.style.removeProperty("--tk-dur");
      ul.classList.add("tk-measure");
      var over = ul.scrollWidth > ul.clientWidth + 2;
      ul.classList.remove("tk-measure");
      return !over;
    }
    function apply() {
      if (fits()) return;
      sec.classList.add("tk-on");
      if (still) { ul.classList.add("tk", "tk-still"); ul.innerHTML = head + items; return; }    // no motion wanted: one line you can swipe
      ul.classList.add("tk");
      ul.innerHTML = '<div class="tk-track"><div class="tk-g">' + head + items + '</div><div class="tk-g" aria-hidden="true">' + head + items + "</div></div>";
      var g = ul.querySelector(".tk-g");
      ul.style.setProperty("--tk-dur", Math.max(12, Math.round(g.scrollWidth / 45)) + "s");   // about 45px a second
    }
    var t, w = window.innerWidth;
    window.addEventListener("resize", function () {
      if (window.innerWidth === w) return;                    // phones fire resize on scroll (address bar)
      w = window.innerWidth; clearTimeout(t); t = setTimeout(apply, 150);
    });
    apply();
  }
  function init() { syncAuth(); menu(); bindDemo(); scrollStory(); faq(); calls(); statement(); reveal(); hubLines(); ticker(); }
  window.addEventListener("storage", function (e) { if (e.key === "va_admin_token") syncAuth(); });
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
"""


@router.get("/landing.js", include_in_schema=False)
def landing_js():
    from fastapi.responses import Response
    return Response(LANDING_JS, media_type="application/javascript", headers={"Cache-Control": "public, max-age=300"})
