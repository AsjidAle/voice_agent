"""Search pages: one per industry (/ai-receptionist-for-<slug>), comparison guides (/compare/...) and the blog (/blog/...).

Server-rendered HTML with the landing page's look (pages.CSS), structured data for search engines (Article, FAQPage,
BreadcrumbList) and links between them, so search engines find and understand every page. Words: app/seo_content.py.
"""
import html
import json
import re

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

from .. import config, seo_content as sc
from .landing import LOGO_SVG, NAV_CSS, site_nav, site_widget
from .pages import CSS as BASE_CSS

router = APIRouter()
e = html.escape

CSS = BASE_CSS + """
.phead .sub{font-size:clamp(17px,1.6vw,20px);color:var(--ink2);max-width:760px;margin:0 0 24px;line-height:1.6}
.phead .acts{display:flex;gap:12px;flex-wrap:wrap}.phead .acts .btn{font-size:15px;padding:12px 22px}
.page{padding-top:clamp(36px,4vw,56px);padding-bottom:clamp(64px,7vw,104px);display:grid;gap:28px}
.page article{max-width:none}.page article>*{max-width:860px}
/* card grids use the full width: 4 a row on big screens (3 when the count divides into rows of 3), then 2, then 1 */
.page .cards{max-width:none!important;grid-template-columns:repeat(4,minmax(0,1fr))}
.page .cards.c3{grid-template-columns:repeat(3,minmax(0,1fr))}
@media (max-width:1100px){.page .cards,.page .cards.c3{grid-template-columns:repeat(2,minmax(0,1fr))}}
/* no box round the words on these pages: they sit on the page, so the text gets the width (most of all on a phone) */
.page article{padding:0;border:0;border-radius:0;background:none}
/* reading pages (an industry, a comparison, a post): the words, and beside them a sticky "On this page" and a sign-up box */
/* the home page's width: full width with the header's side padding (content lines up with the logo); from 1800px wide
   the header, the page and the footer are centered together at 1680px, as on the home page */
@media (min-width:1800px){.wrap,.nav .wrap{max-width:1680px;margin-left:auto;margin-right:auto}}
.rd .phead h1{max-width:920px;font-size:clamp(31px,3.4vw,50px);line-height:1.1}
.rd .phead .sub{max-width:760px}
@media (min-width:1101px){.rd .page .cards.c3{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media (max-width:620px){.page .cards,.page .cards.c3{grid-template-columns:1fr}}
/* laptops: the words, and one column beside them ("On this page" and the sign-up box); big screens: "On this page" on
   the left, the words in the middle, the sign-up box on the right, so the width is used and the lines stay readable */
.rdg{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:clamp(40px,4vw,72px);align-items:start}
.rtoc{display:none}.rtoc .in{position:sticky;top:96px}
@media (min-width:1360px){.rdg:not(.notoc){grid-template-columns:230px minmax(0,1fr) 300px}.rdg:not(.notoc) .rtoc{display:block}
 .rdg:not(.notoc) .rside .toc{display:none}}
.rdg article{font-size:17px;line-height:1.75}
.rd .rdg article>*{max-width:800px}
.rdg article .lead{font-size:19.5px;line-height:1.6;color:var(--ink);margin:0 0 8px}
.rdg article p{margin:0 0 18px}
.rdg article h2{font-size:clamp(22px,2vw,27px);line-height:1.25;letter-spacing:-.015em;margin:52px 0 14px;scroll-margin-top:96px}
.rdg article>h2:first-child,.rdg article>.tocm+h2{margin-top:0}
.rdg article h3{font-size:19px;margin:30px 0 8px}
.rdg .two{grid-template-columns:repeat(auto-fit,minmax(210px,1fr))}.rdg .two .it{font-size:15.5px;line-height:1.6}
.rdg article li{margin:8px 0}
.rdg article ul,.rdg article ol{margin:0 0 20px}
.rd .rdg article .cards{grid-template-columns:repeat(2,minmax(0,1fr));max-width:none!important}
.rside .in{position:sticky;top:96px;display:grid;gap:22px}
.toc h2{font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:var(--mut);margin:0 0 10px;font-weight:600}
.toc ol{list-style:none;margin:0;padding:0;border-left:1px solid var(--line)}
.toc li{margin:0}.toc a{display:block;padding:6px 14px;margin-left:-1px;border-left:2px solid transparent;color:var(--ink2);text-decoration:none;font-size:14px;line-height:1.45}
.toc a:hover{color:#fff;border-left-color:#3b82f6}
.sidecta{padding:20px;border-radius:16px;border:1px solid rgba(96,165,250,.3);background:radial-gradient(300px 120px at 0 0,rgba(59,130,246,.18),transparent),#0a1129}
.sidecta b{display:block;color:#fff;font-size:16px;margin-bottom:6px}.sidecta p{margin:0 0 14px;font-size:14px;color:var(--ink2);line-height:1.55}
.sidecta .btn{font-size:14px;padding:10px 18px}
.rdg details.tocm{display:none;border:1px solid var(--line);border-radius:14px;padding:12px 16px;margin:0 0 26px;background:rgba(255,255,255,.02)}
.tocm ol{list-style:none;margin:10px 0 0;padding:0}.tocm li{margin:0}.tocm a{display:block;padding:7px 0;color:var(--ink2);text-decoration:none;font-size:15px;border-top:1px solid var(--line)}
@media (max-width:1000px){.rdg{grid-template-columns:1fr}.rside,.rtoc{display:none!important}.rdg details.tocm{display:block}}
@media (max-width:620px){.wrap{padding-left:20px;padding-right:20px}.rdg article{font-size:16.5px}.rdg article .lead{font-size:18px}
 .rd .rdg article .cards{grid-template-columns:1fr}.rdg article h2{margin-top:42px}
 .rd .phead{padding-top:32px}
 .rdg .cmp thead{display:none}.rdg .cmp,.rdg .cmp tbody,.rdg .cmp tr,.rdg .cmp td{display:block;width:auto}
 .rdg .cmp tr{padding:14px 0;border-bottom:1px solid var(--line)}.rdg .cmp td{border:0;padding:3px 0}
 .rdg .cmp td:first-child{width:auto;font-size:16px;margin-bottom:4px}
 .rdg .cmp td[data-label]:not(:first-child)::before{content:attr(data-label);display:block;font-size:11.5px;letter-spacing:.08em;
  text-transform:uppercase;color:var(--mut);font-weight:600}}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px;max-width:none!important;margin:16px 0}
.two .it{padding:20px;border:1px solid var(--line);border-radius:14px;background:rgba(255,255,255,.02)}
.two .it b{display:block;color:#fff;margin-bottom:6px}
.ticks{list-style:none;padding:0;columns:2;column-gap:28px}.ticks li{break-inside:avoid;padding-left:26px;position:relative;margin:8px 0}
.ticks li::before{content:"";position:absolute;left:2px;top:.55em;width:10px;height:6px;border-left:2px solid #4ade80;border-bottom:2px solid #4ade80;transform:rotate(-45deg)}
.convo{display:flex;flex-direction:column;gap:10px;padding:20px;border:1px solid var(--line);border-radius:16px;background:#0a1129;max-width:640px!important}
.convo p{margin:0;padding:10px 14px;border-radius:14px;max-width:85%;font-size:15px;line-height:1.5}
.convo .c{align-self:flex-end;background:#2563eb;color:#fff;border-bottom-right-radius:4px}
.convo .a{align-self:flex-start;background:rgba(255,255,255,.06);color:var(--ink);border-bottom-left-radius:4px}
.steps{counter-reset:s;list-style:none;padding:0}.steps li{counter-increment:s;padding-left:46px;position:relative;margin:14px 0}
.steps li::before{content:counter(s);position:absolute;left:0;top:0;width:30px;height:30px;border-radius:50%;background:rgba(59,130,246,.18);color:#7fb0ff;display:grid;place-items:center;font-weight:700;font-size:14px}
.steps b{color:#fff}
details{border-bottom:1px solid var(--line);padding:14px 0}details summary{cursor:pointer;color:#fff;font-weight:600;list-style:none}
details summary::-webkit-details-marker{display:none}details summary::after{content:"+";float:right;color:var(--mut)}details[open] summary::after{content:"–"}
details p{margin:10px 0 0}
.ctab{display:flex;align-items:center;justify-content:space-between;gap:20px;flex-wrap:wrap;padding:clamp(22px,3vw,34px);border-radius:20px;
 border:1px solid rgba(96,165,250,.3);background:radial-gradient(600px 200px at 0 0,rgba(59,130,246,.18),transparent),#0a1129}
.ctab h2{margin:0 0 6px;color:#fff;font-size:24px}.ctab p{margin:0;color:var(--ink2)}.ctab .btn{font-size:15px;padding:12px 22px}
.cmp{width:100%;max-width:none!important}.cmp td:first-child{color:#fff;font-weight:600;width:22%}
.related h2{font-size:14px;letter-spacing:.12em;text-transform:uppercase;color:var(--mut);margin:0 0 12px}
.related .cards{margin-top:0}
.meta{color:var(--mut);font-size:14.5px;margin:0}
@media (max-width:700px){.ticks{columns:1}.convo p{max-width:95%}}
"""


