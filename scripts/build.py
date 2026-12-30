#!/usr/bin/env python3
"""Παράγει όλα τα manifests και τα πακέτα διανομής από μία πηγή.

Πηγές (τα μόνα αρχεία που επεξεργάζεστε με το χέρι):
  metadata.toml                     όνομα, έκδοση, περιγραφές, προτάσεις έναρξης
  skills/<name>/                    το περιεχόμενο του βοηθού (SKILL.md + references/)
  platforms/<channel>/              λεπτά «περιτυλίγματα» ανά πλατφόρμα

Παράγει:
  plugin.json, .codex-plugin/plugin.json,
  .claude-plugin/plugin.json, .claude-plugin/marketplace.json   (στη ρίζα, commit)
  dist/*.zip, dist/*.md, dist/SHA256SUMS.txt                     (δεν γίνονται commit)
  _site/  αρχική σελίδα για GitHub Pages, από site/ + platforms/llms.toml + gallery/

Χρήση:
  python scripts/build.py            # γράφει manifests και dist/
  python scripts/build.py --no-dist  # μόνο manifests
Μόνο βιβλιοθήκες της Python (3.11+), χωρίς εξαρτήσεις.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import io
import json
import math
import re
import shutil
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ZIP_DATE = (1980, 1, 1, 0, 0, 0)  # σταθερή ημερομηνία: ίδια είσοδος → ίδιο ZIP

KNOWLEDGE_PREFIX = (
    "Στη Γνώση (Knowledge): quality-checklist.md, eidi-xrisis.md και yli.md, "
    "που περιέχει όλα τα references/yli-….md.\n\n"
)
CUSTOM_GPT_PREFIX = (
    "Στη Γνώση (Knowledge): quality-checklist.md, eidi-xrisis.md, yli.md (όλα τα references/yli-….md) "
    "και grafimata-elegxos.md. Πριν γράψεις κώδικα διάβασε το grafimata-elegxos.md· ισχύει όπως οι οδηγίες.\n\n"
)


# ---------------------------------------------------------------- φόρτωση
def load_metadata() -> dict:
    return tomllib.loads((ROOT / "metadata.toml").read_text(encoding="utf-8"))


def load_channels() -> dict:
    return tomllib.loads((ROOT / "platforms" / "channels.toml").read_text(encoding="utf-8"))["channels"]


def skill_dir(meta: dict) -> Path:
    return ROOT / "skills" / meta["skill"]["name"]


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def split_frontmatter(text: str) -> tuple[dict, str]:
    """Επιστρέφει (frontmatter, σώμα) ενός SKILL.md."""
    if not text.startswith("---\n"):
        raise ValueError("Το SKILL.md πρέπει να ξεκινά με frontmatter '---'")
    end = text.index("\n---\n", 4)
    fm: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if line.strip():
            key, _, value = line.partition(":")
            fm[key.strip()] = value.strip()
    body = text[end + len("\n---\n"):].lstrip("\n")
    return fm, body


def skill_files(meta: dict) -> list[Path]:
    return sorted(p for p in skill_dir(meta).rglob("*") if p.is_file())


def skill_body(meta: dict) -> str:
    return split_frontmatter(read_text(skill_dir(meta) / "SKILL.md"))[1]


def yli_names(meta: dict) -> list[str]:
    return [n for n in meta["skill"]["runtime_references"] if n.startswith("yli-")]


def reference(meta: dict, name: str) -> str:
    return read_text(skill_dir(meta) / "references" / name)


def runtime_reference_appendix(meta: dict, with_yli: bool = True) -> str:
    parts = []
    for name in meta["skill"]["runtime_references"]:
        if name.startswith("yli-") and not with_yli:
            continue
        parts.append(f"\n\n---\n\n# Παράρτημα: references/{name}\n\n{reference(meta, name).rstrip()}\n")
    return "".join(parts)


# ---------------------------------------------------------------- σχολική ύλη
def yli_files() -> dict[str, str]:
    """Τα references/yli-*.md από το yli_data.py. Κάθε αριθμός ελέγχου επαληθεύεται."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import yli_data

    out = {}
    for t in yli_data.TAXEIS:
        rows = []
        for u in t["units"]:
            value = eval(u["expr"], {"__builtins__": {}, "abs": abs, "math": math})
            if not math.isclose(value, u["val"], rel_tol=0.01, abs_tol=1e-9 if u["val"] == 0 else 0):
                raise ValueError(f'{t["name"]} {u["code"]}: {value} ≠ {u["val"]}')
            rows.append(
                f'**{u["code"]} {u["title"]}** ({u["method"]})\n'
                f'Όρια: {u["limits"]} Αφόρμηση: {u["present"]} Παρανόηση: {u["misc"]} '
                f'Προσομοίωση: {u["sim"]} Έλεγχος: {u["check"]}\n'
            )
        out[f'yli-{t["id"]}.md'] = (
            f'# Ύλη 2026-27: {t["name"]}\nΒιβλίο: {t["book"]}. Ώρες: {t["hours"]}. Μαθηματικά: {t["profile"]}\n'
            f'{t["out"]}\nΠηγή ορίων: {t["src"]}\n\n' + "\n".join(rows)
        )
    return out


