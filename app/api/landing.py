"""The public home page ("/"): a server-rendered, search-friendly landing page for the platform.

No JavaScript is needed to read it (pricing switches monthly/yearly with CSS). The platform's own demo assistant
(app/demo.py, created automatically) loads on the page so visitors can try it themselves.
Prices come from the live plans (app/billing), so the page never disagrees with checkout.
"""
import html
import json
from datetime import date

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from .. import config

router = APIRouter()
e = html.escape

FEATURES = [
    ("chat", "Answers from your own website",
     "It reads your site, then answers questions about your services, areas, prices and guarantees using only facts you've approved."),
    ("lead", "Leads that are ready to quote",
     "Name, number, postcode, job, property type and how urgent it is, collected naturally and sent to you by email and text."),
    ("cal", "Books inspections for you",
     "Offers your real free times, books the one the customer picks and keeps your calendar in step. No double bookings."),
    ("alert", "Emergencies go straight through",
     "Water coming in? It gives safe, simple advice, takes the details and alerts your on-call number in seconds."),
    ("phone", "Chat, voice and phone",
     "Customers can type, talk, or call from your website, or ring a real phone number that the assistant answers 24/7."),
    ("users", "A person when it matters",
     "Customers can ask for a human at any time. You get an alert, take over the chat yourself, or the call is put through to you."),
]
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
}
FAQ = [
    ("Will it make up prices or promises?",
     "No. It only answers from your approved answers and the facts in your business profile. If it doesn't know, it says so and "
     "offers to have your team call back, and the question lands in your dashboard so you can add the answer once."),
    ("How long does it take to set up?",
     "About ten minutes. Paste your website, check the business profile and starter answers it writes, then add one line of code "
     "to your site (or send it to whoever looks after your website)."),
    ("Does it work with my website?",
     "Yes. It works on WordPress, Wix, Squarespace, Shopify and any site where you can add a script tag. Your colours and logo are "
     "picked up automatically, and it looks right on phones."),
    ("Can customers talk to a real person?",
     "Yes, whenever they ask. You get an instant alert and can take over the chat from your dashboard, or calls are put through to "
     "your phone using your own forwarding rules."),
    ("What happens with emergencies at night?",
     "It recognises leaks and storm damage, gives simple safety advice, takes the details and alerts your on-call number straight away."),
    ("Who can see our customers' conversations?",
     "Only your team. The AI runs on our own servers, so conversations aren't sent to outside AI companies, and we never use one "
     "business's conversations to answer another's customers."),
    ("Is there a contract?",
     "No. Your first 14 days are free. Add a card to start the trial and you won't be charged until it ends. After that you "
     "pay monthly or yearly and can cancel any time from your dashboard."),
]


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
    try:
        from ..billing import plans as P
        return [P.public(P.localise(p, currency)) for p in P.listed()], P.FEATURE_LABELS
    except Exception:     # billing not installed: the page still works without prices
        return [], {}


def _pricing_html(plans, labels):
    if not plans:
        return ""
    cards = []
    for p in plans:
        feats = "".join(f"<li>{_icon('check', 16)}{e(labels.get(f, f))}</li>" for f in p["features"])
        lim = p["limits"]
        extras = []
        if lim.get("messages_per_month") is not None:
            extras.append(f"{lim['messages_per_month']:,} messages a month")
        if lim.get("call_minutes_per_month"):
            extras.append(f"{lim['call_minutes_per_month']:,} call minutes a month")
        if lim.get("seats"):
            extras.append(f"{lim['seats']} user" + ("s" if lim["seats"] != 1 else ""))
        feats += "".join(f"<li class=lim>{_icon('check', 16)}{e(x)}</li>" for x in extras)
        if p["contact_sales"]:
            price = '<div class="price"><b>Custom</b></div>'
            cta = f'<a class="btn ghost" href="mailto:{e(config.SUPPORT_EMAIL)}?subject=Enterprise%20plan">Talk to us</a>'
        else:
            pm, py = p["price"].get("month") or 0, p["price"].get("year") or 0
            price = (f'<div class="price m"><b>{_money(pm, p["currency"])}</b><span>/month</span></div>'
                     f'<div class="price y"><b>{_money(py, p["currency"])}</b><span>/year</span></div>')
            cta = f'<a class="btn {"primary" if p["highlighted"] else "ghost"}" href="/signup">Start free trial</a>'
        cards.append(f'<article class="plan{" hl" if p["highlighted"] else ""}">'
                     f'{"<span class=badge>Most popular</span>" if p["highlighted"] else ""}'
                     f'<h3>{e(p["name"])}</h3><p class="tag">{e(p["tagline"])}</p>{price}{cta}<ul>{feats}</ul></article>')
    return f"""
<section id="pricing" class="sec" aria-labelledby="pricing-h">
  <div class="wrap">
    <p class="eyebrow">Pricing</p>
    <h2 id="pricing-h">Simple plans. Every one starts with a free trial.</h2>
    <p class="sub">Every plan starts with 14 days free. You're only charged when your trial ends, and you can cancel any time.</p>
    <input type="radio" name="bill" id="bill-m" checked><input type="radio" name="bill" id="bill-y">
    <div class="toggle" role="group" aria-label="Billing period"><label for="bill-m">Monthly</label><label for="bill-y">Yearly <em>2 months free</em></label></div>
    <div class="plans">{"".join(cards)}</div>
  </div>
</section>"""


