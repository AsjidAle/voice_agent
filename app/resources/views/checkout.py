"""View renderer for the inline Paddle checkout screen."""
import html

from app.resources import render_template


def _build_plan_summary(plan_name, price_text, interval, tagline, features):
    esc = html.escape
    if not plan_name:
        return (
            '<p class="eyebrow">Your plan</p>'
            '<h1 id="plan-name">Your subscription</h1>'
            '<p class="price" id="headline"></p>'
        )

    features_html = "".join(f"<li>{esc(label)}</li>" for label in features)
    tagline_html = f'<p class="tag">{esc(tagline)}</p>' if tagline else ""
    list_html = f'<ul class="feats">{features_html}</ul>' if features_html else ""

    return (
        '<p class="eyebrow">Your plan</p>'
        f"<h1>{esc(plan_name)}</h1>"
        f'<p class="price" id="headline"><b>{price_text}</b> <span>/ {interval}</span></p>'
        f"{tagline_html}"
        f"{list_html}"
    )


def render_checkout_page(
    *,
    brand: str,
    attrs: dict[str, str],
    env: str,
    plan_name: str | None = None,
    price_text: str = "",
    interval: str = "month",
    tagline: str = "",
    features: list[str] | None = None,
) -> str:
    esc = html.escape
    data_attrs = " ".join(f'data-{k}="{esc(v)}"' for k, v in attrs.items())
    summary = _build_plan_summary(plan_name, price_text, interval, tagline, features or [])
    test_banner = '<span class="test">Test mode: use card 4242 4242 4242 4242</span>' if env != "live" else ""

    return render_template(
        "checkout.html",
        {
            "BRAND": esc(brand),
            "DATA_ATTRS": data_attrs,
            "SUMMARY": summary,
            "TEST_BANNER": test_banner,
        },
    ).rstrip("\n")
