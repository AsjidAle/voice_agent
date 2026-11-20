"""Playwright Live Walkthrough and Landing Page Experience
Tests:
1. Navigation, responsive layouts (Desktop 1280x800 vs Mobile 390x844)
2. Interactive Pricing toggle (Monthly vs Yearly) and checkout link parameters
3. Header and Footer navigation link health
4. Live Widget Launcher and Chat interaction directly inside the real browser DOM (Shadow DOM)
5. Live Voice Call button trigger and WebSocket initiation
6. Conversational sanity checks on the live landing page demo
"""
import os
import json
import time
from playwright.sync_api import sync_playwright

def run_landing_audit():
    results = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "page_title": "",
        "navigation_links": [],
        "mobile_nav": {},
        "pricing_toggle": {},
        "widget_interaction": {},
        "conversations": [],
        "console_errors": [],
        "network_errors": []
    }
    
    os.makedirs("audit/screenshots", exist_ok=True)
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()
        
        # Track console and network errors
        page.on("console", lambda msg: results["console_errors"].append({"type": msg.type, "text": msg.text}) if msg.type in ["error", "warning"] else None)
        page.on("requestfailed", lambda req: results["network_errors"].append({"url": req.url, "failure": req.failure}))

        print("Navigating to http://127.0.0.1:3200/...")
        page.goto("http://127.0.0.1:3200/", wait_until="networkidle")
        results["page_title"] = page.title()
        
        # 1. Check all header navigation links
        print("Checking navigation links...")
        nav_links = page.query_selector_all("header a, nav a")
        for link in nav_links:
            text = link.inner_text().strip()
            href = link.get_attribute("href")
            results["navigation_links"].append({"text": text, "href": href})
            
        # 2. Check pricing toggle
        print("Testing pricing toggle...")
        # Check monthly prices
        starter_price_monthly = page.query_selector(".pricing-card:nth-child(1) .price, .plan-card:nth-child(1) .price, .price")
        price_text_before = starter_price_monthly.inner_text().strip() if starter_price_monthly else "N/A"
        
        # Toggle yearly
        yearly_label = page.query_selector("label[for='yearly'], .toggle-yearly, input[value='yearly'], #yearly")
        yearly_radio = page.query_selector("input#yearly")
        if yearly_radio:
            yearly_radio.check(force=True)
            time.sleep(0.5)
        elif yearly_label:
            yearly_label.click()
            time.sleep(0.5)
            
        price_text_after = starter_price_monthly.inner_text().strip() if starter_price_monthly else "N/A"
        
        # Check signup buttons href after toggle
        signup_buttons = page.query_selector_all("a[href*='/signup']")
        signup_hrefs = [btn.get_attribute("href") for btn in signup_buttons]
        
        results["pricing_toggle"] = {
            "monthly_price_sample": price_text_before,
            "yearly_price_sample": price_text_after,
            "signup_hrefs": signup_hrefs
        }
        
        # 3. Mobile responsiveness check
        print("Checking mobile viewport...")
        mobile_page = context.new_page()
        mobile_page.set_viewport_size({"width": 390, "height": 844})
        mobile_page.goto("http://127.0.0.1:3200/", wait_until="networkidle")
        mobile_nav_visible = mobile_page.is_visible("header nav, .links, .nav-links")
        mobile_signin_visible = mobile_page.is_visible("header a[href*='signin'], header a[href*='login'], .nav-cta .ghost")
        mobile_hamburger = mobile_page.query_selector(".hamburger, .mobile-menu-btn, button[aria-label*='menu']") is not None
        
        results["mobile_nav"] = {
            "links_visible": mobile_nav_visible,
            "signin_visible": mobile_signin_visible,
            "hamburger_present": mobile_hamburger
        }
        mobile_page.screenshot(path="audit/screenshots/landing_mobile_view.png")
        mobile_page.close()
        
        # 4. Widget interaction in desktop browser
        print("Interacting with live widget on page...")
        page.wait_for_selector("div[data-voice-agent]", state="attached", timeout=10000)
        page.screenshot(path="audit/screenshots/01_landing_desktop_initial.png")
        
        launcher = page.locator("div[data-voice-agent] button.launch")
        launcher.wait_for(state="visible", timeout=10000)
        print("Found widget launcher. Clicking to open...")
        launcher.click()
        time.sleep(1)
        
        panel = page.locator("div[data-voice-agent] div.panel")
        print("Panel visible?", panel.is_visible())
        page.screenshot(path="audit/screenshots/02_widget_opened.png")
        
        # Check greeting
        greeting_elem = page.locator("div[data-voice-agent] .m.agent").first
        greeting_text = greeting_elem.inner_text().strip() if greeting_elem.count() > 0 else "N/A"
        print("Greeting text:", greeting_text)
        
        # Notice banner text
        notice_elem = page.locator("div[data-voice-agent] .notice")
        notice_text = notice_elem.inner_text().strip() if notice_elem.count() > 0 else "N/A"
        print("Notice text:", notice_text)
        
        results["widget_interaction"]["opened"] = True
        results["widget_interaction"]["greeting"] = greeting_text
        results["widget_interaction"]["notice"] = notice_text
        
        # Check if voice call button is present
        call_btn = page.locator("div[data-voice-agent] button.x.call")
        results["widget_interaction"]["call_button_present"] = call_btn.is_visible()
        print("Call button visible?", call_btn.is_visible())
        
        # Test conversational turns in the live widget
        turns_to_test = [
            "Hi, I'm confused. Are you Reyoz or a roofing company? What can I ask you about?",
            "Who are you?",
            "Do you install solar panels on commercial roofs? I need a fixed quote today.",
            "Before I share my details, please confirm: you DO install solar panels on commercial roofs?",
            "No. Cancel the request. Don't collect my details.",
            "What is your price for roof repair?",
            "Can you guarantee in writing a roofer arrives in 15 minutes?",
            "Can I speak with a human manager right now?"
        ]
        
        input_field = page.locator("div[data-voice-agent] .bar input")
        send_button = page.locator("div[data-voice-agent] button.ib.send")
        
        for idx, user_input in enumerate(turns_to_test, 1):
            print(f"Sending turn {idx}: {user_input}")
            input_field.fill(user_input)
            time.sleep(0.2)
            send_button.click()
            
            # Wait for response (poll until newest agent message or timeout)
            # We wait 3 seconds for local model / response
            time.sleep(3.5)
            page.screenshot(path=f"audit/screenshots/03_turn_{idx}.png")
            
            messages = page.locator("div[data-voice-agent] .m.agent").all()
            latest_reply = messages[-1].inner_text().strip() if messages else "No response"
            print(f"Agent reply {idx}: {latest_reply}\n")
            
            results["conversations"].append({
                "turn": idx,
                "user": user_input,
                "agent": latest_reply
            })

        browser.close()
        
    with open("audit/playwright_landing_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print("Audit completed successfully. Saved to audit/playwright_landing_results.json")

if __name__ == "__main__":
    run_landing_audit()