CSS = """
:root{--ink:#0f1b2d;--ink2:#3c4a5c;--mut:#667386;--line:#e4e7ec;--bg:#fbfaf7;--panel:#fff;--soft:#f2f4f8;--blue:#2458d6;--blue2:#1d47ad;--warm:#c4501b;--ok:#1d7a46}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;color:var(--ink);background:var(--bg);-webkit-font-smoothing:antialiased}
a{color:var(--blue)}img,svg{display:block}
.wrap{max-width:1160px;margin:0 auto;padding:0 24px}
.skip{position:absolute;left:-999px}.skip:focus{left:12px;top:12px;background:#fff;padding:8px 12px;z-index:9}
/* nav */
.nav{position:sticky;top:0;z-index:20;background:color-mix(in srgb,var(--bg) 92%,transparent);backdrop-filter:saturate(1.4) blur(8px);border-bottom:1px solid var(--line)}
.nav .wrap{display:flex;align-items:center;justify-content:space-between;height:68px;gap:20px}
.brand{display:flex;align-items:center;gap:10px;font-weight:750;font-size:19px;color:var(--ink);text-decoration:none;letter-spacing:-.01em}
.logo{width:32px;height:32px;border-radius:9px;background:var(--blue);color:#fff;display:grid;place-items:center;font-size:15px;font-weight:700}
.links{display:flex;align-items:center;gap:26px}.links a{color:var(--ink2);text-decoration:none;font-size:15px}.links a:hover{color:var(--ink)}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;font:inherit;font-weight:600;font-size:15px;padding:11px 20px;border-radius:10px;text-decoration:none;border:1px solid transparent;cursor:pointer;transition:background-color .12s,border-color .12s,color .12s}
.btn.primary{background:var(--blue);color:#fff}.btn.primary:hover{background:var(--blue2)}
.btn.ghost{background:var(--panel);color:var(--ink);border-color:var(--line)}.btn.ghost:hover{border-color:#c9ced6;background:#f7f8fa}
.btn.sm{padding:8px 14px;font-size:14px}
.links .btn{color:#fff}.links .login{color:var(--ink2)}
/* hero */
.hero{padding:64px 0 72px}
.hero .wrap{display:grid;grid-template-columns:1.05fr .95fr;gap:56px;align-items:center}
.pill{display:inline-flex;align-items:center;gap:8px;font-size:13.5px;font-weight:600;color:var(--warm);background:#fbeee6;padding:6px 12px;border-radius:999px;margin:0 0 20px}
.pill i{width:7px;height:7px;border-radius:50%;background:var(--warm)}
h1{font-size:clamp(36px,5.2vw,58px);line-height:1.04;letter-spacing:-.035em;margin:0 0 20px;font-weight:780}
h1 span{color:var(--blue)}
.lede{font-size:19px;color:var(--ink2);max-width:540px;margin:0 0 30px}
.ctas{display:flex;gap:12px;flex-wrap:wrap}.ctas .btn{padding:14px 24px;font-size:16px}
.ticks{display:flex;gap:20px;flex-wrap:wrap;margin:22px 0 0;padding:0;list-style:none;color:var(--mut);font-size:14px}
.ticks li{display:flex;gap:6px;align-items:center}.ticks svg{color:var(--ok)}
/* hero visual: a real conversation */
.stage{position:relative}
.chat{background:var(--panel);border:1px solid var(--line);border-radius:18px;box-shadow:0 1px 2px rgba(15,27,45,.04),0 24px 60px -20px rgba(15,27,45,.25);overflow:hidden;max-width:440px;margin-left:auto}
.chat-h{display:flex;align-items:center;gap:10px;padding:14px 18px;background:var(--blue);color:#fff}
.chat-h b{display:block;font-size:15px}.chat-h small{opacity:.85;font-size:12.5px}
.av{width:34px;height:34px;border-radius:50%;background:rgba(255,255,255,.18);display:grid;place-items:center;font-weight:700}
.chat-b{padding:18px;display:flex;flex-direction:column;gap:10px;background:#fff}
.m{max-width:82%;padding:10px 14px;border-radius:16px;font-size:14.5px;line-height:1.45}
.m.c{align-self:flex-end;background:var(--blue);color:#fff;border-bottom-right-radius:5px}
.m.a{align-self:flex-start;background:var(--soft);color:var(--ink);border-bottom-left-radius:5px}
.slots{display:flex;gap:6px;flex-wrap:wrap}.slots span{font-size:13px;border:1px solid #c9d6f5;color:var(--blue);padding:5px 11px;border-radius:999px;background:#fff}
.chat-f{font-size:11.5px;color:var(--mut);text-align:center;padding:10px;border-top:1px solid var(--line)}
.card-lead{position:relative;z-index:2;margin:-26px 0 0 0;width:290px;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px 16px;box-shadow:0 18px 40px -16px rgba(15,27,45,.3);font-size:13.5px}
.card-lead .h{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}
.urg{font-size:11.5px;font-weight:700;color:#b3261e;background:#fbe7e5;padding:2px 8px;border-radius:999px}
.card-lead dl{display:grid;grid-template-columns:auto 1fr;gap:3px 12px;margin:0}.card-lead dt{color:var(--mut)}.card-lead dd{margin:0;font-weight:600}
.card-time{position:absolute;right:-14px;top:-18px;background:var(--ink);color:#fff;font-size:12.5px;font-weight:600;padding:7px 12px;border-radius:999px;box-shadow:0 10px 24px -10px rgba(15,27,45,.5)}
/* sections */
.sec{padding:88px 0}.sec.alt{background:var(--panel);border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.eyebrow{font-size:13px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--blue);margin:0 0 10px}
h2{font-size:clamp(28px,3.6vw,40px);line-height:1.12;letter-spacing:-.025em;margin:0 0 14px;max-width:760px}
.sub{font-size:18px;color:var(--ink2);margin:0 0 40px;max-width:640px}
.problem{display:grid;grid-template-columns:repeat(3,1fr);gap:20px}
.problem div{padding:24px;border-radius:14px;background:var(--bg);border:1px solid var(--line)}
.problem b{display:block;font-size:17px;margin-bottom:6px}.problem p{margin:0;color:var(--ink2)}
.feats{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
.feat{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:26px;transition:border-color .15s,transform .15s}
.feat:hover{border-color:#c9ced6;transform:translateY(-2px)}
.feat .ic{width:44px;height:44px;border-radius:12px;background:#eaf0fd;color:var(--blue);display:grid;place-items:center;margin-bottom:16px}
.feat h3{font-size:18px;margin:0 0 6px;letter-spacing:-.01em}.feat p{margin:0;color:var(--ink2);font-size:15.5px}
.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:28px;counter-reset:s}
.step{position:relative;padding-top:56px}
.step::before{counter-increment:s;content:counter(s);position:absolute;top:0;left:0;width:40px;height:40px;border-radius:50%;background:var(--ink);color:#fff;display:grid;place-items:center;font-weight:700}
.step h3{font-size:19px;margin:0 0 6px}.step p{margin:0;color:var(--ink2)}
.trust{display:grid;grid-template-columns:1fr 1fr;gap:48px;align-items:center}
.trust ul{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:18px}
.trust li{display:flex;gap:14px}.trust li .ic{flex:none;width:40px;height:40px;border-radius:10px;background:#e8f3ec;color:var(--ok);display:grid;place-items:center}
.trust li b{display:block;margin-bottom:2px}.trust li span{color:var(--ink2)}
.answer{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:22px;box-shadow:0 20px 50px -24px rgba(15,27,45,.25)}
.answer .q{font-weight:650;margin:0 0 10px}
.answer .a{background:var(--soft);border-radius:12px;padding:12px 14px;margin:0 0 12px;color:var(--ink2)}
.answer .src{display:flex;gap:8px;flex-wrap:wrap;font-size:12.5px}.answer .src span{background:#e8f3ec;color:var(--ok);padding:3px 10px;border-radius:999px;font-weight:600}
.answer .src span.n{background:var(--soft);color:var(--mut)}
/* demo */
.demo{background:var(--ink);color:#fff;border-radius:24px;padding:56px;display:grid;grid-template-columns:1.2fr .8fr;gap:40px;align-items:center}
.demo h2{color:#fff}.demo p{color:#c6cfdc;font-size:18px;margin:0 0 26px}
.demo .btn.primary{background:#fff;color:var(--ink)}.demo .btn.primary:hover{background:#e9edf4}
.demo .hint{font-size:14px;color:#8fa0b8;margin:14px 0 0}
.demo ul{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:10px}
.demo li{background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.12);border-radius:12px;padding:12px 16px;font-size:15px;color:#e7ecf4}
/* pricing (CSS-only monthly/yearly) */
#bill-m,#bill-y{position:absolute;opacity:0;pointer-events:none}
.toggle{display:inline-flex;background:var(--soft);border-radius:12px;padding:4px;margin:0 0 30px;border:1px solid var(--line)}
.toggle label{padding:8px 18px;border-radius:9px;cursor:pointer;font-weight:600;font-size:14.5px;color:var(--mut)}
.toggle em{font-style:normal;font-size:12px;color:var(--ok);background:#e8f3ec;padding:2px 7px;border-radius:999px;margin-left:4px}
#bill-m:checked~.toggle label[for=bill-m],#bill-y:checked~.toggle label[for=bill-y]{background:var(--panel);color:var(--ink);box-shadow:0 1px 3px rgba(15,27,45,.12)}
#bill-m:focus-visible~.toggle label[for=bill-m],#bill-y:focus-visible~.toggle label[for=bill-y]{outline:3px solid var(--blue)}
.price.y{display:none}#bill-y:checked~.plans .price.y{display:flex}#bill-y:checked~.plans .price.m{display:none}
.plans{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}
.plan{position:relative;background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:26px;display:flex;flex-direction:column}
.plan.hl{border:2px solid var(--blue);box-shadow:0 24px 50px -24px rgba(36,88,214,.45)}
.plan .badge{position:absolute;top:-12px;left:24px;background:var(--blue);color:#fff;font-size:12px;font-weight:700;padding:4px 12px;border-radius:999px}
.plan h3{font-size:20px;margin:0}.plan .tag{color:var(--mut);font-size:14.5px;min-height:46px;margin:6px 0 14px}
.price{display:flex;align-items:baseline;gap:4px;margin-bottom:18px}.price b{font-size:38px;letter-spacing:-.03em}.price span{color:var(--mut)}
.plan ul{list-style:none;margin:20px 0 0;padding:20px 0 0;border-top:1px solid var(--line);display:flex;flex-direction:column;gap:9px;font-size:14.5px}
.plan li{display:flex;gap:8px;align-items:flex-start}.plan li svg{color:var(--ok);margin-top:3px;flex:none}.plan li.lim{color:var(--ink2)}
/* faq */
.faq{max-width:820px}
.faq details{border-bottom:1px solid var(--line);padding:4px 0}
.faq summary{cursor:pointer;list-style:none;display:flex;justify-content:space-between;align-items:center;gap:16px;padding:18px 0;font-weight:650;font-size:17.5px}
.faq summary::-webkit-details-marker{display:none}
.faq summary::after{content:"+";font-size:24px;font-weight:400;color:var(--mut);transition:transform .2s}
.faq details[open] summary::after{transform:rotate(45deg)}
.faq details p{margin:0 0 20px;color:var(--ink2);max-width:720px}
/* final cta + footer */
.final{text-align:center;padding:96px 0}.final h2{margin:0 auto 14px}.final .sub{margin:0 auto 30px}
.final .ctas{justify-content:center}
footer{background:var(--ink);color:#aeb8c7;font-size:14.5px}
footer .wrap{display:grid;grid-template-columns:1.4fr 1fr 1fr;gap:32px;padding:56px 24px 28px}
footer h4{color:#fff;font-size:14px;margin:0 0 12px}footer ul{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:8px}
footer a{color:#aeb8c7;text-decoration:none}footer a:hover{color:#fff}
footer .brand{color:#fff;margin-bottom:12px}
.legal{border-top:1px solid rgba(255,255,255,.1);padding:18px 24px 28px;max-width:1160px;margin:0 auto;display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px;font-size:13px}
:focus-visible{outline:3px solid var(--blue);outline-offset:2px}
@media (max-width:960px){.hero .wrap,.trust,.demo{grid-template-columns:1fr}.chat{margin:0 auto}.feats,.problem,.steps{grid-template-columns:1fr 1fr}
.links a:not(.btn):not(.login){display:none}footer .wrap{grid-template-columns:1fr 1fr}.demo{padding:36px}}
@media (max-width:620px){.wrap{padding:0 18px}.hero{padding:36px 0 64px}.feats,.problem,.steps{grid-template-columns:1fr}.sec{padding:64px 0}
.card-lead{width:auto;margin:14px 0 0}.card-time{right:8px}.links .login{display:none}
footer .wrap{grid-template-columns:1fr}.demo{padding:28px 22px;border-radius:18px}.lede{font-size:17px}}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}.feat{transition:none}}
"""


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
def home(request: Request):
    brand, app, site = config.BRAND_NAME, config.PUBLIC_URL.rstrip("/"), config.BRAND_URL
    plans, labels = _plans(_visitor_currency(request))
    title = f"{brand} · AI receptionist for roofing & guttering businesses"
    desc = (f"{brand} answers your website visitors and callers 24/7, takes leads, books inspections and puts emergencies "
            "straight through to you, for roofing and guttering businesses in the UK and US. 14 days free.")
    offers = [{"@type": "Offer", "name": p["name"], "price": f'{p["price"]["month"] / 100:.2f}',
               "priceCurrency": p["currency"].upper(), "category": "subscription"}
              for p in plans if not p["contact_sales"] and p["price"].get("month")]
    ld = [
        {"@context": "https://schema.org", "@type": "Organization", "name": config.LEGAL_ENTITY, "brand": brand, "url": site,
         "email": config.SUPPORT_EMAIL},
        {"@context": "https://schema.org", "@type": "SoftwareApplication", "name": brand, "applicationCategory": "BusinessApplication",
         "operatingSystem": "Web", "description": desc, "url": app + "/", **({"offers": offers} if offers else {})},
        {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in FAQ]},
    ]
    feats = "".join(f'<article class="feat"><div class="ic">{_icon(i)}</div><h3>{e(t)}</h3><p>{e(d)}</p></article>' for i, t, d in FEATURES)
    faq = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in FAQ)
    from .. import demo
    demo_key = demo.public_key()
    demo_script = (f'<script src="/widget.js" data-agent="{e(demo_key)}" data-no-ping async></script>'
                   '<script src="/landing.js" defer></script>' if demo_key else "")
    demo_cta = ('<button class="btn primary" type="button" data-open-demo>Talk to the assistant</button>'
                '<p class="hint">Or use the chat button in the corner of this page.</p>' if demo_key
                else '<a class="btn primary" href="/signup">Try it on your own website</a>')
    legal_links = "".join(f'<li><a href="/legal/{s}">{e(n)}</a></li>' for s, n in [
        ("terms", "Terms of Service"), ("privacy", "Privacy Policy"), ("cookies", "Cookie Policy"),
        ("data-deletion", "Data Deletion"), ("cancellation-refunds", "Cancellation & Refunds"), ("acceptable-use", "Acceptable Use")])

    page = f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(app)}/">
