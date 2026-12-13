from playwright.sync_api import sync_playwright
import pathlib

base = pathlib.Path(__file__).resolve().parent
html = (base / "architecture.html").as_uri()
png = base / "architecture.png"

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1600, "height": 1200}, device_scale_factor=2)
    page.goto(html)
    page.wait_for_timeout(400)
    el = page.query_selector(".canvas")
    el.screenshot(path=str(png))
    box = el.bounding_box()
    browser.close()
    print("PNG:", png)
    print("css size:", round(box["width"]), "x", round(box["height"]))
