"""Assistant browser regression; generated images stay outside Git. Uses synthetic preview audio."""
import io
import json
import subprocess
import tempfile
import wave
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from check_assistant_controls import run, cleanup, db, samples, identity, tts

repo = Path(__file__).resolve().parents[1]
artifact_root = repo.parent / "voice-agent-review-artifacts"
artifact_root.mkdir(exist_ok=True)
out = Path(tempfile.mkdtemp(prefix="assistant-controls-", dir=artifact_root))
print("Review screenshots:", out, flush=True)
old_js = subprocess.check_output(["git", "show", "cb37bc8:static/admin/app.js"], cwd=repo)
old_css = subprocess.check_output(["git", "show", "cb37bc8:static/admin/app.css"], cwd=repo)
try:
    client, tenant, tokens = run()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                                     args=["--autoplay-policy=no-user-gesture-required"])
        for phase in ("before", "after"):
          for role in ("super", "owner"):
           for layout, width in (("desktop", 1440), ("tablet", 900), ("mobile", 390)):
            db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"voice": "am_fenrir", "voice_speed": 1.0, "tone": "friendly"}})
            identity.set_assistant_name(tenant["_id"], "Ava")
            page = browser.new_page(viewport={"width": width, "height": 1000}, has_touch=True, is_mobile=width == 390, reduced_motion="reduce")
            page.add_init_script("localStorage.setItem('va_admin_token',"+json.dumps(tokens[role])+");localStorage.setItem('va_theme','light');")
            page.add_init_script("const RealAudio=window.Audio;window.Audio=function(...args){const audio=new RealAudio(...args);window.__reviewAudio=audio;return audio;};window.Audio.prototype=RealAudio.prototype;")
            held_previews = []
            hold_preview = [False]
            def dispatch(route):
                url = urlsplit(route.request.url)
                if url.hostname != "localhost": return route.abort()
                if phase == "before" and url.path in ("/app/app.js", "/app/app.css"):
                    return route.fulfill(body=old_js if url.path.endswith(".js") else old_css,
                        content_type="application/javascript" if url.path.endswith(".js") else "text/css")
                if url.path.startswith("/test-audio/sample-"):
                    n = int(url.path.rsplit("-", 1)[-1].split(".")[0])-1
                    speed = tts.parse_spec(samples[n]["spec"])[1]
                    stream = io.BytesIO()
                    with wave.open(stream, "wb") as wav:
                        wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(8000)
                        wav.writeframes(b"\x00\x00" * int(8000*2/speed))
                    return route.fulfill(body=stream.getvalue(), content_type="audio/wav")
                kwargs = {"headers": {"Authorization": "Bearer "+tokens[role]}, "follow_redirects": False}
                if route.request.post_data: kwargs["content"] = route.request.post_data; kwargs["headers"]["Content-Type"] = "application/json"
                r = client.request(route.request.method, url.path+("?"+url.query if url.query else ""), **kwargs)
                if url.path == "/api/admin/voice/preview" and hold_preview[0]:
                    hold_preview[0] = False
                    held_previews.append((route, r))
                    page.evaluate("window.__previewHeld=true")
                    return
                route.fulfill(status=r.status_code, body=r.content,
                    headers={k:v for k,v in r.headers.items() if k in ("content-type", "location")})
            page.route("**/*", dispatch)
            page.goto("http://localhost:3211/dashboard#/assistant")
            slider = page.get_by_role("slider", name="Speaking speed")
            expect(slider).to_be_visible(timeout=15000)
            if phase == "before":
                expect(page.get_by_label("Assistant name", exact=True)).to_have_count(0)
                expect(page.locator(".vp-section").filter(has=page.get_by_role("heading", name="Speaking speed", exact=True))).to_have_count(1)
            else:
                expect(page.locator(".vp-sum input[type=range]")).to_have_count(1)
                expect(page.locator(".vp-section").filter(has=page.get_by_role("heading", name="Speaking speed", exact=True))).to_have_count(0)
                if role == "super":
                    name = page.get_by_label("Assistant name", exact=True)
                    expect(name).to_be_editable()
                    name.fill("Mira")
                    page.get_by_role("button", name="Save name", exact=True).click()
                    expect(name).to_have_value("Mira")
                    page.reload()
                    expect(page.get_by_label("Assistant name", exact=True)).to_have_value("Mira")
                    expect(slider).to_be_visible()
                else:
                    expect(page.get_by_label("Assistant name", exact=True)).to_have_count(0)
                slider.scroll_into_view_if_needed()
                page.evaluate("window.__sliderNode=document.querySelector('.vp-range')")
                def geometry():
                    return page.evaluate("""() => ({scroll:window.scrollY,summary:document.querySelector('.vp-sum').getBoundingClientRect().height,doc:document.documentElement.scrollHeight,voice:document.querySelector('.vp-voices').getBoundingClientRect().top,slider:document.querySelector('.vp-range').getBoundingClientRect().top})""")
                before = geometry()
                rect = slider.bounding_box()
                page.mouse.move(rect["x"]+rect["width"]*.4, rect["y"]+rect["height"]/2)
                page.mouse.down(); page.mouse.move(rect["x"]+rect["width"]*.85, rect["y"]+rect["height"]/2, steps=8); page.mouse.up()
                after = geometry()
                assert all(abs(before[k]-after[k]) < 2 for k in before), (layout, before, after)
                assert page.evaluate("window.__sliderNode===document.querySelector('.vp-range')")
                assert slider.evaluate("e=>getComputedStyle(e).boxShadow") == "none"
                assert page.locator(".vp-speed-val").inner_text() == f"{float(slider.input_value()):.2f}×"
                expect(page.get_by_role("region", name="Unsaved changes", exact=True)).to_be_visible()
                page.get_by_role("button", name="Discard", exact=True).click()
                expect(slider).to_have_value("1")
                expect(page.get_by_role("region", name="Unsaved changes", exact=True)).to_be_hidden()
                # Native keyboard focus remains visible on the thumb without a rectangular input shadow.
                slider.focus(); slider.press("ArrowRight")
                expect(slider).to_have_value("1.05")
                assert slider.evaluate("e=>e.matches(':focus-visible')")
                if role == "super" and layout == "desktop":
                    page.screenshot(path=out/"after-keyboard-focus.png", full_page=True)
                page.get_by_role("button", name="Discard", exact=True).click()
                # Touch input updates the same mounted slider and does not shift the document.
                before = geometry(); rect = slider.bounding_box()
                page.touchscreen.tap(rect["x"]+rect["width"]*.75, rect["y"]+rect["height"]/2)
                after = geometry()
                assert all(abs(before[k]-after[k]) < 2 for k in before), ("touch", layout, before, after)
                assert page.locator(".vp-speed-val").inner_text() == f"{float(slider.input_value()):.2f}×"
                page.get_by_role("button", name="Save changes", exact=True).click()
                expect(page.get_by_role("region", name="Unsaved changes", exact=True)).to_be_hidden()
                saved = slider.input_value(); page.reload()
                expect(page.get_by_role("slider", name="Speaking speed")).to_have_value(saved)
                # Stock voice changes still save, while unsaved greeting previews use the current pick.
                if role == "super" and layout in ("desktop", "mobile"):
                    page.get_by_role("radio", name="Emma", exact=False).check(force=True)
                    for speed in (0.85, 1.2):
                        slider.evaluate("(e,v)=>{e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}));}", speed)
                        saved_speed = db.tenants.find_one({"_id": tenant["_id"]})["voice_speed"]
                        page.get_by_role("button", name="Play your greeting", exact=True).click()
                        page.wait_for_function("window.__reviewAudio && !window.__reviewAudio.paused && window.__reviewAudio.duration > 0")
                        assert tts.parse_spec(samples[-1]["spec"]) == ("bf_emma", speed)
                        assert "Mira" in samples[-1]["text"]
                        assert abs(page.evaluate("window.__reviewAudio.duration")-2/speed) < .02
                        assert db.tenants.find_one({"_id": tenant["_id"]})["voice_speed"] == saved_speed
                        page.get_by_role("button", name="Stop your greeting", exact=True).click()
                    # Discard also stops a preview of the discarded voice/speed settings.
                    page.get_by_role("button", name="Play your greeting", exact=True).click()
                    page.wait_for_function("window.__reviewAudio && !window.__reviewAudio.paused")
                    page.get_by_role("button", name="Discard", exact=True).click()
                    assert page.evaluate("window.__reviewAudio.paused")
                    expect(page.locator(".vp-sum-name")).to_have_text("Fenrir")
                    page.get_by_role("radio", name="Emma", exact=False).check(force=True)
                    slider.evaluate("e=>{e.value=1.2;e.dispatchEvent(new Event('input',{bubbles:true}));}")
                    if layout == "desktop":
                        # Hold an old-name response across a rename; it must not refill the new cache.
                        slider.evaluate("e=>{e.value=1.05;e.dispatchEvent(new Event('input',{bubbles:true}));}")
                        hold_preview[0] = True
                        page.get_by_role("button", name="Play your greeting", exact=True).click()
                        expect(page.locator(".vp-sum-play .vp-play")).to_have_attribute("data-state", "loading")
                        page.wait_for_function("window.__previewHeld===true")
                        assert len(held_previews) == 1
                        page.get_by_label("Assistant name", exact=True).fill("Nora")
                        page.get_by_role("button", name="Save name", exact=True).click()
                        expect(page.get_by_label("Assistant name", exact=True)).to_have_value("Nora")
                        held_route, held_response = held_previews.pop()
                        held_route.fulfill(status=held_response.status_code, body=held_response.content, content_type="application/json")
                        page.get_by_role("button", name="Play your greeting", exact=True).click()
                        page.wait_for_function("window.__reviewAudio && !window.__reviewAudio.paused")
                        assert "Nora" in samples[-1]["text"] and "Mira" not in samples[-1]["text"]
                        page.get_by_role("button", name="Stop your greeting", exact=True).click()
                    page.screenshot(path=out/f"after-unsaved-preview-{layout}.png", full_page=True)
                    page.get_by_role("button", name="Save changes", exact=True).click()
                    expect(page.get_by_role("region", name="Unsaved changes", exact=True)).to_be_hidden()
                    page.reload(); expect(page.locator(".vp-sum-name")).to_have_text("Emma")
                page.evaluate("window.scrollTo(0,0)")
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.screenshot(path=out/f"{phase}-{role}-{layout}.png", full_page=True)
            print("PASS browser", phase, role, layout, flush=True)
            page.close()
        browser.close()
finally:
    cleanup()
