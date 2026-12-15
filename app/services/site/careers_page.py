"""Careers pages rendering, application form handling, and admin application helpers."""
import csv
from datetime import timedelta
import html
import io

from fastapi import HTTPException

from app.http.controllers.base import NotFound
from app.services import careers as C
from app.services.site import guides
from app.services.site.careers_assets import CSS, HOW, SCRIPT, TEAM_LINE, WHY, _P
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


def _ic(name, size=18):
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" '
        f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="{_P[name]}"/></svg>'
    )


def _day(d):
    return f"{d.strftime('%b')} {d.day}, {d.year}"


def _openings(r):
    n = r.get("openings")
    return f"{n} openings" if n and n > 1 else None


def _chips(r, team=True):
    out = [r["type"], C.where(r)] + ([C.TEAMS[r["team"]]] if team else [])
    html_ = "".join(f'<span class="chip">{e(x)}</span>' for x in out)
    if _openings(r):
        html_ += f'<span class="chip hi">{e(_openings(r))}</span>'
    return f'<div class="chips">{html_}</div>'


def _flow():
    steps_html = "".join(f"<li><b>{e(t)}</b><span>{e(d)}</span></li>" for t, d in HOW)
    return f'<ol class="flow">{steps_html}</ol>'


def _crumbs(items):
    trail = " › ".join(f'<a href="{u}">{e(n)}</a>' for n, u in items[:-1])
    return f'<nav class="crumbs" aria-label="Breadcrumb">{trail} › {e(items[-1][0])}</nav>'


def _role_row(slug, filled=False):
    r = C.ROLES[slug]
    extra_chip = '<span class="done">Filled</span>' if filled else (
        f'<span class="hi">{e(_openings(r))}</span>' if _openings(r) else ""
    )
    meta = f'<span>{e(r["type"])}</span><span>{e(C.where(r))}</span>{extra_chip}'
    cls = "jr filled" if filled else "jr"
    return (
        f'<a class="{cls}" href="/careers/{slug}"><span class="jr-main"><b>{e(r["title"])}</b>'
        f'<span>{e(r["summary"])}</span></span><span class="jr-meta">{meta}</span>'
        f'<span class="jr-go" aria-hidden="true">{_ic("arrow", 16)}</span></a>'
    )


def _team_count_label(open_slugs, filled_slugs):
    if open_slugs:
        suffix = "role" if len(open_slugs) == 1 else "roles"
        base = f"{len(open_slugs)} {suffix}"
    else:
        base = "No open roles"
    if filled_slugs:
        return f"{base}, {len(filled_slugs)} filled"
    return base


