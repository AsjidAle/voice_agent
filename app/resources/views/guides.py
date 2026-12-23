"""HTML rendering helpers and screen builders for guides, industries, compare, about, FAQ, blog, and 404."""
import html
import json
import re

from app.resources import render_template
from app.resources.css import guides_css, nav_css
from app.resources.views import landing as landing_view

e = html.escape


def _nav_links():
    return (
        '<a href="/#features">Product</a><a href="/industries">Industries</a>'
        '<a href="/blog">Blog</a><a href="/#pricing">Pricing</a><a href="/careers">Careers</a>'
    )


def _build_header(v, home_nav):
    if home_nav:
        return landing_view.site_nav(v["brand"], base="/")
    return (
        '<header class="top"><div class="wrap">\n'
        f'<a class="brand" href="/" aria-label="{e(v["brand"])} home">'
        f'<span class="logo" aria-hidden="true">{landing_view.LOGO_SVG}</span>{e(v["brand"])}</a>\n'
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
    *,
    v: dict,
    path: str,
    title: str,
    description: str,
    kicker: str,
    h1: str,
    sub: str | None,
    body: str,
    crumbs: list[tuple[str, str]],
    ld: list,
    updated=None,
    home_updated_year: int,
    industries: dict,
    industry_order: list[str],
    widget_html: str,
    og_type: str = "website",
    reading: bool = False,
    status: int = 200,
    minutes: int | None = None,
    index: bool = True,
    plain: bool = False,
    home_nav: bool = True,
):
    url = f"{v['app']}{path}"
    full = title if v["brand"] in title else f"{title} | {v['brand']}"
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
    head_class = "phead phead-industries" if path == "/industries" else "phead"
    main_html = body if plain else (
        f'<section class="{head_class}"><div class="wrap">\n'
        f'<nav class="crumbs" aria-label="Breadcrumb">{crumbs_html}</nav>\n'
        f'<p class="kicker">{e(kicker)}</p>\n<h1>{e(h1)}</h1>\n{sub_html}{acts}\n{meta}\n'
        f'</div></section>\n<div class="wrap page">\n{body}\n</div>'
    )
    footer_industries = "".join(
        f'<a href="/ai-receptionist-for-{s}">AI receptionist for {e(industries[s]["name"].lower())}</a>'
        for s in industry_order
    )

    html_doc = render_template(
        "layout.html",
        {
            "FULL_TITLE": e(full),
            "DESCRIPTION": e(description),
            "HEAD_INDEX": _build_head_index(url, v, status, index),
            "OG_TYPE": og_type,
            "BRAND": e(v["brand"]),
            "URL": e(url),
            "APP": e(v["app"]),
            "CSS": guides_css(),
            "NAV_CSS": nav_css() if home_nav else "",
            "LD_JSON": json.dumps(ld),
            "BODY_CLASS": ' class="rd"' if reading else "",
            "HEADER": _build_header(v, home_nav),
            "MAIN_HTML": main_html,
            "LOGO_SVG": landing_view.LOGO_SVG,
            "COPYRIGHT_YEAR": str((updated.year if updated else home_updated_year)),
            "ENTITY": e(v["entity"]),
            "NAV_LINKS": _nav_links(),
            "SUPPORT": e(v["support"]),
            "FOOTER_INDUSTRIES": footer_industries,
            "NAV_JS": '<script src="/site/nav.js" defer></script>' if home_nav else "",
            "WIDGET_HTML": widget_html,
        },
    ).rstrip("\n")
    return html_doc, status


def render_plans_table(usd, gbp_by_id, has_enterprise, money_fn):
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
        uk = gbp_by_id.get(p["id"])
        uk_price = money_fn(uk["price"]["month"], "gbp") + " a month" if uk else "–"
        us_price = f"{money_fn(p['price']['month'], 'usd')} a month"
        rows.append(
            f"<tr><td>{e(p['name'])}</td><td>{us_price}</td><td>{uk_price}</td>"
            f"<td>{e(p.get('tagline') or '')}{incl_text}</td></tr>"
        )

    if has_enterprise:
        rows.append(
            "<tr><td>Enterprise</td><td>Priced around your branches</td>"
            "<td>Priced around your branches</td><td>Several locations, custom limits, invoicing</td></tr>"
        )

    return (
        '<table class="cmp"><thead><tr><th>Plan</th><th>US</th><th>UK</th><th>What it\'s for</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table><p class="meta">Prices exclude sales tax and VAT. Current prices are '
        'always on our <a href="/#pricing">pricing section</a>.</p>'
    )


