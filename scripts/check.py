#!/usr/bin/env python3
"""Έλεγχοι συνέπειας. Τρέχει τοπικά και σε κάθε push/PR (GitHub Actions).

Επιστρέφει 0 αν όλα είναι εντάξει, 1 αν υπάρχει σφάλμα. Οι προειδοποιήσεις
δεν αποτυγχάνουν τον έλεγχο.

  1. Το SKILL.md ακολουθεί το πρότυπο Agent Skills (name, description).
  2. Η έκδοση είναι ίδια σε metadata.toml, SKILL.md, references και CHANGELOG.
  3. Κάθε references/... που αναφέρεται υπάρχει, και κάθε αρχείο του references/
     είναι δηλωμένο στο metadata.toml.
  4. Το περιεχόμενο του skill δεν αναφέρει συγκεκριμένη πλατφόρμα.
  5. Τα manifests της ρίζας είναι ενημερωμένα (= ό,τι παράγει το build).
  6. Τα πακέτα χωρούν στα γνωστά όρια των πλατφορμών.
  7. Οι σχετικοί σύνδεσμοι στα .md οδηγούν σε αρχεία που υπάρχουν.
  8. Κάθε κανάλι στο channels.toml έχει πακέτο και γνωστή κατάσταση.
  9. Η σελίδα: ChatGPT, Claude, Gemini στη λίστα, γνωστά πακέτα, πινακοθήκη
     μόνο με συγκατάθεση και χωρίς εξωτερικές συνδέσεις.
 10. Βιβλιοθήκη: έγκυροι κατάλογοι με μοναδικά id και πηγή, και κάθε προσομοίωση
     του σμήνους αντιστοιχεί σε εγγραφή, τηρεί τους στατικούς κανόνες του
     swarm/CONTRACT.md και, αν «εγκρίθηκε», έχει όνομα ελεγκτή.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402

ROOT = build.ROOT
errors: list[str] = []
warnings: list[str] = []

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
# Λέξεις που δεν πρέπει να εμφανίζονται στο κοινό περιεχόμενο του βοηθού.
PLATFORM_TERMS = [
    "ChatGPT", "OpenAI", "GPT-", "Claude", "Anthropic", "Gemini", "Google",
    "Copilot", "Microsoft", "Codex", "Ollama", "Upload Plugin",
]
STATUSES = {"pilot-tested", "tested", "untested"}


def err(msg: str) -> None:
    errors.append(msg)


def warn(msg: str) -> None:
    warnings.append(msg)


def check_skill(meta: dict) -> None:
    sdir = build.skill_dir(meta)
    skill_md = sdir / "SKILL.md"
    if not skill_md.exists():
        err(f"Λείπει το {skill_md.relative_to(ROOT)}")
        return
    fm, body = build.split_frontmatter(build.read_text(skill_md))
    name, desc = fm.get("name", ""), fm.get("description", "")
    if not NAME_RE.match(name) or len(name) > 64:
        err(f"SKILL.md: μη έγκυρο name '{name}' (πεζά, αριθμοί, παύλες, ≤64)")
    if name != meta["skill"]["name"] or name != sdir.name:
        err(f"SKILL.md: name '{name}' ≠ metadata '{meta['skill']['name']}' ή φάκελος '{sdir.name}'")
    if not desc:
        err("SKILL.md: κενό description")
    elif len(desc) > 1024:
        err(f"SKILL.md: description {len(desc)} χαρακτήρες (> 1024)")

    # 2. έκδοση
    v = meta["version"]
    if f"v{v}" not in body.splitlines()[0]:
        err(f"SKILL.md: ο τίτλος δεν γράφει v{v}")
    for ref in sorted((sdir / "references").glob("*.md")):
        first = build.read_text(ref).splitlines()[0]
        if re.search(r"v\d+\.\d+\.\d+", first) and f"v{v}" not in first:
            err(f"{ref.relative_to(ROOT)}: η κεφαλίδα έχει άλλη έκδοση από v{v}")
    changelog = ROOT / "CHANGELOG.md"
    if not changelog.exists() or f"## [{v}]" not in build.read_text(changelog):
        err(f"CHANGELOG.md: δεν υπάρχει ενότητα ## [{v}]")

    # 3. references
    declared = set(meta["skill"]["runtime_references"]) | set(meta["skill"]["dev_references"])
    present = {p.name for p in (sdir / "references").glob("*") if p.is_file()}
    for missing in sorted(declared - present):
        err(f"metadata.toml δηλώνει references/{missing} που δεν υπάρχει")
    for extra in sorted(present - declared):
        err(f"references/{extra} δεν είναι δηλωμένο στο metadata.toml (runtime ή dev)")
    for ref in re.findall(r"references/([\w.\-]+\.md)", body):
        if ref not in present:
            err(f"SKILL.md αναφέρει references/{ref} που δεν υπάρχει")
        elif ref not in meta["skill"]["runtime_references"]:
            err(f"SKILL.md διαβάζει references/{ref}: πρέπει να είναι στα runtime_references")

    # 4. ουδετερότητα πλατφόρμας
    for f in build.skill_files(meta):
        text = build.read_text(f)
        for term in PLATFORM_TERMS:
            if term.lower() in text.lower():
                err(f"{f.relative_to(ROOT)}: αναφέρει πλατφόρμα «{term}». "
                    "Τα ειδικά για πλατφόρμα μπαίνουν στο platforms/")


def check_manifests(meta: dict) -> None:
    for rel, expected in build.manifests(meta).items():
        path = ROOT / rel
        if not path.exists():
            err(f"Λείπει το {rel}. Τρέξτε: python scripts/build.py --no-dist")
        elif build.read_text(path) != expected:
            err(f"{rel} δεν συμφωνεί με το metadata.toml. Τρέξτε: python scripts/build.py --no-dist")


def check_channels(meta: dict) -> None:
    channels = build.load_channels()
    for key, ch in channels.items():
        if ch.get("package") not in build.PACKAGES:
            err(f"channels.toml [{key}]: άγνωστο package '{ch.get('package')}'")
        if ch.get("status") not in STATUSES:
            err(f"channels.toml [{key}]: status πρέπει να είναι ένα από {sorted(STATUSES)}")
        if ch.get("status") in {"tested", "pilot-tested"} and not ch.get("evidence"):
            err(f"channels.toml [{key}]: status {ch['status']} χωρίς evidence")
    for pkg in build.PACKAGES:
        if not any(ch.get("package") == pkg for ch in channels.values()):
            warn(f"Το πακέτο {pkg} δεν αντιστοιχεί σε κανάλι του channels.toml")

    # 6. όρια
    gpt = channels.get("custom-gpt", {})
    limit = gpt.get("limit_chars")
    if limit:
        n = len(build.instructions_with_knowledge(meta))
        if n > limit:
            err(f"custom-gpt instructions.txt: {n} χαρακτήρες > όριο {limit}")
        elif n > 0.97 * limit:
            warn(f"custom-gpt instructions.txt: {n}/{limit} χαρακτήρες, λιγότερο από 3% περιθώριο")
        else:
            print(f"  όριο custom-gpt: {n}/{limit} χαρακτήρες")


LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def check_links() -> None:
    for md in ROOT.rglob("*.md"):
        if any(part in {".git", "dist", "_site", "node_modules"} for part in md.parts):
            continue
        for target in LINK_RE.findall(build.read_text(md)):
            if re.match(r"^[a-z]+:", target) or target.startswith("#"):
                continue
            path = (md.parent / target.split("#", 1)[0]).resolve()
            if not path.exists():
                err(f"{md.relative_to(ROOT)}: σπασμένος σύνδεσμος → {target}")


MAIN_LLMS = {"ChatGPT", "Claude", "Gemini"}
GALLERY_FIELDS = ["title", "topic", "level", "llm", "author", "consent", "consent_date", "license"]
# Φόρτωση πόρων από αλλού: src=, <link href=>, @import, url(). Οι απλοί σύνδεσμοι <a href> επιτρέπονται.
EXTERNAL_LOAD_RE = re.compile(
    r"""(?:\bsrc\s*=\s*["']?|<link\b[^>]*\bhref\s*=\s*["']?|@import\s+(?:url\()?["']?|url\(\s*["']?)(?:https?:)?//(?P<host>[^/"'\s)>]+)""",
    re.IGNORECASE,
)
DATA_SEND_RE = re.compile(r"\bfetch\s*\(|XMLHttpRequest|sendBeacon|new\s+WebSocket", re.IGNORECASE)


def check_site(meta: dict) -> None:
    """Η λίστα LLM της σελίδας, η πινακοθήκη και τα στοιχεία επικοινωνίας."""
    for key in ["site_url", "contact_name", "contact_email", "repository"]:
        if not meta["project"].get(key):
            err(f"metadata.toml [project]: λείπει το {key}")
    llms = build.load_llms()
    names = {l["name"] for l in llms if l.get("main")}
    for missing in sorted(MAIN_LLMS - names):
        err(f"platforms/llms.toml: λείπει το κύριο LLM «{missing}» (main = true)")
    for l in llms:
        if not l.get("option"):
            err(f"platforms/llms.toml: το «{l['name']}» δεν έχει καμία [[llm.option]]")
        for o in l.get("option", []):
            if o.get("package") not in build.PACKAGES:
                err(f"platforms/llms.toml «{l['name']}/{o.get('label')}»: άγνωστο package '{o.get('package')}'")
            if not 1 <= len(o.get("steps", [])) <= 4:
                err(f"platforms/llms.toml «{l['name']}/{o.get('label')}»: 1–4 βήματα, όχι {len(o.get('steps', []))}")
    for item in build.load_gallery(include_hidden=True):
        where = f"gallery/{item['slug']}"
        for f in GALLERY_FIELDS:
            if not str(item.get(f, "")).strip():
                err(f"{where}/meta.toml: λείπει το {f}")
        if not str(item.get("consent", "")).lower().startswith("ναι"):
            err(f"{where}: δεν υπάρχει συγκατάθεση «ναι»· δεν δημοσιεύεται")
        if item.get("license") != "CC-BY-4.0":
            err(f"{where}: η άδεια πρέπει να είναι CC-BY-4.0")
        if item.get("group", "teachers") not in {"creators", "teachers"}:
            err(f"{where}: group πρέπει να είναι creators ή teachers")
        page = ROOT / "gallery" / item["slug"] / "index.html"
        if item.get("url"):
            if not str(item["url"]).startswith("https://"):
                err(f"{where}: το url πρέπει να ξεκινά με https://")
            if page.exists():
                warn(f"{where}: έχει και url και index.html· η σελίδα χρησιμοποιεί το url")
            continue
        if not page.exists():
            err(f"{where}: λείπει index.html ή url")
            continue
        allowed = set(item.get("allow_external", []))
        text = build.read_text(page)
        for m in EXTERNAL_LOAD_RE.finditer(text):
            host = m.group("host")
            if host not in allowed:
                err(f"{where}/index.html: φορτώνει από {host}. Αν είναι αποδεκτό, προσθέστε το στο allow_external")
        for m in DATA_SEND_RE.finditer(text):
            err(f"{where}/index.html: πιθανή αποστολή δεδομένων («{m.group(0)}»)· ελέγξτε το πριν δημοσιευτεί")
    page = build.render_site(meta)
    for leftover in re.findall(r"@@[A-Z_]+@@|<!--@[A-Z_]+-->", page):
        err(f"site/index.html: έμεινε placeholder {leftover}")


CATALOG_FIELDS = ["id", "subject", "level", "grade", "unit", "title", "phenomenon", "kind", "source"]
ID_RE = re.compile(r"^[a-z]{3}(-[a-z0-9]+)+$")
SIM_STATUS = {"υπό έλεγχο", "εγκρίθηκε"}


def check_library() -> None:
    import tomllib
    import check_sim
    ids: dict[str, str] = {}
    for f in sorted((ROOT / "library" / "catalog").glob("*.toml")):
        try:
            entries = tomllib.loads(f.read_text(encoding="utf-8")).get("experiment", [])
        except tomllib.TOMLDecodeError as exc:
            err(f"{f.name}: μη έγκυρο TOML ({exc})")
            continue
        for e in entries:
            eid = e.get("id", "?")
            for k in CATALOG_FIELDS:
                if not str(e.get(k, "")).strip():
                    err(f"{f.name}/{eid}: λείπει το πεδίο {k}")
            if not ID_RE.match(eid):
                err(f"{f.name}/{eid}: μη έγκυρο id")
            if e.get("level") not in ("Γυμνάσιο", "Λύκειο"):
                err(f"{f.name}/{eid}: level πρέπει να είναι Γυμνάσιο ή Λύκειο")
            if eid in ids:
                err(f"διπλό id {eid} σε {ids[eid]} και {f.name}")
            ids[eid] = f.name
    for d in sorted((ROOT / "library" / "sims").glob("*/")):
        sid = d.name
        if not (d / "meta.toml").exists() or not (d / "index.html").exists():
            err(f"library/sims/{sid}: χρειάζονται index.html και meta.toml")
            continue
        m = tomllib.loads((d / "meta.toml").read_text(encoding="utf-8"))
        if m.get("id") != sid:
            err(f"library/sims/{sid}: το id στο meta.toml διαφέρει από τον φάκελο")
        if sid not in ids:
            err(f"library/sims/{sid}: δεν υπάρχει στον κατάλογο")
        if m.get("status") not in SIM_STATUS:
            err(f"library/sims/{sid}: status πρέπει να είναι {' ή '.join(sorted(SIM_STATUS))}")
        if m.get("license") != "CC-BY-4.0":
            err(f"library/sims/{sid}: license πρέπει να είναι CC-BY-4.0")
        if m.get("status") == "εγκρίθηκε" and not m.get("reviewed_by"):
            err(f"library/sims/{sid}: εγκρίθηκε χωρίς reviewed_by")
        for e in check_sim.static_checks((d / "index.html").read_text(encoding="utf-8")):
            err(f"library/sims/{sid}: {e}")


def main() -> int:
    meta = build.load_metadata()
    check_skill(meta)
    check_manifests(meta)
    check_channels(meta)
    check_site(meta)
    check_links()
    check_library()
    for w in warnings:
        print(f"ΠΡΟΕΙΔΟΠΟΙΗΣΗ: {w}")
    for e in errors:
        print(f"ΣΦΑΛΜΑ: {e}")
    if errors:
        print(f"\n{len(errors)} σφάλματα.")
        return 1
    print("Όλοι οι έλεγχοι πέρασαν.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
