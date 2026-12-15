"""View renderer for the public email unsubscribe screens."""
import html

from app.resources import render_template
from app.resources.css import unsubscribe_css


def _render_shell(title: str, body_html: str) -> str:
    return render_template(
        "unsubscribe.html",
        {
            "TITLE": html.escape(title),
            "CSS": unsubscribe_css(),
            "BODY_HTML": body_html,
        },
    ).rstrip("\n")


def render_invalid_link() -> str:
    return _render_shell(
        "Link not recognised",
        "<p>This unsubscribe link isn't valid. Reply to any of our emails and we'll take you off the list.</p>",
    )


def render_confirm_prompt(brand: str, email: str, message_id_param: str = "") -> str:
    safe_brand = html.escape(brand or "us")
    action = f" action=?m={html.escape(message_id_param[:40])}" if message_id_param else ""
    body = (
        f"<p>Stop emails from {safe_brand} to <b>{html.escape(email)}</b>?</p>"
        f'<form method="post"{action}><button type="submit">Unsubscribe</button></form>'
    )
    return _render_shell("Unsubscribe", body)


def render_unsubscribed(email: str) -> str:
    return _render_shell(
        "You're unsubscribed",
        f"<p>We won't send marketing emails to <b>{html.escape(email)}</b> again.</p>",
    )