def render_faq_section(items, heading="Frequently asked questions"):
    if not items:
        return ""
    rows = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in items)
    return f"<h2>{e(heading)}</h2>{rows}"


def render_cta(brand: str, roofing: bool = False, here: str = "", *, show_button: bool = True,
               say_own_website: bool = True) -> str:
    if roofing:
        return (
            f'<section class="ctab"><div><h2>Talk to homeowners while they’re comparing quotes</h2><p>{e(brand)} checks '
            'the job and ZIP code, then helps homeowners reach your team or book an inspection. '
            '<a href="/ai-receptionist-for-roofers">See how it works for roofers</a>.</p></div>'
            '<a class="btn primary" href="/signup">Get started</a></section>'
        )

    guide = "/blog/what-is-an-ai-receptionist"
    intro = (
        f' New to this? Read <a href="{guide}">what an AI receptionist is and how it works</a>.'
        if here != guide
        else ""
    )
    website = "your own website" if say_own_website else "your website"
    button = '<a class="btn primary" href="/signup">Get started</a>' if show_button else ""
    return (
        f'<section class="ctab"><div><h2>Talk to visitors before they leave</h2><p>Try {e(brand)} with {website}. '
        f'See how the AI answers a customer’s first question and helps them reach your team.{intro}</p></div>{button}</section>'
    )


def render_cards(items):
    cls = "cards c3" if len(items) % 3 == 0 and len(items) % 4 != 0 else "cards"
    links = "".join(f'<a href="{u}"><b>{e(t)}</b><span>{e(d)}</span></a>' for u, t, d in items)
    return f'<div class="{cls}">{links}</div>'


def render_related(items):
    return f'<section class="related"><h2>Keep reading</h2>{render_cards(items)}</section>'


def render_guides_for(items):
    if not items:
        return ""
    return f"<h2>Guides for you</h2>{render_cards(items)}"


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


def render_reading(inner, brand: str) -> str:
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
    mobile = ""
    side = (
        f'<div class="sidecta"><b>Never miss another inquiry</b><p>{e(brand)} answers your calls and website chats from '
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


def render_industries_body(brand: str, cards_items: list) -> str:
    cards = render_cards(cards_items)
    return (
        f'<article><p class="lead">A homeowner may need an urgent repair. A salon client may just need a time slot. '
        f'See how {e(brand)} handles those requests by chat or call and when your team can step in.</p>{cards}</article>'
        f'{render_cta(brand, show_button=False, say_own_website=False)}'
    )


def render_industry_inner(
    *,
    brand: str,
    plural: str,
    missed_pairs: list,
    handles: list,
    convo: list,
    urgent: str,
    extra_html: str,
    steps: list,
    faq_pairs: list,
    guides_items: list,
) -> str:
    missed = "".join(f'<div class="it"><b>{e(t)}</b>{e(d)}</div>' for t, d in missed_pairs)
    handles_html = "".join(f"<li>{e(x)}</li>" for x in handles)
    convo_html = "".join(f'<p class="{w}">{e(x)}</p>' for w, x in convo)
    steps_html = "".join(f"<li><b>{e(t)}.</b> {e(d)}</li>" for t, d in steps)
    faq_html = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in faq_pairs)
    return f"""
<h2>The calls {e(plural)} miss</h2><div class="two">{missed}</div>
<h2>What {e(brand)} handles for {e(plural)}</h2><ul class="ticks">{handles_html}</ul>
<h2>What it sounds like</h2><div class="convo" aria-label="Example conversation">{convo_html}</div>
<h2>Urgent jobs reach you right away</h2><p>{e(urgent)}</p>
{extra_html}
<h2>Live in about ten minutes</h2><ol class="steps">{steps_html}</ol>
<h2>Questions {e(plural)} ask us</h2>{faq_html}
{render_guides_for(guides_items)}"""


