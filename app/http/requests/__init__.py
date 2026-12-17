"""HTTP Pydantic request schemas and shared pure-Python validation helpers."""
import re
from urllib.parse import urlparse

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
LEAKED_MESSAGE = (
    "This password has appeared in a data breach, so attackers try it first. "
    "Choose a different one: three or four unrelated words work well."
)


def clean_spaces(value: str | None) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def require_non_blank(value: str, message: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(message)
    return cleaned


def validate_email(value: str | None) -> str:
    email = (value or "").strip().lower()
    if not EMAIL_RE.match(email):
        raise ValueError("Enter a valid email address")
    return email


def validate_new_password(password: str | None) -> str:
    from app.utils import password_filter

    pw = password or ""
    if len(pw) < 10:
        raise ValueError("Use at least 10 characters for the password")
    if len(pw) > 128:
        raise ValueError("Use at most 128 characters for the password")
    if password_filter.is_leaked(pw):
        raise ValueError(LEAKED_MESSAGE)
    return pw


def normalise_website(raw: str | None) -> tuple[str, str]:
    """'Example.co.uk/about' -> ('https://example.co.uk', 'example.co.uk')."""
    text = (raw or "").strip()
    if not text:
        raise ValueError("Please enter your website address")
    if "://" not in text:
        local = text.split("/")[0].split(":")[0].lower() in ("localhost", "127.0.0.1")
        text = ("http://" if local else "https://") + text
    parsed = urlparse(text)
    host = (parsed.hostname or "").lower().rstrip(".")
    if parsed.scheme not in ("http", "https") or not host or ("." not in host and host != "localhost"):
        raise ValueError("That doesn't look like a website address")
    netloc = host + (f":{parsed.port}" if parsed.port else "")
    return f"{parsed.scheme}://{netloc}", host


def domains_for(host: str) -> list[str]:
    bare = host.removeprefix("www.")
    if bare == "localhost" or bare.replace(".", "").isdigit():
        return [bare]
    return [bare, "www." + bare]


def domains_from(entries: list[str]) -> list[str]:
    hosts = {normalise_website(entry)[1] for entry in entries if (entry or "").strip()}
    return sorted({domain for host in hosts for domain in domains_for(host)})


def clean_questions(questions: list[str] | None) -> list[str]:
    seen, result = set(), []
    for raw in questions or []:
        q = (raw or "").strip()
        if q and q.lower() not in seen:
            seen.add(q.lower())
            result.append(q)
    return result

