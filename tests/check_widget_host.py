"""The widget on its own subdomain (config.WIDGET_URL, app/middleware.py WidgetHostOnly): there only the widget is
served (widget.js, widget-call.js, /api/widget/... including live calls, /media/..., /health); its home page goes to
the website, robots are kept out, anything else is not found. The app's own address is unchanged, so snippets
installed with it keep working. Install snippets and our own site load the widget from the subdomain, and the home
page's security policy lets it run. No database: the routing is checked around a stand-in for the app."""
import asyncio
import os
import sys

os.environ.update(PUBLIC_URL="https://reyoz.com", WIDGET_URL="https://agent.reyoz.com", BRAND_URL="https://reyoz.com")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from app.utils import config
from app.http import middlewares as middleware  # noqa: E402
from app.http.controllers import landing  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731


async def _inner(scope, receive, send):        # the app: answers 200 "app" to whatever reaches it
    if scope["type"] == "websocket":
        return await send({"type": "websocket.accept"})
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b"app"})


def hit(host, path, kind="http", method="GET"):
    out = []

    async def send(m):
        out.append(m)
    scope = {"type": kind, "path": path, "method": method, "headers": [(b"host", host.encode())]}
    asyncio.run(middleware.WidgetHostOnly(_inner)(scope, None, send))
    if kind == "websocket":
        return out[0]["type"]
    head = out[0]
    return head["status"], dict(head.get("headers") or []), out[1].get("body", b"")


widget = "agent.reyoz.com"
passed = [hit(widget, p)[0] for p in ("/widget.js", "/widget-call.js", "/health", "/api/widget/pk_x/config",
                                      "/api/widget/pk_x/chat", "/media/t1/brand/logo.png")]
ok(passed == [200] * 6 and hit(widget + ":443", "/widget.js")[2] == b"app",
   f"the widget's own routes pass through on {widget} ({passed})")
ok(hit(widget, "/api/widget/pk_x/call", "websocket") == "websocket.accept"
   and hit(widget, "/api/admin/install", "websocket") == "websocket.close", "live calls connect there; nothing else does")
home = hit(widget, "/")
ok(home[0] == 302 and home[1][b"location"] == b"https://reyoz.com", "its home page goes to the website")
blocked = {p: hit(widget, p)[0] for p in ("/login", "/dashboard", "/platform", "/api/admin/install", "/api/auth/login",
                                          "/api/twilio/voice", "/api/billing/plans", "/pricing", "/docs")}
ok(set(blocked.values()) == {404}, f"the dashboard, admin, billing, phone webhooks and pages aren't there ({blocked})")
rob = hit(widget, "/robots.txt")
ok(rob[0] == 200 and b"Disallow: /" in rob[2], "search engines are kept out of it")
main = {p: hit("reyoz.com", p)[0] for p in ("/", "/login", "/dashboard", "/widget.js", "/api/widget/pk_x/config",
                                            "/api/twilio/voice")}
ok(set(main.values()) == {200}, f"the app's own address is unchanged, old snippets included ({main})")

tag = landing._widget_tag("pk_abc")
ok(tag.startswith('<script src="https://agent.reyoz.com/widget.js?v=') and 'data-agent="pk_abc"' in tag,
   f"our own site loads the widget from the subdomain ({tag[:60]}...)")
ok(landing._widget_src() == "https://agent.reyoz.com/widget.js", "the install example on the home page shows it")
csp = middleware._home_csp()
ok("script-src 'self' https://agent.reyoz.com" in csp and "connect-src 'self' https://agent.reyoz.com wss://agent.reyoz.com" in csp
   and "media-src 'self' https://agent.reyoz.com" in csp and "frame-ancestors 'none'" in csp,
   "the home page's security policy lets the widget's script, requests, calls and audio in, and nothing else")
ok(middleware._ADMIN_CSP.count("agent.reyoz.com") == 0, "the dashboard's policy is unchanged")

config.WIDGET_URL = config.PUBLIC_URL      # no subdomain set: everything as before
ok(hit("reyoz.com", "/login")[0] == 200 and landing._widget_tag("k").startswith('<script src="/widget.js')
   and middleware._home_csp() == middleware._ADMIN_CSP, "without WIDGET_URL nothing changes")
