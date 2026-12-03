#!/usr/bin/env python3
"""Builds the demo roofer websites used to test Reyoz like a customer would: one static website per business,
served at https://<slug>.reyoz.com. See test-sites/README.md.

    python3 test-sites/build.py            -> test-sites/public/<slug>/ for every business in test-sites/sites/

Each business is one file in sites/ (a SITE dict). The Reyoz install code and verification tag for each business go
in widget/<slug>.html, pasted as copied from the dashboard; they are added to every page. No dependencies: plain Python 3."""
import html
import importlib.util
import json
import pathlib
import shutil

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "public"
DOMAIN = "reyoz.com"
YEAR = 2026
esc = html.escape


# ---------- loading ----------

def load_sites():
    sites = []
    for f in sorted((ROOT / "sites").glob("*.py")):
        spec = importlib.util.spec_from_file_location(f.stem, f)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        sites.append(mod.SITE)
    return sites


def load_codes():
    """widget/<slug>.html: the verification tag and the install code as copied from Website widget -> Install.
    A <meta ...> line goes in each page's <head>; everything else goes at the end of each page's <body>."""
    codes = {}
    for f in sorted((ROOT / "widget").glob("*.html")):
        lines = [ln.strip() for ln in f.read_text(encoding="utf-8").splitlines()]
        lines = [ln for ln in lines if ln and not ln.startswith("<!--")]
        codes[f.stem] = {"meta": "\n".join(ln for ln in lines if ln.lower().startswith("<meta")),
                         "snippet": "\n".join(ln for ln in lines if not ln.lower().startswith("<meta"))}
    return codes


# ---------- pieces ----------

def logo_svg(s, size=34):
    return (f'<svg class="logo-mark" width="{size}" height="{size}" viewBox="0 0 40 40" aria-hidden="true">'
            f'<rect width="40" height="40" rx="9" fill="var(--brand)"/>'
            f'<path d="M7 22 20 10l13 12" fill="none" stroke="#fff" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="M12 21v10h16V21" fill="none" stroke="var(--accent)" stroke-width="3" stroke-linejoin="round"/></svg>')


def house_svg():
    return ('<svg class="hero-art" viewBox="0 0 420 300" aria-hidden="true">'
            '<rect x="0" y="262" width="420" height="38" rx="6" fill="var(--ground)"/>'
            '<path d="M70 150 210 40l140 110" fill="var(--roof)" stroke="var(--roof-edge)" stroke-width="8" stroke-linejoin="round"/>'
            '<path d="M70 150 210 40l140 110z" fill="url(#shingles)" opacity=".35"/>'
            '<rect x="96" y="146" width="228" height="118" fill="var(--wall)"/>'
            '<rect x="186" y="190" width="48" height="74" rx="3" fill="var(--brand-dark)"/>'
            '<rect x="120" y="176" width="44" height="38" rx="3" fill="var(--window)"/>'
            '<rect x="256" y="176" width="44" height="38" rx="3" fill="var(--window)"/>'
            '<rect x="268" y="60" width="26" height="52" fill="var(--brand-dark)"/>'
            '<path d="M62 152h296" stroke="var(--accent)" stroke-width="7" stroke-linecap="round"/>'
            '<path d="M352 152v104" stroke="var(--accent)" stroke-width="6" stroke-linecap="round"/>'
            '<defs><pattern id="shingles" width="22" height="12" patternUnits="userSpaceOnUse">'
            '<path d="M0 12h22M11 0v12" stroke="#000" stroke-width="1.4"/></pattern></defs></svg>')


def tel(number):
    digits = "".join(c for c in number if c.isdigit() or c == "+")
    return digits


def nav_pages(s):
    """(path, label) in menu order."""
    items = [("", "Home"), ("services/", "Services")]
    items += [(p["path"], p["nav"]) for p in s.get("pages", []) if p.get("nav")]
    items.append(("areas/", "Areas we cover" if s["region"] == "uk" else "Service areas"))
    if s.get("pricing"):
        items.append(("pricing/", "Prices" if s["region"] == "uk" else "Pricing"))
    items += [("about/", "About"), ("faq/", "FAQ"), ("contact/", "Contact")]
    return items