def _v():
    return {"brand": config.BRAND_NAME, "app": config.PUBLIC_URL.rstrip("/"), "site": config.BRAND_URL,
            "entity": config.LEGAL_ENTITY, "support": config.SUPPORT_EMAIL}


def _t(text, v):
    return text.replace("{brand}", v["brand"])


# ---------- live prices for the articles: never typed into the words, so they can't go out of date ----------

def _plans():
    """-> {"usd": [...], "gbp": [...]} listed plans from the landing snapshot (no database query per view)."""
    from .. import site_snapshot
    return {cur: site_snapshot.plans_for(cur)[0] for cur in ("usd", "gbp")}


def _priced(plans):
    return [p for p in plans if not p.get("contact_sales") and (p.get("price") or {}).get("month")]


def _plans_table():
    from .landing import _money
    ps = _plans()
    usd, gbp = _priced(ps["usd"]), {p["id"]: p for p in _priced(ps["gbp"])}
    if not usd:
        return '<p>See the current prices in our <a href="/#pricing">pricing section</a>.</p>'
    rows = []
    for p in usd:
        lim = p.get("limits") or {}
        incl = [f"{lim['messages_per_month']:,} messages a month" if lim.get("messages_per_month") else "",
                f"{lim['call_minutes_per_month']:,} call minutes a month" if lim.get("call_minutes_per_month") else ""]
        uk = gbp.get(p["id"])
        rows.append(f"<tr><td>{e(p['name'])}</td><td>{_money(p['price']['month'], 'usd')} a month</td>"
                    f"<td>{_money(uk['price']['month'], 'gbp') + ' a month' if uk else '–'}</td>"
                    f"<td>{e(p.get('tagline') or '')}{(' (' + ', '.join(x for x in incl if x) + ')') if any(incl) else ''}</td></tr>")
    if any(p.get("contact_sales") for p in ps["usd"]):
        rows.append("<tr><td>Enterprise</td><td>Priced around your branches</td><td>Priced around your branches</td>"
                    "<td>Several locations, custom limits, invoicing</td></tr>")
    return ('<table class="cmp"><thead><tr><th>Plan</th><th>US</th><th>UK</th><th>What it\'s for</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table><p class="meta">Prices exclude sales tax and VAT. Current prices are '
            'always on our <a href="/#pricing">pricing section</a>.</p>')


