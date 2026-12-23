"""HTML view renderers for /careers, /careers/<role>, and /careers/<role>/thanks screens."""
import html

from app.resources import render_template
from app.resources.css import careers_css

e = html.escape

_ICON_PATHS = {
    "bolt": "M13 2 4 14h7l-1 8 9-12h-7z",
    "heart": "M12 20s-7-4.4-9-9a5 5 0 0 1 9-3 5 5 0 0 1 9 3c-2 4.6-9 9-9 9z",
    "home": "M3 10.5 12 3l9 7.5M5 9v11h5v-6h4v6h5V9",
    "clock": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18M12 7v5l3 2",
    "info": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18M12 11v5M12 8h.01",
    "list": "M9 6h12M9 12h12M9 18h12M4 6h.01M4 12h.01M4 18h.01",
    "check": "M9 12l2 2 4-4M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18",
    "star": "M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z",
    "steps": "M4 19h4v-4h4v-4h4V7h4",
    "upload": "M12 16V4M7 9l5-5 5 5M4 20h16",
    "arrow": "M5 12h14M13 6l6 6-6 6",
    "back": "M19 12H5M11 18l-6-6 6-6",
}

WHY_ITEMS = [
    ("bolt", "Real ownership", "A small team means your work ships and your ideas get used. No layers between you and the people who decide."),
    ("heart", "A product owners need", "Every missed call is a lost job for a roofer. You'll help local businesses answer every one of them."),
    (
        "home",
        "An office in Lahore",
        "Most roles work from our office in Johar Town, Lahore; engineering roles are remote, "
        "from anywhere. Calling and sales roles work US business hours.",
    ),
    ("clock", "Quick, clear hiring", "We read every application and reply within a week. You'll know the pay and hours before you say yes."),
]

TEAM_LINES = {
    "sales": "Find the owners who miss calls, and show them what Reyoz does.",
    "engineering": "Build the product that answers the phone.",
    "quality": "Make sure every release, and every call, is right.",
    "growth": "Partnerships that bring us customers.",
    "people": "Hire well, and look after the people who join.",
}

HIRING_STEPS = [
    ("Apply", "Send the form with your CV."),
    ("We read it", "If your experience fits, we contact you by email or phone within a week."),
    ("A short call", "15 to 20 minutes about you and the role."),
    ("Interview", "Experience and skills valitidation, with a few practical questions."),
    ("Offer", "The pay, the hours and the start date, in writing."),
]


def _ic(name: str, size: int = 18) -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" '
        f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="{_ICON_PATHS[name]}"/></svg>'
    )


def _openings_badge(role: dict) -> str | None:
    count = role.get("openings")
    return f"{count} openings" if count and count > 1 else None


def _chips(role: dict, where_text: str, team_label: str | None = None) -> str:
    out = [role["type"], where_text] + ([team_label] if team_label else [])
    html_ = "".join(f'<span class="chip">{e(x)}</span>' for x in out)
    openings = _openings_badge(role)
    if openings:
        html_ += f'<span class="chip hi">{e(openings)}</span>'
    return f'<div class="chips">{html_}</div>'


def _flow() -> str:
    steps_html = "".join(f"<li><b>{e(t)}</b><span>{e(d)}</span></li>" for t, d in HIRING_STEPS)
    return f'<ol class="flow">{steps_html}</ol>'


def _crumbs(items: list[tuple[str, str]]) -> str:
    trail = " › ".join(f'<a href="{u}">{e(n)}</a>' for n, u in items[:-1])
    return f'<nav class="crumbs" aria-label="Breadcrumb">{trail} › {e(items[-1][0])}</nav>'


def _role_row(slug: str, role: dict, where_text: str, status: str = "open") -> str:
    openings = _openings_badge(role)
    status_label = (f'{role["openings"]} filled' if status == "filled" and (role.get("openings") or 0) > 1
                    else status.title())
    extra_chip = (f'<span class="done">{e(status_label)}</span>' if status != "open"
                  else (f'<span class="hi">{e(openings)}</span>' if openings else ""))
    meta = f'<span>{e(role["type"])}</span><span>{e(where_text)}</span>{extra_chip}'
    cls = "jr " + status if status != "open" else "jr"
    return (
        f'<a class="{cls}" href="/careers/{slug}"><span class="jr-main"><b>{e(role["title"])}</b>'
        f'<span>{e(role["summary"])}</span></span><span class="jr-meta">{meta}</span>'
        f'<span class="jr-go" aria-hidden="true">{_ic("arrow", 16)}</span></a>'
    )


def _team_count_label(open_count: int, filled_count: int, closed_count: int = 0) -> str:
    if closed_count:
        return f"{open_count} open, {filled_count} filled, {closed_count} closed"
    if open_count:
        suffix = "role" if open_count == 1 else "roles"
        base = f"{open_count} {suffix}"
    else:
        base = "No open roles"
    if filled_count:
        return f"{base}, {filled_count} filled"
    return base