def write_yli(meta: dict) -> list[str]:
    changed = []
    for name, text in yli_files().items():
        path = skill_dir(meta) / "references" / name
        if not path.exists() or read_text(path) != text:
            path.write_text(text, encoding="utf-8", newline="\n")
            changed.append(str(path.relative_to(ROOT)))
    return changed


# ---------------------------------------------------------------- manifests
def dump_json(obj: dict) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def manifests(meta: dict) -> dict[str, str]:
    p, v = meta["plugin"], meta["version"]
    interface = {
        "displayName": p["display_name"],
        "shortDescription": p["short_description"],
        "longDescription": p["long_description"],
        "category": p["category"],
        "defaultPrompt": p["default_prompts"],
    }
    root_plugin = {
        "$schema": p["schema"],
        "name": p["name"],
        "version": v,
        "description": p["description"],
        "keywords": p["keywords"],
        "extensions": {"com.openai": {"interface": interface}},
    }
    codex_plugin = {
        "interface": {**interface, "developerName": p["developer_name"], "capabilities": []},
        "name": p["name"],
        "version": v,
        "description": p["description"],
        "author": {"name": p["author_name"]},
        "keywords": p["keywords"],
        "skills": "./skills",
    }
    authors = ", ".join(meta["project"]["authors"])
    claude_plugin = {
        "name": p["name"],
        "version": v,
        "description": p["description"],
        "author": {"name": authors},
        "license": f'{meta["project"]["license_content"]} AND {meta["project"]["license_code"]}',
        "keywords": p["keywords"],
    }
    if meta["project"]["repository"]:
        claude_plugin["repository"] = meta["project"]["repository"]
        claude_plugin["homepage"] = meta["project"]["repository"]
    marketplace = {
        "name": p["name"],
        "owner": {"name": authors},
        "plugins": [
            {"name": p["name"], "source": "./", "description": p["description"], "version": v}
        ],
    }
    return {
        "plugin.json": dump_json(root_plugin),
        ".codex-plugin/plugin.json": dump_json(codex_plugin),
        ".claude-plugin/plugin.json": dump_json(claude_plugin),
        ".claude-plugin/marketplace.json": dump_json(marketplace),
    }


# ---------------------------------------------------------------- πακέτα
Files = dict[str, bytes]


def pkg_chatgpt_plugin(meta: dict) -> Files:
    """Ίδια διάταξη με το ZIP της πιλοτικής."""
    m = manifests(meta)
    files: Files = {
        "plugin.json": m["plugin.json"].encode(),
        ".codex-plugin/plugin.json": m[".codex-plugin/plugin.json"].encode(),
        "README_EL.md": guide("chatgpt-plugin"),
    }
    for f in skill_files(meta):
        files[f"skills/{f.relative_to(ROOT / 'skills').as_posix()}"] = f.read_bytes()
    return files