<meta name="robots" content="index, follow, max-image-preview:large">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{e(brand)}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(app)}/">
<meta property="og:locale" content="en_GB">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{e(title)}">
<meta name="twitter:description" content="{e(desc)}">
<meta name="theme-color" content="#2458d6">
<link rel="icon" href="data:,">
<style>{CSS}</style>
<script type="application/ld+json">{json.dumps(ld)}</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="nav"><div class="wrap">
  <a class="brand" href="/" aria-label="{e(brand)} home"><span class="logo" aria-hidden="true">{e(brand[:1])}</span>{e(brand)}</a>
  <nav class="links" aria-label="Main">
    <a href="#features">Features</a><a href="#how">How it works</a>{'<a href="#pricing">Pricing</a>' if plans else ''}<a href="#faq">FAQ</a>
    <a class="login" href="/login">Log in</a><a class="btn primary sm" href="/signup">Start free trial</a>
  </nav>
</div></header>

<main id="main">
<section class="hero"><div class="wrap">
  <div>
    <h1>The receptionist that <span>never misses</span> a roofing job.</h1>
    <p class="lede">{e(brand)} answers your website chats and calls day and night, using only facts from your own business. It books
    inspections, takes leads that are ready to quote, and puts emergencies straight through to you.</p>
    <div class="ctas"><a class="btn primary" href="/signup">Start your free trial {_icon('arrow', 18)}</a>
      <a class="btn ghost" href="#try" data-open-demo>Talk to it now</a></div>
    <ul class="ticks"><li>{_icon('check', 16)}14 days free</li><li>{_icon('check', 16)}Ready in about 10 minutes</li>
      <li>{_icon('check', 16)}UK and US</li></ul>
  </div>
  <div class="stage" aria-label="Example conversation">
    <span class="card-time">Saturday · 10:41 pm</span>
    <div class="chat">
      <div class="chat-h"><span class="av">H</span><div><b>Hartley Roofing</b><small>Virtual assistant, replies instantly</small></div></div>
      <div class="chat-b">
        <div class="m c">Hi, water's dripping through the bedroom ceiling after the storm. Can someone come out?</div>
        <div class="m a">I'm sorry, that sounds stressful. Please keep away from any wet electrics and put a bucket under the drip. I'm alerting the on-call roofer now. What's your postcode?</div>
        <div class="m c">LS6 2AB</div>
        <div class="m a">Thanks. Sam is on call tonight and will ring you within 30 minutes. Would you also like an inspection booked?</div>
        <div class="slots"><span>Mon 9am</span><span>Mon 2pm</span><span>Tue 11am</span></div>
      </div>
      <div class="chat-f">Virtual assistant · Powered by {e(brand)}</div>
    </div>
    <div class="card-lead" aria-hidden="true">
      <div class="h"><b>New lead sent to you</b><span class="urg">Urgent</span></div>
      <dl><dt>Job</dt><dd>Storm leak, bedroom ceiling</dd><dt>Postcode</dt><dd>LS6 2AB</dd><dt>Alerted</dt><dd>On-call phone · text</dd></dl>
    </div>
  </div>
