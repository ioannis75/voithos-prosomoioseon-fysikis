#!/usr/bin/env python3
"""Αυτόματος έλεγχος μιας προσομοίωσης της Βιβλιοθήκης (swarm/CONTRACT.md).

    python scripts/check_sim.py fys-lyk-a-004            # library/sims/<id>/index.html
    python scripts/check_sim.py --all                    # όλες οι προσομοιώσεις
    python scripts/check_sim.py path/to/file.html --id fys-lyk-a-004 --json

Στατικοί έλεγχοι (χωρίς browser) και έλεγχοι σε headless Chromium (Playwright):
σφάλματα JavaScript, SIM_TESTS, κενή οθόνη, ετικέτες χειριστηρίων, πλάτος 390 px.
Αν όλα περάσουν, γράφει το thumb.jpg δίπλα στο index.html.
Χρειάζεται: pip install playwright pillow και Chromium (playwright install chromium ή CHROME_PATH).
Έξοδος 0 αν περάσουν όλες, 1 αλλιώς.
"""
from __future__ import annotations

import argparse
import asyncio
import functools
import http.server
import io
import json
import os
import re
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SIMS = ROOT / "library" / "sims"
MAX_BYTES = 300 * 1024
MIN_TESTS = 4
AI_NOTE_START = "Παράχθηκε από σμήνος πρακτόρων AI"

EXTERNAL_LOAD_RE = re.compile(
    r"""(?:\bsrc\s*=\s*["']?|<link\b[^>]*\bhref\s*=\s*["']?|@import\s+(?:url\()?["']?|url\(\s*["']?)(?:https?:)?//(?P<host>[^/"'\s)>]+)""",
    re.IGNORECASE,
)
DATA_SEND_RE = re.compile(
    r"\bfetch\s*\(|XMLHttpRequest|sendBeacon|new\s+WebSocket|new\s+EventSource|localStorage|sessionStorage|document\.cookie|<form\b[^>]*\baction\s*=",
    re.IGNORECASE,
)


def static_checks(html: str) -> list[str]:
    errors = []
    size = len(html.encode("utf-8"))
    if size > MAX_BYTES:
        errors.append(f"μέγεθος {size // 1024} KB > {MAX_BYTES // 1024} KB")
    for m in EXTERNAL_LOAD_RE.finditer(html):
        errors.append(f"εξωτερικό φόρτωμα από {m.group('host')}")
    for m in DATA_SEND_RE.finditer(html):
        errors.append(f"απαγορευμένο API: {m.group(0)}")
    if not re.search(r"<html\b[^>]*\blang\s*=\s*[\"']el[\"']", html, re.I):
        errors.append('λείπει <html lang="el">')
    if not re.search(r"<title>\s*\S", html, re.I):
        errors.append("λείπει <title>")
    for needle, label in [
        ('id="ai-simeiosi"', "σημείωση προέλευσης (id=ai-simeiosi)"),
        ('id="fyllo-ergasias"', "φύλλο εργασίας (id=fyllo-ergasias)"),
        ('id="gia-ton-ekpaideutiko"', "σημειώσεις εκπαιδευτικού (id=gia-ton-ekpaideutiko)"),
        ("SIM_MODEL", "window.SIM_MODEL"),
        ("SIM_TESTS", "window.SIM_TESTS"),
        ("prefers-reduced-motion", "prefers-reduced-motion"),
    ]:
        if needle not in html.replace("'", '"'):
            errors.append(f"λείπει {label}")
    if not re.search(r"<(canvas|svg)\b", html, re.I):
        errors.append("λείπει <canvas> ή <svg>")
    return errors


BROWSER_PROBE = r"""
() => {
  const out = {tests: [], labels: [], aiNote: null, overflow: 0, hasModel: false};
  out.hasModel = typeof window.SIM_MODEL === 'object' && window.SIM_MODEL !== null;
  const tests = Array.isArray(window.SIM_TESTS) ? window.SIM_TESTS : null;
  out.testCount = tests ? tests.length : -1;
  (tests || []).forEach((t, i) => {
    let ok = false, err = null;
    try { ok = t.run() === true; } catch (e) { err = String(e); }
    out.tests.push({name: t.name || ('#' + i), ok, err});
  });
  document.querySelectorAll('input, select, textarea, button').forEach(el => {
    if (el.type === 'hidden') return;
    const id = el.id;
    const labelled = (id && document.querySelector('label[for="' + CSS.escape(id) + '"]')) ||
      el.closest('label') || el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') ||
      el.getAttribute('title') || (el.tagName === 'BUTTON' && el.textContent.trim());
    if (!labelled) out.labels.push(el.outerHTML.slice(0, 80));
  });
  const note = document.getElementById('ai-simeiosi');
  out.aiNote = note ? note.textContent.trim() : null;
  out.overflow = document.documentElement.scrollWidth - window.innerWidth;
  return out;
}
"""


