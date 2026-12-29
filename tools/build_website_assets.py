"""Makes the small web versions of the café pictures: website/img/

    python tools/build_website_assets.py
"""
import json
import shutil
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ASSETS, OUT = ROOT / "assets", ROOT / "website" / "img"
FILMS = {"coffee": 640, "brownie": 640, "waffle": 640, "dip": 600}   # name: size in pixels

counts = {}
for name, size in FILMS.items():
    folder = OUT / name
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    frames = sorted((ASSETS / "frames" / name).glob("*.webp"))
    picked = frames[::2]
    if name != "dip" and picked[-1] != frames[-1]:       # always end on the finished dish; dip is a loop
        picked.append(frames[-1])
    for i, path in enumerate(picked):
        Image.open(path).resize((size, size), Image.LANCZOS).save(folder / f"{i}.webp", quality=72, method=6)
    counts[name] = len(picked)

(OUT / "menu").mkdir(exist_ok=True)
for path in (ASSETS / "menu").glob("*.webp"):
    Image.open(path).resize((480, 480), Image.LANCZOS).save(OUT / "menu" / path.name, quality=82, method=6)
for kind, px in (("bean", 110), ("strawberry", 110), ("chunk", 110)):     # one sheet of 24 turning sprites
    paths = sorted((ASSETS / "sprites" / kind).glob("*.webp"))[:24]
    sheet = Image.new("RGBA", (px * len(paths), px))
    for i, path in enumerate(paths):
        sheet.paste(Image.open(path).convert("RGBA").resize((px, px), Image.LANCZOS), (i * px, 0))
    sheet.save(OUT / f"{kind}.webp", quality=85, method=6)
Image.open(ASSETS / "cafe.jpg").save(OUT / "cafe.webp", quality=80, method=6)
print(json.dumps(counts))