def hours_table(s):
    rows = "".join(f"<tr><th scope=\"row\">{esc(d)}</th><td>{esc(h)}</td></tr>" for d, h in s["hours"])
    return f'<table class="hours"><tbody>{rows}</tbody></table>'


def json_ld(s):
    a = s["address"]
    data = {"@context": "https://schema.org", "@type": "RoofingContractor", "name": s["name"],
            "url": f"https://{s['slug']}.{DOMAIN}/", "telephone": s["phone"], "email": s["email"],
            "address": {"@type": "PostalAddress", "streetAddress": a["street"], "addressLocality": a["city"],
                        "addressRegion": a["region"], "postalCode": a["postcode"],
                        "addressCountry": "GB" if s["region"] == "uk" else "US"},
            "areaServed": [n for group in s["areas"]["groups"].values() for n in group][:20],
            "openingHours": s.get("opening_hours_spec", [])}
    if s.get("price_range"):
        data["priceRange"] = s["price_range"]
    return f'<script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script>'


def page(s, codes, path, title, body, description=None):
    url = f"https://{s['slug']}.{DOMAIN}/{path}"
    code = codes.get(s["slug"]) or {}
    meta_tag = (code.get("meta") or "").strip()
    snippet = (code.get("snippet") or "").strip()
    current = ' aria-current="page"'
    nav = "".join(f'<a href="/{p}"{current if p == path else ""}>{esc(label)}</a>' for p, label in nav_pages(s))
    full_title = s["name"] if not path else f"{title} | {s['name']}"
    desc = description or s["meta_description"]
    em = s.get("emergency_banner")
    top = (f'<div class="topbar"><span>{esc(em)}</span> <a href="tel:{tel(s.get("emergency_phone") or s["phone"])}">'
           f'{esc(s.get("emergency_phone") or s["phone"])}</a></div>') if em else ""
    links = "".join(f'<li><a href="/{p}">{esc(label)}</a></li>' for p, label in nav_pages(s)[1:])
    posts = [p for p in s.get("pages", []) if not p.get("nav")]
    post_links = "".join(f'<li><a href="/{p["path"]}">{esc(p["title"])}</a></li>' for p in posts)
    a = s["address"]
    return f"""<!DOCTYPE html>
<html lang="{'en-GB' if s['region'] == 'uk' else 'en-US'}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="noindex, nofollow">
<link rel="canonical" href="{url}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/style.css">
{meta_tag}
{json_ld(s) if not path else ""}
</head>
<body class="{s['theme']['classes']}">
{top}
<header class="site-header">
  <div class="wrap header-row">
    <a class="brand" href="/">{logo_svg(s)}<span><b>{esc(s['name'])}</b><small>{esc(s['short_tagline'])}</small></span></a>
    <nav class="main-nav" aria-label="Main">{nav}</nav>
    <a class="btn header-call" href="tel:{tel(s['phone'])}">Call {esc(s['phone'])}</a>
  </div>
</header>
<main>
{body}
</main>
<footer class="site-footer">
  <div class="wrap footer-grid">
    <div>
      <a class="brand" href="/">{logo_svg(s, 30)}<span><b>{esc(s['name'])}</b></span></a>
      <p>{esc(s['tagline'])}</p>
      <p>{esc(a['street'])}<br>{esc(a['city'])}, {esc(a['region'])} {esc(a['postcode'])}</p>
    </div>
    <div><h3>Pages</h3><ul>{links}</ul></div>
    <div><h3>Get in touch</h3>
      <p><a href="tel:{tel(s['phone'])}">{esc(s['phone'])}</a><br><a href="mailto:{esc(s['email'])}">{esc(s['email'])}</a></p>
      <p>{esc(s['hours_summary'])}</p>
    </div>
    {f'<div><h3>Advice</h3><ul>{post_links}</ul></div>' if posts else ''}
  </div>
  <div class="wrap footer-bottom">
    <p>&copy; {YEAR} {esc(s['name'])}. {esc(s.get('footer_note', ''))}</p>
    <p class="demo-note">Demo website made for testing Reyoz. {esc(s['name'])} is not a real business.</p>
  </div>
</footer>
{snippet}
</body>
</html>
"""