def _price_from():
    from .landing import _money
    ps = _plans()
    usd, gbp = _priced(ps["usd"]), _priced(ps["gbp"])
    if not usd:
        return 'a fixed monthly price (see <a href="/#pricing">pricing</a>)'
    lo = min(p["price"]["month"] for p in usd)
    uk = f" (£ prices in the UK, from {_money(min(p['price']['month'] for p in gbp), 'gbp')})" if gbp else ""
    return f"from {_money(lo, 'usd')} a month{uk}"


def _body(text, v):
    """An article's words with {brand} and, only where used, the live prices and the first-month offer."""
    out = _t(text, v)
    if "{plans_table}" in out:
        out = out.replace("{plans_table}", _plans_table())
    if "{price_from}" in out:
        out = out.replace("{price_from}", _price_from())
    if "{intro}" in out:
        from ..billing import plans as P
        out = out.replace("{intro}", str(P.INTRO_OFFER.get("value") or 30))
    return out


def _nav_links():
    return ('<a href="/#features">Product</a><a href="/industries">Industries</a><a href="/blog">Blog</a>'
            '<a href="/#pricing">Pricing</a>')


def layout(path, title, description, kicker, h1, sub, body, crumbs, ld_extra=(), updated=None, og_type="website", reading=False,
           status=200, minutes=None, index=True, plain=False, home_nav=True):
    """plain: the page draws its own hero and sections (careers); `body` is the whole of <main>.
    home_nav: the home page's header (landing.site_nav) in place of this one."""
    v = _v()
    url = f"{v['app']}{path}"
    head_index = (f'<link rel="canonical" href="{e(url)}">\n'
                  f'<link rel="alternate" type="text/markdown" title="{e(v["brand"])} AI crawler guide (llms.txt)" href="/llms.txt">\n'
                  f'<link rel="alternate" type="text/markdown" title="{e(v["brand"])} full FAQ and guides (llms-full.txt)" href="/llms-full.txt">\n'
                  '<meta name="robots" content="index, follow, max-image-preview:large">'
                  if status == 200 and index else '<meta name="robots" content="noindex">')
    full = title if v["brand"] in title else f"{title} | {v['brand']}"
    ld = [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": f"{v['app']}{u}"} for i, (n, u) in enumerate(crumbs)]}]
    ld += list(ld_extra)
    crumbs_html = " › ".join(f'<a href="{u}">{e(n)}</a>' for n, u in crumbs[:-1]) + f" › {e(crumbs[-1][0])}"
    acts = ('<div class="acts"><a class="btn primary" href="/signup">Get started</a>'
            '<a class="btn ghost" href="/#pricing">See pricing</a></div>') if sub is not None else ""
    meta = (f'<p class="meta">Updated {updated.day} {updated.strftime("%B %Y")}{f" · {minutes} min read" if minutes else ""}</p>'
            if updated and sub is None else "")
    sub_html = f'<p class="sub">{e(sub)}</p>' if sub else ""
    header = site_nav(v["brand"], base="/") if home_nav else (
        '<header class="top"><div class="wrap">\n'
        f'<a class="brand" href="/" aria-label="{e(v["brand"])} home"><span class="logo" aria-hidden="true">{LOGO_SVG}</span>{e(v["brand"])}</a>\n'
        f'<nav class="links" aria-label="Main">{_nav_links()}</nav>\n'
        '<div class="cta"><a class="btn ghost" href="/login">Sign in</a><a class="btn primary" href="/signup">Get started</a></div>\n'
        '</div></header>')
    main_html = body if plain else (
        f'<section class="phead"><div class="wrap">\n<nav class="crumbs" aria-label="Breadcrumb">{crumbs_html}</nav>\n'
        f'<p class="kicker">{e(kicker)}</p>\n<h1>{e(h1)}</h1>\n{sub_html}{acts}\n{meta}\n'
        f'</div></section>\n<div class="wrap page">\n{body}\n</div>')
    return HTMLResponse(f"""<!doctype html>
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
<style>{CSS}{NAV_CSS if home_nav else ""}</style>
<script type="application/ld+json">{json.dumps(ld)}</script>
</head>
<body{' class="rd"' if reading else ''}>
{header}
<main>
{main_html}
</main>
<footer>
<div class="wrap row"><div class="left"><a class="brand" href="/"><span class="logo" aria-hidden="true">{LOGO_SVG}</span>{e(v['brand'])}</a>
<span>© {(updated or sc.HOME_UPDATED).year} {e(v['entity'])}. All rights reserved.</span></div>
<nav aria-label="Footer"><a href="/about">About</a>{_nav_links()}<a href="/compare/ai-receptionist-vs-answering-service">Compare</a><a href="/faq">FAQ</a><a href="/careers">Careers</a><a href="mailto:{e(v['support'])}">Contact</a></nav></div>
<div class="wrap legal">{"".join(f'<a href="/ai-receptionist-for-{s}">AI receptionist for {e(sc.INDUSTRIES[s]["name"].lower())}</a>' for s in sc.INDUSTRY_ORDER)}<a href="/llms.txt">llms.txt</a><a href="/legal">Legal</a></div>
</footer>
{'<script src="/site/nav.js" defer></script>' if home_nav else ""}
{site_widget()}
</body>
</html>""", status_code=status)


def _faq_ld(items, v):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": _body(q, v), "acceptedAnswer": {"@type": "Answer", "text": _body(a, v)}} for q, a in items]}


def _faq_section(items, v, heading="Frequently asked questions"):
    if not items:
        return "", None
    rows = "".join(f"<details><summary>{e(_body(q, v))}</summary><p>{e(_body(a, v))}</p></details>" for q, a in items)
    return f"<h2>{e(heading)}</h2>{rows}", _faq_ld(items, v)


def _cta(v, roofing=False, here=""):
    if roofing:     # roofing articles all point at the one page meant to rank for roofing searches
        return (f'<section class="ctab"><div><h2>An AI receptionist for roofers</h2><p>{e(v["brand"])} answers your calls and '
                'website chats 24/7, quotes your prices, books inspections and puts active leaks through to you. '
                '<a href="/ai-receptionist-for-roofers">See how the AI receptionist and answering service for roofers works</a>.</p></div>'
                '<a class="btn primary" href="/signup">Get started</a></section>')
    guide = "/blog/what-is-an-ai-receptionist"     # every other page points new readers at the one guide meant to rank for it
    intro = (f' New to this? Read <a href="{guide}">what an AI receptionist is and how it works</a>.' if here != guide else "")
    return (f'<section class="ctab"><div><h2>Never miss another inquiry</h2><p>Set {e(v["brand"])} up and test it free. '
            f'Go live with 30% off your first month. Cancel any time.{intro}</p></div>'
            '<a class="btn primary" href="/signup">Get started</a></section>')


def _cards(items):
    # rows of 4 unless the count splits evenly into rows of 3 (6 -> 3+3; 7 -> 4+3; 8 -> 4+4)
    cls = "cards c3" if len(items) % 3 == 0 and len(items) % 4 != 0 else "cards"
    return f'<div class="{cls}">' + "".join(f'<a href="{u}"><b>{e(t)}</b><span>{e(d)}</span></a>' for u, t, d in items) + "</div>"


def _card(ref, v):
    """'blog/<slug>', 'compare/<slug>' or 'industry/<slug>' -> (url, title, description) for a card."""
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
    """Up to 4 cards: the page's own related articles first, then industries and a comparison to fill the row."""
    items = [_card(r, v) for r in (refs or [])][:4]
    fill = [(f"/ai-receptionist-for-{s}", sc.INDUSTRIES[s]["title"], _t(sc.INDUSTRIES[s]["kicker"], v))
            for s in sc.INDUSTRY_ORDER if s != exclude]
    fill.append((f"/compare/{sc.COMPARE_ORDER[0]}", sc.COMPARE[sc.COMPARE_ORDER[0]]["short"], "An honest comparison"))
    for it in fill:
        if len(items) >= 4:
            break
        if all(it[0] != x[0] for x in items):
            items.append(it)
    return f'<section class="related"><h2>Keep reading</h2>{_cards(items)}</section>'


def _words(html_text):
    return len(re.sub(r"<[^>]+>", " ", html_text).split())


def _minutes(html_text):
    """Reading time at about 220 words a minute (shown next to the date)."""
    return max(1, round(_words(html_text) / 220))


def _anchor(text, used):
    a = re.sub(r"[^a-z0-9]+", "-", html.unescape(re.sub(r"<[^>]+>", "", text)).lower()).strip("-")[:60].strip("-") or "section"
    base, n = a, 2
    while a in used:
        a, n = f"{base}-{n}", n + 1
    used.add(a)
    return a


def _labelled(m):
    """A table's cells carry their column's name, so on a phone each row stacks as a small card ('US: $99 a month')."""
    t = m.group(0)
    heads = [re.sub(r"<[^>]+>", "", h).strip() for h in re.findall(r"<th[^>]*>(.*?)</th>", t, re.S)]

    def row(r):
        i = iter(range(len(heads) or 99))
        return re.sub(r"<td>", lambda _: (lambda k: f'<td data-label="{e(heads[k])}">' if k < len(heads) and heads[k] else "<td>")(next(i)),
                      r.group(0))
    return re.sub(r"<tr>.*?</tr>", row, t, flags=re.S)


def _reading(inner, v):
    """An article and its column: every <h2> gets an id (so search results can link straight to a section) and is listed
    under "On this page", beside the words on a big screen and folded up above them on a phone, with a sign-up box."""
    used, toc = set(), []

    def tag(m):
        a = _anchor(m.group(1), used)
        toc.append((a, re.sub(r"<[^>]+>", "", m.group(1))))
        return f'<h2 id="{a}">{m.group(1)}</h2>'
    inner = re.sub(r"<h2>(.*?)</h2>", tag, inner, flags=re.S)
    inner = re.sub(r'<table class="cmp">.*?</table>', _labelled, inner, flags=re.S)
    items = "".join(f'<li><a href="#{a}">{t}</a></li>' for a, t in toc)
    mobile = f'<details class="tocm"><summary>On this page</summary><ol>{items}</ol></details>' if len(toc) > 2 else ""
    side = (f'<nav class="toc" aria-label="On this page"><h2>On this page</h2><ol>{items}</ol></nav>' if len(toc) > 2 else "")
    side += (f'<div class="sidecta"><b>Never miss another inquiry</b><p>{e(v["brand"])} answers your calls and website chats from '
             'your own prices, books the job and sends you every lead. Set it up and test it free.</p>'
             '<a class="btn primary" href="/signup">Get started</a></div>')
    left = (f'<aside class="rtoc" aria-label="On this page"><div class="in"><nav class="toc"><h2>On this page</h2><ol>{items}</ol>'
            '</nav></div></aside>') if len(toc) > 2 else ""
    return (f'<div class="rdg{"" if left else " notoc"}">{left}<article>{mobile}{inner}</article>'
            f'<aside class="rside" aria-label="On this page and sign up"><div class="in">{side}</div></aside></div>')


def _guides_for(v, refs):
    """Industry pages: the articles written for that trade (a short list of links under the FAQ)."""
    if not refs:
        return ""
    return f'<h2>Guides for you</h2>{_cards([_card(r, v) for r in refs])}'


# ---------- industries ----------

@router.get("/industries", response_class=HTMLResponse, include_in_schema=False)
def industries():
    v = _v()
    cards = _cards([(f"/ai-receptionist-for-{s}", sc.INDUSTRIES[s]["title"], _t(sc.INDUSTRIES[s]["description"], v))
                    for s in sc.INDUSTRY_ORDER])
    body = f'<article><p class="lead">{e(v["brand"])} answers calls and website chats for local businesses. Pick your trade to see what it handles for you.</p>{cards}</article>{_cta(v)}'
    return layout("/industries", f"AI receptionist by industry | {v['brand']}",
                  f"How {v['brand']}'s AI receptionist and 24/7 answering service works for roofers, plumbers, electricians, "
                  "HVAC companies, dental practices and salons.",
                  "Industries", "An AI receptionist for your trade", None, body, [("Home", "/"), ("Industries", "/industries")],
                  updated=sc.HOME_UPDATED)


@router.get("/ai-receptionist-for-{slug}", response_class=HTMLResponse, include_in_schema=False)
def industry(slug: str):
    p = sc.INDUSTRIES.get(slug)
    if not p:
        raise HTTPException(404, "Not found")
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
    ld = [{"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": _body(q, v), "acceptedAnswer": {"@type": "Answer", "text": _body(a, v)}} for q, a in p["faq"]]},
          {"@context": "https://schema.org", "@type": "Service", "name": p["title"], "serviceType": "AI receptionist",
           "provider": {"@type": "Organization", "@id": f"{v['site']}/#organization", "name": v["brand"], "url": v["site"]},
           "audience": {"@type": "BusinessAudience", "audienceType": _t(p["kicker"], v)}, "areaServed": ["GB", "US"],
           "description": _t(p["description"], v), "url": f"{v['app']}/ai-receptionist-for-{slug}"}]
    suffix = " · 24/7 answering" if len(p["title"]) <= 36 else ""     # long names: keep the tab title short enough to show in full
    return layout(f"/ai-receptionist-for-{slug}", f"{p.get('seo_title') or p['title'] + suffix} | {v['brand']}",
                  _t(p["description"], v), _t(p["kicker"], v), p["title"], _t(p["lead"], v), body,
                  [("Home", "/"), ("Industries", "/industries"), (p["name"], f"/ai-receptionist-for-{slug}")], ld, p["updated"], reading=True)


