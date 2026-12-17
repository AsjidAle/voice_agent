"""Stylesheet accessors backed by app/resources/css/*.css."""
from functools import lru_cache

from app.resources import read_css


@lru_cache(maxsize=1)
def nav_css() -> str:
    return read_css("nav.css")


@lru_cache(maxsize=1)
def landing_css() -> str:
    return read_css("landing.css").replace("/* @import nav.css */\n", nav_css(), 1)


@lru_cache(maxsize=1)
def pages_css() -> str:
    return read_css("pages.css")


@lru_cache(maxsize=1)
def guides_css() -> str:
    return pages_css() + read_css("guides.css")


@lru_cache(maxsize=1)
def careers_css() -> str:
    return read_css("careers.css")


@lru_cache(maxsize=1)
def unsubscribe_css() -> str:
    return read_css("unsubscribe.css")


@lru_cache(maxsize=1)
def email_css() -> str:
    return read_css("email.css")
