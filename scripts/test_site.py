"""A blank local "customer website" with the chat/call widget on it, for testing on your own machine.

    .venv/bin/python scripts/test_site.py            # http://localhost:5500
    .venv/bin/python scripts/test_site.py 5600       # another port

It runs on its own port, so the widget is loaded cross-origin exactly as it is on a real business's site
(localhost is allowed in development: ALLOW_LOCALHOST, on when PUBLIC_URL is http://localhost…).
A small panel in the corner switches between the businesses in your local database (each one is a
"different website") and links to that business's dashboard, where you clone a voice
(Your assistant > Voice); calls on this page then use that voice. ?key=pk_... picks a business directly,
and ?open=1 starts with the widget open. The panel hides with H. Never run this on a server.
"""
import html
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass
from app.utils import config
from app.models import db  # noqa: E402

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · widget test</title>
<style>
  html, body {{ margin: 0; height: 100%; background: #fff; font: 14px/1.4 system-ui, -apple-system, Segoe UI, sans-serif; }}
  #panel {{ position: fixed; top: 12px; left: 12px; z-index: 1; width: 280px; padding: 12px; border-radius: 12px;
    background: rgba(17, 24, 39, .92); color: #e5e7eb; box-shadow: 0 10px 30px rgba(0,0,0,.25); }}
  #panel[hidden] {{ display: none; }}
  #panel b {{ display: block; margin-bottom: 8px; font-size: 13px; color: #fff; }}
  #panel select {{ width: 100%; padding: 7px; border-radius: 8px; border: 1px solid #374151; background: #111827; color: #fff; }}
  #panel .row {{ display: flex; gap: 8px; margin-top: 8px; flex-wrap: wrap; }}
  #panel a, #panel button {{ font: inherit; font-size: 12.5px; color: #93c5fd; background: none; border: 0; padding: 0; cursor: pointer; text-decoration: none; }}
  #panel a:hover, #panel button:hover {{ text-decoration: underline; }}
  #panel small {{ display: block; margin-top: 8px; color: #9ca3af; font-size: 11.5px; }}
  #panel code {{ color: #d1d5db; }}
</style></head>
<body>
<div id="panel">
  <b>Widget test page</b>
  <select id="biz" aria-label="Business">{options}</select>
  <div class="row">
    <a href="{base}/dashboard#/assistant/voice" target="_blank" rel="noopener">Clone a voice (dashboard)</a>
    <a href="{base}/platform/#/orgs" target="_blank" rel="noopener">Platform admin</a>
    <a href="?key={key}&open=1">Open widget</a>
    <button type="button" id="hide">Hide (H)</button>
  </div>
  <small>Widget from <code>{base}</code> as business <code>{key}</code>. Log in to the dashboard as this business's owner
  to clone its voice, then start a call here.</small>
</div>
{script}
<script>
  var sel = document.getElementById("biz"), panel = document.getElementById("panel");
  sel.addEventListener("change", function () {{
    try {{ localStorage.setItem("vt_key", sel.value); }} catch (e) {{}}
    location.search = "?key=" + encodeURIComponent(sel.value);
  }});
  if (!/[?&]key=/.test(location.search)) {{
    try {{ var k = localStorage.getItem("vt_key"); if (k && k !== sel.value && [].some.call(sel.options, function (o) {{ return o.value === k; }})) location.search = "?key=" + encodeURIComponent(k); }} catch (e) {{}}
  }}
  document.getElementById("hide").addEventListener("click", function () {{ panel.hidden = true; }});
  document.addEventListener("keydown", function (e) {{
    if ((e.key === "h" || e.key === "H") && !/input|textarea|select/i.test(e.target.tagName) && !e.target.isContentEditable) panel.hidden = !panel.hidden;
  }});
</script>
</body></html>
"""


def businesses():
    return list(db.tenants.find({"suspended": {"$ne": True}}, {"name": 1, "public_key": 1, "website": 1}).sort("name", 1))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if url.path not in ("/", "/index.html"):
            self.send_error(404)
            return
        q = parse_qs(url.query)
        biz = businesses()
        keys = [b["public_key"] for b in biz]
        key = (q.get("key") or [""])[0]
        if key not in keys:
            key = keys[0] if keys else ""
        current = next((b for b in biz if b["public_key"] == key), {})
        base = config.PUBLIC_URL.rstrip("/")
        options = "".join(
            f'<option value="{html.escape(b["public_key"])}"{" selected" if b["public_key"] == key else ""}>'
            f'{html.escape(b.get("name") or b["public_key"])}{" · " + html.escape(b["website"]) if b.get("website") else ""}</option>'
            for b in biz) or '<option value="">No businesses yet: create one at /signup</option>'
        open_attr = ' data-open="true"' if (q.get("open") or [""])[0] == "1" else ""
        script = (f'<script src="{html.escape(base)}/widget.js" data-agent="{html.escape(key)}" data-no-ping'
                  f'{open_attr} async></script>') if key else ""
        body = PAGE.format(title=html.escape(current.get("name") or "No business"), options=options, base=html.escape(base),
                           key=html.escape(key), script=script).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        pass


def main():
    if not config.PUBLIC_URL.startswith("http://localhost") and not config.PUBLIC_URL.startswith("http://127.0.0.1"):
        sys.exit("This test page is for local development only (PUBLIC_URL isn't localhost).")
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5500
    print(f"Widget test page: http://localhost:{port}   (widget from {config.PUBLIC_URL}; Ctrl+C to stop)")
    print("Businesses:", json.dumps([b.get("name") for b in businesses()]))
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