def careers_index_page():
    v = guides._v()
    slugs = C.open_roles()
    filled = C.filled_roles()
    teams = [
        (t, label, [s for s in slugs if C.ROLES[s]["team"] == t], [s for s in filled if C.ROLES[s]["team"] == t])
        for t, label in C.TEAMS.items()
    ]
    teams = [x for x in teams if x[2] or x[3]]

    tnav = f'<a href="#roles" aria-current="true">All roles<span>{len(slugs)}</span></a>' + "".join(
        f'<a href="#team-{t}">{e(label)}<span>{len(ss)}</span></a>'
        for t, label, ss, _ in teams
    )

    group_sections = []
    for t, label, ss, fs in teams:
        line_html = f"<p>{e(TEAM_LINE[t])}</p>" if t in TEAM_LINE else ""
        open_html = "".join(_role_row(x, filled=False) for x in ss)
        filled_html = "".join(_role_row(x, filled=True) for x in fs)
        group_sections.append(
            f'<section class="tsec" id="team-{t}" aria-labelledby="th-{t}"><div class="th">'
            f'<h3 id="th-{t}">{e(label)}</h3><span>{_team_count_label(ss, fs)}</span>{line_html}</div>'
            f'<div class="jlist">{open_html}{filled_html}</div></section>'
        )

    roles = "".join(group_sections) or "<p>We don't have open roles right now. Check back soon.</p>"
    stats = [
        (str(len(slugs)), "open roles"),
        (str(len([x for x in teams if x[2]])), "teams hiring"),
        (C.OFFICE["city"], f"office in {C.OFFICE['area']}"),
        ("1 week", "to hear back"),
    ]
    stats_html = "".join(f'<div><dt>{e(b)}</dt><dd>{e(a)}</dd></div>' for a, b in stats)
    why_html = "".join(
        f'<div class="wc"><span class="ibox">{_ic(i, 19)}</span><b>{e(t)}</b><p>{e(d)}</p></div>'
        for i, t, d in WHY
    )

    body = f"""{CSS}
<section class="cr-hero cr-top"><div class="cw">
{_crumbs([("Home", "/"), ("Careers", "/careers")])}
<p class="kick">Careers at {e(v['brand'])}</p>
<h1>Help local businesses answer every call.</h1>
<p class="lede">{e(v['brand'])} is an AI receptionist for roofers and other home-service businesses. It answers their calls and
website chats day and night, quotes from their own prices and books the job. We're a small team in Lahore, growing fast, and we're
hiring people who like to own their work.</p>
<div class="acts"><a class="btn primary" href="#roles">See open roles</a><a class="btn ghost" href="/">What we build</a></div>
<dl class="kpis">{stats_html}</dl>
</div></section>
<section class="blk" id="roles"><div class="cw">
<div class="sh"><div><h2>Open roles</h2><p>On-site at our office in Johar Town, Lahore; engineering roles are remote. Pick a role to see the details and apply.</p></div></div>
<div class="roles-grid"><nav class="tnav" aria-label="Teams"><div class="in">{tnav}</div></nav><div class="tlist">{roles}</div></div>
</div></section>
<section class="blk"><div class="cw">
<div class="sh"><div><h2>Why work here</h2></div></div>
<div class="why">{why_html}</div>
</div></section>
<section class="blk"><div class="cw">
<div class="sh"><div><h2>How we hire</h2><p>Five steps, usually two to three weeks from applying to an offer.</p></div></div>
{_flow()}
</div></section>
<section class="blk" style="padding-top:0;border-top:0"><div class="cw">
<div class="band"><div><h2>Don't see your role?</h2><p>Tell us what you'd do for {e(v['brand'])} and send your CV.</p></div>
<a class="btn primary" href="mailto:{e(config.HELLO_EMAIL)}?subject=Working%20at%20{e(v['brand'])}">Email {e(config.HELLO_EMAIL)}</a></div>
</div></section>
{SCRIPT}"""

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


def _field(name, label, value="", kind="text", required=True, hint="", attrs="", full=False):
    req = " required" if required else ""
    opt = "" if required else " <small>(optional)</small>"
    hint_html = f"<div class=hint>{e(hint)}</div>" if hint else ""
    full_cls = " full" if full else ""
    return (
        f'<div class="fl{full_cls}"><label for="f-{name}">{e(label)}{opt}</label>'
        f'<input id="f-{name}" name="{name}" type="{kind}" value="{e(value or "")}"{req}{attrs}>'
        f"{hint_html}</div>"
    )


def _options(options, value, empty="Choose…"):
    opts = "".join(f'<option{" selected" if o == value else ""}>{e(o)}</option>' for o in options)
    return f'<option value="">{e(empty)}</option>{opts}'


def _select(name, label, options, value=""):
    return (
        f'<div class="fl"><label for="f-{name}">{e(label)}</label>'
        f'<span class="selw"><select id="f-{name}" name="{name}" required>{_options(options, value)}</select></span></div>'
    )


def _pay(f):
    return (
        '<div class="fl"><label for="f-pay">Expected monthly pay <small>(optional)</small></label><div class="money">'
        '<span class="selw"><select id="f-pay_currency" name="pay_currency" aria-label="Currency">'
        f'{_options(C.CURRENCIES, f.get("pay_currency"), "Currency")}</select></span>'
        f'<input id="f-pay" name="pay" type="text" inputmode="decimal" value="{e(f.get("pay") or "")}" maxlength="80" placeholder="3,500">'
        "</div></div>"
    )


def _area(name, label, value="", required=True, hint=""):
    opt = "" if required else " <small>(optional)</small>"
    req = " required" if required else ""
    hint_html = f"<div class=hint>{e(hint)}</div>" if hint else ""
    return (
        f'<div class="fl full"><label for="f-{name}">{e(label)}{opt}</label>'
        f'<textarea id="f-{name}" name="{name}" maxlength="3000"{req}>{e(value or "")}</textarea>'
        f"{hint_html}</div>"
    )