def pkg_agent_skill(meta: dict) -> Files:
    """Μόνο ο φάκελος του skill στη ρίζα του ZIP (απαίτηση του ανεβάσματος skill)."""
    return {f.relative_to(ROOT / "skills").as_posix(): f.read_bytes() for f in skill_files(meta)}


def instructions_with_knowledge(meta: dict) -> str:
    return KNOWLEDGE_PREFIX + skill_body(meta)


def guide(channel: str) -> bytes:
    """Οδηγίες του καναλιού μαζί με τις κοινές συμβουλές χρήσης."""
    name = "README_EL.md" if channel == "chatgpt-plugin" else "ODIGIES_EL.md"
    own = read_text(ROOT / "platforms" / channel / name).rstrip()
    return (own + "\n\n" + read_text(ROOT / "platforms/KALYTERO.md")
            + "\n" + read_text(ROOT / "platforms/FOTOGRAFIA.md")).encode()


def knowledge_files(meta: dict) -> Files:
    """Τρία αρχεία: έλεγχος, είδη χρήσης, και όλη η ύλη μαζί."""
    files = {
        f"knowledge/{n}": reference(meta, n).encode()
        for n in meta["skill"]["runtime_references"] if not n.startswith("yli-")
    }
    files["knowledge/yli.md"] = "\n".join(reference(meta, n) for n in yli_names(meta)).encode()
    return files


def split_for_custom_gpt(meta: dict) -> tuple[str, str]:
    """(οδηγίες, ενότητες για τη Γνώση). Μαζί δίνουν όλο το πρωτόκολλο."""
    chunks = re.split(r"(?m)^(?=## )", skill_body(meta))
    moved = meta["skill"]["custom_gpt_moved_sections"]
    is_moved = lambda c: c.split("\n", 1)[0].removeprefix("## ").strip() in moved
    return "".join(c for c in chunks if not is_moved(c)), "".join(c for c in chunks if is_moved(c))


def custom_gpt_instructions(meta: dict) -> str:
    return CUSTOM_GPT_PREFIX + split_for_custom_gpt(meta)[0]


def pkg_custom_gpt(meta: dict) -> Files:
    return {
        "instructions.txt": custom_gpt_instructions(meta).encode(),
        "conversation-starters.txt": ("\n".join(meta["plugin"]["default_prompts"]) + "\n").encode(),
        "ODIGIES_EL.md": guide("custom-gpt"),
        **knowledge_files(meta),
        "knowledge/grafimata-elegxos.md": split_for_custom_gpt(meta)[1].encode(),
    }


def pkg_gemini_gem(meta: dict) -> Files:
    return {
        "instructions.txt": instructions_with_knowledge(meta).encode(),
        "ODIGIES_EL.md": guide("gemini-gem"),
        **knowledge_files(meta),
    }


def full_system_prompt(meta: dict, with_yli: bool = True) -> str:
    """Σώμα του SKILL.md με τα runtime references ως παραρτήματα."""
    return skill_body(meta).rstrip("\n") + runtime_reference_appendix(meta, with_yli)


def universal_prompt(meta: dict) -> str:
    header = read_text(ROOT / "platforms/universal-prompt/header.md").format(version=meta["version"])
    return header + full_system_prompt(meta)


def pkg_universal_prompt(meta: dict) -> Files:
    return {
        prompt_file_name(meta): universal_prompt(meta).encode(),
        "ODIGIES_EL.md": guide("universal-prompt"),
    }


def pkg_ollama(meta: dict) -> Files:
    # Χωρίς τον χάρτη της ύλης: δεν χωράει στο παράθυρο των μικρών μοντέλων.
    system = full_system_prompt(meta, with_yli=False) + (
        "\n\nΣε αυτή τη μορφή δεν υπάρχουν τα references/yli-….md. "
        "Για σχολική τάξη ζήτησε να σου δώσουν το αρχείο της τάξης ή τα όρια της ενότητας.\n"
    )
    if '"""' in system:
        raise ValueError('Το κείμενο περιέχει """ και δεν χωράει σε Modelfile SYSTEM')
    template = read_text(ROOT / "platforms/ollama/Modelfile.template")
    modelfile = template.replace("{version}", meta["version"]).replace("{system}", system.rstrip("\n"))
    return {
        "Modelfile": modelfile.encode(),
        "system-prompt.md": system.encode(),
        **{f"yli/{n}": reference(meta, n).encode() for n in yli_names(meta)},
        "ODIGIES_EL.md": guide("ollama"),
    }


