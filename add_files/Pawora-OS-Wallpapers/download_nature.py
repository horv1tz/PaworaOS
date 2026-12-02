#!/usr/bin/env python3
"""Download the five original photos and prepare 1920x1080 wallpapers."""
from pathlib import Path
from urllib.request import Request, urlopen
import io, json, sys, time
try:
    from PIL import Image, ImageOps
except ImportError:
    sys.exit("Install Pillow first: python -m pip install Pillow")
root = Path(__file__).resolve().parent
folder = root / "Nature"
folder.mkdir(exist_ok=True)
failures = []
for item in json.loads((root / "nature-sources.json").read_text(encoding="utf-8")):
    target = folder / (item["name"] + ".jpg")
    if target.exists():
        print("Already exists:", target.name)
        continue
    try:
        req = Request(item["url"], headers={"User-Agent": "PaworaWallpaperDownloader/1.0 (personal desktop wallpaper pack; Wikimedia Commons)"})
        with urlopen(req, timeout=90) as response:
            data = response.read()
        with Image.open(io.BytesIO(data)) as original:
            image = ImageOps.fit(ImageOps.exif_transpose(original).convert("RGB"), (1920, 1080), method=Image.Resampling.LANCZOS)
            image.save(target, quality=94, optimize=True, subsampling=0)
        print("Saved:", target.name)
    except Exception as exc:
        failures.append(item["name"])
        print("Could not download", item["name"], ":", exc, "\nOpen manually:", item["source"])
    time.sleep(2)
if failures:
    sys.exit("Missing: " + ", ".join(failures))
print("All five nature wallpapers are ready.")
