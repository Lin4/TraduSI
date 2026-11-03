"""App Store screenshots from the running app: iPhone with Dynamic Island (medium) 1206x2622 and iPad 13-inch 2064x2752.
Usage: python /app/scripts/store_screens.py [iphone|iphone-1179x2556|ipad|all] [preview]
"""
import asyncio
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from playwright.async_api import async_playwright

BASE = "https://optionscope.preview.emergentagent.com"
OUT = Path("/app/backend/store_screenshots")
DEVICES = {  # css viewport x scale = required pixels. iPhones: app area below the status bar, above the home indicator (pt)
    "iphone": {"viewport": {"width": 402, "height": 874}, "scale": 3, "size": (1206, 2622), "chrome": {"top": 62, "bottom": 34}},
    "iphone-1179x2556": {"viewport": {"width": 393, "height": 852}, "scale": 3, "size": (1179, 2556), "chrome": {"top": 59, "bottom": 34}},
    "ipad": {"viewport": {"width": 1032, "height": 1376}, "scale": 2, "size": (2064, 2752)},
}
EMAIL, PASSWORD = "lingesa4@gmail.com", "Linges1@12"
FONT = "/root/.fonts/Inter-SemiBold.ttf"


def _mix(a, b, t):
    return tuple(round(x * t + y * (1 - t)) for x, y in zip(a, b))


def iphone_chrome(app: Image.Image, d) -> Image.Image:
    """Full iPhone screen: iOS status bar (9:41, signal, Wi-Fi, battery) around the Dynamic Island, the app, home indicator."""
    s, (W, H) = d["scale"], d["size"]
    top, bottom = d["chrome"]["top"] * s, d["chrome"]["bottom"] * s
    bg, bg_low = app.getpixel((W // 2, 1)), app.getpixel((W // 2, app.height - 2))
    out = Image.new("RGB", (W, H), bg)
    out.paste(Image.new("RGB", (W, bottom), bg_low), (0, H - bottom))
    out.paste(app, (0, top))
    dr = ImageDraw.Draw(out)
    ink = (0, 0, 0) if sum(bg) / 3 > 140 else (255, 255, 255)
    dim = _mix(ink, bg, 0.4)
    iw, ih, iy = 126 * s, 37 * s, 11 * s  # Dynamic Island
    dr.rounded_rectangle(((W - iw) // 2, iy, (W + iw) // 2, iy + ih), radius=ih // 2, fill=(0, 0, 0))
    cy = iy + ih / 2
    ear = (W - iw) / 4  # centre of the space left / right of the island
    dr.text((ear + 4 * s, cy), "9:41", font=ImageFont.truetype(FONT, 17 * s), fill=ink, anchor="mm")
    x = W - ear - 36 * s
    base = cy + 5.5 * s
    for i, h in enumerate((4, 6.5, 9, 11.5)):  # signal bars
        bx = x + i * 4.5 * s
        dr.rounded_rectangle((bx, base - h * s, bx + 3 * s, base), radius=s, fill=ink)
    wx = x + 18 * s + 8.5 * s  # Wi-Fi fan, pointing up from its base
    for r, col in ((11.5, ink), (9, bg), (7.5, ink), (5, bg), (3.5, ink)):
        dr.pieslice((wx - r * s, base - r * s, wx + r * s, base + r * s), 225, 315, fill=col)
    bx = wx + 8.5 * s + 6 * s  # battery
    dr.rounded_rectangle((bx, cy - 6 * s, bx + 25 * s, cy + 6 * s), radius=3.5 * s, outline=dim, width=max(1, int(s)))
    dr.rounded_rectangle((bx + 2 * s, cy - 4 * s, bx + 23 * s, cy + 4 * s), radius=2 * s, fill=ink)
    dr.rounded_rectangle((bx + 26 * s, cy - 2 * s, bx + 27.5 * s, cy + 2 * s), radius=s, fill=dim)
    hw, hh = 134 * s, 5 * s  # home indicator
    dr.rounded_rectangle(((W - hw) // 2, H - 8 * s - hh, (W + hw) // 2, H - 8 * s), radius=hh // 2, fill=ink)
    return out


async def painted(page):
    await page.wait_for_function("document.querySelector('#root') && document.querySelector('#root').innerText.trim().length > 0",
                                 timeout=120000)
    await page.wait_for_timeout(2500)


async def shot(page, name, device):
    d = DEVICES[device]
    raw = OUT / f"_{device}_{name}.png"
    await page.screenshot(path=str(raw), full_page=False)
    img = Image.open(raw).convert("RGB")  # App Store: no alpha channel
    if "chrome" in d:
        img = iphone_chrome(img, d)
    assert img.size == d["size"], img.size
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
        for device in (list(DEVICES) if which == "all" else [which]):
            d = DEVICES[device]
            vp = dict(d["viewport"])
            if "chrome" in d:  # the app fills the screen between the status bar and the home indicator, like on the phone
                vp["height"] -= d["chrome"]["top"] + d["chrome"]["bottom"]
            ctx = await browser.new_context(viewport=vp, device_scale_factor=d["scale"], is_mobile=True, has_touch=True)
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
