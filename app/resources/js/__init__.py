"""JavaScript asset accessors backed by app/resources/js/*.js."""
from functools import lru_cache

from app.resources import read_js


@lru_cache(maxsize=1)
def landing_js() -> str:
    return read_js("landing.js")
