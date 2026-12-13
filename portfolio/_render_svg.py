from playwright.sync_api import sync_playwright
import pathlib

base = pathlib.Path(__file__).resolve().parent
svg = (base / "architecture.svg").as_uri()
png = base / "architecture.png"

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 7228, "height": 1200}, device_scale_factor=2)
    page.goto(svg)
    page.wait_for_timeout(300)
    page.screenshot(path=str(png), omit_background=False, clip={"x":0,"y":0,"width":7228,"height":1030})
    browser.close()
    print("PNG from SVG:", png)