</div></section>

<section class="sec alt" aria-labelledby="problem-h"><div class="wrap">
  <p class="eyebrow">The problem</p>
  <h2 id="problem-h">You're up a ladder. The phone rings. The job goes to someone else.</h2>
  <p class="sub">Customers with a leak or a quote request contact two or three firms and go with whoever answers first.</p>
  <div class="problem">
    <div><b>Calls you can't take</b><p>On a roof, driving or with a customer, you can't pick up. Most people won't leave a voicemail.</p></div>
    <div><b>Questions out of hours</b><p>Evenings and weekends are when homeowners have time to look, and when nobody's there to answer.</p></div>
    <div><b>Leads with half the details</b><p>"Call me back" with no postcode or job details means more phone tag before you can quote.</p></div>
  </div>
</div></section>

<section id="features" class="sec" aria-labelledby="features-h"><div class="wrap">
  <p class="eyebrow">What it does</p>
  <h2 id="features-h">Everything a great receptionist does, around the clock.</h2>
  <p class="sub">Trained on your own website and the answers you approve, so it talks about your business, not someone else's.</p>
  <div class="feats">{feats}</div>
</div></section>

<section id="how" class="sec alt" aria-labelledby="how-h"><div class="wrap">
  <p class="eyebrow">How it works</p>
  <h2 id="how-h">Live on your website in three steps.</h2>
  <p class="sub">No training sessions and no scripts to write.</p>
  <div class="steps">
    <div class="step"><h3>Paste your website</h3><p>{e(brand)} reads your pages and finds your services, areas, hours, guarantees and prices.</p></div>
    <div class="step"><h3>Check your answers</h3><p>Review the profile and starter answers it writes. Approve them, change anything, and you're in control.</p></div>
    <div class="step"><h3>Add one line to your site</h3><p>Copy the snippet into your website, or send it to whoever looks after it. Done.</p></div>
  </div>