# ---------- pages ----------

def home(s):
    services = "".join(
        f'<a class="card service-card" href="/services/#{sv["id"]}"><h3>{esc(sv["title"])}</h3><p>{esc(sv["summary"])}</p>'
        f'<span class="more">Learn more &rarr;</span></a>' for sv in s["services"][:6])
    why = "".join(f'<div class="why"><h3>{esc(t)}</h3><p>{esc(d)}</p></div>' for t, d in s["why"])
    reviews = "".join(
        f'<figure class="card review"><div class="stars" aria-label="5 out of 5">&#9733;&#9733;&#9733;&#9733;&#9733;</div>'
        f'<blockquote>{esc(q)}</blockquote><figcaption>{esc(n)}, {esc(p)}</figcaption></figure>' for q, n, p in s["reviews"])
    badges = "".join(f"<li>{esc(b)}</li>" for b in s["badges"])
    posts = [p for p in s.get("pages", []) if not p.get("nav")]
    blog = ""
    if posts:
        blog = ('<section class="section"><div class="wrap"><h2>Advice from our team</h2><div class="grid three">'
                + "".join(f'<a class="card" href="/{p["path"]}"><h3>{esc(p["title"])}</h3><p>{esc(p["teaser"])}</p>'
                          f'<span class="more">Read more &rarr;</span></a>' for p in posts) + "</div></div></section>")
    emergency = ""
    if s.get("emergency_section"):
        emergency = (f'<section class="section emergency"><div class="wrap narrow"><h2>{esc(s["emergency_section"][0])}</h2>'
                     f'{s["emergency_section"][1]}<p><a class="btn" href="tel:{tel(s.get("emergency_phone") or s["phone"])}">'
                     f'Call {esc(s.get("emergency_phone") or s["phone"])}</a></p></div></section>')
    area_names = ", ".join(n for group in s["areas"]["groups"].values() for n in group[:3])
    return f"""
<section class="hero">
  <div class="wrap hero-grid">
    <div class="hero-copy">
      <p class="eyebrow">{esc(s['eyebrow'])}</p>
      <h1>{esc(s['hero_title'])}</h1>
      <p class="lead">{esc(s['hero_text'])}</p>
      <div class="actions">
        <a class="btn" href="tel:{tel(s['phone'])}">Call {esc(s['phone'])}</a>
        <a class="btn ghost" href="/contact/">{esc(s['cta'])}</a>
      </div>
    </div>
    <div class="hero-visual">{house_svg()}</div>
  </div>
</section>
<section class="badges-strip"><div class="wrap"><ul class="badges">{badges}</ul></div></section>
<section class="section">
  <div class="wrap">
    <h2>What we do</h2>
    <p class="section-lead">{esc(s['services_intro'])}</p>
    <div class="grid three">{services}</div>
    <p><a href="/services/">See all our services &rarr;</a></p>
  </div>
</section>
{emergency}
<section class="section alt">
  <div class="wrap">
    <h2>Why homeowners choose {esc(s['name'])}</h2>
    <div class="grid four">{why}</div>
  </div>
</section>
<section class="section">
  <div class="wrap">
    <h2>What our customers say</h2>
    <div class="grid three">{reviews}</div>
  </div>
</section>
<section class="section alt">
  <div class="wrap narrow center">
    <h2>{'Areas we cover' if s['region'] == 'uk' else 'Where we work'}</h2>
    <p>Based in {esc(s['base'])}, we work across {esc(area_names)} and nearby. <a href="/areas/">Check if we cover you &rarr;</a></p>
  </div>
</section>
{blog}
<section class="section cta-band">
  <div class="wrap narrow center">
    <h2>{esc(s['closing_title'])}</h2>
    <p>{esc(s['closing_text'])}</p>
    <a class="btn" href="tel:{tel(s['phone'])}">Call {esc(s['phone'])}</a>
  </div>
</section>
"""