PACKAGES = {
    "chatgpt-plugin": pkg_chatgpt_plugin,
    "agent-skill": pkg_agent_skill,
    "custom-gpt": pkg_custom_gpt,
    "gemini-gem": pkg_gemini_gem,
    "universal-prompt": pkg_universal_prompt,
    "ollama": pkg_ollama,
}


def zip_bytes(files: Files) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, date_time=ZIP_DATE)
            info.external_attr = 0o644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, files[name])
    return buf.getvalue()


def package_name(meta: dict, channel: str) -> str:
    return f'{meta["plugin"]["name"]}-{meta["version"]}-{channel}.zip'


# ---------------------------------------------------------------- εγγραφή
def write_manifests(meta: dict) -> list[str]:
    changed = []
    for rel, text in manifests(meta).items():
        path = ROOT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8", newline="\n")
            changed.append(rel)
    return changed


def write_dist(meta: dict) -> list[Path]:
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    for old in dist.iterdir():
        if old.is_file():
            old.unlink()
    written = []
    for channel, builder in PACKAGES.items():
        out = dist / package_name(meta, channel)
        out.write_bytes(zip_bytes(builder(meta)))
        written.append(out)
    # Το γενικό prompt και σκέτο, για άμεση λήψη και επικόλληση.
    flat = dist / prompt_file_name(meta)
    flat.write_text(universal_prompt(meta), encoding="utf-8", newline="\n")
    written.append(flat)
    sums = "".join(
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in sorted(written)
    )
    (dist / "SHA256SUMS.txt").write_text(sums, encoding="utf-8", newline="\n")
    return written


# ---------------------------------------------------------------- αρχική σελίδα
def load_llms() -> list[dict]:
    return tomllib.loads(read_text(ROOT / "platforms" / "llms.toml"))["llm"]


def load_gallery(include_hidden: bool = False) -> list[dict]:
    """Οι προσομοιώσεις της σελίδας. Όσες έχουν public = false δεν εμφανίζονται."""
    items = []
    for meta_file in sorted((ROOT / "gallery").glob("*/meta.toml")):
        item = tomllib.loads(read_text(meta_file))
        item["slug"] = meta_file.parent.name
        if include_hidden or item.get("public", True):
            items.append(item)
    return sorted(items, key=lambda i: (i.get("order", 999), i.get("consent_date", "")))


def inline_md(text: str) -> str:
    """Ασφαλές HTML από κείμενο με `κώδικα`."""
    parts = html.escape(text).split("`")
    return "".join(f"<code>{p}</code>" if i % 2 else p for i, p in enumerate(parts))


def render_llm_list(meta: dict) -> str:
    """Ένα <details> ανά LLM: ο ένας τρόπος που προτείνουμε για μόνιμη εγκατάσταση."""
    out = []
    for llm in load_llms():
        body = []
        for opt in llm["option"]:
            steps = "".join(f"<li>{inline_md(s)}</li>" for s in opt["steps"])
            note = f'<p class="muted">{inline_md(opt["note"])}</p>' if opt.get("note") else ""
            body.append(
                f'<h3>{html.escape(opt["label"])}</h3>'
                f'<p><a href="downloads/{package_name(meta, opt["package"])}" download>Λήψη αρχείου (ZIP)</a></p>'
                f"<ol>{steps}</ol>{note}"
            )
        out.append(f'<details><summary>{html.escape(llm["name"])}</summary>{"".join(body)}</details>')
    return "\n".join(out)


