"""One response shape for every dashboard API (the owner dashboard, the platform admin and sign-in), in one place.

    {"success": true,  "message": "Success", "data": ...}
    {"success": false, "message": "What went wrong, in plain words", "errors": ...}   # errors only when there are some

How it's applied, so no endpoint repeats it:
  - An endpoint returns its data as usual; ApiRoute wraps it as a success. To choose the message or the status, it returns
    success_response(...) / created_response(...) itself.
  - Errors are raised, wherever they happen (an endpoint, a dependency, a service): HTTPException, or the shorter
    ApiError / NotFound / Unauthorized / Forbidden below. One exception handler (install) turns them into the error shape,
    including FastAPI's own validation errors and anything unexpected (logged, never leaked).
  - Only dashboard paths (ENVELOPED) get this shape. Twilio and payment webhooks, the website widget, the mail links and
    the public pages keep the formats the outside world expects.

The browser side reads it in one function per app (request() in static/admin/app.js and static/platform/app.js).
"""
import json
import logging
import re
from contextlib import contextmanager

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger(__name__)

ENVELOPED = re.compile(r"^/api/(admin|platform|auth|tenants)(/|$)")
_DROP_HEADERS = {b"content-length", b"content-type"}


def enveloped(path):
    return bool(ENVELOPED.match(path or ""))


# ---------- responses (the PHP Controller's helpers) ----------

class ApiResponse(JSONResponse):
    """A response already in the shared shape (ApiRoute leaves it as it is)."""


def success_response(data=None, message="Success", status_code=200, headers=None):
    return ApiResponse({"success": True, "message": message, "data": data}, status_code=status_code, headers=headers)


def created_response(data=None, message="Created successfully"):
    return success_response(data, message, 201)


def error_response(message="Error", status_code=400, errors=None, headers=None):
    payload = {"success": False, "message": message}
    if errors is not None:
        payload["errors"] = errors
    return ApiResponse(payload, status_code=status_code, headers=headers)


def not_found_response(message="Resource not found"):
    return error_response(message, 404)


def unauthorized_response(message="Unauthorized"):
    return error_response(message, 401)


def forbidden_response(message="Forbidden"):
    return error_response(message, 403)


# ---------- errors to raise (from endpoints, dependencies or services) ----------

class ApiError(HTTPException):
    """Raise anywhere: becomes error_response(message, status_code, errors)."""

    def __init__(self, message="Error", status_code=400, errors=None, headers=None):
        super().__init__(status_code, message, headers)
        self.errors = errors


class NotFound(ApiError):
    def __init__(self, message="Resource not found"):
        super().__init__(message, 404)


class Unauthorized(ApiError):
    def __init__(self, message="Unauthorized"):
        super().__init__(message, 401)


class Forbidden(ApiError):
    def __init__(self, message="Forbidden"):
        super().__init__(message, 403)


@contextmanager
def invalid_input():
    """The app's own modules (identity, questions, business facts, pricing...) reject bad input with a plain-language
    ValueError. Inside this block that becomes a 422 with the same words. Only around those calls: a ValueError from
    a bug elsewhere should stay a 500, not look like the user's mistake."""
    try:
        yield
    except ValueError as e:
        raise ApiError(str(e), 422) from e


# ---------- the router every dashboard module uses ----------

class ApiRoute(APIRoute):
    """Wraps a dashboard endpoint's plain return value as success_response(data). Responses that are already in the
    shape, errors, and anything that isn't JSON (redirects, files, TwiML, pages) pass through unchanged."""

    def get_route_handler(self):
        handler = super().get_route_handler()
        if not enveloped(self.path):
            return handler

        async def route(request: Request):
            response = await handler(request)
            if isinstance(response, ApiResponse) or type(response) is not JSONResponse or response.status_code >= 400:
                return response
            wrapped = success_response(json.loads(response.body or b"null"), status_code=response.status_code)
            wrapped.background = response.background
            wrapped.raw_headers.extend((k, v) for k, v in response.raw_headers if k.lower() not in _DROP_HEADERS)
            return wrapped
        return route


def ApiRouter(**kwargs):
    """APIRouter whose dashboard routes answer in the shared shape (other paths in the same module are untouched)."""
    return APIRouter(route_class=ApiRoute, **kwargs)


# ---------- the exception handlers ----------

def _readable(err):
    field = ".".join(str(x) for x in (err.get("loc") or [])[1:]) or "request"
    return field, err.get("msg") or "Invalid value"


_NOT_PAGES = ("/api", "/media", "/widget", "/voice", "/twilio", "/signalwire", "/ws", "/app/", "/site/", "/demo/", "/platform/", "/admin/")


def _wants_page(request: Request, exc) -> bool:
    """A browser or crawler asking for a page that isn't there: they get the site's 404 page, not a line of JSON."""
    return (exc.status_code == 404 and request.method in ("GET", "HEAD")
            and not request.url.path.startswith(_NOT_PAGES)
            and "text/html" in (request.headers.get("accept") or ""))


async def _http_error(request: Request, exc: StarletteHTTPException):
    if not enveloped(request.url.path):
        if _wants_page(request, exc):
            from app.http.controllers.guides import not_found_page
            return not_found_page()
        return await http_exception_handler(request, exc)
    detail = exc.detail
    errors = getattr(exc, "errors", None)
    if not isinstance(detail, str):
        errors = detail
        detail = "Request failed"
    return error_response(detail, exc.status_code, errors, headers=getattr(exc, "headers", None))


async def _validation_error(request: Request, exc: RequestValidationError):
    if not enveloped(request.url.path):
        return await request_validation_exception_handler(request, exc)
    errors = [{"field": f, "message": m} for f, m in map(_readable, exc.errors())]
    first = errors[0] if errors else {"field": "request", "message": "Invalid request"}
    message = first["message"]
    if message.lower().startswith("value error, "):
        message = message[13:]
    # A root-level request error has no useful field name for an end user.
    detail = message if first["field"] == "request" else f"{first['field']}: {message}"
    return error_response(detail, 422, errors)


async def _unexpected(request: Request, exc: Exception):
    log.exception("Unhandled error on %s %s", request.method, request.url.path)
    if enveloped(request.url.path):
        return error_response("Something went wrong on our side. Please try again.", 500)
    return JSONResponse({"detail": "Internal Server Error"}, status_code=500)


def install(app: FastAPI):
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(Exception, _unexpected)
