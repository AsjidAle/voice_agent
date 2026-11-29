"""Search pages: one per industry (/ai-receptionist-for-<slug>), comparison guides (/compare/...) and the blog (/blog/...).

Server-rendered HTML with the landing page's look (pages.CSS), structured data for search engines (Article, FAQPage,
BreadcrumbList) and links between them, so search engines find and understand every page. Words: app/seo_content.py.
"""
import html
import json

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

from .. import config, seo_content as sc
from .landing import LOGO_SVG, site_widget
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
/* reading pages (an industry, a comparison, a post): one centred column on wide screens, heading lined up with it */
.rd .phead .wrap,.rd .page{max-width:1120px;margin-left:auto;margin-right:auto}
.rd .page article>*{max-width:none}
@media (min-width:1101px){.rd .page .cards.c3{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media (max-width:620px){.page .cards,.page .cards.c3{grid-template-columns:1fr}}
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


def _nav_links():
    return ('<a href="/#features">Product</a><a href="/industries">Industries</a><a href="/blog">Blog</a>'
            '<a href="/#pricing">Pricing</a>')


def layout(path, title, description, kicker, h1, sub, body, crumbs, ld_extra=(), updated=None, og_type="website", reading=False):
    v = _v()
    url = f"{v['app']}{path}"
    full = title if v["brand"] in title else f"{title} | {v['brand']}"
    ld = [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": f"{v['app']}{u}"} for i, (n, u) in enumerate(crumbs)]}]
    ld += list(ld_extra)
    crumbs_html = " › ".join(f'<a href="{u}">{e(n)}</a>' for n, u in crumbs[:-1]) + f" › {e(crumbs[-1][0])}"
    acts = ('<div class="acts"><a class="btn primary" href="/signup">Get started</a>'
            '<a class="btn ghost" href="/#pricing">See pricing</a></div>') if sub is not None else ""
    return HTMLResponse(f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(full)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{e(url)}">
<meta name="robots" content="index, follow, max-image-preview:large">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{e(v['brand'])}">
<meta property="og:title" content="{e(full)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{e(url)}">
<meta property="og:image" content="{e(v['app'])}/site/og.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{e(v['app'])}/site/og.png">
<meta name="theme-color" content="#060b1d">
<link rel="icon" href="/site/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/site/favicon-96.png" sizes="96x96" type="image/png"><link rel="icon" href="/site/favicon-192.png" sizes="192x192" type="image/png"><link rel="apple-touch-icon" href="/site/apple-touch-icon.png">
<style>{CSS}</style>
<script type="application/ld+json">{json.dumps(ld)}</script>
</head>
<body{' class="rd"' if reading else ''}>
<header class="top"><div class="wrap">
<a class="brand" href="/" aria-label="{e(v['brand'])} home"><span class="logo" aria-hidden="true">{LOGO_SVG}</span>{e(v['brand'])}</a>
<nav class="links" aria-label="Main">{_nav_links()}</nav>
<div class="cta"><a class="btn ghost" href="/login">Sign in</a><a class="btn primary" href="/signup">Get started</a></div>
</div></header>
<main>
<section class="phead"><div class="wrap">
<nav class="crumbs" aria-label="Breadcrumb">{crumbs_html}</nav>
<p class="kicker">{e(kicker)}</p>
<h1>{e(h1)}</h1>
{f'<p class="sub">{e(sub)}</p>' if sub else ''}{acts}
{f'<p class="meta">Updated {updated.day} {updated.strftime("%B %Y")}</p>' if updated and sub is None else ''}
</div></section>
<div class="wrap page">
{body}
</div>
</main>
<footer>
<div class="wrap row"><div class="left"><a class="brand" href="/"><span class="logo" aria-hidden="true">{LOGO_SVG}</span>{e(v['brand'])}</a>
<span>© {(updated or sc.HOME_UPDATED).year} {e(v['entity'])}. All rights reserved.</span></div>
<nav aria-label="Footer">{_nav_links()}<a href="/compare/ai-receptionist-vs-answering-service">Compare</a><a href="mailto:{e(v['support'])}">Contact</a></nav></div>
<div class="wrap legal">{"".join(f'<a href="/ai-receptionist-for-{s}">AI receptionist for {e(sc.INDUSTRIES[s]["name"].lower())}</a>' for s in sc.INDUSTRY_ORDER)}<a href="/legal">Legal</a></div>
</footer>
{site_widget()}
</body>
</html>""")


def _cta(v):
    return (f'<section class="ctab"><div><h2>Never miss another enquiry</h2><p>Set {e(v["brand"])} up and test it free. '
            'Go live with 30% off your first month. Cancel any time.</p></div>'
            '<a class="btn primary" href="/signup">Get started</a></section>')


def _cards(items):
    # rows of 4 unless the count splits evenly into rows of 3 (6 -> 3+3; 7 -> 4+3; 8 -> 4+4)
    cls = "cards c3" if len(items) % 3 == 0 and len(items) % 4 != 0 else "cards"
    return f'<div class="{cls}">' + "".join(f'<a href="{u}"><b>{e(t)}</b><span>{e(d)}</span></a>' for u, t, d in items) + "</div>"


def _related(v, exclude=None):
    items = [(f"/ai-receptionist-for-{s}", sc.INDUSTRIES[s]["title"], _t(sc.INDUSTRIES[s]["kicker"], v))
             for s in sc.INDUSTRY_ORDER if s != exclude][:3]
    items.append((f"/compare/{sc.COMPARE_ORDER[0]}", sc.COMPARE[sc.COMPARE_ORDER[0]]["short"], "An honest comparison"))
    return f'<section class="related"><h2>Keep reading</h2>{_cards(items)}</section>'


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
    faq = "".join(f"<details><summary>{e(q)}</summary><p>{e(_t(a, v))}</p></details>" for q, a in p["faq"])
    plural = p["name"].lower()
    body = f"""<article>
<h2>The calls {e(plural)} miss</h2><div class="two">{missed}</div>
<h2>What {e(v['brand'])} handles for {e(plural)}</h2><ul class="ticks">{handles}</ul>
<h2>What it sounds like</h2><div class="convo" aria-label="Example conversation">{convo}</div>
<h2>Urgent jobs reach you straight away</h2><p>{e(_t(p['urgent'], v))}</p>
<h2>Live in about ten minutes</h2><ol class="steps">{steps}</ol>
<h2>Questions {e(plural)} ask us</h2>{faq}
</article>{_cta(v)}{_related(v, slug)}"""
    ld = [{"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": _t(a, v)}} for q, a in p["faq"]]},
          {"@context": "https://schema.org", "@type": "Service", "name": p["title"], "serviceType": "AI receptionist",
           "provider": {"@type": "Organization", "name": v["brand"], "url": v["site"]}, "areaServed": ["GB", "US"],
           "description": _t(p["description"], v), "url": f"{v['app']}/ai-receptionist-for-{slug}"}]
    return layout(f"/ai-receptionist-for-{slug}", f"{p['title']} · 24/7 answering | {v['brand']}",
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
    body = f"""<article>
<p class="lead">{e(_t(p['lead'], v))}</p>
<h2>At a glance</h2>
<table class="cmp"><thead><tr><th></th><th>{e(left)}</th><th>{e(right.capitalize())}</th></tr></thead><tbody>{rows}</tbody></table>
{_t(p['body'], v)}
</article>{_cta(v)}{_related(v)}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": p["title"], "description": _t(p["description"], v),
           "dateModified": p["updated"].isoformat(), "datePublished": p["updated"].isoformat(),
           "author": {"@type": "Organization", "name": v["brand"]},
           "publisher": {"@type": "Organization", "name": v["brand"], "logo": {"@type": "ImageObject", "url": f"{v['app']}/site/reyoz-mark-512.png"}},
           "mainEntityOfPage": f"{v['app']}/compare/{slug}"}]
    return layout(f"/compare/{slug}", p["title"], _t(p["description"], v), "Compare", p["title"], None, body,
                  [("Home", "/"), ("Blog", "/blog"), (p["short"], f"/compare/{slug}")], ld, p["updated"], "article", reading=True)


# ---------- blog ----------

@router.get("/blog", response_class=HTMLResponse, include_in_schema=False)
def blog():
    v = _v()
    items = [(f"/blog/{s}", sc.POSTS[s]["title"], _t(sc.POSTS[s]["description"], v)) for s in sc.POST_ORDER]
    items += [(f"/compare/{s}", sc.COMPARE[s]["title"], _t(sc.COMPARE[s]["description"], v)) for s in sc.COMPARE_ORDER]
    body = f'<article><p class="lead">Practical guides for busy local businesses: answering every enquiry, winning more jobs and getting time back.</p>{_cards(items)}</article>{_cta(v)}'
    return layout("/blog", f"Blog: guides for busy local businesses | {v['brand']}",
                  "Practical guides on missed calls, after-hours enquiries, website chat and turning visitors into booked jobs.",
                  "Blog", "Guides for busy local businesses", None, body, [("Home", "/"), ("Blog", "/blog")], updated=sc.HOME_UPDATED)


@router.get("/blog/{slug}", response_class=HTMLResponse, include_in_schema=False)
def post(slug: str):
    p = sc.POSTS.get(slug)
    if not p:
        raise HTTPException(404, "Not found")
    v = _v()
    body = f"<article>{_t(p['body'], v)}</article>{_cta(v)}{_related(v)}"
    ld = [{"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"], "description": _t(p["description"], v),
           "datePublished": p["date"].isoformat(), "dateModified": p["date"].isoformat(),
           "author": {"@type": "Organization", "name": v["brand"]},
           "publisher": {"@type": "Organization", "name": v["brand"], "logo": {"@type": "ImageObject", "url": f"{v['app']}/site/reyoz-mark-512.png"}},
           "image": f"{v['app']}/site/og.png", "mainEntityOfPage": f"{v['app']}/blog/{slug}"}]
    return layout(f"/blog/{slug}", p["title"], _t(p["description"], v), "Blog", p["title"], None, body,
                  [("Home", "/"), ("Blog", "/blog"), (p["title"], f"/blog/{slug}")], ld, p["date"], "article", reading=True)


def all_urls():
    """[(path, lastmod date, changefreq, priority)] for the sitemap and IndexNow."""
    out = [("/industries", sc.HOME_UPDATED, "monthly", "0.8")]
    out += [(f"/ai-receptionist-for-{s}", sc.INDUSTRIES[s]["updated"], "monthly", "0.9") for s in sc.INDUSTRY_ORDER]
    out += [(f"/compare/{s}", sc.COMPARE[s]["updated"], "monthly", "0.7") for s in sc.COMPARE_ORDER]
    out += [("/blog", max(sc.POSTS[s]["date"] for s in sc.POST_ORDER), "weekly", "0.7")]
    out += [(f"/blog/{s}", sc.POSTS[s]["date"], "monthly", "0.6") for s in sc.POST_ORDER]
    return out
