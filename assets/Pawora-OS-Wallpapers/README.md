# PaworaOS wallpapers

[← PaworaOS](../../README.md) · **English** · [Русский](README.ru.md)

| Collection | Files | Images |
| --- | --- | --- |
| [Brand](Brand/) | Five 1920 × 1080 PNGs | Orbit (default), Moonrise, Paw Trail, Fox, Lavender Waves |
| [Nature](Nature/) | Five 1920 × 1080 JPEGs | Yosemite, Grand Teton, Grand Canyon, Zion, Olympic |

The brand images were cropped and scaled from generated concept panels and adapted to the PaworaOS palette. The nature photographs are already included; building an ISO does **not** download them. See [CREDITS.txt](CREDITS.txt) for each photographer, source, license and modifications. Keep these credits when redistributing the photos.

## Restore missing photographs

From this directory, run `python download_nature.py` (Windows: `py download_nature.py`). This optional tool needs internet access and Pillow (`sudo pacman -S python python-pillow` on Arch, or `py -m pip install Pillow` on Windows). It skips existing JPEGs and writes missing ones to `Nature/`. If a download fails, the `.url` shortcuts and [source list](nature-sources.json) point to the original photographs.