def render_compare_inner(*, lead: str, left: str, right: str, rows_data: list, body_html: str, faq_html: str) -> str:
    rows = "".join(f"<tr><td>{e(a)}</td><td>{e(b)}</td><td>{e(c)}</td></tr>" for a, b, c in rows_data)
    return f"""
<p class="lead">{e(lead)}</p>
<h2>At a glance</h2>
<table class="cmp"><thead><tr><th></th><th>{e(left)}</th><th>{e(right.capitalize())}</th></tr></thead><tbody>{rows}</tbody></table>
{body_html}{faq_html}"""


def render_about_inner(
    *,
    brand: str,
    site_url: str,
    definition: str,
    operator: str,
    hello_email: str,
    social_profiles: list,
) -> str:
    b = e(brand)
    profiles = "".join(
        f'<li><a href="{e(u)}" rel="me">{e(u.split("//", 1)[-1])}</a></li>'
        for u in social_profiles
    )
    operator_row = ""
    return f"""
<p class="lead">{e(definition)}</p>
<h2>Why we built {b}</h2>
<p>When someone asks for a quote, the time between their question and your reply gives them a chance to call a competitor.
With {b}, they can start a chat or a voice call while they’re still on your site. The AI asks about the job.
Your team can join the chat or take the call when a customer needs a person.</p>
<p>Give {b} your website address and it drafts answers from your pages. Review them, add anything missing and install the widget.
You can also forward missed calls from your existing business number to the same assistant. When your team is busy,
it can take a callback request or book an appointment on your connected calendar.</p>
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
<tr><th>What it is</th><td>AI website chat and voice widget with live handoff and business phone answering</td></tr>
<tr><th>Website</th><td><a href="{e(site_url)}/">{e(site_url.split("//", 1)[-1])}</a></td></tr>
<tr><th>Built for</th><td>Roofing companies first; also plumbers, electricians, HVAC companies, dental practices and salons</td></tr>
<tr><th>Answers</th><td>Phone calls, website chat and voice calls in the browser</td></tr>
<tr><th>Where</th><td>Businesses in the United States and the United Kingdom, in English</td></tr>
<tr><th>Launched</th><td>2026</td></tr>
{operator_row}
<tr><th>Contact</th><td><a href="mailto:{e(hello_email)}">{e(hello_email)}</a></td></tr>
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
<p>{b}'s only website is {e(site_url.split("//", 1)[-1])}. Its official profiles elsewhere:</p>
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


def render_faq_inner(brand: str, grouped_faqs: list[tuple[str, list[tuple[str, str]]]]) -> str:
    blocks = []
    for heading, items in grouped_faqs:
        rows = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in items)
        blocks.append(f"<h2>{e(heading)}</h2>{rows}")
    return (
        f'<p class="lead">Direct answers about how {e(brand)} answers phone calls and website chats, quotes from '
        f'your approved prices, forwards urgent jobs, and protects customer privacy.</p>{"".join(blocks)}'
    )


def render_blog_body(brand: str, sections_data: list[tuple[str, list]]) -> str:
    sections = [f"<h2>{e(heading)}</h2>{render_cards(items)}" for heading, items in sections_data]
    return (
        '<article><p class="lead">Practical guides for roofing companies first: answering every inquiry, booking more '
        f'inspections and winning more jobs while the crew is on the roof. The wider home-service guides follow.</p>'
        f'{"".join(sections)}</article>{render_cta(brand)}'
    )


def render_not_found_body(cards_items: list) -> str:
    return (
        '<article><p class="lead">That page doesn\'t exist, or it has moved. Try the <a href="/">home page</a>, the '
        f'<a href="/blog">blog</a> or one of these.</p>{render_cards(cards_items)}</article>'
    )