# ---------- comparisons ----------

@router.get("/compare/{slug}", response_class=HTMLResponse, include_in_schema=False)
def compare(slug: str):
    p = sc.COMPARE.get(slug)
    if not p:
        raise HTTPException(404, "Not found")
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
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": p["title"], "description": _t(p["description"], v),
           "dateModified": p["updated"].isoformat(), "datePublished": p.get("published", p["updated"]).isoformat(),
           "author": {"@type": "Organization", "@id": f"{v['site']}/#organization", "name": v["brand"], "url": v["site"]},
           "publisher": {"@type": "Organization", "@id": f"{v['site']}/#organization", "name": v["brand"], "logo": {"@type": "ImageObject", "url": f"{v['app']}/site/reyoz-mark-512.png"}},
           "mainEntityOfPage": f"{v['app']}/compare/{slug}"}]
    if faq_ld:
        ld.append(faq_ld)
    return layout(f"/compare/{slug}", p.get("seo_title", p["title"]), _t(p["description"], v), "Compare", p["title"], None, body,
                  [("Home", "/"), ("Blog", "/blog"), (p["short"], f"/compare/{slug}")], ld, p["updated"], "article", reading=True,
                  minutes=_minutes(inner))


# ---------- about: what the brand is, in one place ----------

@router.get("/about", response_class=HTMLResponse, include_in_schema=False)
def about_page():
    """Who and what {brand} is, stated plainly: the page search engines and AI answers can quote when someone searches the
    name. Same facts as the home page's structured data (landing.organization_ld) and /llms.txt."""
    from .landing import organization_ld
    v = _v()
    b = e(v["brand"])
    profiles = "".join(f'<li><a href="{e(u)}" rel="me">{e(u.split("//", 1)[-1])}</a></li>' for u in config.SOCIAL_PROFILES)
    operator = (config.LEGAL_OPERATOR or "").strip()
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
{f'<tr><th>Operated by</th><td>{e(operator)}</td></tr>' if operator else ''}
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
    org = organization_ld()
    ld = [{"@context": "https://schema.org", "@type": "AboutPage", "name": f"About {v['brand']}", "url": f"{v['app']}/about",
           "description": config.BRAND_DEFINITION, "mainEntity": {"@id": org["@id"]}, "inLanguage": "en-US"}, org]
    return layout("/about", f"About {v['brand']}: the AI receptionist for roofing companies", config.BRAND_DEFINITION,
                  "About", f"About {v['brand']}", None, body, [("Home", "/"), ("About", "/about")], ld, sc.HOME_UPDATED, reading=True)