def one_click_text(meta: dict, header_file: str = "header.md") -> str:
    """Το κείμενο που αντιγράφουν τα κουμπιά της σελίδας. Χωρίς ύλη: τη βρίσκει το LLM."""
    header = read_text(ROOT / "platforms/one-click" / header_file).format(version=meta["version"])
    text = full_system_prompt(meta, with_yli=False)
    # Οι ενότητες του sections.md αντικαθιστούν όσες έχουν τον ίδιο τίτλο.
    for new in re.split(r"(?m)^(?=## )", read_text(ROOT / "platforms/one-click/sections.md")):
        if not new.strip():
            continue
        title = re.escape(new.split("\n", 1)[0])
        text, n = re.subn(rf"(?ms)^{title}\n.*?(?=^## |\Z)", lambda _: new.rstrip() + "\n\n", text)
        if n != 1:
            raise ValueError(f"one-click/sections.md: «{new.splitlines()[0]}» βρέθηκε {n} φορές")
    # Αφορά μόνο τον έτοιμο χάρτη, που δεν υπάρχει σε αυτή τη μορφή.
    text = re.sub(r"(?ms)^## Πώς διαβάζεται ο χάρτης της ύλης\n.*?(?=^## |\Z)", "", text)
    return header + text.rstrip() + "\n"


def render_tips(name: str) -> str:
    """Οι ίδιες συμβουλές που μπαίνουν και μέσα στα πακέτα."""
    text = read_text(ROOT / "platforms" / name)
    items = re.findall(r"(?m)^\d+\. (.+)$", text)
    bold = lambda s: re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(s))
    return "<ol>" + "".join(f"<li>{bold(i)}</li>" for i in items) + "</ol>"


def render_contacts(meta: dict) -> str:
    return ", ".join(
        f'<a href="mailto:{c["email"]}">{html.escape(c["name"])}</a>' for c in meta["project"]["contacts"]
    )


def gallery_href(item: dict) -> str:
    return item["url"] if item.get("url") else f'gallery/{item["slug"]}/index.html'


USES = ("mathima", "ergastirio", "ennoia", "arthro")


def render_examples(use: str) -> str:
    """Τα παραδείγματα μιας περίπτωσης χρήσης (πεδίο `use` στο meta.toml)."""
    return render_cards([i for i in load_gallery() if i.get("listed", True) and i.get("use") == use])


def render_cards(items: list[dict]) -> str:
    cards = []
    for i in items:
        href = html.escape(gallery_href(i), quote=True)
        ws = (f' · <a href="gallery/{i["slug"]}/{html.escape(i["worksheet"], quote=True)}">Φύλλο εργασίας</a>'
              if i.get("worksheet") else "")
        cards.append(
            f'<li><a href="{href}"><img src="gallery/{i["slug"]}/thumb.jpg" alt="" width="640" height="400" loading="lazy">'
            f'{html.escape(i.get("short", i["title"]))}</a>'
            f'<span class="muted">{html.escape(i["level"])}{ws}</span></li>'
        )
    return '<ul class="gal">' + "\n".join(cards) + "</ul>"


def render_examples_en() -> str:
    """Όσες φαίνονται στην ελληνική σελίδα και έχουν short_en, με αγγλική λεζάντα."""
    cards = [
        f'<li><a href="../{gallery_href(i)}" hreflang="el"><img src="../gallery/{i["slug"]}/thumb.jpg" alt="" width="640" height="400" loading="lazy">'
        f'{html.escape(i["short_en"])}</a><span class="muted">{html.escape(i["level_en"])}</span></li>'
        for i in listed_examples() if i.get("short_en")
    ]
    return '<ul class="gal">' + "\n".join(cards) + "</ul>"


# ---------------------------------------------------------------- εύρεση από μηχανές αναζήτησης
SITE_NAME = {"el": "Βοηθός Προσομοιώσεων Φυσικής", "en": "Physics Simulation Assistant"}
HOME_TEXT = {
    "el": ("Βοηθός Προσομοιώσεων Φυσικής: εικονικά εργαστήρια με AI για καθηγητές",
           "Φτιάξτε δωρεάν εικονικά εργαστήρια και προσομοιώσεις Φυσικής για Γυμνάσιο, Λύκειο και πανεπιστήμιο, "
           "με το ChatGPT, το Claude ή το Gemini. Χωρίς προγραμματισμό. Από το ΕΜΠ."),
    "en": ("Physics Simulation Assistant: build virtual labs with AI, free for teachers",
           "Free assistant for physics teachers. Build virtual labs and interactive simulations with ChatGPT, Claude "
           "or Gemini, without programming. From the National Technical University of Athens."),
}
# Διεύθυνση κάθε δίγλωσσης σελίδας: όνομα → γλώσσα → διαδρομή
PATHS = {"home": {"el": "", "en": "en/"}, "fasma": {"el": "fasma/", "en": "en/spectrum/"}}


