"""View renderers for legal pages and SPA HTML shell."""
import html
import json

from app.resources import render_template
from app.resources.css import pages_css


def render_legal_layout(
    *,
    slug: str,
    title: str,
    description: str,
    body_html: str,
    values: dict[str, str],
    crumbs: list[tuple[str, str]],
    order: list[str],
    pages_map: dict,
    updated_iso: str,
    updated_year: int,
    logo_svg: str,
    widget_html: str,
) -> str:
    esc = html.escape
    canonical = f"{values['app']}/legal" + (f"/{slug}" if slug else "")
    full_title = f"{title} | {values['brand']}"
    ld = [
        {
            "@context": "https://schema.org",
            "@type": "WebPage",
            "name": title,
            "description": description,
            "url": canonical,
            "dateModified": updated_iso,
            "inLanguage": "en-GB",
            "publisher": {
                "@type": "Organization",
                "name": values["entity"],
                "url": values["site"],
                "contactPoint": {
                    "@type": "ContactPoint",
                    "email": values["support"],
                    "contactType": "customer support",
                },
            },
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": n, "item": u}
                for i, (n, u) in enumerate(crumbs)
            ],
        },
    ]
    nav_html = "".join(
        f'<li><a href="/legal/{s}"{" aria-current=page" if s == slug else ""}>{esc(pages_map[s]["title"])}</a></li>'
        for s in order
    )
    crumbs_html = (
        " › ".join(f'<a href="{u}">{esc(n)}</a>' for n, u in crumbs[:-1])
        + f" › {esc(crumbs[-1][0])}"
    )
    footer_legal = "".join(f'<a href="/legal/{s}">{esc(pages_map[s]["title"])}</a>' for s in order)

    return render_template(
        "legal.html",
        {
            "FULL_TITLE": esc(full_title),
            "DESCRIPTION": esc(description),
            "CANONICAL": esc(canonical),
            "BRAND": esc(values["brand"]),
            "CSS": pages_css(),
            "LD_JSON": json.dumps(ld),
            "LOGO_SVG": logo_svg,
            "CRUMBS_HTML": crumbs_html,
            "TITLE": esc(title),
            "UPDATED_TEXT": esc(values["updated_text"]),
            "NAV_HTML": nav_html,
            "SUPPORT": esc(values["support"]),
            "BODY_HTML": body_html,
            "UPDATED_YEAR": str(updated_year),
            "ENTITY": esc(values["entity"]),
            "OPERATOR": esc(values["operator"]),
            "FOOTER_LEGAL": footer_legal,
            "WIDGET_HTML": widget_html,
        },
    ).rstrip("\n")


def render_legal_index_body(values: dict[str, str], cards_data: list[tuple[str, str, str]]) -> str:
    esc = html.escape
    cards = "".join(
        f'<a href="/legal/{slug}"><b>{esc(title)}</b><span>{esc(desc)}</span></a>'
        for slug, title, desc in cards_data
    )
    return (
        f'<p class="lead">The terms and policies for using {esc(values["brand"])}, the AI receptionist for businesses. '
        f'Questions? Email <a href="mailto:{esc(values["support"])}">{esc(values["support"])}</a>.</p>'
        f'<div class="cards">{cards}</div>'
    )


def render_spa_shell(template_text: str, *, title: str, desc: str, canonical: str, index: bool, app_url: str, brand: str) -> str:
    return (
        template_text.replace("{{TITLE}}", html.escape(f"{title} · {brand}"))
        .replace("{{DESC}}", html.escape(desc.format(brand=brand)))
        .replace("{{CANONICAL}}", canonical)
        .replace("{{ROBOTS}}", "index, follow" if index else "noindex, nofollow")
        .replace("{{APP_URL}}", app_url)
        .replace("{{BRAND}}", html.escape(brand))
    )
