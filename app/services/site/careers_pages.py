"""Careers page orchestration, application submission, and admin application helpers."""
import csv
from datetime import timedelta
import html
import io

from fastapi import HTTPException

from app.http.controllers.base import NotFound
from app.resources.views import careers as careers_view
from app.services import careers as C
from app.services.site import guides
from app.utils import config, security
from app.utils.common import audit

e = html.escape

_FORM_FIELDS = (
    "name",
    "email",
    "phone",
    "location",
    "linkedin",
    "experience",
    "start",
    "pay",
    "pay_currency",
    "answer",
    "message",
    "consent",
)


def _day(d):
    return f"{d.strftime('%b')} {d.day}, {d.year}"


def careers_index_page():
    v = guides._v()
    slugs = C.open_roles()
    filled = C.filled_roles()
    closed = C.closed_roles()
    teams_data = []
    for t, label in C.TEAMS.items():
        open_roles = [
            {"slug": s, "role": C.ROLES[s], "where": C.where(C.ROLES[s])}
            for s in slugs
            if C.ROLES[s]["team"] == t
        ]
        filled_roles = [
            {"slug": s, "role": C.ROLES[s], "where": C.where(C.ROLES[s])}
            for s in filled
            if C.ROLES[s]["team"] == t
        ]
        closed_roles = [
            {"slug": s, "role": C.ROLES[s], "where": C.where(C.ROLES[s])}
            for s in closed
            if C.ROLES[s]["team"] == t
        ]
        if open_roles or filled_roles or closed_roles:
            teams_data.append({
                "slug": t,
                "label": label,
                "open_roles": open_roles,
                "filled_roles": filled_roles,
                "closed_roles": closed_roles,
            })

    stats = [
        (str(len(slugs)), "open roles"),
        (str(len([td for td in teams_data if td["open_roles"]])), "teams hiring"),
        (C.OFFICE["city"], f"office in {C.OFFICE['area']}"),
        ("1 week", "to hear back"),
    ]
    body = careers_view.render_careers_index_body(
        brand=v["brand"],
        hello_email=config.HELLO_EMAIL,
        open_count=len(slugs),
        teams_data=teams_data,
        stats=stats,
    )
    return guides.render_layout(
        "/careers",
        f"Careers at {v['brand']}: open roles",
        f"Open roles at {v['brand']}, the AI receptionist for home-service businesses: sales, calling, a sales "
        "internship, full stack, frontend and DevOps engineering, software QA, call quality and HR. "
        "On-site in Lahore, Pakistan; engineering roles remote.",
        "Careers",
        f"Work at {v['brand']}",
        None,
        body,
        [("Home", "/"), ("Careers", "/careers")],
        updated=C.UPDATED,
        plain=True,
        home_nav=True,
    )


def _job_ld(slug, r, v):
    desc = f"<p>{e(r['about'])}</p>"
    for head, key in (("What you'll do", "do"), ("What you need", "need")):
        if r.get(key):
            items_html = "".join(f"<li>{e(x)}</li>" for x in r[key])
            desc += f"<p><strong>{head}</strong></p><ul>{items_html}</ul>"

    o = C.OFFICE
    ld = {
        "@context": "https://schema.org",
        "@type": "JobPosting",
        "title": r["title"],
        "description": desc,
        "datePosted": C.posted(r).isoformat(),
        "validThrough": (C.posted(r) + timedelta(days=120)).isoformat() + "T23:59",
        "employmentType": C.TYPES.get(r["type"], "FULL_TIME"),
        "hiringOrganization": {
            "@type": "Organization",
            "name": v["brand"],
            "sameAs": v["site"],
            "logo": f"{v['app']}/site/reyoz-mark-512.png",
        },
        "directApply": True,
        "url": f"{v['app']}/careers/{slug}",
        "jobLocation": {
            "@type": "Place",
            "address": {
                "@type": "PostalAddress",
                "streetAddress": o["area"],
                "addressLocality": o["city"],
                "addressRegion": o["region"],
                "addressCountry": o["country"],
            },
        },
    }
    if r.get("openings"):
        ld["totalJobOpenings"] = r["openings"]
    if r.get("remote"):
        ld["jobLocationType"] = "TELECOMMUTE"
        if C.APPLICANT_COUNTRIES:
            ld["applicantLocationRequirements"] = [
                {"@type": "Country", "name": c} for c in C.APPLICANT_COUNTRIES
            ]
    return ld


def role_page(slug, vals=None, error=None, status=200):
    r = C.ROLES.get(slug)
    if not r or not (r.get("open", True) or r.get("filled") or r.get("closed")):
        raise HTTPException(404, "Not found")

    role_status = "open" if r.get("open", True) else "filled" if r.get("filled") else "closed"
    v = guides._v()
    other_slugs = [s for s in C.open_roles() if s != slug][:5]
    others = [(s, C.ROLES[s]["title"], C.TEAMS[C.ROLES[s]["team"]]) for s in other_slugs]

    body = careers_view.render_role_body(
        slug=slug,
        role=r,
        role_status=role_status,
        brand=v["brand"],
        privacy_email=config.PRIVACY_EMAIL,
        team_label=C.TEAMS[r["team"]],
        where_short=C.where(r),
        where_long=C.where(r, long=True),
        posted_label=_day(C.posted(r)),
        others=others,
        currencies=C.CURRENCIES,
        experience_opts=C.EXPERIENCE,
        start_opts=C.START,
        max_cv=C.MAX_CV,
        vals=vals,
        error=error,
    )

    meta_tail = (f"Apply online at {v['brand']}." if role_status == "open"
                 else f"This role has been {role_status}.")
    ld_list = [_job_ld(slug, r, v)] if role_status == "open" else []
    extra_kw = {} if role_status == "open" else {"index": False}
    return guides.render_layout(
        f"/careers/{slug}",
        f"{r['title']} ({C.where(r)}) | Careers at {v['brand']}",
        f"{r['summary']} {r['type']}, {C.where(r, long=True).lower()}. {meta_tail}",
        f"Careers · {C.TEAMS[r['team']]}",
        r["title"],
        None,
        body,
        [("Home", "/"), ("Careers", "/careers"), (r["title"], f"/careers/{slug}")],
        ld_list,
        updated=C.UPDATED,
        status=status,
        plain=True,
        home_nav=True,
        **extra_kw,
    )