def listed_examples() -> list[dict]:
    return [i for i in load_gallery() if i.get("listed", True) and i.get("use") in USES and not i.get("url")]


def head_tags(meta: dict, lang: str, title: str, description: str, path: str, image: str,
              alternates: dict[str, str] | None = None, learning: dict | None = None) -> str:
    """Τίτλος, περιγραφή, canonical, γλώσσες, κάρτα κοινοποίησης και schema.org για μία σελίδα."""
    base = meta["project"]["site_url"]
    e = lambda s: html.escape(s, quote=True)
    out = [
        f"<title>{html.escape(title)}</title>",
        f'<meta name="description" content="{e(description)}">',
        f'<link rel="canonical" href="{base}{path}">',
    ]
    for code, p in (alternates or {}).items():
        out.append(f'<link rel="alternate" hreflang="{code}" href="{base}{p}">')
    if alternates:
        out.append(f'<link rel="alternate" hreflang="x-default" href="{base}{alternates["en"]}">')
    out += [
        f'<meta property="og:title" content="{e(title)}">',
        f'<meta property="og:description" content="{e(description)}">',
        f'<meta property="og:url" content="{base}{path}">',
        '<meta property="og:type" content="website">',
        f'<meta property="og:site_name" content="{e(SITE_NAME[lang])}">',
        f'<meta property="og:locale" content="{"el_GR" if lang == "el" else "en_US"}">',
        f'<meta property="og:image" content="{base}{image}">',
        '<meta name="twitter:card" content="summary_large_image">',
    ]
    data = {
        "@context": "https://schema.org", "@type": "LearningResource",
        "name": title, "description": description, "url": base + path, "image": base + image,
        "inLanguage": lang, "isAccessibleForFree": True,
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "learningResourceType": "simulation", "about": "Physics",
        "publisher": {"@type": "CollegeOrUniversity", "name": "National Technical University of Athens",
                      "alternateName": "Εθνικό Μετσόβιο Πολυτεχνείο", "url": "https://www.ntua.gr/"},
        **(learning or {}),
    }
    out.append('<script type="application/ld+json">'
               + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + "</script>")
    return "\n".join(out)


def people(meta: dict) -> list[dict]:
    return [{"@type": "Person", "name": a} for a in meta["project"]["authors"]]


def home_head(meta: dict, lang: str) -> str:
    title, description = HOME_TEXT[lang]
    return head_tags(meta, lang, title, description, PATHS["home"][lang], f"share-{lang}.png", PATHS["home"],
                     {"@type": "WebApplication", "applicationCategory": "EducationalApplication",
                      "operatingSystem": "Web", "author": people(meta),
                      "audience": {"@type": "EducationalAudience", "educationalRole": "teacher"}})


def gallery_head(meta: dict, item: dict) -> str:
    """Ό,τι λείπει από μια προσομοίωση για να βρεθεί. Ο τίτλος του αρχείου δεν αλλάζει."""
    description = f'{item["topic"]}. {item["level"]}. Δωρεάν διαδραστική προσομοίωση Φυσικής.'
    tags = head_tags(meta, "el", item["title"], description, gallery_href(item).removesuffix("index.html"),
                     f'gallery/{item["slug"]}/thumb.jpg', learning={"educationalLevel": item["level"]})
    return tags.split("\n", 1)[1]


def with_gallery_head(meta: dict, item: dict, page: str) -> str:
    """Το αντίγραφο του _site/ παίρνει τα στοιχεία στο <head>. Το αρχείο του gallery/ μένει όπως είναι."""
    if re.search(r'rel=["\']canonical', page) or "</head>" not in page:
        return page
    if re.search(r'name=["\']description', page):
        return page
    return page.replace("</head>", gallery_head(meta, item) + "\n</head>", 1)


