"""Public web, HTML, SEO, and health routes."""
from fastapi import APIRouter
from fastapi.responses import HTMLResponse, PlainTextResponse

from app.http.controllers import (billing, careers, guides, indexnow, landing, mail, pages)

router = APIRouter()


# ---------- billing ----------
router.add_api_route('/pay', billing.pay_page, methods=["GET"], include_in_schema=False)
router.add_api_route('/checkout/{txn}', billing.checkout_page, methods=["GET"], include_in_schema=False)

# ---------- mail ----------
router.add_api_route('/u/{token}', mail.unsubscribe_page, methods=["GET"], include_in_schema=False)
router.add_api_route('/u/{token}', mail.unsubscribe_post, methods=["POST"], include_in_schema=False)
router.add_api_route('/t/o/{mid}.gif', mail.track_open, methods=["GET"], include_in_schema=False)
router.add_api_route('/t/c/{mid}/{i}', mail.track_click, methods=["GET"], include_in_schema=False)

# ---------- pages ----------
router.add_api_route('/legal', pages.legal_index, methods=["GET"], response_class=HTMLResponse, include_in_schema=False)
router.add_api_route('/legal/', pages.legal_index, methods=["GET"], response_class=HTMLResponse, include_in_schema=False)
router.add_api_route('/legal/{slug}', pages.legal_page, methods=["GET"], response_class=HTMLResponse, include_in_schema=False)
for _alias, _slug in pages.LEGAL_ALIASES.items():
    router.add_api_route(f'/{_alias}', lambda s=_slug: pages.redirect_to(f'/legal/{s}'), methods=["GET"], include_in_schema=False)
router.add_api_route('/favicon.ico', pages.favicon, methods=["GET"], include_in_schema=False)
router.add_api_route('/robots.txt', pages.robots, methods=["GET"], response_class=PlainTextResponse, include_in_schema=False)
router.add_api_route('/sitemap.xml', pages.sitemap, methods=["GET"], include_in_schema=False)
router.add_api_route('/llms.txt', pages.llms_txt, methods=["GET"], response_class=PlainTextResponse, include_in_schema=False)
router.add_api_route('/llms-full.txt', pages.llms_full_txt, methods=["GET"], response_class=PlainTextResponse, include_in_schema=False)
for _app_path in pages.APP_PAGES:
    router.add_api_route(_app_path, lambda _p=_app_path: pages._app_page(_p), methods=["GET"], include_in_schema=False)
    router.add_api_route(_app_path + '/', lambda _p=_app_path: pages.redirect_to(_p), methods=["GET"], include_in_schema=False)
router.add_api_route('/admin/', pages.admin_index, methods=["GET"], include_in_schema=False)

# ---------- guides ----------
router.add_api_route('/industries', guides.industries, methods=["GET"], response_class=HTMLResponse, include_in_schema=False)
router.add_api_route('/ai-receptionist-for-{slug}', guides.industry, methods=["GET"], response_class=HTMLResponse, include_in_schema=False)
router.add_api_route('/compare/{slug}', guides.compare, methods=["GET"], response_class=HTMLResponse, include_in_schema=False)
router.add_api_route('/about', guides.about_page, methods=["GET"], response_class=HTMLResponse, include_in_schema=False)
router.add_api_route('/faq', guides.faq_page, methods=["GET"], response_class=HTMLResponse, include_in_schema=False)
router.add_api_route('/blog', guides.blog, methods=["GET"], response_class=HTMLResponse, include_in_schema=False)
router.add_api_route('/blog/{slug}', guides.post, methods=["GET"], response_class=HTMLResponse, include_in_schema=False)

# ---------- careers ----------
router.add_api_route('/careers', careers.careers_index, methods=["GET"], response_class=HTMLResponse, include_in_schema=False)
router.add_api_route('/careers/{slug}', careers.role, methods=["GET"], response_class=HTMLResponse, include_in_schema=False)
router.add_api_route('/careers/{slug}', careers.apply, methods=["POST"], response_class=HTMLResponse, include_in_schema=False)
router.add_api_route('/careers/{slug}/thanks', careers.thanks, methods=["GET"], response_class=HTMLResponse, include_in_schema=False)

# ---------- indexnow ----------
router.add_api_route(f'/{indexnow.KEY}.txt', indexnow.key_file, methods=["GET"], response_class=PlainTextResponse, include_in_schema=False)

# ---------- landing ----------
router.add_api_route('/', landing.home, methods=["GET"], response_class=HTMLResponse, include_in_schema=False)
router.add_api_route('/landing.js', landing.landing_js, methods=["GET"], include_in_schema=False)

# ---------- pages ----------
router.add_api_route('/widget.js', pages.widget_js, methods=["GET"], include_in_schema=False)
router.add_api_route('/widget-call.js', pages.widget_call_js, methods=["GET"], include_in_schema=False)
router.add_api_route('/health', pages.health, methods=["GET"])