def services_page(s):
    toc = "".join(f'<li><a href="#{sv["id"]}">{esc(sv["title"])}</a></li>' for sv in s["services"])
    secs = "".join(f'<section class="service" id="{sv["id"]}"><h2>{esc(sv["title"])}</h2>{sv["body"]}</section>'
                   for sv in s["services"])
    not_offered = ""
    if s.get("not_offered"):
        items = "".join(f"<li>{esc(x)}</li>" for x in s["not_offered"]["items"])
        not_offered = (f'<section class="service" id="not-offered"><h2>What we don\'t do</h2>'
                       f'<p>{esc(s["not_offered"]["intro"])}</p><ul>{items}</ul></section>')
    return f"""
<section class="page-head"><div class="wrap"><h1>Our services</h1><p class="lead">{esc(s['services_intro'])}</p></div></section>
<div class="wrap with-aside">
  <aside class="toc"><h2>On this page</h2><ul>{toc}</ul></aside>
  <div class="content">{secs}{not_offered}</div>
</div>
"""


def areas_page(s):
    ar = s["areas"]
    groups = "".join(f'<div class="card"><h3>{esc(g)}</h3><ul>{"".join(f"<li>{esc(n)}</li>" for n in names)}</ul></div>'
                     for g, names in ar["groups"].items())
    excluded = ""
    if ar.get("excluded"):
        excluded = ("<h2>Areas we don't cover</h2><ul>" + "".join(f"<li>{esc(x)}</li>" for x in ar["excluded"]) + "</ul>")
    return f"""
<section class="page-head"><div class="wrap"><h1>{'Areas we cover' if s['region'] == 'uk' else 'Service areas'}</h1>
<p class="lead">{esc(ar['intro'])}</p></div></section>
<div class="wrap content">
  <div class="grid three">{groups}</div>
  {ar.get('more', '')}
  {excluded}
  <h2>{'Outside our area?' if s['region'] == 'uk' else 'Not on the list?'}</h2>
  <p>{esc(ar['outside'])}</p>
</div>
"""


def pricing_page(s):
    return f"""
<section class="page-head"><div class="wrap"><h1>{'Prices' if s['region'] == 'uk' else 'Pricing'}</h1>
<p class="lead">{esc(s['pricing']['intro'])}</p></div></section>
<div class="wrap content">{s['pricing']['body']}</div>
"""


def about_page(s):
    team = "".join(f'<div class="card person"><h3>{esc(n)}</h3><p class="role">{esc(r)}</p><p>{esc(b)}</p></div>'
                   for n, r, b in s["team"])
    creds = "".join(f"<li>{esc(c)}</li>" for c in s["credentials"])
    return f"""
<section class="page-head"><div class="wrap"><h1>About {esc(s['name'])}</h1><p class="lead">{esc(s['tagline'])}</p></div></section>
<div class="wrap content">
  {s['about']}
  <h2>The team</h2>
  <div class="grid three">{team}</div>
  <h2>Insurance, licences and guarantees</h2>
  <ul>{creds}</ul>
  {s.get('warranty', '')}
</div>
"""


def faq_page(s):
    items = "".join(f'<details class="faq" open><summary>{esc(q)}</summary><div>{a}</div></details>' for q, a in s["faq"])
    return f"""
<section class="page-head"><div class="wrap"><h1>Frequently asked questions</h1>
<p class="lead">Can't find your answer? Call us on <a href="tel:{tel(s['phone'])}">{esc(s['phone'])}</a>.</p></div></section>
<div class="wrap narrow content">{items}</div>
"""