def home_style(prefix: str) -> str:
    """Το CSS της αρχικής, για τις σελίδες που βρίσκονται σε υποφάκελο."""
    css = re.search(r"(?s)<style>\n(.*?)\n</style>", read_text(ROOT / "site" / "index.html")).group(1)
    return css.replace("url(fonts/", f"url({prefix}fonts/")


def render_en(meta: dict) -> str:
    return fill(read_text(ROOT / "site" / "en.html"), {
        "<!--@HEAD-->": home_head(meta, "en"),
        "@@STYLE@@": home_style("../"),
        "<!--@EX_EN-->": render_examples_en(),
        "@@VERSION@@": meta["version"],
        "@@REPO@@": meta["project"]["repository"],
        "@@CONTACTS@@": render_contacts(meta),
    })


def render_fasma(meta: dict, lang: str) -> str:
    texts = tomllib.loads(read_text(ROOT / "site/fasma/strings.toml"))[lang]
    t, other = texts["page"], "en" if lang == "el" else "el"
    up = "../" * PATHS["fasma"][lang].count("/")
    return fill(read_text(ROOT / "site/fasma/index.html"), {
        "<!--@HEAD-->": head_tags(meta, lang, t["title"], t["description"], PATHS["fasma"][lang],
                                  f"share-{lang}.png", PATHS["fasma"], {"author": people(meta)}),
        "@@STYLE@@": home_style(up),
        **{f"@@T:{k}@@": html.escape(v, quote=True) for k, v in t.items()},
        "@@STRINGS@@": json.dumps({**texts["js"], "idea_ph": t["idea_ph"], "idea_copy": t["idea_copy"]},
                                  ensure_ascii=False).replace("</", "<\\/"),
        "@@HOME@@": up + PATHS["home"][lang],
        "@@OTHER@@": up + PATHS["fasma"][other],
        "@@OTHER_LANG@@": other,
        "@@ASSETS@@": up + "fasma/",
        "@@REPO@@": meta["project"]["repository"],
        "@@LANG@@": lang,
    })


def render_sitemap(meta: dict) -> str:
    base = meta["project"]["site_url"]
    paths = [p for langs in PATHS.values() for p in langs.values()]
    paths += [gallery_href(i).removesuffix("index.html") for i in listed_examples()]
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join(f"<url><loc>{html.escape(base + p)}</loc></url>\n" for p in paths) + "</urlset>\n")


def render_llms_txt(meta: dict) -> str:
    """Σύντομη περιγραφή για LLM που ψάχνουν στον ιστό (llmstxt.org)."""
    base = meta["project"]["site_url"]
    lines = [f'# {SITE_NAME["en"]} ({SITE_NAME["el"]})', "", f'> {HOME_TEXT["en"][1]}', "", HOME_TEXT["el"][1], "",
             "## Pages", "",
             f"- [Greek home page]({base}): the assistant, one click per LLM",
             f'- [English home page]({base}en/)',
             f'- [From hand to AI]({base}en/spectrum/): one experiment in six degrees of human and machine control',
             f'- [Full assistant text]({base}downloads/{prompt_file_name(meta)}): includes the Greek 2026-27 curriculum map',
             f'- [Source code]({meta["project"]["repository"]}): content CC BY 4.0, code MIT', "",
             "## Example simulations (in Greek)", ""]
    lines += [f'- [{i["title"]}]({base}{gallery_href(i)}): {i["topic"]}, {i["level"]}' for i in listed_examples()]
    return "\n".join(lines) + "\n"


def prompt_file_name(meta: dict) -> str:
    return f'{meta["plugin"]["name"]}-{meta["version"]}.md'


def fill(page: str, replacements: dict[str, str]) -> str:
    for key, value in replacements.items():
        page = page.replace(key, value)
    return page


