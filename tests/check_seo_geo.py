"""Verify SEO blog posts, /faq hub, FAQPage JSON-LD schema, sitemap, and AI-crawler /llms.txt feeds.

Throwaway database; one PASS/FAIL line per check (discovered automatically by tests/run.py).
"""
import json
import os
import re
import sys
import tempfile

os.environ["MONGO_DB"] = "va_test_seo_geo"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-seo-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1", PUBLIC_URL="https://reyoz.example")
sys.path.insert(0, os.getcwd())

from fastapi.testclient import TestClient  # noqa: E402
from app.models import db, seo_content as sc  # noqa: E402
from app.main import app  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
client = TestClient(app)
LD_RE = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)


def extract_ld(html_text):
    blocks = []
    for raw in LD_RE.findall(html_text):
        parsed = json.loads(raw)
        blocks.extend(parsed if isinstance(parsed, list) else [parsed])
    return blocks


# 1. Integrity of POST_ORDER, COMPARE_ORDER, and all related card references
missing_posts = [s for s in sc.POST_ORDER if s not in sc.POSTS]
extra_posts = [s for s in sc.POSTS if s not in sc.POST_ORDER]
bad_refs = []
for src_name, mapping in [("POSTS", sc.POSTS), ("COMPARE", sc.COMPARE)]:
    for slug, item in mapping.items():
        for ref in item.get("related") or []:
            kind, target = ref.split("/", 1)
            valid = (kind == "blog" and target in sc.POSTS) or (kind == "compare" and target in sc.COMPARE) or (kind == "industry" and target in sc.INDUSTRIES)
            if not valid:
                bad_refs.append((src_name, slug, ref))
ok(not missing_posts and not extra_posts, f"POST_ORDER matches POSTS ({len(sc.POST_ORDER)} posts)")
ok(not bad_refs, f"all related links resolve cleanly ({bad_refs})")

# 2. Every blog post, comparison, industry page, and /faq renders 200 with valid JSON-LD + FAQPage where defined
all_ok = True
faq_pages_ok = True
for slug in sc.POST_ORDER:
    r = client.get(f"/blog/{slug}")
    if r.status_code != 200:
        all_ok = False
        continue
    types = [b.get("@type") for b in extract_ld(r.text)]
    if "BlogPosting" not in types:
        all_ok = False
    if sc.POSTS[slug].get("faq") and ("FAQPage" not in types or "<details><summary>" not in r.text):
        faq_pages_ok = False

for slug in sc.COMPARE_ORDER:
    r = client.get(f"/compare/{slug}")
    if r.status_code != 200:
        all_ok = False
        continue
    types = [b.get("@type") for b in extract_ld(r.text)]
    if "Article" not in types:
        all_ok = False
    if sc.COMPARE[slug].get("faq") and ("FAQPage" not in types or "<details><summary>" not in r.text):
        faq_pages_ok = False

ok(all_ok, "every /blog/* and /compare/* page renders HTTP 200 with valid Article/BlogPosting JSON-LD")
ok(faq_pages_ok, "every blog and comparison with FAQs renders visible <details> accordions + FAQPage JSON-LD")

# 3. Dedicated /faq hub + /blog link + /sitemap.xml
r_faq = client.get("/faq")
faq_types = [b.get("@type") for b in extract_ld(r_faq.text)] if r_faq.status_code == 200 else []
faq_ld = next((b for b in extract_ld(r_faq.text) if b.get("@type") == "FAQPage"), {}) if r_faq.status_code == 200 else {}
ok(r_faq.status_code == 200 and "FAQPage" in faq_types and len(faq_ld.get("mainEntity") or []) >= 15,
   f"/faq renders 200 with FAQPage JSON-LD ({len(faq_ld.get('mainEntity') or [])} questions)")

r_map = client.get("/sitemap.xml")
ok(r_map.status_code == 200 and "/faq</loc>" in r_map.text and "/blog/best-ai-receptionist-small-business</loc>" in r_map.text
   and "/blog/roofing-answering-service-vs-ai-receptionist</loc>" in r_map.text,
   "sitemap.xml includes /faq and new roofing blog URLs")

# 4. AI crawler Markdown feeds (/llms.txt and /llms-full.txt) + robots.txt + <head> alternate links
r_llms = client.get("/llms.txt")
r_llms_full = client.get("/llms-full.txt")
ok(r_llms.status_code == 200 and "/faq" in r_llms.text and "/llms-full.txt" in r_llms.text
   and "<a " not in r_llms.text and "<p>" not in r_llms.text,
   "/llms.txt serves clean Markdown directory for AI crawlers without stray HTML tags")
ok(r_llms_full.status_code == 200 and "**Q:" in r_llms_full.text and "roofing-answering-service-vs-ai-receptionist" in r_llms_full.text,
   "/llms-full.txt serves complete structured Q&A Markdown corpus including roofing guides")

r_rob = client.get("/robots.txt")
ok(r_rob.status_code == 200 and "OAI-SearchBot" in r_rob.text and "PerplexityBot" in r_rob.text
   and "ClaudeBot" in r_rob.text and "LLMs-Txt:" in r_rob.text and "Disallow: /dashboard" in r_rob.text,
   "/robots.txt advertises AI search crawlers and llms.txt while keeping private routes disallowed")

# 5. Entity disambiguation, WebPage/Service @id links, and <link rel="alternate" href="/llms.txt">
r_home = client.get("/")
home_ld = extract_ld(r_home.text)
home_org = next((b for b in home_ld if b.get("@type") == "Organization"), {})
home_wp = next((b for b in home_ld if b.get("@type") == "WebPage"), {})
home_app = next((b for b in home_ld if b.get("@type") == "SoftwareApplication"), {})
r_roof = client.get("/ai-receptionist-for-roofers")
roof_svc = next((b for b in extract_ld(r_roof.text) if b.get("@type") == "Service"), {})
alt_ok = all('href="/llms.txt"' in client.get(p).text for p in ("/", "/about", "/faq", "/ai-receptionist-for-roofers", "/legal"))
ok(r_home.status_code == 200 and bool(home_org.get("disambiguatingDescription"))
   and (home_wp.get("mainEntity") or {}).get("@id", "").endswith("/#organization")
   and (home_app.get("brand") or {}).get("@id", "").endswith("/#organization")
   and (roof_svc.get("provider") or {}).get("@id", "").endswith("/#organization")
   and alt_ok,
   "Home, roofing service, and legal pages link unified #organization @id, disambiguatingDescription, and llms.txt")

db._client.drop_database("va_test_seo_geo")
