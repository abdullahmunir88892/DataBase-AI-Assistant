"""Optional development utility; needs playwright and a browser, not required by the app."""
import argparse
import re
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument("--channel", default=None, help="Use an installed browser, e.g. msedge or chrome")
parser.add_argument("--live", action="store_true", help="Ask a real Gemini question through the dashboard (uses API quota)")
args = parser.parse_args()
destination = Path(__file__).resolve().parents[1] / "docs" / "screenshots"
destination.mkdir(parents=True, exist_ok=True)

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(headless=True, channel=args.channel)
    page = browser.new_page(viewport={"width": 1440, "height": 1100}, device_scale_factor=1)
    page.goto("http://127.0.0.1:8501", wait_until="domcontentloaded")
    page.get_by_role("heading", name="Database AI Assistant", exact=True).wait_for(timeout=30000)
    page.get_by_text("From question to evidence", exact=True).wait_for()
    page.get_by_text("Database connected", exact=True).wait_for()
    page.screenshot(path=str(destination / "dashboard.png"), full_page=True)
    if args.live:
        page.get_by_role("textbox", name="Your question", exact=True).fill("How many customers are in the database?")
        page.get_by_role("button", name="Ask assistant →", exact=True).click()
        answer = page.get_by_role("heading", name="Your answer", exact=True)
        failure = page.locator('[data-testid="stAlert"]').filter(
            has_text=re.compile("Gemini|timed out|Could not|could not|Unable"))
        expect(answer.or_(failure).first).to_be_visible(timeout=210000)
        if not answer.is_visible():
            raise RuntimeError("Live question failed: " + " ".join(failure.all_text_contents()))
        page.locator('[data-testid="stDataFrame"]').wait_for()
        page.get_by_text("SQL query 1 · 1 rows returned", exact=True).click()
        page.screenshot(path=str(destination / "answer.png"), full_page=True)
    page.get_by_role("button", name="Monthly sales", exact=True).click()
    page.get_by_role("textbox", name="Your question", exact=True).wait_for()
    expect(page.get_by_role("textbox", name="Your question", exact=True)).to_have_value("Show monthly sales.")
    page.close()
    page = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=1, is_mobile=True)
    page.goto("http://127.0.0.1:8501", wait_until="domcontentloaded")
    page.get_by_text("From question to evidence", exact=True).wait_for(timeout=30000)
    page.screenshot(path=str(destination / "mobile.png"), full_page=True)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "Horizontal overflow"
    browser.close()
print("PASS: dashboard rendered, example button populated input, mobile layout has no horizontal overflow.")