# ---------- FAQ hub ----------

@router.get("/faq", response_class=HTMLResponse, include_in_schema=False)
def faq_page():
    """Dedicated FAQ hub structured for homeowners, trade businesses, search engines, and AI crawlers."""
    from .landing import FAQ as HOME_FAQ
    v = _v()
    all_faqs = []
    seen_q = set()
    blocks = []
    for heading, items in [("General questions", HOME_FAQ)] + list(getattr(sc, "SITE_FAQS", [])):
        clean_items = []
        for q, a in items:
            if q.lower() not in seen_q:
                seen_q.add(q.lower())
                clean_items.append((q, a))
                all_faqs.append((q, a))
        if clean_items:
            rows = "".join(f"<details><summary>{e(_body(q, v))}</summary><p>{e(_body(a, v))}</p></details>" for q, a in clean_items)
            blocks.append(f"<h2>{e(heading)}</h2>{rows}")
    inner = (f'<p class="lead">Direct answers about how {e(v["brand"])} answers phone calls and website chats, quotes from '
             f'your approved prices, forwards urgent jobs, and protects customer privacy.</p>{"".join(blocks)}')
    body = _reading(inner, v) + _cta(v) + _related(v, refs=["blog/what-is-an-ai-receptionist", "industry/roofers", "blog/roofing-answering-service-faq", "blog/how-roofers-get-more-leads"])
    ld = [_faq_ld(all_faqs, v)]
    return layout("/faq", f"Frequently asked questions | {v['brand']}",
                  f"Answers to common questions about {v['brand']}'s AI receptionist: pricing, accuracy, call forwarding, emergencies, calendar bookings, setup and data privacy.",
                  "FAQ", f"Frequently asked questions about {v['brand']}", None, body, [("Home", "/"), ("FAQ", "/faq")],
                  ld, sc.HOME_UPDATED, reading=True)