def _form(slug, r, vals=None, error=None):
    f = vals or {}
    err = f'<p class="err" role="alert">{_ic("info", 18)}<span>{e(error)}</span></p>' if error else ""
    checked = " checked" if f.get("consent") else ""
    return f"""<section class="card apply" id="apply" aria-labelledby="apply-h">
<h2 id="apply-h"><span class="ibox">{_ic("upload", 17)}</span>Apply for this role</h2>
<p class="intro">It takes about five minutes. Fields marked optional can be left blank.</p>
{err}
<form method="post" action="/careers/{slug}#apply" enctype="multipart/form-data">
<fieldset class="fs"><legend><i>1</i>About you</legend><div class="fg">
{_field("name", "Full name", f.get("name"), attrs=' autocomplete="name" maxlength="100"')}
{_field("email", "Email", f.get("email"), "email", attrs=' autocomplete="email" maxlength="200"')}
{_field("phone", "Phone", f.get("phone"), "tel", attrs=' autocomplete="tel" maxlength="40" placeholder="+92 300 1234567"')}
{_field("location", "City and country", f.get("location"), attrs=' autocomplete="address-level2" maxlength="100" placeholder="Lahore, Pakistan"')}
{_field("linkedin", "LinkedIn profile", f.get("linkedin"), "url", required=False, attrs=' maxlength="300" placeholder="https://www.linkedin.com/in/your-name"')}
{_pay(f)}
</div></fieldset>
<fieldset class="fs"><legend><i>2</i>Your experience</legend><div class="fg">
{_select("experience", "Years of relevant experience", C.EXPERIENCE, f.get("experience"))}
{_select("start", "When could you start?", C.START, f.get("start"))}
{_area("answer", r["question"], f.get("answer"), hint="A few sentences is plenty.")}
{_area("message", "Anything else you'd like us to know?", f.get("message"), required=False)}
</div></fieldset>
<fieldset class="fs"><legend><i>3</i>Your CV</legend>
<label class="drop" for="f-cv"><span class="ibox">{_ic("upload", 22)}</span>
<span><b data-name>Choose your CV or drag it here</b><span data-hint>PDF or Word (.pdf, .docx, .doc), up to 5 MB</span></span>
<input id="f-cv" name="cv" type="file" required data-max="{C.MAX_CV}"
 accept=".pdf,.doc,.docx,application/pdf,application/msword,application/vnd.openxmlformats-officedocument.wordprocessingml.document"></label>
</fieldset>
<div class="hp" aria-hidden="true"><label for="f-website">Leave this empty</label><input id="f-website" name="website" tabindex="-1" autocomplete="off"></div>
<label class="consent"><input type="checkbox" name="consent" value="1" required{checked}>
<span>I agree that {e(guides._v()['brand'])} can keep my application and CV to consider me for this and similar roles. I can ask for them
to be deleted at any time by emailing <a href="mailto:{e(config.PRIVACY_EMAIL)}">{e(config.PRIVACY_EMAIL)}</a>.</span></label>
<div class="submit"><button class="btn primary" type="submit">Send application</button><span>We reply within a week.</span></div>
</form>
</section>"""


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


def _role_card(icon, title, inner):
    return f'<section class="card"><h2><span class="ibox">{_ic(icon, 17)}</span>{e(title)}</h2>{inner}</section>'


def _role_list(items, cls="ck"):
    rows = "".join(f"<li>{e(x)}</li>" for x in items)
    return f'<ul class="{cls}">{rows}</ul>'