def render_careers_index_body(
    *,
    brand: str,
    hello_email: str,
    open_count: int,
    teams_data: list[dict],
    stats: list[tuple[str, str]],
) -> str:
    tnav = f'<a href="#roles" aria-current="true">All roles<span>{open_count}</span></a>' + "".join(
        f'<a href="#team-{td["slug"]}">{e(td["label"])}<span>{len(td["open_roles"])}</span></a>'
        for td in teams_data
    )

    group_sections = []
    for td in teams_data:
        team_slug = td["slug"]
        line_html = f"<p>{e(TEAM_LINES[team_slug])}</p>" if team_slug in TEAM_LINES else ""
        open_html = "".join(
            _role_row(item["slug"], item["role"], item["where"])
            for item in td["open_roles"]
        )
        filled_html = "".join(
            _role_row(item["slug"], item["role"], item["where"], status="filled")
            for item in td["filled_roles"]
        )
        closed_html = "".join(
            _role_row(item["slug"], item["role"], item["where"], status="closed")
            for item in td["closed_roles"]
        )
        if team_slug == "engineering":
            count_html = ""
        elif team_slug == "quality":
            count = len(td["open_roles"]) + len(td["filled_roles"]) + len(td["closed_roles"])
            count_html = f'<span>{count} {"role" if count == 1 else "roles"}</span>'
        else:
            count_html = f'<span>{_team_count_label(len(td["open_roles"]), len(td["filled_roles"]), len(td["closed_roles"]))}</span>'
        group_sections.append(
            f'<section class="tsec" id="team-{team_slug}" aria-labelledby="th-{team_slug}"><div class="th">'
            f'<h3 id="th-{team_slug}">{e(td["label"])}</h3>{count_html}{line_html}</div>'
            f'<div class="jlist">{open_html}{filled_html}{closed_html}</div></section>'
        )

    roles = "".join(group_sections) or "<p>We don't have open roles right now. Check back soon.</p>"
    stats_html = "".join(f'<div><dt>{e(b)}</dt><dd>{e(a)}</dd></div>' for a, b in stats)
    why_html = "".join(
        f'<div class="wc"><span class="ibox">{_ic(i, 19)}</span><b>{e(t)}</b><p>{e(d)}</p></div>'
        for i, t, d in WHY_ITEMS
    )

    return render_template(
        "careers_index.html",
        {
            "CSS": careers_css(),
            "CRUMBS": _crumbs([("Home", "/"), ("Careers", "/careers")]),
            "BRAND": e(brand),
            "STATS_HTML": stats_html,
            "TNAV": tnav,
            "ROLES": roles,
            "WHY_HTML": why_html,
            "FLOW": _flow(),
            "HELLO_EMAIL": e(hello_email),
        },
    ).rstrip("\n")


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


