"""Application routes split cleanly into web (HTML/SEO/public) and API (/api/*) routers."""
from . import api, web

__all__ = ["api", "web"]