# ---------- blog ----------

@router.get("/blog", response_class=HTMLResponse, include_in_schema=False)
def blog():
    v = _v()
    sections = []
    for key, heading in sc.TOPICS:
        items = [(f"/blog/{s}", sc.POSTS[s]["title"], _t(sc.POSTS[s]["description"], v))
                 for s in sc.POST_ORDER if sc.POSTS[s].get("topic", "leads") == key]
        if items:
            sections.append(f"<h2>{e(heading)}</h2>{_cards(items)}")
    cmp = [(f"/compare/{s}", sc.COMPARE[s]["title"], _t(sc.COMPARE[s]["description"], v)) for s in sc.COMPARE_ORDER]
    sections.append(f"<h2>Comparisons &amp; FAQ</h2>{_cards(cmp + [('/faq', 'Frequently asked questions', 'Direct answers on pricing, accuracy, call forwarding, setup and GDPR privacy.')])}")
    body = (f'<article><p class="lead">Practical guides for roofing companies first: answering every inquiry, booking more '
            f'inspections and winning more jobs while the crew is on the roof. The wider home-service guides follow.</p>{"".join(sections)}</article>{_cta(v)}')
    return layout("/blog", f"Roofing AI receptionist guides | {v['brand']}",
                  "AI receptionist and roofing answering service guides: missed calls, storm-season leads, inspections, pricing, "
                  "website chat and customer questions for roofing companies.",
                  "Blog", "Guides for busy local businesses", None, body, [("Home", "/"), ("Blog", "/blog")], updated=_blog_updated())