def role_page(slug, vals=None, error=None, status=200):
    r = C.ROLES.get(slug)
    if not r or not (r.get("open", True) or r.get("filled")):
        raise HTTPException(404, "Not found")

    filled = not r.get("open", True)
    v = guides._v()

    status_row = (
        [("Status", "Filled")]
        if filled
        else ([("Openings", str(r["openings"]))] if r.get("openings") else [])
    )
    fact_rows = (
        [("Team", C.TEAMS[r["team"]]), ("Type", r["type"]), ("Location", C.where(r, long=True))]
        + status_row
        + [("Posted", _day(C.posted(r)))]
    )
    facts = "".join(f"<div><span>{e(k)}</span><b>{e(val)}</b></div>" for k, val in fact_rows)

    others = [s for s in C.open_roles() if s != slug][:5]
    others_html = "".join(
        f'<a href="/careers/{s}">{e(C.ROLES[s]["title"])}<small>{e(C.TEAMS[C.ROLES[s]["team"]])}</small></a>'
        for s in others
    )

    how_steps = '<ol class="steps">' + "".join(f"<li><b>{e(t)}.</b> {e(d)}</li>" for t, d in HOW) + "</ol>"
    main = "".join([
        _role_card("info", "About the role", f"<p>{e(r['about'])}</p>"),
        _role_card("list", "What you'll do", _role_list(r["do"], "ck blue")) if r.get("do") else "",
        _role_card("check", "What you need", _role_list(r["need"])) if r.get("need") else "",
        _role_card("star", "Nice to have", _role_list(r["nice"], "ck blue")) if r.get("nice") else "",
        "" if filled else _role_card("steps", "How we hire", how_steps),
        "" if filled else _form(slug, r, vals, error),
    ])

    side = (
        '<div class="cta-side"><b>This role is filled</b><p>We\'ve hired for it and aren\'t taking applications. '
        'See the other open roles below.</p></div>'
        if filled
        else (
            '<div class="cta-side"><b>Interested?</b><p>Applying takes about five minutes. Have your CV ready as a PDF or Word file.</p>'
            '<a class="btn primary" href="#apply">Apply now</a></div>'
        )
    )
    if others:
        side += f'<nav class="others" aria-label="Other open roles"><h3>Other open roles</h3>{others_html}</nav>'

    acts = "" if filled else '<div class="acts" style="margin-top:26px"><a class="btn primary" href="#apply">Apply now</a></div>'
    body = f"""{CSS}
<section class="cr-hero"><div class="cw">
{_crumbs([("Home", "/"), ("Careers", "/careers"), (r["title"], f"/careers/{slug}")])}
<div class="hero-grid role-hero"><div>
<h1>{e(r["title"])}</h1>
<p class="lede">{e(r["summary"])}</p>
{_chips(r)}
{acts}
</div>
<div class="facts">{facts}</div></div>
</div></section>
<div class="cw rbody"><div class="stackc">{main}</div>
<aside class="rside" aria-label="About this role"><div class="in">{side}</div></aside></div>
{SCRIPT}"""

    meta_tail = "This role has been filled." if filled else f"Apply online at {v['brand']}."
    ld_list = [] if filled else [_job_ld(slug, r, v)]
    extra_kw = {"index": False} if filled else {}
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
    """Return ('redirect', target) for moved slugs or ('html', (doc, status)) for active/filled roles."""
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
    nxt = "".join(f"<li><b>{e(t)}</b><span>{e(d)}</span></li>" for t, d in HOW[1:])
    others = _other_role_suggestions(slug)
    cards = "".join(
        f'<a class="rc" href="/careers/{x}"><b>{e(C.ROLES[x]["title"])}</b><p>{e(C.ROLES[x]["summary"])}</p>'
        f'<div class="foot">{_chips(C.ROLES[x])}<span class="go">View role {_ic("arrow", 15)}</span></div></a>'
        for x in others
    )
    more_section = (
        '<section class="blk"><div class="cw"><div class="sh"><div><h2>Other open roles</h2>'
        f'<p>You can apply for more than one.</p></div></div><div class="grid2">{cards}</div></div></section>'
        if cards
        else ""
    )

    body = (
        f'{CSS}<section class="cr-hero"><div class="cw"><div class="done">'
        f'<span class="ibox">{_ic("check", 30)}</span>'
        f'<h1>Application received</h1><p>Thank you. We\'ve received your application for <b>{e(r["title"])}</b>. '
        'We read every application, and if you applied for this role before, this one replaces the earlier one.</p>'
        '<div class="acts"><a class="btn primary" href="/careers">All open roles</a>'
        f'<a class="btn ghost" href="/">About {e(v["brand"])}</a></div></div></div></section>'
        '<section class="blk"><div class="cw"><div class="sh"><div><h2>What happens next</h2>'
        '<p>Usually two to three weeks from here to an offer.</p></div></div>'
        f'<ol class="flow next">{nxt}</ol></div></section>'
        f"{more_section}{SCRIPT}"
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
