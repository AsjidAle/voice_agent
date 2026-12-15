"""Careers public pages and platform admin application endpoints."""
from fastapi import Body, Depends, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from app.services.site import careers_pages
from app.services.site.careers_pages import urls
from app.utils.auth import platform_admin

P = "/api/platform/careers"


def careers_index():
    html_doc, status = careers_pages.careers_index_page()
    return HTMLResponse(html_doc, status_code=status)


def role(slug: str):
    outcome, payload = careers_pages.resolve_role_view(slug)
    if outcome == "redirect":
        return RedirectResponse(payload, status_code=301)

    html_doc, status = payload
    return HTMLResponse(html_doc, status_code=status)


async def apply(slug: str, request: Request):
    outcome, payload = await careers_pages.submit_application(slug, request)
    if outcome == "redirect":
        return RedirectResponse(payload, status_code=303)

    html_doc, status = payload
    return HTMLResponse(html_doc, status_code=status)


def thanks(slug: str):
    html_doc, status = careers_pages.thanks_page(slug)
    return HTMLResponse(html_doc, status_code=status)


def admin_summary(user=Depends(platform_admin)):
    return careers_pages.admin_summary()


def admin_list(
    role: str = Query("", max_length=60),
    status: str = Query("", max_length=20),
    q: str = Query("", max_length=100),
    page: int = Query(1, ge=1, le=10_000),
    user=Depends(platform_admin),
):
    return careers_pages.admin_list(role, status, q, page)


def admin_get(aid: str, user=Depends(platform_admin)):
    return careers_pages.admin_get(aid)


def admin_update(aid: str, body: dict = Body(...), user=Depends(platform_admin)):
    return careers_pages.admin_update(aid, body, user)


def admin_delete(aid: str, user=Depends(platform_admin)):
    return careers_pages.admin_delete(aid, user)


def admin_cv(aid: str, user=Depends(platform_admin)):
    f = careers_pages.admin_cv(aid)
    return Response(
        bytes(f["data"]),
        media_type=f["type"],
        headers={
            "Content-Disposition": f'attachment; filename="{f["name"]}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


def admin_export(
    role: str = Query("", max_length=60),
    status: str = Query("", max_length=20),
    q: str = Query("", max_length=100),
    user=Depends(platform_admin),
):
    csv_bytes = careers_pages.admin_export_csv(role, status, q, user)
    return Response(
        csv_bytes,
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="applications.csv"',
            "Cache-Control": "no-store",
        },
    )