def _post_updated(p):
    return p.get("updated") or p["date"]


def _blog_updated():
    return max([_post_updated(sc.POSTS[s]) for s in sc.POST_ORDER] + [sc.COMPARE[s]["updated"] for s in sc.COMPARE_ORDER] + [sc.HOME_UPDATED])


@router.get("/blog/{slug}", response_class=HTMLResponse, include_in_schema=False)
def post(slug: str):
    p = sc.POSTS.get(slug)
    if not p:
        raise HTTPException(404, "Not found")
    v = _v()
    faq_html, faq_ld = _faq_section(p.get("faq") or [], v)
    if p.get("faq_groups"):     # a question hub: each group under its own heading, one FAQPage for them all
        faq_html = "".join(_faq_section(items, v, heading)[0] for heading, items in p["faq_groups"]) + faq_html
        faq_ld = _faq_ld(sc.post_faqs(p), v)
    inner = _body(p['body'], v) + faq_html
    body = _reading(inner, v) + _cta(v, roofing=p["topic"] == "roofing", here=f"/blog/{slug}") + _related(v, refs=p.get('related'))
    ld = [{"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"], "description": _t(p["description"], v),
           "datePublished": p["date"].isoformat(), "dateModified": _post_updated(p).isoformat(),
           "author": {"@type": "Organization", "@id": f"{v['site']}/#organization", "name": v["brand"], "url": v["site"]},
           "publisher": {"@type": "Organization", "@id": f"{v['site']}/#organization", "name": v["brand"], "logo": {"@type": "ImageObject", "url": f"{v['app']}/site/reyoz-mark-512.png"}},
           "image": f"{v['app']}/site/og.png", "mainEntityOfPage": f"{v['app']}/blog/{slug}", "wordCount": _words(inner),
           "articleSection": dict(sc.TOPICS).get(p.get("topic"), "Guides"), "inLanguage": "en"}]
    if faq_ld:
        ld.append(faq_ld)
    return layout(f"/blog/{slug}", p.get("seo_title", p["title"]), _t(p["description"], v), "Blog", p["title"], None, body,
                  [("Home", "/"), ("Blog", "/blog"), (p["title"], f"/blog/{slug}")], ld, _post_updated(p), "article", reading=True,
                  minutes=_minutes(inner))


