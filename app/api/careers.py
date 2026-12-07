"""Careers: /careers (the open roles), /careers/<role> (the role and its application form), and the platform admin's
list of applications (/api/platform/careers/...). Roles and storage: app/careers.py.

The pages draw their own hero and sections inside the site's header and footer (guides.layout, plain=True), on one
centered width so the hero, the roles and the form line up. The form works without JavaScript: a plain multipart POST
to /careers/<role>, then a redirect to /careers/<role>/thanks; a mistake re-shows the form with what the applicant typed
and what to fix. /site/careers.js only adds niceties (the chosen CV's name, a size warning). Each role page carries
JobPosting structured data so it can show in Google's job search."""
import csv
import html
import io
from datetime import timedelta

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from .. import careers as C, config, security
from ..auth import platform_admin
from ..services.common import audit
from .base import ApiRouter, NotFound
from .guides import _v, layout

router = APIRouter()
api = ApiRouter()
e = html.escape
LOCATION = "Remote (US)"

_P = {   # small line icons (24x24, stroke)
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


def _ic(name, size=18):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="{_P[name]}"/></svg>')


CSS = """<style>
/* one width for everything: the content uses the header's side padding, so its left edge lines up with the logo; on
   very wide screens the header, the content and the footer are centered together at the same width */
.cw{max-width:1440px;margin:0 auto;padding:0 clamp(16px,3.5vw,72px)}
.top .wrap,footer .wrap{max-width:1440px;margin-left:auto;margin-right:auto}
.cr-hero{border-bottom:1px solid var(--line);background:radial-gradient(900px 420px at 85% -20%,rgba(59,130,246,.22),transparent 70%),
 radial-gradient(700px 320px at -10% 120%,rgba(79,70,229,.13),transparent 70%)}
.cr-hero .cw{padding-top:clamp(28px,4vw,48px);padding-bottom:clamp(40px,6vw,76px)}
.cr-hero .crumbs{margin-bottom:clamp(24px,4vw,44px)}
.hero-grid{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);gap:clamp(28px,5vw,72px);align-items:center}
.eyebrow{display:inline-flex;align-items:center;gap:8px;font-size:13px;font-weight:600;color:#86efac;padding:5px 12px 5px 10px;border-radius:999px;
 background:rgba(74,222,128,.08);border:1px solid rgba(74,222,128,.25)}
.eyebrow i{width:7px;height:7px;border-radius:50%;background:#4ade80;box-shadow:0 0 0 4px rgba(74,222,128,.18)}
.eyebrow.blue{color:#93c5fd;background:rgba(59,130,246,.1);border-color:rgba(96,165,250,.3)}.eyebrow.blue i{background:#60a5fa;box-shadow:0 0 0 4px rgba(96,165,250,.18)}
.cr-hero h1{font-size:clamp(36px,4.6vw,60px);line-height:1.05;letter-spacing:-.035em;margin:18px 0 16px;color:#fff;font-weight:650}
.lede{font-size:clamp(17px,1.5vw,19.5px);line-height:1.6;color:var(--ink2);max-width:640px;margin:0 0 26px}
.acts{display:flex;gap:12px;flex-wrap:wrap}.acts .btn{font-size:15px;padding:12px 22px}
.stats{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.stat{padding:20px 22px;border-radius:16px;border:1px solid var(--line);background:rgba(255,255,255,.03)}
.stat b{display:block;font-size:30px;font-weight:650;color:#fff;letter-spacing:-.02em;line-height:1.15}.stat span{font-size:14px;color:var(--mut)}
.blk{padding:clamp(44px,6vw,80px) 0}.blk+.blk{border-top:1px solid var(--line)}
.sh{display:flex;align-items:flex-end;justify-content:space-between;gap:20px;flex-wrap:wrap;margin-bottom:26px}
.sh h2{font-size:clamp(24px,2.4vw,32px);letter-spacing:-.02em;margin:0;color:#fff;font-weight:650}
.sh p{margin:6px 0 0;color:var(--mut);font-size:15.5px}
.pills{display:flex;gap:8px;flex-wrap:wrap}
.pill{font-size:13.5px;font-weight:600;padding:7px 14px;border-radius:999px;border:1px solid var(--line2);color:var(--ink2);text-decoration:none;background:rgba(255,255,255,.02)}
.pill:hover{color:#fff;border-color:#3b82f6}.pill span{color:var(--mut);margin-left:5px;font-weight:500}
.team{scroll-margin-top:90px}.team+.team{margin-top:36px}
.team h3{display:flex;align-items:center;gap:10px;font-size:12.5px;letter-spacing:.12em;text-transform:uppercase;color:var(--mut);margin:0 0 14px;font-weight:600}
.team h3::after{content:"";flex:1;height:1px;background:var(--line)}
.grid2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.rc{display:flex;flex-direction:column;gap:12px;padding:24px;border-radius:18px;border:1px solid var(--line);
 background:linear-gradient(180deg,rgba(255,255,255,.04),rgba(255,255,255,.01));text-decoration:none;color:var(--ink2);transition:border-color .2s,transform .2s,background .2s}
.rc:hover{border-color:rgba(96,165,250,.5);transform:translateY(-2px);background:linear-gradient(180deg,rgba(59,130,246,.08),rgba(255,255,255,.01))}
.rc b{font-size:19px;color:#fff;font-weight:600;line-height:1.3}
.rc p{margin:0;font-size:15px;line-height:1.6}
.rc .foot{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-top:auto;padding-top:6px}
.rc .go{display:inline-flex;align-items:center;gap:6px;font-size:14px;font-weight:650;color:#7fb0ff;white-space:nowrap}
.chips{display:flex;gap:6px;flex-wrap:wrap}
.chip{display:inline-block;font-size:12.5px;font-weight:600;padding:3px 10px;border-radius:999px;border:1px solid var(--line2);color:var(--ink2);white-space:nowrap}
.chip.hi{border-color:rgba(74,222,128,.4);color:#86efac;background:rgba(74,222,128,.06)}
.why{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}
.wc{padding:22px;border-radius:16px;border:1px solid var(--line);background:rgba(255,255,255,.02)}
.ibox{width:38px;height:38px;border-radius:10px;display:grid;place-items:center;background:rgba(59,130,246,.14);color:#7fb0ff;flex:none}
.wc .ibox{margin-bottom:14px}
.wc b{display:block;color:#fff;font-size:16.5px;margin-bottom:6px}.wc p{margin:0;font-size:14.5px;line-height:1.6;color:var(--ink2)}
.flow{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:14px;counter-reset:f;list-style:none;padding:0;margin:0}
.flow li{counter-increment:f;padding:20px;border-radius:16px;border:1px solid var(--line);background:rgba(255,255,255,.02);margin:0}
.flow li::before{content:counter(f);display:grid;place-items:center;width:30px;height:30px;border-radius:50%;background:rgba(59,130,246,.18);color:#7fb0ff;font-weight:700;font-size:14px;margin-bottom:12px}
.flow b{display:block;color:#fff;margin-bottom:4px;font-size:15.5px}.flow span{font-size:14px;line-height:1.55;color:var(--ink2)}
.band{display:flex;justify-content:space-between;align-items:center;gap:20px;flex-wrap:wrap;padding:clamp(24px,3vw,36px);border-radius:20px;
 border:1px solid rgba(96,165,250,.3);background:radial-gradient(600px 200px at 0 0,rgba(59,130,246,.18),transparent),#0a1129}
.band h2{margin:0 0 6px;color:#fff;font-size:22px}.band p{margin:0;color:var(--ink2)}
/* a role */
.rbody{display:grid;grid-template-columns:minmax(0,1fr) 360px;gap:clamp(28px,4vw,48px);align-items:start;padding-top:clamp(32px,4vw,56px);padding-bottom:clamp(56px,7vw,96px)}
.stackc{display:grid;gap:20px;min-width:0}
.card{padding:clamp(22px,2.6vw,32px);border-radius:20px;border:1px solid var(--line);background:linear-gradient(180deg,rgba(255,255,255,.035),rgba(255,255,255,.01))}
.card h2{display:flex;align-items:center;gap:12px;font-size:20px;color:#fff;margin:0 0 16px;letter-spacing:-.01em;font-weight:600}
.card h2 .ibox{width:34px;height:34px;border-radius:9px}
.card>p{margin:0;font-size:16.5px;line-height:1.75;color:var(--ink2)}
.ck{list-style:none;padding:0;margin:0;display:grid;gap:12px}
.ck li{position:relative;padding-left:34px;margin:0;font-size:16px;line-height:1.6;color:var(--ink2)}
.ck li::before{content:"";position:absolute;left:0;top:2px;width:22px;height:22px;border-radius:50%;background:rgba(74,222,128,.13)}
.ck li::after{content:"";position:absolute;left:7px;top:8px;width:8px;height:4.5px;border-left:2px solid #4ade80;border-bottom:2px solid #4ade80;transform:rotate(-45deg)}
.ck.blue li::before{background:rgba(96,165,250,.14)}.ck.blue li::after{border-color:#7fb0ff}
.rside .in{position:sticky;top:92px;display:grid;gap:16px}
.facts{display:grid;gap:0;padding:6px 20px;border-radius:18px;border:1px solid var(--line);background:rgba(255,255,255,.025)}
.facts div{display:flex;justify-content:space-between;gap:12px;padding:13px 0;font-size:14.5px}.facts div+div{border-top:1px solid var(--line)}
.facts span{color:var(--mut)}.facts b{color:#fff;text-align:right;font-weight:600}
.cta-side{padding:22px;border-radius:18px;border:1px solid rgba(96,165,250,.3);background:radial-gradient(300px 140px at 0 0,rgba(59,130,246,.2),transparent),#0a1129}
.cta-side b{display:block;color:#fff;font-size:17px;margin-bottom:6px}.cta-side p{margin:0 0 16px;font-size:14.5px;color:var(--ink2);line-height:1.55}
.cta-side .btn{width:100%;justify-content:center;font-size:15px;padding:12px 18px}
.others{padding:18px 20px;border-radius:18px;border:1px solid var(--line)}
.others h3{font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:var(--mut);margin:0 0 8px;font-weight:600}
.others a{display:flex;justify-content:space-between;gap:10px;padding:9px 0;color:var(--ink2);text-decoration:none;font-size:14.5px}
.others a+a{border-top:1px solid var(--line)}.others a:hover{color:#fff}.others a small{color:var(--mut);white-space:nowrap}
/* the form */
.apply{scroll-margin-top:90px;border-color:rgba(96,165,250,.3);background:radial-gradient(700px 240px at 0 0,rgba(59,130,246,.13),transparent),#0a1129}
.apply .intro{margin:-6px 0 24px;color:var(--ink2);font-size:15.5px}
.fs{border:0;padding:0;margin:0}.fs+.fs{margin-top:28px;padding-top:24px;border-top:1px solid var(--line)}
.fs legend{display:flex;align-items:center;gap:10px;font-size:15px;font-weight:600;color:#fff;margin:0 0 16px;padding:0}
.fs legend i{font-style:normal;display:grid;place-items:center;width:24px;height:24px;border-radius:50%;background:rgba(59,130,246,.2);color:#93c5fd;font-size:12.5px;font-weight:700}
.fg{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px 18px}
.fg .full{grid-column:1/-1}
.fl label{display:block;font-size:14px;font-weight:600;color:#fff;margin-bottom:7px}.fl label small{font-weight:400;color:var(--mut)}
.fl input,.fl select,.fl textarea{width:100%;font:inherit;font-size:15.5px;color:var(--ink);background:#060b1d;border:1px solid var(--line2);
 border-radius:11px;padding:12px 14px;transition:border-color .15s}
.fl input:hover,.fl select:hover,.fl textarea:hover{border-color:rgba(255,255,255,.24)}
.fl textarea{min-height:124px;resize:vertical;line-height:1.55}
.fl input:focus,.fl select:focus,.fl textarea:focus{outline:2px solid #3b82f6;outline-offset:1px;border-color:transparent}
.fl .hint{font-size:13px;color:var(--mut);margin-top:6px}
.drop{position:relative;display:flex;align-items:center;gap:16px;padding:22px;border-radius:14px;border:1.5px dashed rgba(96,165,250,.45);
 background:rgba(59,130,246,.05);cursor:pointer;transition:background .15s,border-color .15s}
.drop:hover,.drop.over{background:rgba(59,130,246,.1);border-color:#60a5fa}.drop:focus-within{outline:2px solid #3b82f6;outline-offset:2px}
.drop input{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer}
.drop .ibox{width:46px;height:46px;border-radius:12px}
.drop b{display:block;color:#fff;font-size:15.5px}.drop span{font-size:13.5px;color:var(--mut)}
.drop.has b{color:#86efac}.drop.bad b{color:#fca5a5}
.consent{display:flex;gap:12px;align-items:flex-start;font-size:14.5px;line-height:1.6;color:var(--ink2);margin-top:26px}
.consent input{margin-top:3px;width:18px;height:18px;flex:none;accent-color:#3b82f6}
.submit{display:flex;align-items:center;gap:16px;flex-wrap:wrap;margin-top:22px}
.submit .btn{font-size:16px;padding:13px 28px;border:0;cursor:pointer}.submit span{font-size:14px;color:var(--mut)}
.err{display:flex;gap:10px;align-items:flex-start;padding:13px 16px;border-radius:12px;border:1px solid rgba(248,113,113,.45);background:rgba(248,113,113,.1);color:#fecaca;margin:0 0 22px}
.hp{position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden}
.done{max-width:640px;margin:0 auto;text-align:center;padding:clamp(56px,8vw,110px) 0}
.done .ibox{width:64px;height:64px;border-radius:50%;margin:0 auto 22px;background:rgba(74,222,128,.14);color:#4ade80}
.done h1{font-size:clamp(30px,3.4vw,42px);color:#fff;letter-spacing:-.03em;margin:0 0 12px}.done p{color:var(--ink2);font-size:17px;line-height:1.65;margin:0 0 12px}
.done .acts{justify-content:center;margin-top:26px}
@media (max-width:1080px){.why{grid-template-columns:repeat(2,minmax(0,1fr))}.flow{grid-template-columns:repeat(3,minmax(0,1fr))}}
.role-hero{grid-template-columns:minmax(0,1.6fr) minmax(280px,380px)}
@media (max-width:980px){.hero-grid,.role-hero{grid-template-columns:1fr}.rbody{grid-template-columns:1fr}.rside{display:none}}
@media (max-width:720px){.grid2{grid-template-columns:1fr}.fg{grid-template-columns:1fr}.flow{grid-template-columns:1fr}
 .rc{padding:20px}.sh{align-items:flex-start}}
@media (max-width:520px){.why{grid-template-columns:1fr}.stat b{font-size:25px}.acts .btn{flex:1;justify-content:center}}
</style>"""

WHY = [("bolt", "Real ownership", "A small team means your work ships and your ideas get used. No layers between you and the people who decide."),
       ("heart", "A product owners need", "Every missed call is a lost job for a roofer. You'll help local businesses answer every one of them."),
       ("home", "Remote, in the US", "Work from home anywhere in the US. Calling and sales roles work US business hours."),
       ("clock", "Quick, clear hiring", "We read every application and reply within a week. You'll know the pay and hours before you say yes.")]

HOW = [("Apply", "Send the form with your CV. It takes about five minutes."),
       ("We read it", "If your experience fits, we contact you by email or phone within a week."),
       ("A short call", "15 to 20 minutes about you and the role. Calling roles also make a short practice call."),
       ("Interview", "A conversation with the team you'd join, and for some roles a small task."),
       ("Offer", "The pay, the hours and the start date, in writing.")]


def _openings(r):
    n = r.get("openings")
    return f"{n} openings" if n and n > 1 else None


def _chips(r, team=True):
    out = [r["type"], LOCATION] + ([C.TEAMS[r["team"]]] if team else [])
    html_ = "".join(f'<span class="chip">{e(x)}</span>' for x in out)
    if _openings(r):
        html_ += f'<span class="chip hi">{e(_openings(r))}</span>'
    return f'<div class="chips">{html_}</div>'


def _flow():
    return '<ol class="flow">' + "".join(f"<li><b>{e(t)}</b><span>{e(d)}</span></li>" for t, d in HOW) + "</ol>"


def _crumbs(items):
    return ('<nav class="crumbs" aria-label="Breadcrumb">'
            + " › ".join(f'<a href="{u}">{e(n)}</a>' for n, u in items[:-1]) + f" › {e(items[-1][0])}</nav>")


SCRIPT = '<script src="/site/careers.js" defer></script>'


# ---------- /careers ----------

@router.get("/careers", response_class=HTMLResponse, include_in_schema=False)
def careers_index():
    v = _v()
    slugs = C.open_roles()
    teams = [(t, label, [s for s in slugs if C.ROLES[s]["team"] == t]) for t, label in C.TEAMS.items()]
    teams = [x for x in teams if x[2]]
    pills = "".join(f'<a class="pill" href="#team-{t}">{e(label)}<span>{len(ss)}</span></a>' for t, label, ss in teams)
    groups = "".join(
        f'<div class="team" id="team-{t}"><h3>{e(label)}</h3><div class="grid2">' + "".join(
            f'<a class="rc" href="/careers/{s}"><b>{e(C.ROLES[s]["title"])}</b><p>{e(C.ROLES[s]["summary"])}</p>'
            f'<div class="foot">{_chips(C.ROLES[s], team=False)}<span class="go">View role {_ic("arrow", 15)}</span></div></a>'
            for s in ss) + "</div></div>" for t, label, ss in teams)
    roles = groups or "<p>We don't have open roles right now. Check back soon.</p>"
    stats = [(str(len(slugs)), "open roles"), (str(len(teams)), "teams hiring"), ("Remote", "anywhere in the US"), ("1 week", "to hear back")]
    why = "".join(f'<div class="wc"><span class="ibox">{_ic(i, 19)}</span><b>{e(t)}</b><p>{e(d)}</p></div>' for i, t, d in WHY)
    body = f"""{CSS}
<section class="cr-hero"><div class="cw">
{_crumbs([("Home", "/"), ("Careers", "/careers")])}
<div class="hero-grid"><div>
<span class="eyebrow"><i></i>We're hiring</span>
<h1>Work at {e(v['brand'])}</h1>
<p class="lede">{e(v['brand'])} is an AI receptionist for roofers and other home-service businesses. It answers their calls and
website chats day and night, quotes from their own prices and books the job. We're a small remote team growing fast, and we're
hiring people who like to own their work.</p>
<div class="acts"><a class="btn primary" href="#roles">See open roles</a><a class="btn ghost" href="/">What we build</a></div>
</div>
<div class="stats">{"".join(f'<div class="stat"><b>{e(a)}</b><span>{e(b)}</span></div>' for a, b in stats)}</div>
</div></div></section>
<section class="blk" id="roles" style="scroll-margin-top:70px"><div class="cw">
<div class="sh"><div><h2>Open roles</h2><p>Full-time and remote. Pick a role to see the details and apply.</p></div><div class="pills">{pills}</div></div>
{roles}
</div></section>
<section class="blk"><div class="cw">
<div class="sh"><div><h2>Why work here</h2></div></div>
<div class="why">{why}</div>
</div></section>
<section class="blk"><div class="cw">
<div class="sh"><div><h2>How we hire</h2><p>Five steps, usually two to three weeks from applying to an offer.</p></div></div>
{_flow()}
</div></section>
<section class="blk" style="padding-top:0;border-top:0"><div class="cw">
<div class="band"><div><h2>Don't see your role?</h2><p>Tell us what you'd do for {e(v['brand'])} and send your CV.</p></div>
<a class="btn primary" href="mailto:{e(config.HELLO_EMAIL)}?subject=Working%20at%20{e(v['brand'])}">Email {e(config.HELLO_EMAIL)}</a></div>
</div></section>"""
    return layout("/careers", f"Careers at {v['brand']}: open roles",
                  f"Open roles at {v['brand']}, the AI receptionist for home-service businesses: sales, calling, telephony "
                  "engineering, software QA, call quality and business development. Remote, US.",
                  "Careers", f"Work at {v['brand']}", None, body, [("Home", "/"), ("Careers", "/careers")], updated=C.UPDATED,
                  plain=True)


# ---------- /careers/<role> ----------

def _field(name, label, value="", kind="text", required=True, hint="", attrs="", full=False):
    req = " required" if required else ""
    opt = "" if required else " <small>(optional)</small>"
    return (f'<div class="fl{" full" if full else ""}"><label for="f-{name}">{e(label)}{opt}</label>'
            f'<input id="f-{name}" name="{name}" type="{kind}" value="{e(value or "")}"{req}{attrs}>'
            f'{f"<div class=hint>{e(hint)}</div>" if hint else ""}</div>')


def _select(name, label, options, value=""):
    opts = '<option value="">Choose…</option>' + "".join(
        f'<option{" selected" if o == value else ""}>{e(o)}</option>' for o in options)
    return f'<div class="fl"><label for="f-{name}">{e(label)}</label><select id="f-{name}" name="{name}" required>{opts}</select></div>'


def _area(name, label, value="", required=True, hint=""):
    opt = "" if required else " <small>(optional)</small>"
    return (f'<div class="fl full"><label for="f-{name}">{e(label)}{opt}</label>'
            f'<textarea id="f-{name}" name="{name}" maxlength="3000"{" required" if required else ""}>{e(value or "")}</textarea>'
            f'{f"<div class=hint>{e(hint)}</div>" if hint else ""}</div>')


def _form(slug, r, vals=None, error=None):
    f = vals or {}
    err = f'<p class="err" role="alert">{_ic("info", 18)}<span>{e(error)}</span></p>' if error else ""
    return f"""<section class="card apply" id="apply" aria-labelledby="apply-h">
<h2 id="apply-h"><span class="ibox">{_ic("upload", 17)}</span>Apply for this role</h2>
<p class="intro">It takes about five minutes. Fields marked optional can be left blank.</p>
{err}
<form method="post" action="/careers/{slug}#apply" enctype="multipart/form-data">
<fieldset class="fs"><legend><i>1</i>About you</legend><div class="fg">
{_field("name", "Full name", f.get("name"), attrs=' autocomplete="name" maxlength="100"')}
{_field("email", "Email", f.get("email"), "email", attrs=' autocomplete="email" maxlength="200"')}
{_field("phone", "Phone", f.get("phone"), "tel", attrs=' autocomplete="tel" maxlength="40" placeholder="(303) 555-0100"')}
{_field("location", "City and state", f.get("location"), attrs=' autocomplete="address-level2" maxlength="100" placeholder="Denver, CO"')}
{_field("linkedin", "LinkedIn profile", f.get("linkedin"), "url", required=False, attrs=' maxlength="300" placeholder="https://www.linkedin.com/in/your-name"')}
{_field("pay", "Expected monthly pay", f.get("pay"), required=False, attrs=' maxlength="100" placeholder="$3,500"', hint="In US dollars.")}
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
<label class="consent"><input type="checkbox" name="consent" value="1" required{" checked" if f.get("consent") else ""}>
<span>I agree that {e(_v()['brand'])} can keep my application and CV to consider me for this and similar roles. I can ask for them
to be deleted at any time by emailing <a href="mailto:{e(config.PRIVACY_EMAIL)}">{e(config.PRIVACY_EMAIL)}</a>.</span></label>
<div class="submit"><button class="btn primary" type="submit">Send application</button><span>We reply within a week.</span></div>
</form>
</section>"""


def _job_ld(slug, r, v):
    desc = (f"<p>{e(r['about'])}</p><p><strong>What you'll do</strong></p><ul>{''.join(f'<li>{e(x)}</li>' for x in r['do'])}</ul>"
            f"<p><strong>What you need</strong></p><ul>{''.join(f'<li>{e(x)}</li>' for x in r['need'])}</ul>")
    ld = {"@context": "https://schema.org", "@type": "JobPosting", "title": r["title"], "description": desc,
          "datePosted": C.UPDATED.isoformat(), "validThrough": (C.UPDATED + timedelta(days=120)).isoformat() + "T23:59",
          "employmentType": "FULL_TIME" if r["type"] == "Full-time" else "PART_TIME",
          "hiringOrganization": {"@type": "Organization", "name": v["brand"], "sameAs": v["site"],
                                 "logo": f"{v['app']}/site/reyoz-mark-512.png"},
          "directApply": True, "url": f"{v['app']}/careers/{slug}"}
    if r.get("openings"):
        ld["totalJobOpenings"] = r["openings"]
    if C.APPLICANT_COUNTRIES:   # Google lists remote jobs only with the countries applicants may live in
        ld["jobLocationType"] = "TELECOMMUTE"
        ld["applicantLocationRequirements"] = [{"@type": "Country", "name": c} for c in C.APPLICANT_COUNTRIES]
    return ld


def _role_page(slug, vals=None, error=None, status=200):
    r = C.ROLES.get(slug)
    if not r or not r.get("open", True):
        raise HTTPException(404, "Not found")
    v = _v()

    def card(icon, title, inner):
        return f'<section class="card"><h2><span class="ibox">{_ic(icon, 17)}</span>{e(title)}</h2>{inner}</section>'

    ul = lambda xs, cls="ck": f'<ul class="{cls}">' + "".join(f"<li>{e(x)}</li>" for x in xs) + "</ul>"   # noqa: E731
    d = C.UPDATED
    facts = "".join(f"<div><span>{e(k)}</span><b>{e(val)}</b></div>" for k, val in
                    [("Team", C.TEAMS[r["team"]]), ("Type", r["type"]), ("Location", LOCATION)]
                    + ([("Openings", str(r["openings"]))] if r.get("openings") else [])
                    + [("Posted", f"{d.strftime('%b')} {d.day}, {d.year}")])
    others = [s for s in C.open_roles() if s != slug][:5]
    others_html = "".join(f'<a href="/careers/{s}">{e(C.ROLES[s]["title"])}<small>{e(C.TEAMS[C.ROLES[s]["team"]])}</small></a>' for s in others)
    main = "".join([
        card("info", "About the role", f"<p>{e(r['about'])}</p>"),
        card("list", "What you'll do", ul(r["do"], "ck blue")),
        card("check", "What you need", ul(r["need"])),
        card("star", "Nice to have", ul(r["nice"], "ck blue")) if r.get("nice") else "",
        card("steps", "How we hire", '<ol class="steps">' + "".join(f"<li><b>{e(t)}.</b> {e(d)}</li>" for t, d in HOW) + "</ol>"),
        _form(slug, r, vals, error)])
    side = (f'<div class="cta-side"><b>Interested?</b><p>Applying takes about five minutes. Have your CV ready as a PDF or Word file.</p>'
            f'<a class="btn primary" href="#apply">Apply now</a></div>'
            + (f'<nav class="others" aria-label="Other open roles"><h3>Other open roles</h3>{others_html}</nav>' if others else ""))
    body = f"""{CSS}
<section class="cr-hero"><div class="cw">
{_crumbs([("Home", "/"), ("Careers", "/careers"), (r["title"], f"/careers/{slug}")])}
<div class="hero-grid role-hero"><div>
<span class="eyebrow blue"><i></i>{e(C.TEAMS[r["team"]])}</span>
<h1>{e(r["title"])}</h1>
<p class="lede">{e(r["summary"])}</p>
{_chips(r)}
<div class="acts" style="margin-top:26px"><a class="btn primary" href="#apply">Apply now</a>
<a class="btn ghost" href="/careers">{_ic("back", 15)} All open roles</a></div>
</div>
<div class="facts">{facts}</div></div>
</div></section>
<div class="cw rbody"><div class="stackc">{main}</div>
<aside class="rside" aria-label="About this role"><div class="in">{side}</div></aside></div>
{SCRIPT}"""
    # a form sent back with a mistake (422) is noindex: the role's own address is the one that's indexed
    return layout(f"/careers/{slug}", f"{r['title']} (Remote) | Careers at {v['brand']}",
                  f"{r['summary']} {r['type']}, remote in the US. Apply online at {v['brand']}.",
                  f"Careers · {C.TEAMS[r['team']]}", r["title"], None, body,
                  [("Home", "/"), ("Careers", "/careers"), (r["title"], f"/careers/{slug}")], [_job_ld(slug, r, v)],
                  updated=C.UPDATED, status=status, plain=True)


@router.get("/careers/{slug}", response_class=HTMLResponse, include_in_schema=False)
def role(slug: str):
    return _role_page(slug)


@router.post("/careers/{slug}", response_class=HTMLResponse, include_in_schema=False)
async def apply(slug: str, request: Request):
    if slug not in C.ROLES or not C.ROLES[slug].get("open", True):
        raise HTTPException(404, "Not found")
    form = await request.form()
    vals = {k: form.get(k) for k in ("name", "email", "phone", "location", "linkedin", "experience", "start", "pay",
                                     "answer", "message", "consent")}
    vals = {k: (x if isinstance(x, str) else None) for k, x in vals.items()}
    if (form.get("website") or "").strip():          # the hidden field only robots fill in
        return RedirectResponse(f"/careers/{slug}/thanks", status_code=303)
    up = form.get("cv")
    data, name = b"", ""
    if up is not None and hasattr(up, "read"):
        data = await up.read(C.MAX_CV + 1)
        name = getattr(up, "filename", "") or ""
    try:
        C.apply(slug, vals, data, name, security.client_ip(request))
    except C.ApplyError as err:
        return _role_page(slug, vals, str(err), status=422)
    return RedirectResponse(f"/careers/{slug}/thanks", status_code=303)


@router.get("/careers/{slug}/thanks", response_class=HTMLResponse, include_in_schema=False)
def thanks(slug: str):
    r = C.ROLES.get(slug)
    if not r:
        raise HTTPException(404, "Not found")
    v = _v()
    body = (f'{CSS}<div class="cw"><div class="done"><span class="ibox">{_ic("check", 30)}</span>'
            f'<h1>Application received</h1><p>Thank you. We\'ve received your application for <b>{e(r["title"])}</b>.</p>'
            '<p>We read every application. If your experience is a good fit, we\'ll contact you by email or phone within a '
            'week. If you applied for this role before, this application replaces the earlier one.</p>'
            '<div class="acts"><a class="btn primary" href="/careers">See other open roles</a>'
            f'<a class="btn ghost" href="/">About {e(v["brand"])}</a></div></div></div>')
    return layout(f"/careers/{slug}/thanks", f"Application received | {v['brand']}", "Your application was received.",
                  "Careers", "Application received", None, body,
                  [("Home", "/"), ("Careers", "/careers"), (r["title"], f"/careers/{slug}"), ("Thank you", f"/careers/{slug}/thanks")],
                  index=False, plain=True)


def urls():
    """For the sitemap: [(path, lastmod, changefreq, priority)]."""
    return [("/careers", C.UPDATED, "weekly", "0.6")] + [(f"/careers/{s}", C.UPDATED, "weekly", "0.5") for s in C.open_roles()]



# ---------- platform admin: applications ----------

P = "/api/platform/careers"


@api.get(P)
def admin_summary(user=Depends(platform_admin)):
    return C.summary()


@api.get(f"{P}/applications")
def admin_list(role: str = Query("", max_length=60), status: str = Query("", max_length=20), q: str = Query("", max_length=100),
               page: int = Query(1, ge=1, le=10_000), user=Depends(platform_admin)):
    return C.search(role or None, status or None, q or None, page)


@api.get(f"{P}/applications/{{aid}}")
def admin_get(aid: str, user=Depends(platform_admin)):
    a = C.applications.find_one({"_id": aid})
    if not a:
        raise NotFound("Application not found")
    return C.public(a)


@api.patch(f"{P}/applications/{{aid}}")
def admin_update(aid: str, body: dict = Body(...), user=Depends(platform_admin)):
    try:
        a = C.update(aid, body.get("status"), body.get("notes"))
    except C.ApplyError as err:
        raise HTTPException(422, str(err))
    if not a:
        raise NotFound("Application not found")
    if body.get("status"):
        audit(user, "careers.status", aid, {"status": body["status"], "role": a.get("role")})
    return a


@api.delete(f"{P}/applications/{{aid}}")
def admin_delete(aid: str, user=Depends(platform_admin)):
    if not C.delete(aid):
        raise NotFound("Application not found")
    audit(user, "careers.delete", aid)
    return {"deleted": True}


@api.get(f"{P}/applications/{{aid}}/cv")
def admin_cv(aid: str, user=Depends(platform_admin)):
    try:
        f = C.cv(aid)
    except Exception:   # noqa: BLE001 - the bucket didn't answer
        raise HTTPException(502, "Couldn't fetch the CV from file storage. Try again in a minute.")
    if not f:
        raise NotFound("CV not found")
    return Response(bytes(f["data"]), media_type=f["type"], headers={
        "Content-Disposition": f'attachment; filename="{f["name"]}"', "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store"})


def _cell(x):
    """A spreadsheet never runs a cell that starts like a formula."""
    return "'" + x if x[:1] in ("=", "+", "-", "@", "\t", "\r") else x


@api.get(f"{P}/export")
def admin_export(role: str = Query("", max_length=60), status: str = Query("", max_length=20), q: str = Query("", max_length=100),
                 user=Depends(platform_admin)):
    buf = io.StringIO()
    w = csv.writer(buf)
    for row in C.export_rows(role or None, status or None, q or None):
        w.writerow([_cell(c) for c in row])
    audit(user, "careers.export", role or "all", {"status": status})
    return Response(buf.getvalue().encode("utf-8-sig"), media_type="text/csv", headers={
        "Content-Disposition": 'attachment; filename="applications.csv"', "Cache-Control": "no-store"})