</div></section>

<section class="sec" aria-labelledby="trust-h"><div class="wrap trust">
  <div>
    <p class="eyebrow">Accurate by design</p>
    <h2 id="trust-h">It won't make things up about your business.</h2>
    <ul>
      <li><span class="ic">{_icon('check')}</span><div><b>Only approved answers</b><span>Prices, guarantees and timings come from facts you've confirmed, never guesses.</span></div></li>
      <li><span class="ic">{_icon('shield')}</span><div><b>Knows when to hand over</b><span>Anything it isn't sure about goes to your team, and you can add the answer once.</span></div></li>
      <li><span class="ic">{_icon('lock')}</span><div><b>Private AI</b><span>The AI runs on our own servers. Your customers' conversations aren't sent to outside AI companies.</span></div></li>
    </ul>
  </div>
  <div class="answer" aria-hidden="true">
    <p class="q">"Do you give a guarantee on new roofs?"</p>
    <p class="a">Yes. New roofs come with a 10-year workmanship guarantee, plus the manufacturer's guarantee on materials.</p>
    <div class="src"><span>Approved answer</span><span>From your profile</span><span class="n">0.2 s</span></div>
  </div>
</div></section>

<section id="try" class="sec" aria-labelledby="try-h"><div class="wrap">
  <div class="demo">
    <div>
      <h2 id="try-h">Ask it something a customer would.</h2>
      <p>Chat or talk to a live assistant set up for a demo roofing company. Try asking about prices, a leak, or booking an inspection.</p>
      {demo_cta}
    </div>
    <ul aria-label="Things to try">
      <li>"How much is gutter cleaning?"</li><li>"Water is coming through my ceiling"</li>
      <li>"Do you cover Harrogate?"</li><li>"Can I book an inspection next week?"</li>
    </ul>
  </div>