def serve(directory: Path) -> tuple[http.server.ThreadingHTTPServer, int]:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):  # σιωπηλός διακομιστής
            pass

    handler = functools.partial(Quiet, directory=str(directory))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def blank(png: bytes) -> bool:
    from PIL import Image, ImageStat
    img = Image.open(io.BytesIO(png)).convert("L")
    return max(ImageStat.Stat(img).stddev) < 4.0


async def browser_checks(html_path: Path, thumb: Path | None) -> list[str]:
    from playwright.async_api import async_playwright
    from PIL import Image

    errors: list[str] = []
    httpd, port = serve(html_path.parent)
    url = f"http://127.0.0.1:{port}/{html_path.name}"
    try:
        async with async_playwright() as p:
            kw = {"args": ["--no-sandbox"]}
            if os.environ.get("CHROME_PATH"):
                kw["executable_path"] = os.environ["CHROME_PATH"]
            browser = await p.chromium.launch(**kw)
            ctx = await browser.new_context(viewport={"width": 1280, "height": 800}, reduced_motion="no-preference")
            page = await ctx.new_page()
            js_errors: list[str] = []
            requests: list[str] = []
            page.on("pageerror", lambda e: js_errors.append(str(e)))
            page.on("console", lambda m: js_errors.append(m.text)
                    if m.type == "error" and "favicon" not in (m.location or {}).get("url", "") else None)
            page.on("request", lambda r: requests.append(r.url) if not r.url.startswith(f"http://127.0.0.1:{port}") and not r.url.startswith("data:") else None)
            await page.goto(url, wait_until="load")
            await page.wait_for_timeout(3000)
            probe = await page.evaluate(BROWSER_PROBE)
            png = await page.screenshot(clip={"x": 0, "y": 0, "width": 1280, "height": 800})
            for e in js_errors:
                errors.append(f"σφάλμα JavaScript: {e[:160]}")
            for r in requests:
                errors.append(f"αίτημα δικτύου προς {r[:100]}")
            if not probe["hasModel"]:
                errors.append("το window.SIM_MODEL δεν είναι αντικείμενο")
            if probe["testCount"] < MIN_TESTS:
                errors.append(f"SIM_TESTS: {max(probe['testCount'], 0)} τεστ, χρειάζονται ≥ {MIN_TESTS}")
            for t in probe["tests"]:
                if not t["ok"]:
                    errors.append(f"αποτυχία τεστ «{t['name']}»" + (f": {t['err'][:120]}" if t["err"] else ""))
            for el in probe["labels"]:
                errors.append(f"χειριστήριο χωρίς ετικέτα: {el}")
            if not probe["aiNote"] or not (probe["aiNote"].startswith(AI_NOTE_START) or probe["aiNote"].startswith("Ελέγχθηκε από")):
                errors.append("η σημείωση ai-simeiosi λείπει ή έχει άλλο κείμενο")
            if blank(png):
                errors.append("κενή οθόνη μετά από 3 s")
            # κινητό
            mobile = await browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
            mpage = await mobile.new_page()
            await mpage.goto(url, wait_until="load")
            await mpage.wait_for_timeout(800)
            over = await mpage.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            if over > 2:
                errors.append(f"οριζόντια κύλιση {over}px σε πλάτος 390")
            await browser.close()
        if not errors and thumb is not None:
            img = Image.open(io.BytesIO(png)).convert("RGB").resize((640, 400), Image.LANCZOS)
            img.save(thumb, "JPEG", quality=82, optimize=True, progressive=True)
    finally:
        httpd.shutdown()
    return errors


def check(path: Path, write_thumb: bool = True) -> list[str]:
    if not path.exists():
        return [f"δεν υπάρχει {path}"]
    html = path.read_text(encoding="utf-8")
    errors = static_checks(html)
    thumb = path.parent / "thumb.jpg" if write_thumb else None
    errors += asyncio.run(browser_checks(path, thumb))
    return errors


def resolve(target: str) -> Path:
    p = Path(target)
    if p.suffix == ".html":
        return p.resolve()
    return SIMS / target / "index.html"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("targets", nargs="*", help="id ή διαδρομή .html")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--json", action="store_true", help="αναφορά σε JSON")
    ap.add_argument("--no-thumb", action="store_true")
    args = ap.parse_args(argv)
    targets = [str(p.parent.name) for p in sorted(SIMS.glob("*/index.html"))] if args.all else args.targets
    report = {}
    for t in targets:
        report[t] = check(resolve(t), write_thumb=not args.no_thumb)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for t, errs in report.items():
            print(f"{'✓' if not errs else '✗'} {t}")
            for e in errs:
                print(f"    {e}")
    return 0 if all(not e for e in report.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