def not_found_page():
    """The 404 for a page address (not the API): a real page with a way on, instead of a line of JSON."""
    v = _v()
    featured = ["what-is-an-ai-receptionist", "roofing-answering-service-faq"]
    items = [_card(f"blog/{s}", v) for s in featured]
    items.append(("/ai-receptionist-for-roofers", sc.INDUSTRIES["roofers"]["title"], sc.INDUSTRIES["roofers"]["kicker"]))
    body = (f'<article><p class="lead">That page doesn\'t exist, or it has moved. Try the <a href="/">home page</a>, the '
            f'<a href="/blog">blog</a> or one of these.</p>{_cards(items)}</article>')
    return layout("/404", f"Page not found | {v['brand']}", "This page doesn't exist.", "404", "Page not found", None, body,
                  [("Home", "/"), ("Page not found", "/404")], status=404)


CORE_PILLAR_SLUGS = {
    "what-is-an-ai-receptionist", "best-ai-receptionist-small-business", "ai-receptionist-cost",
    "ai-receptionist-comparison-2026", "cheapest-vs-best-value-ai-receptionist",
    "ai-powered-receptionist-guide", "ai-receptionist-software-for-small-business",
    "ai-receptionist-roi-calculator-guide", "keep-your-business-number-ai-receptionist",
    "ai-receptionist-features", "ai-receptionist-glossary",
}


def all_urls():
    """[(path, lastmod date, changefreq, priority)] for the sitemap and IndexNow."""
    out = [("/about", sc.HOME_UPDATED, "monthly", "0.8"),
           ("/industries", sc.HOME_UPDATED, "monthly", "0.8"),
           ("/faq", sc.HOME_UPDATED, "weekly", "0.8")]
    out += [(f"/ai-receptionist-for-{s}", sc.INDUSTRIES[s]["updated"], "monthly", "1.0" if s == "roofers" else "0.9") for s in sc.INDUSTRY_ORDER]
    out += [(f"/compare/{s}", sc.COMPARE[s]["updated"], "monthly", "0.8") for s in sc.COMPARE_ORDER]
    out += [("/blog", _blog_updated(), "weekly", "0.8")]
    out += [(f"/blog/{s}", _post_updated(sc.POSTS[s]), "monthly",
             "0.9" if s in CORE_PILLAR_SLUGS else ("0.8" if sc.POSTS[s].get("topic") == "roofing" else "0.6"))
            for s in sc.POST_ORDER]
    return out
