"""Capture the README screenshots into docs/screenshots/ with Playwright (Chromium).

All data shown is the fictional demo data created by scripts/seed_demo.py (run that first).
The widget shots load the Brightwave test site (http://127.0.0.1:5200) and inject the real one-line embed code,
exactly as a customer would paste it. Every chatbot answer in the images is generated live by the local LLM.

Usage (from backend/, with the app and the test site running):
  .venv/bin/python scripts/take_screenshots.py
"""
from __future__ import annotations

import time
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

from chatbot_ai.config import settings

APP = "http://127.0.0.1:3000"
SITE = "http://127.0.0.1:5200"
OUT = Path(__file__).resolve().parents[2] / "docs" / "screenshots"
WIDTH, OUT_WIDTH = 1440, 1600                      # CSS viewport width -> image width in pixels
# the test site is intentionally messy HTML (it exercises the crawler); tidy it for the photo only
SITE_CSS = ("body{font-family:system-ui;max-width:760px;margin:40px auto;padding:0 24px;line-height:1.6;color:#1e293b}"
            "nav a{margin-right:14px;color:#0f766e} h1{font-size:44px;margin:32px 0 8px} aside,footer{display:none}")


def wait_for_answer(pg: Page) -> None:
    time.sleep(2)
    for _ in range(90):
        if pg.locator('[aria-label="Typing"]').count() == 0:
            break
        time.sleep(1)
    time.sleep(1.5)


def widget_shot(browser, bot_id: str, questions: list[str], name: str) -> None:
    ctx = browser.new_context(viewport={"width": WIDTH, "height": 900}, device_scale_factor=OUT_WIDTH / WIDTH)
    pg = ctx.new_page()
    pg.goto(SITE + "/", wait_until="networkidle")
    pg.add_style_tag(content=SITE_CSS)
    pg.evaluate("""([app, id]) => { const s = document.createElement('script'); s.src = app + '/widget.js';
                   s.async = true; s.dataset.chatbotId = id; document.body.appendChild(s); }""", [APP, bot_id])
    pg.get_by_role("button", name="Open chat").first.click()
    time.sleep(1.5)
    for q in questions:
        pg.get_by_role("textbox", name="Message").fill(q)
        pg.get_by_role("button", name="Send message").click()
        wait_for_answer(pg)
    pg.screenshot(path=OUT / f"{name}.png")
    ctx.close()


def main() -> None:
    token = (settings.run_dir / "demo_session.txt").read_text().strip()
    bot_id = (settings.run_dir / "demo_chatbot.txt").read_text().strip()
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        # 1. the widget on the (fictional) customer's website
        widget_shot(browser, bot_id, ["How long is the panel warranty?", "Do you install home batteries?"], "widget")
        widget_shot(browser, bot_id, ["Where are you based?", "What is the capital of France?"], "widget-refusal")

        # 2. public pages
        ctx = browser.new_context(viewport={"width": WIDTH, "height": 900}, device_scale_factor=OUT_WIDTH / WIDTH)
        pg = ctx.new_page()
        for name, path in (("home", "/"), ("features", "/features")):
            pg.goto(APP + path, wait_until="networkidle"); time.sleep(1)
            pg.screenshot(path=OUT / f"{name}.png")

        # 3. dashboard, signed in as the demo account
        ctx.add_cookies([{"name": "sc_session", "value": token, "url": APP}])
        pg.goto(APP + "/app/chatbots/new", wait_until="networkidle"); time.sleep(0.5)
        pg.get_by_label("Website address").fill(SITE + "/")
        pg.get_by_label("Chatbot name").fill("Brightwave Assistant")
        pg.screenshot(path=OUT / "create.png")            # the form only: nothing is submitted

        pg.set_viewport_size({"width": WIDTH, "height": 1000})
        pg.goto(f"{APP}/app/chatbots/{bot_id}", wait_until="networkidle"); time.sleep(1)
        pg.get_by_label("Test message").fill("How many installations have you completed?")
        pg.get_by_role("button", name="Send", exact=True).click()
        wait_for_answer(pg)
        pg.evaluate("window.scrollTo(0, 0)"); time.sleep(0.5)
        pg.screenshot(path=OUT / "preview-chat.png")
        pg.set_viewport_size({"width": WIDTH, "height": 900})

        for name, path in (("pages", "pages"), ("integration", "integration"), ("schedule", "schedule")):
            pg.goto(f"{APP}/app/chatbots/{bot_id}/{path}", wait_until="networkidle"); time.sleep(1.5)
            pg.screenshot(path=OUT / f"{name}.png")
        pg.goto(f"{APP}/app/chatbots/{bot_id}/analytics", wait_until="networkidle"); time.sleep(1)
        pg.get_by_role("button", name="7 days").click(); time.sleep(2)
        pg.screenshot(path=OUT / "analytics.png", full_page=True)
        pg.goto(APP + "/app", wait_until="networkidle"); time.sleep(1.5)
        pg.screenshot(path=OUT / "dashboard.png")
        pg.goto(APP + "/app/conversations", wait_until="networkidle"); time.sleep(1)
        pg.locator("a[href*='/app/conversations/']").first.click()
        pg.wait_for_load_state("networkidle"); time.sleep(1.5)
        pg.screenshot(path=OUT / "conversation.png")
        ctx.close()

        # 4. mobile
        m = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=560 / 390, is_mobile=True, has_touch=True)
        mp = m.new_page()
        mp.goto(APP + "/", wait_until="networkidle"); time.sleep(1)
        mp.screenshot(path=OUT / "mobile-home.png")
        browser.close()
    print(f"screenshots written to {OUT}")
    print("note: building.png shows a build in progress; capture it by hand while seed_demo.py --reset is building.")


if __name__ == "__main__":
    main()