def resolve_role_view(slug: str):
    """Return ('redirect', target) for moved slugs or ('html', (doc, status)) for visible roles."""
    if slug in C.MOVED:
        return "redirect", f"/careers/{C.MOVED[slug]}"
    return "html", role_page(slug)


async def submit_application(slug: str, request):
    """Validate and process multipart application POST, returning ('redirect', url) or ('html', (doc, status))."""
    if slug not in C.ROLES or not C.ROLES[slug].get("open", True):
        raise HTTPException(404, "Not found")

    form = await request.form()
    vals = {
        k: (form.get(k) if isinstance(form.get(k), str) else None)
        for k in _FORM_FIELDS
    }
    if (form.get("website") or "").strip():
        return "redirect", f"/careers/{slug}/thanks"

    up = form.get("cv")
    data = b""
    name = ""
    if up is not None and hasattr(up, "read"):
        data = await up.read(C.MAX_CV + 1)
        name = getattr(up, "filename", "") or ""

    try:
        C.apply(slug, vals, data, name, security.client_ip(request))
    except C.ApplyError as err:
        return "html", role_page(slug, vals, str(err), status=422)

    return "redirect", f"/careers/{slug}/thanks"


def _other_role_suggestions(slug):
    rest = [x for x in C.open_roles() if x != slug]
    seen_teams = set()
    picked = []
    for x in rest:
        if C.ROLES[x]["team"] not in seen_teams:
            seen_teams.add(C.ROLES[x]["team"])
            picked.append(x)
    return (picked + [x for x in rest if x not in picked])[:4]


def thanks_page(slug: str):
    r = C.ROLES.get(slug)
    if not r:
        raise HTTPException(404, "Not found")

    v = guides._v()
    others = _other_role_suggestions(slug)
    other_cards = [
        {
            "slug": x,
            "role": C.ROLES[x],
            "where": C.where(C.ROLES[x]),
            "team_label": C.TEAMS[C.ROLES[x]["team"]],
        }
        for x in others
    ]
    body = careers_view.render_thanks_body(
        role_title=r["title"],
        brand=v["brand"],
        other_cards=other_cards,
    )
    return guides.render_layout(
        f"/careers/{slug}/thanks",
        f"Application received | {v['brand']}",
        "Your application was received.",
        "Careers",
        "Application received",
        None,
        body,
        [("Home", "/"), ("Careers", "/careers"), (r["title"], f"/careers/{slug}"), ("Thank you", f"/careers/{slug}/thanks")],
        index=False,
        plain=True,
        home_nav=True,
    )


def urls():
    """Return [(path, lastmod, changefreq, priority)] for sitemap inclusion."""
    return [("/careers", C.UPDATED, "weekly", "0.6")] + [
        (f"/careers/{s}", C.UPDATED, "weekly", "0.5") for s in C.open_roles()
    ]


def admin_summary():
    return C.summary()


def admin_list(role: str, status: str, q: str, page: int):
    return C.search(role or None, status or None, q or None, page)


def admin_get(aid: str):
    a = C.applications.find_one({"_id": aid})
    if not a:
        raise NotFound("Application not found")
    return C.public(a)


def admin_update(aid: str, body: dict, user):
    try:
        a = C.update(aid, body.get("status"), body.get("notes"))
    except C.ApplyError as err:
        raise HTTPException(422, str(err))

    if not a:
        raise NotFound("Application not found")

    if body.get("status"):
        audit(user, "careers.status", aid, {"status": body["status"], "role": a.get("role")})
    return a


def admin_delete(aid: str, user):
    if not C.delete(aid):
        raise NotFound("Application not found")
    audit(user, "careers.delete", aid)
    return {"deleted": True}


def admin_cv(aid: str):
    try:
        f = C.cv(aid)
    except Exception:   # noqa: BLE001 - the bucket didn't answer
        raise HTTPException(502, "Couldn't fetch the CV from file storage. Try again in a minute.")

    if not f:
        raise NotFound("CV not found")
    return f


def _cell(x):
    """Prefix leading formula characters so spreadsheets treat cell text as literal data."""
    if x[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + x
    return x


def admin_export_csv(role: str, status: str, q: str, user):
    buf = io.StringIO()
    writer = csv.writer(buf)
    for row in C.export_rows(role or None, status or None, q or None):
        writer.writerow([_cell(c) for c in row])

    audit(user, "careers.export", role or "all", {"status": status})
    return buf.getvalue().encode("utf-8-sig")
