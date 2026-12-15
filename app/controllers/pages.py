"""Public legal pages, crawler endpoints (robots/sitemap/llms), widget assets, and dashboard SPA routes."""
from fastapi.responses import FileResponse, HTMLResponse, Response

from app.services.site import pages
from app.services.site.pages import (
    APP_PAGES,
    CSS,
    LEGAL_ALIASES,
    ORDER,
    PAGES,
    UPDATED,
    _date,
    sitemap_entries,
)


def legal_index():
    return pages.legal_index()


def legal_page(slug: str):
    return pages.legal_page(slug)


def redirect_to(location: str):
    return Response(status_code=301, headers={"Location": location})


def favicon():
    """Search engines and browsers ask for /favicon.ico at the root before anything else."""
    return FileResponse(
        pages.favicon_path(),
        media_type="image/x-icon",
        headers={"Cache-Control": "public, max-age=86400"},
    )


def robots():
    return pages.robots_text()


def sitemap():
    return Response(pages.sitemap_xml(), media_type="application/xml")


def llms_txt():
    """Structured Markdown index for AI crawlers and answer engines (llmstxt.org)."""
    return Response(
        pages.llms_text(full=False),
        media_type="text/plain; charset=utf-8",
        headers={"Cache-Control": "public, max-age=3600"},
    )


def llms_full_txt():
    """Complete Markdown FAQ & guide reference for AI crawlers and answer engines."""
    return Response(
        pages.llms_text(full=True),
        media_type="text/plain; charset=utf-8",
        headers={"Cache-Control": "public, max-age=3600"},
    )


def _app_page(path):
    return HTMLResponse(pages.app_page_html(path), headers={"Cache-Control": "no-cache"})


def admin_index():
    """Old address: the page sends people on to /dashboard (keeping #/... deep links) or /login."""
    return _app_page("/dashboard")


def widget_js():
    return FileResponse(
        pages.widget_js_path(),
        media_type="application/javascript",
        headers={"Cache-Control": "public, max-age=300, must-revalidate"},
    )


def widget_call_js():
    return FileResponse(
        pages.widget_call_js_path(),
        media_type="application/javascript",
        headers={"Cache-Control": "public, max-age=300, must-revalidate"},
    )


def health():
    return pages.health_view()
