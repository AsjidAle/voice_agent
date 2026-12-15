"""Export the public website (landing page + legal pages) as plain files, for free static hosting
(Cloudflare Pages, Netlify, GitHub Pages). No server, database or AI is needed to serve them.

Everything that needs the running app is turned into a contact action instead:
  "Start free trial", "Get Pro", "Sign in" -> early access (an email to you, or your form's URL)
  "Try the demo" / "Try calling it"        -> book a demo
  the demo chat widget                      -> removed

Run it on a machine where the app works (it reads plan prices from MongoDB), then upload the folder:

    .venv/bin/python scripts/export_static.py --site-url https://reyoz.com
    .venv/bin/python scripts/export_static.py --site-url https://reyoz.com --cta-url https://tally.so/r/abc123

Output: dist/ (index.html in dollars, uk/index.html in pounds, legal pages, landing.js, images,
robots.txt, sitemap.xml, _headers for caching). Upload dist/ as-is.
"""
import argparse
import os
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site-url", required=True, help="the address the site will live at, e.g. https://reyoz.com")
    ap.add_argument("--out", default=str(ROOT / "dist"), help="output folder (default: dist/)")
    ap.add_argument("--cta-url", default="", help="early-access form URL (default: an email to SUPPORT_EMAIL)")
    ap.add_argument("--demo-url", default="", help="booking link for demos, e.g. a Calendly page (default: an email)")
    ap.add_argument("--app-url", default="", help="where the app runs, e.g. https://app.reyoz.com: sign-up, sign-in and plan "
                                                  "buttons then go there instead of to early-access emails")
    args = ap.parse_args()

    site = args.site_url.rstrip("/")
    os.environ["PUBLIC_URL"] = site          # canonical links, Open Graph and sitemap use the real address
    os.environ.setdefault("DEV_MODE", "0")
    sys.path.insert(0, str(ROOT))
    import warnings
    warnings.filterwarnings("ignore")
    from fastapi.testclient import TestClient
    from app.utils import config
    from app.main import app
    from app.http.controllers import pages

    email = config.SUPPORT_EMAIL
    mail = lambda subject: f"mailto:{email}?subject={quote(subject)}"
    early = args.cta_url or mail(f"Early access to {config.BRAND_NAME}")
    demo = args.demo_url or mail(f"Book a {config.BRAND_NAME} demo")

    def plan_link(m):
        plan = m.group(1)
        return f'href="{args.cta_url or mail(f"Early access: {plan.title()} plan")}"'

    app_url = args.app_url.rstrip("/")

    def to_static(html):
        """App links -> the app (with --app-url) or contact actions; drop the demo widget."""
        html = re.sub(r'<script src="/widget\.js[^"]*"[^>]*></script>', "", html)
        if app_url:     # the app is live: real sign-up and sign-in, on the app's own address
            html = re.sub(r'href="/(signup|login|dashboard)', rf'href="{app_url}/\1', html)
            html = re.sub(r'<a class="(btn[^"]*)" href="#(?:top)?" data-open-demo>(.*?)(Try the demo|Try calling it|Try it now|Try the assistant)',
                          lambda m: f'<a class="{m.group(1)}" href="{demo}">{m.group(2)}Book a demo', html)
            return re.sub(r'\s*data-open-demo', "", html)
        html = re.sub(r'<a class="btn ghost[^"]*" href="/login">Sign in</a>', "", html)
        html = re.sub(r'href="/signup\?plan=([a-z0-9_-]+)"', plan_link, html)
        html = html.replace('href="/signup"', f'href="{early}"').replace('href="/login"', f'href="{early}"')
        # demo buttons: book a demo instead of opening the live chat
        html = re.sub(r'<a class="(btn[^"]*)" href="#(?:top)?" data-open-demo>(.*?)(Try the demo|Try calling it|Try it now|Try the assistant)',
                      lambda m: f'<a class="{m.group(1)}" href="{demo}">{m.group(2)}Book a demo', html)
        html = re.sub(r'\s*data-open-demo', "", html)
        html = html.replace("Start free trial", "Get early access").replace("Start your free trial", "Get early access")
        html = re.sub(r'>Get started(\s*<)', r'>Get early access\1', html)
        html = re.sub(r'>Try it free(\s*<)', r'>Get early access\1', html)
        html = html.replace("The chat in the corner is the real thing, set up for a demo roofing business. Ask it what a customer would.",
                            "See it answer real customer questions for a business like yours, in a short demo.")
        html = html.replace("Ask the assistant itself", "See it for yourself")
        return html

    out = Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    client = TestClient(app)          # not as a context manager: no startup jobs, no model loading

    def save(path, text):
        p = out / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        print(f"  {path}")

    def get(url, **headers):
        r = client.get(url, headers=headers)
        if r.status_code != 200:
            raise SystemExit(f"{url} returned {r.status_code}: is MongoDB running?")
        return r.text

    print(f"Exporting to {out}")
    us = to_static(get("/", **{"cf-ipcountry": "US"}))
    uk = to_static(get("/", **{"cf-ipcountry": "GB"}))
    alt = (f'<link rel="alternate" hreflang="en-us" href="{site}/"><link rel="alternate" hreflang="en-gb" href="{site}/uk/">'
           f'<link rel="alternate" hreflang="x-default" href="{site}/">')
    # UK browsers see pounds (the same rule the app uses when it can't see the country)
    to_uk = ('<script>try{if(/^en-gb/i.test(navigator.language||"")&&location.pathname==="/")'
             'location.replace("/uk/"+location.hash)}catch(e){}</script>')
    us = us.replace("</head>", alt + to_uk + "</head>", 1)
    uk = uk.replace(f'rel="canonical" href="{site}/"', f'rel="canonical" href="{site}/uk/"', 1)
    uk = re.sub(r'(property="og:url" content=")[^"]*"', rf'\g<1>{site}/uk/"', uk, count=1).replace("</head>", alt + "</head>", 1)
    save("index.html", us)
    save("uk/index.html", uk)
    save("legal/index.html", to_static(get("/legal")))
    for slug in pages.ORDER:
        save(f"legal/{slug}.html", to_static(get(f"/legal/{slug}")))
    from app.http.controllers.guides import all_urls
    from app.http.controllers.careers import urls as careers_urls
    for path, _, _, _ in all_urls():     # industry pages, comparisons, /about, /faq and the blog
        save(path.lstrip("/") + ".html", to_static(get(path)))
    for path, _, _, _ in careers_urls():
        save(path.lstrip("/") + ".html", to_static(get(path)))
    js = get("/landing.js")
    save("landing.js", js)
    for f in (config.STATIC_DIR / "site").glob("*"):
        if f.is_file():
            (out / "site").mkdir(exist_ok=True)
            shutil.copy2(f, out / "site" / f.name)
            print(f"  site/{f.name}")

    save("llms.txt", get("/llms.txt"))
    save("llms-full.txt", get("/llms-full.txt"))
    save("robots.txt", get("/robots.txt"))
    entries = [(p, d) for p, d, _, _ in pages.sitemap_entries()] + [("/uk/", pages.UPDATED)]
    save("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
         + "".join(f"<url><loc>{site}{p}</loc><lastmod>{d.isoformat()}</lastmod></url>" for p, d in entries) + "</urlset>")
    # Cloudflare Pages / Netlify: cache assets for a year (their URLs carry ?v=), pages briefly
    save("_headers", "/landing.js\n  Cache-Control: public, max-age=31536000, immutable\n"
                     "/site/*\n  Cache-Control: public, max-age=31536000, immutable\n"
                     "/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n")
    left = [p for p in out.rglob("*.html") if re.search(r'href="/(signup|login|dashboard)"', p.read_text())]
    print("Done." + (f" Still linking to the app: {', '.join(str(p) for p in left)}" if left else " No links to the app left."))


if __name__ == "__main__":
    main()
