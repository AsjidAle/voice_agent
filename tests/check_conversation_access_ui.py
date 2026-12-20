"""Browser regression and review captures; images are always outside the repository."""
import json
import os
import subprocess
import tempfile
from datetime import timedelta
from pathlib import Path
from types import ModuleType
from urllib.parse import urlsplit

from check_conversation_access import run, db, scratch
from playwright.sync_api import sync_playwright, expect

repo = Path(__file__).resolve().parents[1]
artifact_root = repo.parent / "voice-agent-review-artifacts"
artifact_root.mkdir(exist_ok=True)
out = Path(tempfile.mkdtemp(prefix="conversation-access-", dir=artifact_root))
print("Review screenshots:", out, flush=True)
old_js = subprocess.check_output(["git", "show", "cb37bc8:static/admin/app.js"], cwd=repo)
baseline = ModuleType("inbox_baseline")
exec(compile(subprocess.check_output(["git", "show", "cb37bc8:app/services/inbox.py"], cwd=repo), "inbox_baseline.py", "exec"), baseline.__dict__)

try:
    client, tenant, tokens, users = run()
    # Restore the just-replied fixture to a waiting state for browser verification.
    db.conversations.update_one({"_id": "waiting-long"}, {"$pop": {"messages": 1}, "$set": {"updated_at": db.now()-timedelta(hours=48)}})
    db.handovers.update_one({"_id": "ho-waiting-long"}, {"$set": {"status": "waiting"}})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe")
        for phase in ("before", "after"):
          for role in ("owner", "super"):
           for layout, width in (("desktop", 1440), ("mobile", 390)):
            page = browser.new_page(viewport={"width": width, "height": 1000}, reduced_motion="reduce")
            page.add_init_script("localStorage.setItem('va_admin_token',"+json.dumps(tokens[role])+");localStorage.setItem('va_theme','light');")
            def dispatch(route):
                url = urlsplit(route.request.url)
                if url.hostname != "localhost": return route.abort()
                if phase == "before":
                    if url.path == "/app/app.js": return route.fulfill(body=old_js, content_type="application/javascript")
                    if url.path == "/api/admin/conversations":
                        return route.fulfill(json={"success": True, "data": baseline.list_conversations(tenant)})
                    if url.path.startswith("/api/admin/conversations/"):
                        return route.fulfill(json={"success": True, "data": baseline.get_conversation(tenant, url.path.rsplit("/", 1)[-1])})
                r = client.request(route.request.method, url.path+("?"+url.query if url.query else ""),
                    headers={"Authorization": "Bearer "+tokens[role]}, follow_redirects=False)
                route.fulfill(status=r.status_code, body=r.content,
                    headers={k:v for k,v in r.headers.items() if k in ("content-type", "location")})
            page.route("**/*", dispatch)
            page.goto("http://localhost:3211/dashboard#/conversations/latest")
            expect(page.locator(".ib-head h2")).to_have_text("latest")
            expect(page.locator(".ib-rec audio")).to_have_count(1)
            expect(page.locator(".ib-item").filter(has_text="latest").get_by_text("Recording", exact=True)).to_have_count(1)
            if phase == "after" and role == "owner":
                expect(page.locator(".ib-paths")).to_have_count(0)
                expect(page.locator(".path-pill")).to_have_count(0)
            else:
                expect(page.locator(".ib-paths")).to_be_visible()
                expect(page.locator(".ib-tx .path-pill")).to_have_count(1)
            page.screenshot(path=out/f"{phase}-{role}-{layout}.png", full_page=True)
            if phase == "after":
                if width < 900: page.get_by_role("button", name="Back to list").click()
                expect(page.locator(".ib-item")).to_have_count(5)
                # Exercise the actual custom select UI and verify all six server modes.
                modes = [("All conversations", ["latest", "responded-new", "responded-old", "waiting-short", "waiting-long"]),
                    ("Needs response", ["responded-new", "waiting-short", "waiting-long"]),
                    ("Longest waiting", ["waiting-long", "responded-new", "waiting-short"]),
                    ("Recently responded", ["responded-new", "responded-old"]),
                    ("Newest first", ["latest", "responded-new", "responded-old", "waiting-short", "waiting-long"]),
                    ("Oldest first", ["waiting-long", "waiting-short", "responded-old", "responded-new", "latest"])]
                for label, expected in modes:
                    scroll = page.evaluate("window.scrollY")
                    page.locator(".ib-tools .rs-control").click()
                    if role == "owner" and layout == "desktop" and label == "All conversations":
                        page.screenshot(path=out/"after-sort-options.png", full_page=True)
                    page.get_by_role("option", name=label, exact=True).click()
                    expect(page.locator(".ib-item .ib-row1 b")).to_have_text(expected)
                    assert abs(page.evaluate("window.scrollY")-scroll) < 2
                    assert "#/conversations" in page.url
                    page.screenshot(path=out/f"after-{role}-{layout}-{label.replace(' ', '-')}.png", full_page=True)
                page.get_by_role("searchbox", name="Search messages").fill("waiting-long")
                expect(page.locator(".ib-item .ib-row1 b")).to_have_text(["waiting-long"])
                page.get_by_role("searchbox", name="Search messages").fill("")
                expect(page.locator(".ib-item")).to_have_count(5)
                # Incoming message moves the oldest conversation to the newest position on polling.
                page.locator(".ib-tools .rs-control").click()
                page.get_by_role("option", name="Needs response", exact=True).click()
                expect(page.locator(".ib-item")).to_have_count(3)
                if role == "owner" and layout == "desktop":
                    at = db.now()
                    db.conversations.update_one({"_id": "waiting-long"}, {"$push": {"messages": {"role": "user", "text": "Incoming customer message", "at": at}}, "$set": {"updated_at": at}})
                    expect(page.locator(".ib-item .ib-row1 b")).to_have_text(["waiting-long", "responded-new", "waiting-short"], timeout=12000)
                    db.conversations.update_one({"_id": "waiting-long"}, {"$pop": {"messages": 1}, "$set": {"updated_at": db.now()-timedelta(hours=48)}})
                at = db.now()
                db.conversations.update_one({"_id": "waiting-long"}, {"$push": {"messages": {"role": "human", "text": "New business reply", "at": at}}, "$set": {"updated_at": at}})
                expect(page.locator(".ib-item .ib-row1 b")).to_have_text(["responded-new", "waiting-short"], timeout=12000)
                page.locator(".ib-tools .rs-control").click()
                page.get_by_role("option", name="Recently responded", exact=True).click()
                expect(page.locator(".ib-item .ib-row1 b")).to_have_text(["waiting-long", "responded-new", "responded-old"])
                # Restore for the next browser context.
                db.conversations.update_one({"_id": "waiting-long"}, {"$pop": {"messages": 1}, "$set": {"updated_at": db.now()-timedelta(hours=48)}})
            print("PASS browser", phase, role, layout, flush=True)
            page.close()
        browser.close()
finally:
    db._client.drop_database(os.environ["MONGO_DB"])
    db._client.close()
    scratch.cleanup()
