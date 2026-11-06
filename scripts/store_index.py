"""Zips + a download page for the App Store screenshots in /app/backend/store_screenshots (served at /api/store-screenshots/)."""
import glob
import os
import zipfile

from PIL import Image

os.chdir("/app/backend/store_screenshots")
files = sorted(glob.glob("*.png"))
groups = [
    ("App Store ready - iPhone with Dynamic Island (medium display) - 1179 x 2556", "appstore-iphone-1179x2556.zip",
     lambda f: f.startswith("appstore-iphone-")),
    ("App Store ready - iPad 13-inch display - 2064 x 2752", "appstore-ipad-2064x2752.zip", lambda f: f.startswith("appstore-ipad-")),
    ("Plain app screens - iPhone with Dynamic Island (medium display) - 1206 x 2622", "iphone-1206x2622.zip",
     lambda f: f.startswith("iphone-") and not f.startswith("iphone-1179")),
    ("Plain app screens - iPhone with Dynamic Island (medium display) - 1179 x 2556", "iphone-1179x2556.zip",
     lambda f: f.startswith("iphone-1179")),
    ("Plain app screens - iPad 13-inch display - 2064 x 2752", "ipad-2064x2752.zip", lambda f: f.startswith("ipad-")),
]
html = []
for title, zname, match in groups:
    sel = [f for f in files if match(f)]
    for f in sel:
        assert Image.open(f).mode == "RGB", f  # App Store: no alpha channel
    with zipfile.ZipFile(zname, "w") as z:
        for f in sel:
            z.write(f)
    cards = "".join(f'<div class="c"><a href="{f}" download><img src="{f}"></a><p><a href="{f}" download>{f}</a></p></div>' for f in sel)
    html.append(f'<h3>{title}</h3><a class="b" href="{zname}" download>Download all ({len(sel)} images, zip)</a><div class="g">{cards}</div>')
    print(zname, len(sel))
with open("index.html", "w") as fh:
    fh.write(f"""<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>TraduSI App Store screenshots</title>
<style>body{{font-family:-apple-system,Helvetica,Arial;margin:16px;color:#111}}.g{{display:flex;flex-wrap:wrap;gap:12px}}.c{{width:150px}}img{{width:150px;border:1px solid #ddd;border-radius:8px}}p{{font-size:11px;word-break:break-all}}a.b{{display:inline-block;margin:4px 0 12px;padding:10px 14px;background:#0f766e;color:#fff;border-radius:8px;text-decoration:none}}</style></head>
<body><h2>TraduSI - App Store screenshots</h2><p>PNG, no transparency. Upload each set to the slot with the same name in App Store Connect.</p>{''.join(html)}</body></html>""")
