"""Application presentation resources: HTML views, CSS stylesheets, and client JS assets."""
from functools import lru_cache
from pathlib import Path

RESOURCES_DIR = Path(__file__).resolve().parent
CSS_DIR = RESOURCES_DIR / "css"
JS_DIR = RESOURCES_DIR / "js"
VIEWS_DIR = RESOURCES_DIR / "views"


def _safe_path(base_dir: Path, name: str) -> Path:
    path = (base_dir / name).resolve()
    if base_dir.resolve() not in path.parents:
        raise ValueError(f"Invalid resource path: {name}")
    return path


@lru_cache(maxsize=None)
def read_css(name: str) -> str:
    return _safe_path(CSS_DIR, name).read_text(encoding="utf-8")


@lru_cache(maxsize=None)
def read_js(name: str) -> str:
    return _safe_path(JS_DIR, name).read_text(encoding="utf-8")


@lru_cache(maxsize=None)
def read_view(name: str) -> str:
    return _safe_path(VIEWS_DIR, name).read_text(encoding="utf-8")


def render_template(name: str, context: dict[str, str]) -> str:
    """Replace {{KEY}} placeholders in a view template without interpreting CSS/JS braces."""
    output = read_view(name)
    for key, value in context.items():
        output = output.replace(f"{{{{{key}}}}}", value)
    return output