def _pay(f, currencies):
    return (
        '<div class="fl"><label for="f-pay">Expected monthly pay <small>(optional)</small></label><div class="money">'
        '<span class="selw"><select id="f-pay_currency" name="pay_currency" aria-label="Currency">'
        f'{_options(currencies, f.get("pay_currency"), "Currency")}</select></span>'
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


def _render_apply_form(
    slug: str,
    role: dict,
    *,
    brand: str,
    privacy_email: str,
    currencies: tuple,
    experience_opts: tuple,
    start_opts: tuple,
    max_cv: int,
    vals=None,
    error=None,
) -> str:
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
{_pay(f, currencies)}
</div></fieldset>
<fieldset class="fs"><legend><i>2</i>Your experience</legend><div class="fg">
{_select("experience", "Years of relevant experience", experience_opts, f.get("experience"))}
{_select("start", "When could you start?", start_opts, f.get("start"))}
{_area("answer", role["question"], f.get("answer"), hint="A few sentences is plenty.")}
{_area("message", "Anything else you'd like us to know?", f.get("message"), required=False)}
</div></fieldset>
<fieldset class="fs"><legend><i>3</i>Your CV</legend>
<label class="drop" for="f-cv"><span class="ibox">{_ic("upload", 22)}</span>
<span><b data-name>Choose your CV or drag it here</b><span data-hint>PDF or Word (.pdf, .docx, .doc), up to 5 MB</span></span>
<input id="f-cv" name="cv" type="file" required data-max="{max_cv}"
 accept=".pdf,.doc,.docx,application/pdf,application/msword,application/vnd.openxmlformats-officedocument.wordprocessingml.document"></label>
</fieldset>
<div class="hp" aria-hidden="true"><label for="f-website">Leave this empty</label><input id="f-website" name="website" tabindex="-1" autocomplete="off"></div>
<label class="consent"><input type="checkbox" name="consent" value="1" required{checked}>
<span>I agree that {e(brand)} can keep my application and CV to consider me for this and similar roles. I can ask for them
to be deleted at any time by emailing <a href="mailto:{e(privacy_email)}">{e(privacy_email)}</a>.</span></label>
<div class="submit"><button class="btn primary" type="submit">Send application</button><span>We reply within a week.</span></div>
</form>
</section>"""


def _role_card(icon: str, title: str, inner: str) -> str:
    return f'<section class="card"><h2><span class="ibox">{_ic(icon, 17)}</span>{e(title)}</h2>{inner}</section>'


def _role_list(items: list, cls: str = "ck") -> str:
    rows = "".join(f"<li>{e(x)}</li>" for x in items)
    return f'<ul class="{cls}">{rows}</ul>'


def render_role_body(
    *,
    slug: str,
    role: dict,
    role_status: str,
    brand: str,
    privacy_email: str,
    team_label: str,
    where_short: str,
    where_long: str,
    posted_label: str,
    others: list[tuple[str, str, str]],
    currencies: tuple,
    experience_opts: tuple,
    start_opts: tuple,
    max_cv: int,
    vals=None,
    error=None,
) -> str:
    open_role = role_status == "open"
    if open_role:
        status_row = [("Openings", str(role["openings"]))] if role.get("openings") else []
    else:
        status_label = (f'{role["openings"]} positions filled'
                        if role_status == "filled" and (role.get("openings") or 0) > 1 else role_status.title())
        status_row = [("Status", status_label)]
    fact_rows = (
        [("Team", team_label), ("Type", role["type"]), ("Location", where_long)]
        + status_row
        + [("Posted", posted_label)]
    )
    facts = "".join(f"<div><span>{e(k)}</span><b>{e(val)}</b></div>" for k, val in fact_rows)

    others_html = "".join(
        f'<a href="/careers/{s}">{e(title)}<small>{e(t_label)}</small></a>'
        for s, title, t_label in others
    )

    how_steps = '<ol class="steps">' + "".join(f"<li><b>{e(t)}.</b> {e(d)}</li>" for t, d in HIRING_STEPS) + "</ol>"
    form_html = "" if not open_role else _render_apply_form(
        slug,
        role,
        brand=brand,
        privacy_email=privacy_email,
        currencies=currencies,
        experience_opts=experience_opts,
        start_opts=start_opts,
        max_cv=max_cv,
        vals=vals,
        error=error,
    )
    main = "".join([
        _role_card("info", "About the role", f"<p>{e(role['about'])}</p>"),
        _role_card("list", "What you'll do", _role_list(role["do"], "ck blue")) if role.get("do") else "",
        _role_card("check", "What you need", _role_list(role["need"])) if role.get("need") else "",
        _role_card("star", "Nice to have", _role_list(role["nice"], "ck blue")) if role.get("nice") else "",
        "" if not open_role else _role_card("steps", "How we hire", how_steps),
        form_html,
    ])

    side = (
        '<div class="cta-side"><b>This role is filled</b><p>We\'ve hired for it and aren\'t taking applications. '
        'See the other open roles below.</p></div>'
        if role_status == "filled"
        else (
            '<div class="cta-side"><b>This role is closed</b><p>We aren\'t taking applications for it. '
            'See the other open roles below.</p></div>'
            if role_status == "closed"
            else (
                '<div class="cta-side"><b>Interested?</b><p>Applying takes about five minutes. Have your CV ready as a PDF or Word file.</p>'
                '<a class="btn primary" href="#apply">Apply now</a></div>'
            )
        )
    )
    if others_html:
        side += f'<nav class="others" aria-label="Other open roles"><h3>Other open roles</h3>{others_html}</nav>'

    acts = "" if not open_role else '<div class="acts" style="margin-top:26px"><a class="btn primary" href="#apply">Apply now</a></div>'

    return render_template(
        "careers_role.html",
        {
            "CSS": careers_css(),
            "CRUMBS": _crumbs([("Home", "/"), ("Careers", "/careers"), (role["title"], f"/careers/{slug}")]),
            "TITLE": e(role["title"]),
            "SUMMARY": e(role["summary"]),
            "CHIPS": _chips(role, where_short, team_label),
            "ACTS": acts,
            "FACTS": facts,
            "MAIN": main,
            "SIDE": side,
        },
    ).rstrip("\n")


def render_thanks_body(*, role_title: str, brand: str, other_cards: list[dict]) -> str:
    nxt = "".join(f"<li><b>{e(t)}</b><span>{e(d)}</span></li>" for t, d in HIRING_STEPS[1:])
    cards = "".join(
        f'<a class="rc" href="/careers/{item["slug"]}"><b>{e(item["role"]["title"])}</b>'
        f'<p>{e(item["role"]["summary"])}</p>'
        f'<div class="foot">{_chips(item["role"], item["where"], item["team_label"])}'
        f'<span class="go">View role {_ic("arrow", 15)}</span></div></a>'
        for item in other_cards
    )
    more_section = (
        '<section class="blk"><div class="cw"><div class="sh"><div><h2>Other open roles</h2>'
        f'<p>You can apply for more than one.</p></div></div><div class="grid2">{cards}</div></div></section>'
        if cards
        else ""
    )

    return render_template(
        "careers_thanks.html",
        {
            "CSS": careers_css(),
            "CHECK_ICON": _ic("check", 30),
            "TITLE": e(role_title),
            "BRAND": e(brand),
            "NEXT_STEPS": nxt,
            "MORE_SECTION": more_section,
        },
    ).rstrip("\n")
