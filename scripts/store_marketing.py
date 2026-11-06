"""App Store marketing screenshots, Robinhood-style: one dark background across the set, a short headline + supporting line
above the device, the real app screen inside an iPhone 16 Pro / iPad Pro frame that runs off the bottom edge.
  iPhone with Dynamic Island (medium display): 1179 x 2556, from the user's own iPhone screenshots (/tmp/store_src)
  iPad 13-inch: 2064 x 2752, from real iPad captures of the app in dark mode (store_screens.py ipad-dark -> /tmp/ipad_dark)
Usage: python /app/scripts/store_marketing.py
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from store_screens import draw_status_bar

OUT = Path("/app/backend/store_screenshots")
SRC, IPAD_SRC = Path("/tmp/store_src"), Path("/tmp/ipad_dark")
FONTS = "/root/.fonts/"
BG_TOP, BG_BOTTOM = (10, 14, 13), (6, 24, 21)  # one near-black teal background for the whole set
TEAL, WHITE, GREY = (45, 212, 191), (255, 255, 255), (170, 182, 179)

IPHONE = [  # order = story; the first three also show in search results
    ("IMG_6607.webp", "Find the best\noption trades", "Hundreds of setups ranked by OptiScore, with odds, cost and risk."),
    ("IMG_6615_2.webp", "See profit and loss\nbefore you trade", "Every price and every date, after fees, on live option chains."),
    ("IMG_6614_2.webp", "Build any\noptions strategy", "Live payoff chart, breakevens and probability of profit."),
    ("IMG_6608_2.webp", "Track every plan\nin one tap", "Take-profit, stop and close-date alerts, tracked live in Portfolio."),
    ("IMG_6609_2.webp", "Day trade plans,\nsized for you", "Entry, stop and target, sized from your own account risk."),
]
IPAD = [
    ("ipad-dark-1-discover.png", "Find the best\noption trades", "Hundreds of setups ranked by OptiScore, with odds, cost and risk."),
    ("ipad-dark-2-optiiq-value.png", "Know what any\nstock is worth", "OptiIQ Value averages 9 valuation methods, from 20-year cash flows to PEG."),
    ("ipad-dark-3-buy-levels.png", "Buy levels\nyou can act on", "Support zones, moving averages and value combined into clear entry levels."),
    ("ipad-dark-4-valuation-board.png", "The whole S&P 500,\nvalued", "See which stocks trade below their OptiIQ Value, sector by sector."),
    ("ipad-dark-5-option-chain.png", "Live option chains,\nall in one place", "Prices, Greeks and implied volatility from live market data."),
]


def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(f"{FONTS}Inter-{weight}.ttf", size)


def background(W: int, H: int, glow_y: int, glow_r: int) -> Image.Image:
    """Vertical near-black gradient with a faint teal glow behind the device."""
    column = Image.new("RGB", (1, 256))
    for y in range(256):
        column.putpixel((0, y), tuple(round(a + (b - a) * y / 255) for a, b in zip(BG_TOP, BG_BOTTOM)))
    bg = column.resize((W, H), Image.BILINEAR)
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse((W / 2 - glow_r, glow_y - glow_r * 0.55, W / 2 + glow_r, glow_y + glow_r * 0.55), fill=46)
    glow = glow.filter(ImageFilter.GaussianBlur(glow_r * 0.35))
    return Image.composite(Image.new("RGB", (W, H), TEAL), bg, glow)


def wrap(dr, text: str, f, max_w: float) -> list:
    lines = []
    for para in text.split("\n"):
        line = ""
        for word in para.split():
            test = f"{line} {word}".strip()
            if dr.textlength(test, font=f) <= max_w or not line:
                line = test
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines


def captions(img: Image.Image, title: str, sub: str, top: int, title_px: int, sub_px: int, max_w: int) -> int:
    """Centered headline + supporting line; returns the y where they end."""
    dr = ImageDraw.Draw(img)
    W = img.width
    tf, sf = font("SemiBold", title_px), font("Regular", sub_px)
    y = top
    for line in wrap(dr, title, tf, max_w):
        dr.text((W / 2, y), line, font=tf, fill=WHITE, anchor="mt")
        y += round(title_px * 1.14)
    y += round(sub_px * 0.7)
    for line in wrap(dr, sub, sf, max_w * 0.92):
        dr.text((W / 2, y), line, font=sf, fill=GREY, anchor="mt")
        y += round(sub_px * 1.38)
    return y


def rounded_mask(size, radius) -> Image.Image:
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=255)
    return m


def place_device(canvas: Image.Image, screen: Image.Image, x0: int, y0: int, screen_r: int, bezel: int, frame: int, buttons) -> None:
    """Device body (titanium edge + black bezel) with the screen inset; side buttons as (side, y, length) in px."""
    sw, sh = screen.size
    ow, oh = sw + 2 * (bezel + frame), sh + 2 * (bezel + frame)
    dr = ImageDraw.Draw(canvas)
    for side, by, length in buttons:  # drawn first, so the body covers their inner half
        bx = x0 - 5 if side == "left" else x0 + ow - 7
        dr.rounded_rectangle((bx, y0 + by, bx + 12, y0 + by + length), radius=5, fill=(58, 60, 62))
    outer_r = screen_r + bezel + frame
    body = Image.new("RGB", (ow, oh), (66, 68, 70))  # titanium edge
    canvas.paste(body, (x0, y0), rounded_mask((ow, oh), outer_r))
    inner = Image.new("RGB", (ow - 2 * frame, oh - 2 * frame), (4, 4, 4))  # bezel
    canvas.paste(inner, (x0 + frame, y0 + frame), rounded_mask(inner.size, outer_r - frame))
    canvas.paste(screen, (x0 + frame + bezel, y0 + frame + bezel), rounded_mask((sw, sh), screen_r))


def clean_status_bar(shot: Image.Image) -> Image.Image:
    """Replace the captured status bar (live activity, focus icon, battery level) with a clean 9:41 one."""
    img = shot.convert("RGB")
    s = img.width / 393.0  # px per pt (screens captured on a 393-pt-wide iPhone)
    bg = img.getpixel((img.width // 2, int(70 * s)))
    dr = ImageDraw.Draw(img)
    dr.rectangle((0, 0, img.width, int(57 * s)), fill=bg)
    draw_status_bar(dr, img.width, s, bg, (255, 255, 255))
    return img


def draw_island(canvas: Image.Image, sx: float, sy: float, sw: float) -> None:
    """The Dynamic Island on a dark app: black pill with a faint rim and the front camera lens, so it reads as hardware."""
    s = sw / 393.0
    iw, ih = 126 * s, 37 * s
    x0, y0 = sx + (sw - iw) / 2, sy + 11 * s
    dr = ImageDraw.Draw(canvas)
    dr.rounded_rectangle((x0, y0, x0 + iw, y0 + ih), radius=ih / 2, fill=(0, 0, 0), outline=(44, 46, 50), width=2)
    cx, cy, r = x0 + iw - ih / 2, y0 + ih / 2, ih * 0.2
    dr.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(16, 18, 30), outline=(36, 40, 58), width=2)
    dr.ellipse((cx - r * 0.35, cy - r * 0.55, cx + r * 0.05, cy - r * 0.15), fill=(52, 60, 88))


def iphone_frame(src: str, title: str, sub: str, n: int) -> Path:
    W, H = 1179, 2556
    sw = 900
    screen = clean_status_bar(Image.open(SRC / src))
    screen = screen.resize((sw, round(screen.height * sw / screen.width)), Image.LANCZOS)
    img = background(W, H, glow_y=1500, glow_r=760)
    y_text_end = captions(img, title, sub, top=150, title_px=100, sub_px=46, max_w=1010)
    bezel, frame = 14, 8
    x0, y0 = (W - sw) // 2 - bezel - frame, max(y_text_end + 90, 600)
    place_device(img, screen, x0=x0, y0=y0, screen_r=118, bezel=bezel, frame=frame,
                 buttons=[("left", 250, 70), ("left", 370, 130), ("left", 530, 130), ("right", 410, 200)])
    draw_island(img, x0 + bezel + frame, y0 + bezel + frame, sw)
    out = OUT / f"appstore-iphone-1179x2556-{n}.png"
    img.save(out, "PNG")
    return out


def ipad_frame(src: str, title: str, sub: str, n: int) -> Path:
    W, H = 2064, 2752
    sw = 1560
    screen = Image.open(IPAD_SRC / src).convert("RGB")
    screen = screen.resize((sw, round(screen.height * sw / screen.width)), Image.LANCZOS)
    img = background(W, H, glow_y=1650, glow_r=1250)
    y_text_end = captions(img, title, sub, top=200, title_px=132, sub_px=64, max_w=1700)
    place_device(img, screen, x0=(W - sw) // 2 - 50, y0=max(y_text_end + 120, 700), screen_r=60, bezel=38, frame=12,
                 buttons=[("right", 180, 150)])
    out = OUT / f"appstore-ipad-2064x2752-{n}.png"
    img.save(out, "PNG")
    return out


if __name__ == "__main__":
    for i, (src, title, sub) in enumerate(IPHONE, 1):
        p = iphone_frame(src, title, sub, i)
        print("saved", p, Image.open(p).size)
    for i, (src, title, sub) in enumerate(IPAD, 1):
        if (IPAD_SRC / src).exists():
            p = ipad_frame(src, title, sub, i)
            print("saved", p, Image.open(p).size)
