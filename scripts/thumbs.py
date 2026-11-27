#!/usr/bin/env python3
"""Φτιάχνει στιγμιότυπα (gallery/<slug>/thumb.jpg) για τις κάρτες της πινακοθήκης.

Τρέχει τοπικά, όχι στο GitHub Actions. Χρειάζεται: pip install playwright pillow
και έναν Chromium/Chrome (playwright install chromium ή CHROME_PATH).

    python scripts/thumbs.py                       # όλες οι εγγραφές με index.html
    python scripts/thumbs.py nmr-spinq=../bits-to-qubits/index.html
                                                    # εγγραφή με url: τοπικό αντίγραφο ή διεύθυνση
Τα στιγμιότυπα γίνονται commit, ώστε το build να μη χρειάζεται browser.
"""
from __future__ import annotations

import asyncio
import io
import os
import sys
from pathlib import Path

from PIL import Image
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
VIEWPORT = {"width": 1280, "height": 800}
THUMB_SIZE = (640, 400)


async def shoot(page, target: str, out: Path) -> None:
    await page.goto(target, wait_until="load")
    await page.wait_for_timeout(2000)          # χρόνος για canvas και κινούμενα στοιχεία
    png = await page.screenshot(clip={"x": 0, "y": 0, **VIEWPORT})
    img = Image.open(io.BytesIO(png)).convert("RGB")
    img.thumbnail((VIEWPORT["width"], VIEWPORT["height"]))
    img = img.resize(THUMB_SIZE, Image.LANCZOS)
    img.save(out, "JPEG", quality=82, optimize=True, progressive=True)
    print(f"{out.relative_to(ROOT)}  ({out.stat().st_size // 1024} KB)")


async def main(argv: list[str]) -> int:
    explicit = dict(a.split("=", 1) for a in argv if "=" in a)
    targets: dict[str, str] = {}
    for meta in sorted((ROOT / "gallery").glob("*/meta.toml")):
        slug = meta.parent.name
        page = meta.parent / "index.html"
        if slug in explicit:
            src = explicit[slug]
            targets[slug] = src if "://" in src else Path(src).resolve().as_uri()
        elif page.exists():
            targets[slug] = page.as_uri()
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME_PATH"):
            kw["executable_path"] = os.environ["CHROME_PATH"]
        browser = await p.chromium.launch(**kw)
        page = await browser.new_page(viewport=VIEWPORT, device_scale_factor=1, reduced_motion="reduce")
        for slug, target in targets.items():
            await shoot(page, target, ROOT / "gallery" / slug / "thumb.jpg")
        await browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