def contact_page(s):
    a = s["address"]
    em = ""
    if s.get("emergency_phone"):
        em = (f'<p><b>Emergencies:</b> <a href="tel:{tel(s["emergency_phone"])}">{esc(s["emergency_phone"])}</a> '
              f'({esc(s["emergency_hours"])})</p>')
    return f"""
<section class="page-head"><div class="wrap"><h1>Contact us</h1><p class="lead">{esc(s['contact_intro'])}</p></div></section>
<div class="wrap content grid two">
  <div>
    <h2>Call or email</h2>
    <p><b>Phone:</b> <a href="tel:{tel(s['phone'])}">{esc(s['phone'])}</a></p>
    {em}
    <p><b>Email:</b> <a href="mailto:{esc(s['email'])}">{esc(s['email'])}</a></p>
    <p><b>{'Address' if s['region'] == 'uk' else 'Office'}:</b> {esc(a['street'])}, {esc(a['city'])}, {esc(a['region'])} {esc(a['postcode'])}</p>
    <h2>Opening hours</h2>
    {hours_table(s)}
    {s.get('hours_note', '')}
  </div>
  <div>
    <h2>{'How quotes work' if s['region'] == 'uk' else 'How estimates work'}</h2>
    {s['quote_process']}
    <h2>Paying us</h2>
    {s['payment']}
  </div>
</div>
"""


def extra_page(p):
    return f"""
<section class="page-head"><div class="wrap"><h1>{esc(p['title'])}</h1>{f'<p class="lead">{esc(p["lead"])}</p>' if p.get('lead') else ''}</div></section>
<div class="wrap narrow content">{p['body']}</div>
"""


def not_found(s):
    return f"""
<section class="page-head"><div class="wrap narrow center"><h1>Page not found</h1>
<p class="lead">That page doesn't exist. Try the <a href="/">home page</a> or call us on {esc(s['phone'])}.</p></div></section>
"""


# ---------- style ----------

