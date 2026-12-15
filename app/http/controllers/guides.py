"""Search pages: industries, comparisons, FAQ hub, about page, and blog."""
from fastapi import HTTPException
from fastapi.responses import HTMLResponse

from app.services.site import guides
from app.services.site.guides import _body, _price_from, _v, all_urls
from app.services.site.guides_assets import CORE_PILLAR_SLUGS, CSS


def layout(*args, **kwargs):
    html_doc, status = guides.render_layout(*args, **kwargs)
    return HTMLResponse(html_doc, status_code=status)


def industries():
    html_doc, status = guides.industries_page()
    return HTMLResponse(html_doc, status_code=status)


def industry(slug: str):
    rendered = guides.industry_page(slug)
    if not rendered:
        raise HTTPException(404, "Not found")

    html_doc, status = rendered
    return HTMLResponse(html_doc, status_code=status)


def compare(slug: str):
    rendered = guides.compare_page(slug)
    if not rendered:
        raise HTTPException(404, "Not found")

    html_doc, status = rendered
    return HTMLResponse(html_doc, status_code=status)


def about_page():
    html_doc, status = guides.about_page()
    return HTMLResponse(html_doc, status_code=status)


def faq_page():
    html_doc, status = guides.faq_page()
    return HTMLResponse(html_doc, status_code=status)


def blog():
    html_doc, status = guides.blog_page()
    return HTMLResponse(html_doc, status_code=status)


def post(slug: str):
    rendered = guides.post_page(slug)
    if not rendered:
        raise HTTPException(404, "Not found")

    html_doc, status = rendered
    return HTMLResponse(html_doc, status_code=status)


def not_found_page():
    html_doc, status = guides.not_found_html()
    return HTMLResponse(html_doc, status_code=status)
