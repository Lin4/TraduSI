"""App Store screenshots from the running app: iPhone with Dynamic Island (medium) 1206x2622 and iPad 13-inch 2064x2752.
Usage: python /app/scripts/store_screens.py [iphone|ipad|all] [preview]
"""
import asyncio
import sys
from pathlib import Path

from PIL import Image
from playwright.async_api import async_playwright

BASE = "https://optionscope.preview.emergentagent.com"
OUT = Path("/app/backend/store_screenshots")
DEVICES = {  # css viewport x scale = required pixels
    "iphone": {"viewport": {"width": 402, "height": 874}, "scale": 3, "size": (1206, 2622)},
    "iphone-1179x2556": {"viewport": {"width": 393, "height": 852}, "scale": 3, "size": (1179, 2556)},
    "ipad": {"viewport": {"width": 1032, "height": 1376}, "scale": 2, "size": (2064, 2752)},
}
EMAIL, PASSWORD = "lingesa4@gmail.com", "Linges1@12"


async def painted(page):
    await page.wait_for_function("document.querySelector('#root') && document.querySelector('#root').innerText.trim().length > 0",
                                 timeout=120000)
    await page.wait_for_timeout(2500)


async def shot(page, name, device):
    raw = OUT / f"_{device}_{name}.png"
    await page.screenshot(path=str(raw), full_page=False)
    img = Image.open(raw).convert("RGB")  # App Store: no alpha channel
    assert img.size == DEVICES[device]["size"], img.size
    final = OUT / f"{device}-{name}.png"
    img.save(final, "PNG")
    raw.unlink()
    print("saved", final, img.size)


async def top(page, test_id):
    """Scroll so this element sits at the top of the screen."""
    await page.get_by_test_id(test_id).first.evaluate("el => el.scrollIntoView({block: 'start'})")
    await page.wait_for_timeout(1500)


async def scenes(page, device):
    base = BASE
    await page.goto(base)
    await painted(page)
    if await page.get_by_test_id("login-email").count():
        await page.get_by_test_id("login-email").fill(EMAIL)
        await page.get_by_test_id("login-password").fill(PASSWORD)
        await page.get_by_test_id("login-submit").click()
        await page.wait_for_timeout(7000)
    # 1. Discover: scan results
    await page.goto(base + "/")
    await painted(page)
    await page.get_by_test_id("disc-run").click()
    await page.get_by_test_id("scan-stats").wait_for(timeout=120000)
    await top(page, "scan-stats")
    await shot(page, "1-discover", device)
    # 2-4. Long-term analysis: OptiIQ Value, buy levels
    await page.goto(base + "/analyze")
    await page.get_by_test_id("lab-long").wait_for(timeout=90000)
    await page.get_by_test_id("lab-long").click()
    await page.get_by_test_id("analyze-ticker").fill("NVDA")
    await page.get_by_test_id("analyze-run").click()
    await page.get_by_test_id("buy-levels").wait_for(timeout=120000)  # full result loaded
    await page.wait_for_timeout(1500)
    await top(page, "optiiq-card")
    await shot(page, "2-optiiq-value", device)
    await top(page, "buy-levels")
    await shot(page, "3-buy-levels", device)
    # 4. S&P 500 valuation board
    await page.get_by_test_id("lab-long").click()
    await page.wait_for_timeout(1000)
    await top(page, "valuation-board")
    await shot(page, "4-valuation-board", device)
    # 5. Option chain
    await page.goto(base + "/chain")
    await painted(page)
    await page.wait_for_timeout(5000)
    await shot(page, "5-option-chain", device)


async def main(which, preview):
    OUT.mkdir(exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for device in (["iphone", "ipad"] if which == "all" else [which]):
            d = DEVICES[device]
            ctx = await browser.new_context(viewport=d["viewport"], device_scale_factor=d["scale"], is_mobile=True, has_touch=True)
            page = await ctx.new_page()
            if preview:
                await page.goto(BASE)
                await painted(page)
                await shot(page, "preview", device)
            else:
                await scenes(page, device)
            await ctx.close()
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "all", len(sys.argv) > 2))