CSS = """
:root{--brand:#1d5fbf;--brand-dark:#123d7a;--accent:#f28c28;--ink:#1d232b;--muted:#5b6672;--bg:#fff;--alt:#f4f6f8;
--line:#e2e6ea;--head:system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;--body:system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;
--radius:12px;--roof:#5a6470;--roof-edge:#3c434b;--wall:#f3ede4;--window:#cfe3f2;--ground:#dfe7d4}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;font:17px/1.65 var(--body);color:var(--ink);background:var(--bg)}
a{color:var(--brand)}img,svg{max-width:100%}
h1,h2,h3{font-family:var(--head);line-height:1.2;margin:1.4em 0 .5em}h1{font-size:clamp(2rem,4.5vw,3.1rem);margin-top:0}
h2{font-size:clamp(1.45rem,2.6vw,2rem)}h3{font-size:1.15rem}
.wrap{max-width:1140px;margin:0 auto;padding:0 22px}.narrow{max-width:820px}.center{text-align:center}
.topbar{background:var(--accent);color:#111;text-align:center;font-size:.92rem;font-weight:600;padding:7px 12px}
.topbar a{color:#111}
.site-header{background:var(--bg);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:5}
.header-row{display:flex;align-items:center;gap:22px;min-height:72px;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:10px;color:inherit;text-decoration:none}
.brand b{display:block;font-family:var(--head);font-size:1.12rem}.brand small{display:block;color:var(--muted);font-size:.78rem}
.main-nav{display:flex;flex-wrap:wrap;gap:4px 16px;margin-left:auto}
.main-nav a{color:var(--ink);text-decoration:none;font-weight:500;font-size:.95rem;padding:4px 0;border-bottom:2px solid transparent}
.main-nav a[aria-current]{border-color:var(--accent)}
.btn{display:inline-block;background:var(--brand);color:#fff;text-decoration:none;font-weight:700;padding:12px 22px;border-radius:var(--radius);border:2px solid var(--brand)}
.btn.ghost{background:transparent;color:var(--brand)}.header-call{padding:9px 16px;font-size:.92rem}
.hero{background:linear-gradient(160deg,var(--alt),var(--bg));padding:64px 0}
.hero-grid{display:grid;grid-template-columns:1.1fr .9fr;gap:40px;align-items:center}
.eyebrow{text-transform:uppercase;letter-spacing:.08em;font-size:.8rem;font-weight:700;color:var(--brand)}
.lead{font-size:1.15rem;color:var(--muted)}.actions{display:flex;gap:12px;flex-wrap:wrap;margin-top:24px}
.badges-strip{border-block:1px solid var(--line);background:var(--bg)}
.badges{display:flex;flex-wrap:wrap;gap:10px 28px;justify-content:center;list-style:none;margin:0;padding:16px 0;font-weight:600;font-size:.93rem}
.badges li::before{content:"\\2713  ";color:var(--accent)}
.section{padding:56px 0}.section.alt{background:var(--alt)}.section-lead{color:var(--muted);max-width:760px}
.grid{display:grid;gap:20px}.grid.two{grid-template-columns:repeat(2,1fr);gap:40px}.grid.three{grid-template-columns:repeat(3,1fr)}.grid.four{grid-template-columns:repeat(4,1fr)}
.card{display:block;background:var(--bg);border:1px solid var(--line);border-radius:var(--radius);padding:22px;color:inherit;text-decoration:none}
.card h3{margin-top:0}.card p{color:var(--muted);margin:.3em 0}.more{color:var(--brand);font-weight:600;font-size:.92rem}
a.card:hover{border-color:var(--brand)}
.why h3{margin-top:0;color:var(--brand)}
.review{margin:0}.review blockquote{margin:.6em 0;font-style:italic}.review figcaption{color:var(--muted);font-size:.9rem}.stars{color:#e8a317;letter-spacing:2px}
.emergency{background:var(--brand-dark);color:#fff}.emergency a{color:#fff}.emergency .btn{background:var(--accent);border-color:var(--accent);color:#111}
.cta-band{background:var(--brand);color:#fff}.cta-band .btn{background:#fff;color:var(--brand);border-color:#fff}
.page-head{background:var(--alt);padding:48px 0 30px;border-bottom:1px solid var(--line)}
.content{padding:28px 22px 56px}.content table{border-collapse:collapse;width:100%;margin:12px 0 22px}
.content th,.content td{text-align:left;border-bottom:1px solid var(--line);padding:9px 10px;vertical-align:top}
.content thead th{background:var(--alt)}
.with-aside{display:grid;grid-template-columns:240px 1fr;gap:36px}
.toc{position:sticky;top:96px;align-self:start;padding-top:28px}.toc h2{font-size:1rem;margin-top:0}.toc ul{list-style:none;padding:0;margin:0}
.toc li{margin:4px 0}.toc a{text-decoration:none;color:var(--muted)}
.service{border-bottom:1px solid var(--line);padding-bottom:12px}.service h2{margin-top:1em}
.hours th{font-weight:600;width:42%}
.faq{border:1px solid var(--line);border-radius:var(--radius);padding:4px 18px;margin:12px 0}
.faq summary{font-weight:700;cursor:pointer;padding:10px 0}
.person .role{color:var(--brand);font-weight:600}
.note{background:var(--alt);border-left:4px solid var(--accent);padding:12px 16px;border-radius:6px}
.site-footer{background:var(--footer-bg,#151b22);color:#cfd6dd;padding:48px 0 18px;font-size:.95rem}
.site-footer a{color:#fff}.site-footer h3{color:#fff;margin-top:0;font-size:1rem}.site-footer ul{list-style:none;padding:0;margin:0}
.site-footer li{margin:4px 0}.footer-grid{display:grid;grid-template-columns:1.4fr 1fr 1fr 1fr;gap:28px}
.footer-bottom{border-top:1px solid #2c3640;margin-top:28px;padding-top:14px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px}
.demo-note{opacity:.7;font-size:.85rem}
/* variants */
.nav-dark .site-header{background:var(--brand-dark);border-color:transparent}.nav-dark .site-header *{color:#fff}
.nav-dark .main-nav a[aria-current]{border-color:var(--accent)}.nav-dark .header-call{background:var(--accent);border-color:var(--accent);color:#111}
.nav-dark .brand small{color:#c9d3dd}
.hero-center .hero{background:linear-gradient(135deg,var(--brand-dark),var(--brand));color:#fff;text-align:center}
.hero-center .hero-grid{grid-template-columns:1fr}.hero-center .hero-visual{display:none}.hero-center .lead{color:#e9eef3;max-width:720px;margin-inline:auto}
.hero-center .eyebrow{color:var(--accent)}.hero-center .actions{justify-content:center}
.hero-center .hero .btn{background:var(--accent);border-color:var(--accent);color:#111}.hero-center .hero .btn.ghost{background:transparent;color:#fff;border-color:#fff}
.serif{--head:Georgia,"Times New Roman",serif}
.rounded{--radius:22px}.square{--radius:4px}
@media (max-width:900px){.hero-grid,.with-aside,.grid.two{grid-template-columns:1fr}.grid.three,.grid.four{grid-template-columns:1fr 1fr}
.footer-grid{grid-template-columns:1fr 1fr}.toc{position:static}.main-nav{order:3;width:100%;margin-left:0}}
@media (max-width:600px){.grid.three,.grid.four,.footer-grid{grid-template-columns:1fr}.header-call{display:none}body{font-size:16px}}
"""


