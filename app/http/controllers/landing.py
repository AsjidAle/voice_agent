"""Public home page ("/") and landing.js routes."""
from fastapi import Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from app.services.site import landing as landing_service
from app.services.site.landing import (  # noqa: F401 - re-exported for other modules/tests
    FAQ,
    LANDING_JS,
    LOGO_SVG,
    NAV_CSS,
    _money,
    _widget_src,
    _widget_tag,
    organization_ld,
    site_nav,
    site_widget,
)


def home(request: Request):
    page, redirect_url = landing_service.home_page_or_redirect(request)
    if redirect_url:
        return RedirectResponse(redirect_url, status_code=302)
    return HTMLResponse(
        page,
        headers={
            "Vary": "Accept-Language, CF-IPCountry",
            "Cache-Control": "public, max-age=60, stale-while-revalidate=600",
        },
    )


def landing_js():
    return Response(
        LANDING_JS,
        media_type="application/javascript",
        headers={"Cache-Control": "public, max-age=300"},
    )