def render_pages(meta: dict) -> dict[str, str]:
    """Όλες οι σελίδες που παράγει το site/, εκτός από την αρχική."""
    return {
        "en/index.html": render_en(meta),
        "fasma/index.html": render_fasma(meta, "el"),
        "en/spectrum/index.html": render_fasma(meta, "en"),
    }


def voithos_js(text: str) -> str:
    return "window.VOITHOS = " + json.dumps(text, ensure_ascii=False) + ";\n"


def render_site(meta: dict) -> str:
    page = read_text(ROOT / "site" / "index.html")
    replacements = {
        "<!--@HEAD-->": home_head(meta, "el"),
        "<!--@LLM_LIST-->": render_llm_list(meta),
        **{f"<!--@EX:{use}-->": render_examples(use) for use in USES},
        "<!--@TIPS-->": render_tips("KALYTERO.md"),
        "<!--@PHOTO-->": render_tips("FOTOGRAFIA.md"),
        "@@PROMPT_FILE@@": prompt_file_name(meta),
        "@@FORM@@": html.escape(meta["project"]["feedback_form_url"], quote=True),
        "@@VERSION@@": meta["version"],
        "@@REPO@@": meta["project"]["repository"],
        "@@CONTACTS@@": render_contacts(meta),
    }
    return fill(page, replacements)


def write_site(meta: dict) -> Path:
    """Χτίζει το _site/ (GitHub Pages): σελίδα, γραμματοσειρές, λήψεις, πινακοθήκη."""
    site = ROOT / "_site"
    if site.exists():
        shutil.rmtree(site)
    (site / "downloads").mkdir(parents=True)
    (site / "index.html").write_text(render_site(meta), encoding="utf-8", newline="\n")
    extra = {
        **render_pages(meta),
        "voithos.js": voithos_js(one_click_text(meta)),
        "en/voithos.js": voithos_js(one_click_text(meta, "header.en.md")),
        "fasma/physics.js": read_text(ROOT / "site/fasma/physics.js"),
        "fasma/app.js": read_text(ROOT / "site/fasma/app.js"),
        "sitemap.xml": render_sitemap(meta),
        "llms.txt": render_llms_txt(meta),
    }
    for rel, text in extra.items():
        (site / rel).parent.mkdir(parents=True, exist_ok=True)
        (site / rel).write_text(text, encoding="utf-8", newline="\n")
    for lang in ("el", "en"):
        shutil.copy2(ROOT / "site" / f"share-{lang}.png", site / f"share-{lang}.png")
    shutil.copytree(ROOT / "site" / "fonts", site / "fonts")
    for channel, builder in PACKAGES.items():
        (site / "downloads" / package_name(meta, channel)).write_bytes(zip_bytes(builder(meta)))
    (site / "downloads" / prompt_file_name(meta)).write_text(universal_prompt(meta), encoding="utf-8", newline="\n")
    for item in load_gallery():
        src = ROOT / "gallery" / item["slug"]
        dest = site / "gallery" / item["slug"]
        dest.mkdir(parents=True)
        if (src / "thumb.jpg").exists():
            shutil.copy2(src / "thumb.jpg", dest / "thumb.jpg")
        if not item.get("url"):
            for f in src.iterdir():
                if f.suffix in {".html", ".js", ".css"}:
                    shutil.copy2(f, dest / f.name)
            if item in listed_examples():
                page = dest / "index.html"
                page.write_text(with_gallery_head(meta, item, read_text(page)), encoding="utf-8", newline="\n")
        if item.get("worksheet"):
            shutil.copy2(src / item["worksheet"], dest / item["worksheet"])
    (site / ".nojekyll").write_text("", encoding="utf-8")
    return site


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-dist", action="store_true", help="μόνο manifests, χωρίς dist/ και _site/")
    args = ap.parse_args(argv)
    meta = load_metadata()
    for rel in write_yli(meta) + write_manifests(meta):
        print(f"ενημερώθηκε  {rel}")
    if not args.no_dist:
        for p in write_dist(meta):
            print(f"δημιουργήθηκε dist/{p.name}  ({p.stat().st_size:,} bytes)")
        site = write_site(meta)
        print(f"δημιουργήθηκε {site.name}/ (αρχική σελίδα)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