def css_for(s):
    t = s["theme"]
    vars_ = ";".join(f"--{k}:{v}" for k, v in t["vars"].items())
    return CSS + f"\n:root{{{vars_}}}\n"


def favicon(s):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40"><rect width="40" height="40" rx="9" '
            f'fill="{s["theme"]["vars"]["brand"]}"/><path d="M7 22 20 10l13 12" fill="none" stroke="#fff" stroke-width="3.4" '
            f'stroke-linecap="round" stroke-linejoin="round"/><path d="M12 21v10h16V21" fill="none" '
            f'stroke="{s["theme"]["vars"]["accent"]}" stroke-width="3" stroke-linejoin="round"/></svg>')


# ---------- build ----------

def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_site(s, codes):
    root = OUT / s["slug"]
    if root.exists():
        shutil.rmtree(root)
    pages = [("", s["name"], home(s), None), ("services/", "Services", services_page(s), None),
             ("areas/", "Areas we cover" if s["region"] == "uk" else "Service areas", areas_page(s), None),
             ("about/", "About us", about_page(s), None), ("faq/", "FAQ", faq_page(s), None),
             ("contact/", "Contact us", contact_page(s), None)]
    if s.get("pricing"):
        pages.append(("pricing/", "Prices" if s["region"] == "uk" else "Pricing", pricing_page(s), None))
    for p in s.get("pages", []):
        pages.append((p["path"], p["title"], extra_page(p), p.get("teaser")))
    for path, title, body, desc in pages:
        write(root / path / "index.html", page(s, codes, path, title, body, desc))
    write(root / "404.html", page(s, codes, "404", "Page not found", not_found(s)))
    write(root / "style.css", css_for(s))
    write(root / "favicon.svg", favicon(s))
    base = f"https://{s['slug']}.{DOMAIN}/"
    write(root / "robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {base}sitemap.xml\n")
    urls = "".join(f"<url><loc>{base}{p}</loc></url>" for p, *_ in pages)
    write(root / "sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n'
                                f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n')
    return len(pages)


def main():
    sites, codes = load_sites(), load_codes()
    OUT.mkdir(exist_ok=True)
    for s in sites:
        n = build_site(s, codes)
        installed = "widget installed" if (codes.get(s["slug"]) or {}).get("snippet") else "no widget yet"
        print(f"{s['slug']:<24} {n} pages  https://{s['slug']}.{DOMAIN}/  ({installed})")


if __name__ == "__main__":
    main()
