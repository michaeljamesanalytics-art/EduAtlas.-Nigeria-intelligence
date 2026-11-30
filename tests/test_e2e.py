#!/usr/bin/env python3
"""EduAtlas functional browser regression tests. Run against the checked-out website."""
from __future__ import annotations
import os
import pathlib
import subprocess
import sys
import time
import urllib.request
from playwright.sync_api import sync_playwright

BASE = os.environ.get("EDUATLAS_TEST_URL", "http://127.0.0.1:8765/").rstrip("/") + "/"
SCREENSHOTS = pathlib.Path("test-results")
SCREENSHOTS.mkdir(exist_ok=True)
ROUTES = ["overview", "daily", "updates", "policies", "power", "system", "money", "history", "learning", "glossary", "sources", "action"]
errors = []
server = None

def check(condition, message):
    if not condition:
        raise AssertionError(message)
    print("✓", message)

def test_profile(browser, profile, viewport):
    print(f"\n--- {profile} / {viewport['width']}x{viewport['height']} ---")
    context = browser.new_context(viewport=viewport, device_scale_factor=1, is_mobile=profile=="mobile", has_touch=profile=="mobile", accept_downloads=True)
    page = context.new_page()
    browser_errors = []
    page.on("pageerror", lambda error: browser_errors.append(str(error)))
    try:
        response=page.goto(BASE, wait_until="load", timeout=20000)
        check(response is not None and response.status==200, "Homepage loads over HTTP")
        page.locator(".nav-links").wait_for(timeout=10000)
        check(page.locator('[data-route="learning"]').count()>=1, "Navigation mounted")
        check(page.locator(".stat-card").count()>=4, "Overview dashboard populated")
        for route in ROUTES:
            page.goto(BASE+"#"+route, wait_until="load", timeout=20000)
            page.locator(".content h1").first.wait_for(timeout=10000)
            check(page.locator(".content h1").first.inner_text().strip()!="", route+" renders a nonempty title")
            check(not page.locator("body").inner_text().startswith("Loading your education"), route+" is not stuck loading")
        page.goto(BASE+"#learning")
        check(page.locator("[data-study-track]").count()==13, "All 13 study tracks accessible")
        initial = page.locator("[data-study-complete]").first.inner_text()
        page.locator("[data-study-complete]").first.click(timeout=5000)
        saved = page.evaluate("localStorage.getItem('eduatlas_ng_v1')")
        check("studyCompleted" in (saved or ""), "Lesson completion saved")
        check(page.locator("[data-study-complete]").first.inner_text()!=initial, "Lesson completion state changed")
        page.locator("#studyNote").fill("QA field note survives refresh")
        page.reload(wait_until="load")
        check(page.locator("#studyNote").input_value()=="QA field note survives refresh", "Lesson notes persist across reload")
        page.locator("[data-study-answer]").first.click()
        check(page.locator(".answer-guide").count()==1, "Reasoning guide opens")
        page.locator("[data-study-next]").first.click()
        check(page.locator("#studyNote").count()==1, "Next lesson navigation works")
        page.locator("[data-study-track]").nth(1).click()
        check(page.locator("[data-study-lesson]").count()>=1, "Switching study tracks works")
        page.goto(BASE+"#action")
        page.locator("#notes").fill("QA personal research notebook")
        page.reload(wait_until="load")
        check(page.locator("#notes").input_value()=="QA personal research notebook", "Research notebook saves")
        page.goto(BASE+"#glossary")
        count_before=page.locator(".gloss-card").count()
        check(count_before>=60,"Glossary dataset available")
        page.locator("#globalSearch").fill("numeracy")
        count_after=page.locator(".gloss-card").count()
        check(0 < count_after < count_before, "Glossary search filters results")
        page.goto(BASE+"#updates")
        check(page.locator("[data-update]").count()>0, "Curated intelligence records available")
        page.locator("[data-update]").first.click()
        check("open" in (page.locator("#drawer").get_attribute("class") or ""), "Evidence drawer opens")
        page.keyboard.press("Escape")
        check("open" not in (page.locator("#drawer").get_attribute("class") or ""), "Evidence drawer closes with Escape")
        page.goto(BASE+"#daily")
        check(page.locator(".stat-card").count()==3, "Daily source health dashboard renders")
        page.goto(BASE+"#power")
        check(page.locator(".stake-card").count()>0, "Stakeholder cards render")
        page.goto(BASE+"#money")
        check(page.locator(".fund-step").count()==5, "Five finance evidence checkpoints render")
        check(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 3"),"No horizontal page overflow")
        check(not browser_errors, "No uncaught JavaScript errors: "+str(browser_errors[:3]))
        page.screenshot(path=str(SCREENSHOTS / (profile+"-success.png")), full_page=True, animations="disabled")
    except Exception:
        page.screenshot(path=str(SCREENSHOTS / (profile+"-failure.png")), full_page=True)
        print("Browser JavaScript errors:",browser_errors, file=sys.stderr)
        raise
    finally:
        context.close()

def main():
    global server
    if BASE.startswith("http://127.0.0.1"):
        server = subprocess.Popen([sys.executable,"-m","http.server","8765","--bind","127.0.0.1"],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        for _ in range(40):
            try:
                with urllib.request.urlopen(BASE, timeout=1) as response:
                    if response.status==200: break
            except Exception:
                time.sleep(.2)
        else:
            raise RuntimeError("Local test server did not start")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, executable_path=os.environ.get("EDUATLAS_CHROME", "/usr/bin/google-chrome"),args=["--no-sandbox","--disable-dev-shm-usage"])
            try:
                test_profile(browser,"desktop",{"width":1366,"height":800})
                test_profile(browser,"mobile",{"width":390,"height":844})
            finally:
                browser.close()
    finally:
        if server is not None:
            server.terminate()
    print("\nAll EduAtlas functional browser checks passed.")
if __name__=="__main__":
    main()