</div></section>

{_pricing_html(plans, labels)}

<section id="faq" class="sec alt" aria-labelledby="faq-h"><div class="wrap">
  <p class="eyebrow">Questions</p>
  <h2 id="faq-h">Frequently asked questions</h2>
  <div class="faq">{faq}</div>
</div></section>

<section class="final" aria-labelledby="final-h"><div class="wrap">
  <h2 id="final-h">Stop losing jobs to missed calls.</h2>
  <p class="sub">Set up your AI receptionist in about ten minutes. Free for 14 days.</p>
  <div class="ctas"><a class="btn primary" href="/signup">Start your free trial {_icon('arrow', 18)}</a>
    <a class="btn ghost" href="mailto:{e(config.SUPPORT_EMAIL)}">Talk to us</a></div>
</div></section>
</main>

<footer>
  <div class="wrap">
    <div><a class="brand" href="/"><span class="logo" aria-hidden="true">{e(brand[:1])}</span>{e(brand)}</a>
      <p>The AI receptionist for roofing and guttering businesses in the UK and US.</p></div>
    <div><h4>Product</h4><ul><li><a href="#features">Features</a></li><li><a href="#how">How it works</a></li>
      {'<li><a href="#pricing">Pricing</a></li>' if plans else ''}<li><a href="/login">Log in</a></li><li><a href="/signup">Start free trial</a></li></ul></div>
    <div><h4>Legal</h4><ul>{legal_links}</ul></div>
  </div>
  <div class="legal"><span>© {date.today().year} {e(config.LEGAL_ENTITY)}. All rights reserved.</span><a href="mailto:{e(config.SUPPORT_EMAIL)}">{e(config.SUPPORT_EMAIL)}</a></div>
</footer>
{demo_script}
</body>
</html>"""
    return HTMLResponse(page, headers={"Vary": "Accept-Language, CF-IPCountry"})   # prices differ by country


LANDING_JS = """(function () {
  function bind() {
    document.querySelectorAll("[data-open-demo]").forEach(function (b) {
      b.addEventListener("click", function (e) {
        if (window.VoiceAgent && window.VoiceAgent.open) { e.preventDefault(); window.VoiceAgent.open(); }
      });
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", bind); else bind();
})();
"""


@router.get("/landing.js", include_in_schema=False)
def landing_js():
    from fastapi.responses import Response
    return Response(LANDING_JS, media_type="application/javascript", headers={"Cache-Control": "public, max-age=300"})
