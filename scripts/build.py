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

ICON = "assets/icon.png"
"""512×512 PNG, από το assets/icon.svg. Η κάθετος «/» είναι το νήμα ενός εκκρεμούς."""
KNOWLEDGE_PREFIX = (
    "Στη Γνώση (Knowledge): quality-checklist.md, eidi-xrisis.md, alli-xora.md και yli.md, "
    "που περιέχει όλα τα references/yli-….md.\n\n"
)
CUSTOM_GPT_PREFIX = (
    "Στη Γνώση (Knowledge): quality-checklist.md, eidi-xrisis.md, alli-xora.md, yli.md (όλα τα references/yli-….md) "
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
        "brandColor": p["brand_color"],
        "composerIcon": f"./{ICON}",
        "logo": f"./{ICON}",
    }
    root_plugin = {
        "$schema": p["schema"],
        "name": p["chatgpt_id"],
        "version": v,
        "description": p["description"],
        "keywords": p["keywords"],
        "extensions": {"com.openai": {"interface": interface}},
    }
    codex_plugin = {
        "interface": {**interface, "developerName": p["developer_name"], "capabilities": []},
        "name": p["chatgpt_id"],
        "version": v,
        "description": p["description"],
        "author": {"name": p["author_name"]},
        "keywords": p["keywords"],
        "skills": "./skills",
    }
    authors = ", ".join(meta["project"]["authors"])
    claude_plugin = {
        "name": p["name"],
        "displayName": p["display_name"],
        "version": v,
        "description": p["description"],
        "author": {"name": authors},
        "license": f'{meta["project"]["license_content"]} AND {meta["project"]["license_code"]}',
        "keywords": p["keywords"],
        "icon": f"./{ICON}",
        "homepage": meta["project"]["site_url"],
    }
    if meta["project"]["repository"]:
        claude_plugin["repository"] = meta["project"]["repository"]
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


def icon_file() -> Files:
    return {ICON: (ROOT / ICON).read_bytes()}


def pkg_chatgpt_plugin(meta: dict) -> Files:
    """Ίδια διάταξη με το ZIP της πιλοτικής."""
    m = manifests(meta)
    files: Files = {
        "plugin.json": m["plugin.json"].encode(),
        ".codex-plugin/plugin.json": m[".codex-plugin/plugin.json"].encode(),
        "README_EL.md": guide("chatgpt-plugin"),
        **icon_file(),
        **plugin_skill(meta),
    }
    return files


def plugin_skill(meta: dict) -> Files:
    return {f"skills/{n}": data for n, data in pkg_agent_skill(meta).items()}


def pkg_claude_plugin(meta: dict) -> Files:
    """Το skill μαζί με όνομα και εικονίδιο. Το plugin.json στη .claude-plugin/ της ρίζας του ZIP."""
    return {
        ".claude-plugin/plugin.json": manifests(meta)[".claude-plugin/plugin.json"].encode(),
        "README.md": read_text(ROOT / "platforms/claude-plugin/README.md").encode(),
        "LICENSE": (ROOT / "LICENSE").read_bytes(),
        **icon_file(),
        **plugin_skill(meta),
    }


def pkg_agent_skill(meta: dict) -> Files:
    """Μόνο ο φάκελος του skill στη ρίζα του ZIP (απαίτηση του ανεβάσματος skill)."""
    return {f.relative_to(ROOT / "skills").as_posix(): f.read_bytes() for f in skill_files(meta)}


def pkg_gemini_skill(meta: dict) -> Files:
    """Το ίδιο skill με το SKILL.md στη ρίζα του ZIP (support.google.com/gemini/answer/18977944)."""
    folder = skill_dir(meta)
    return {f.relative_to(folder).as_posix(): f.read_bytes() for f in skill_files(meta)}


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
    "claude-plugin": pkg_claude_plugin,
    "gemini-skill": pkg_gemini_skill,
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


def reuse_file(meta: dict, channel: str) -> str:
    """Όνομα λήψης για το «Την επόμενη φορά, χωρίς επικόλληση». Για το Claude με κατάληξη .skill:
    ο Safari αποσυμπιέζει μόνος του τα .zip."""
    return meta["plugin"]["claude_file"] if channel == "agent-skill" else package_name(meta, channel)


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
    skill = dist / reuse_file(meta, "agent-skill")
    skill.write_bytes(zip_bytes(pkg_agent_skill(meta)))
    written.append(skill)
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
def repo_name(meta: dict) -> str:
    return meta["project"]["repository"].removeprefix("https://github.com/")


def with_names(meta: dict, text: str) -> str:
    """Το όνομα γράφεται μόνο στο metadata.toml. Έτσι είναι το ίδιο σε κάθε σελίδα."""
    for key, value in {"@@SKILL@@": meta["skill"]["name"], "@@NAME@@": meta["plugin"]["display_name"],
                       "@@SUBTITLE@@": meta["plugin"]["short_description"], "@@REPO_NAME@@": repo_name(meta)}.items():
        text = text.replace(key, value)
    return text


def load_llms() -> list[dict]:
    return tomllib.loads(with_names(load_metadata(), read_text(ROOT / "platforms" / "llms.toml")))["llm"]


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
    """Ασφαλές HTML από κείμενο με `κώδικα`, **έντονα** και [σύνδεσμο](https://…)."""
    parts = html.escape(text).split("`")
    out = "".join(f"<code>{p}</code>" if i % 2 else p for i, p in enumerate(parts))
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    return re.sub(r"\[([^\]]+)\]\((https://[^)\s]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', out)


def is_main_site(meta: dict) -> bool:
    """Το «ενημερώνεται μόνος του» διαβάζει τον κλάδο main, οπότε δεν γράφεται στην προεπισκόπηση."""
    return not meta["project"]["site_url"].endswith("/preview/")


def render_reuse(meta: dict) -> str:
    """«Την επόμενη φορά, χωρίς επικόλληση»: μία φορά και μετά κάθε φορά, ανά LLM."""
    out = []
    for llm in load_llms():
        r = llm.get("reuse")
        if not r:
            continue
        once = [f'Κατεβάστε <a href="downloads/{reuse_file(meta, r["file"])}" data-count="/ph" download>το αρχείο του βοηθού</a>. Μην το ανοίξετε.',
                *map(inline_md, r["once"])]
        out.append(
            f'<details data-ph="{html.escape(llm["name"])}" data-sign="{html.escape(r["sign"])}">'
            f'<summary>{html.escape(llm["name"])}: γράφετε <code>{html.escape(r["sign"])}</code></summary>'
            f'<h3>Μία φορά</h3><ol>{"".join(f"<li>{s}</li>" for s in once)}</ol>'
            f'<h3>Κάθε φορά</h3><p>{inline_md(r["every"])}</p>'
            f'<h3>Όταν βγει νεότερη έκδοση</h3><p>{inline_md(r["update"] + (" " + r["auto"] if r.get("auto") and is_main_site(meta) else ""))}</p>'
            f'<p class="muted">{inline_md(r["note"])}</p></details>'
        )
    return "\n".join(out)


def render_get(meta: dict, root: str = "", css: str = "btn") -> str:
    """Ένα κουμπί λήψης ανά AI, πάντα με την τελευταία έκδοση."""
    return "\n".join(
        f'<a class="{css}" data-get="{html.escape(l["name"])}" data-count="/ph" href="{root}downloads/{reuse_file(meta, l["reuse"]["file"])}" download>{html.escape(l["name"])}</a>'
        for l in load_llms() if l.get("reuse"))


def render_llm_list(meta: dict) -> str:
    """Ένα <details> ανά LLM με τους υπόλοιπους τρόπους εγκατάστασης."""
    out = []
    for llm in load_llms():
        if not llm.get("option"):
            continue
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


ONE_CLICK_LIMIT = 9_700
"""Πάνω από 10.000 χαρακτήρες το ChatGPT κάνει την επικόλληση συνημμένο (docs/PLATFORMS.md).
Το περιθώριο καλύπτει όσους browsers μετρούν διπλή την αλλαγή γραμμής."""


def one_click_text(meta: dict) -> str:
    """Το κείμενο που αντιγράφουν τα κουμπιά: το πρωτόκολλο αυτούσιο και λίγες συμπληρώσεις.

    Οι αναλυτικές οδηγίες (eidi-xrisis.md, quality-checklist.md, ύλη) μένουν στο αρχείο
    και στα πακέτα. Εδώ δεν χωράνε.
    """
    folder = ROOT / "platforms/one-click"
    title, protocol = skill_body(meta).split("\n", 1)
    # Η πρώτη παραπέμπει σε αρχεία που δεν υπάρχουν εδώ, και τη θέση της παίρνει το additions.md.
    # Η δεύτερη περισσεύει: το κουμπί δίνει πάντα την τελευταία έκδοση.
    for section in ("Είδος χρήσης και σχολική ύλη", "Νεότερη έκδοση"):
        protocol, n = re.subn(rf"(?ms)^## {section}\n.*?(?=^## )", "", protocol)
        if n != 1:
            raise ValueError(f"SKILL.md: η ενότητα «{section}» βρέθηκε {n} φορές")
    additions = read_text(folder / "additions.md").replace("{form}", meta["project"]["feedback_form_short"])
    return "\n\n".join([title, read_text(folder / "header.md").strip(), protocol.strip(), additions.strip()]) + "\n"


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


# ---------------------------------------------------------------- μηχανές αναζήτησης και κοινοποίηση
SITE_TITLE = "Physics Simulation Assistant: Βοηθός Προσομοιώσεων Φυσικής με ChatGPT, Claude ή Gemini"
SITE_DESCRIPTION = ("Φτιάξτε δωρεάν προσομοιώσεις και εικονικά πειράματα Φυσικής για Γυμνάσιο, Λύκειο και "
                    "πανεπιστήμιο, με το ChatGPT, το Claude ή το Gemini. Χωρίς προγραμματισμό. Από τη ΣΕΜΦΕ του ΕΜΠ.")


def listed_examples() -> list[dict]:
    return [i for i in load_gallery() if i.get("listed", True) and i.get("use") in USES and not i.get("url")]


def page_url(meta: dict, item: dict | None = None) -> str:
    return meta["project"]["site_url"] + (f'gallery/{item["slug"]}/' if item else "")


def head_tags(meta: dict, title: str, description: str, url: str, image: str) -> str:
    """Περιγραφή, κανονική διεύθυνση και κάρτα κοινοποίησης για μία σελίδα."""
    e = lambda text: html.escape(text, quote=True)
    return "\n".join([
        f'<meta name="description" content="{e(description)}">',
        f'<link rel="canonical" href="{url}">',
        f'<meta property="og:title" content="{e(title)}">',
        f'<meta property="og:description" content="{e(description)}">',
        f'<meta property="og:url" content="{url}">',
        '<meta property="og:type" content="website">',
        '<meta property="og:locale" content="el_GR">',
        f'<meta property="og:image" content="{meta["project"]["site_url"]}{image}">',
        '<meta name="twitter:card" content="summary_large_image">',
    ])


def with_example_head(meta: dict, item: dict, page: str) -> str:
    """Τα στοιχεία μπαίνουν μόνο στο αντίγραφο του _site/. Το αρχείο του gallery/ δεν αλλάζει."""
    if re.search(r"""(?:name=["']description|rel=["']canonical)""", page) or "</head>" not in page:
        return page
    tags = head_tags(meta, item["title"], f'{item["topic"]}. {item["level"]}. Διαδραστική προσομοίωση Φυσικής, δωρεάν.',
                     page_url(meta, item), f'gallery/{item["slug"]}/thumb.jpg')
    return page.replace("</head>", tags + "\n</head>", 1)


def render_sitemap(meta: dict) -> str:
    urls = [page_url(meta)] + [page_url(meta, i) for i in listed_examples()]
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join(f"<url><loc>{u}</loc></url>\n" for u in urls) + "</urlset>\n")


def prompt_file_name(meta: dict) -> str:
    return f'{meta["plugin"]["name"]}-{meta["version"]}.md'


def with_counter(meta: dict, page: str) -> str:
    """Ο μετρητής μπαίνει μόνο όταν υπάρχει διεύθυνση, και τότε το γράφει και η ίδια η σελίδα."""
    on = bool(meta["project"].get("counter_url"))
    notes = {
        "el": "<p>Η σελίδα μετρά μόνο πόσες φορές άνοιξε και ποια κουμπιά πατήθηκαν, χωρίς cookies και χωρίς στοιχεία επισκεπτών.</p>",
        "en": "<p><small>This page only counts how often it is opened and which files are taken. No cookies, nothing about you.</small></p>",
    }
    for lang, note in notes.items():
        page = page.replace(f"<!--@COUNTER_NOTE:{lang}-->\n", note + "\n" if on else "")
    url = html.escape(meta["project"].get("counter_url", ""), quote=True)
    for name, tag in (("voithos", 'src="metritis.js"'), ("diy", 'src="../metritis.js" data-site="llm-hacker-diy" data-root="./"')):
        page = page.replace(f"<!--@COUNTER:{name}-->\n", f'<script {tag} data-counter="{url}"></script>\n' if on else "")
    return page


def render_site(meta: dict) -> str:
    page = with_names(meta, read_text(ROOT / "site" / "index.html"))
    replacements = {
        "<!--@HEAD-->": f"<title>{html.escape(SITE_TITLE)}</title>\n"
                        '<link rel="icon" href="icon.svg" type="image/svg+xml">\n'
                        '<link rel="apple-touch-icon" href="icon-180.png">\n'
                        + head_tags(meta, SITE_TITLE, SITE_DESCRIPTION, page_url(meta), "share.png"),
        "<!--@DEMO-->": read_text(ROOT / "site" / "paste-demo.html").strip(),
        "<!--@LLM_LIST-->": render_llm_list(meta),
        "<!--@REUSE-->": render_reuse(meta),
        "<!--@GET-->": render_get(meta),
        **{f"<!--@EX:{use}-->": render_examples(use) for use in USES},
        "<!--@TIPS-->": render_tips("KALYTERO.md"),
        "<!--@PHOTO-->": render_tips("FOTOGRAFIA.md"),
        "@@PROMPT_FILE@@": prompt_file_name(meta),
        "@@FORM@@": html.escape(meta["project"]["feedback_form_url"], quote=True),
        "@@VERSION@@": meta["version"],
        "@@REPO@@": meta["project"]["repository"],
        "@@CONTACTS@@": render_contacts(meta),
    }
    for key, value in replacements.items():
        page = page.replace(key, value)
    return with_counter(meta, page)


def render_diy(meta: dict) -> str:
    """Η «άλλη σελίδα» (site/diy/): κάθε ετικέτα μαζεύει μόνη της ό,τι την έχει, όπως τα hashtags."""
    things = tomllib.loads(read_text(ROOT / "site/diy/list.toml"))["thing"]
    page = with_names(meta, read_text(ROOT / "site/diy/index.html"))
    own = set(re.findall(r'<section id="([^"]+)"', page))
    a = lambda tag: f'<a href="#{tag}">#{tag}</a>'
    tags_of = lambda t: [t["tag"], *t["tags"]]
    for t in things:
        for tag in tags_of(t):
            if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", tag) or tag in {"ph", "make", "home"}:
                raise ValueError(f"site/diy/list.toml: μη έγκυρη ετικέτα «{tag}»")
        if t.get("demo") and not (ROOT / "gallery" / t["demo"] / "index.html").exists():
            raise ValueError(f'site/diy/list.toml: δεν υπάρχει gallery/{t["demo"]}/index.html')

    def row(t: dict) -> str:
        href = t.get("href") or f'../gallery/{t["demo"]}/index.html'
        return (f'<li>{html.escape(t["line"], quote=False)} <span class="in"><a href="{html.escape(href, quote=True)}">'
                f'{html.escape(t.get("label", "see it"))}</a></span><br>{" ".join(map(a, tags_of(t)))}</li>')

    order = list(dict.fromkeys(tag for t in things for tag in tags_of(t)))
    pages = []
    for tag in order:
        if tag in own:
            continue
        with_it = [t for t in things if tag in tags_of(t)]
        near = [x for x in dict.fromkeys(x for t in with_it for x in tags_of(t)) if x != tag]
        pages.append(f'<section id="{tag}">\n<h2>#{tag}</h2>\n<ul>{"".join(map(row, with_it))}</ul>\n'
                     f'<p>make your own, in your AI:</p>\n<p class="cmd"><code>/{meta["skill"]["name"]} #{tag}</code></p>\n<p><small>First time? <a href="#ph">Add it to your AI</a>.</small></p>\n'
                     f'<p>goes with {" ".join(map(a, near))}</p>\n<p><a href="#">everything</a></p>\n</section>')
    count = lambda tag: sum(tag in tags_of(t) for t in things)
    for key, value in {
        "<!--@THINGS-->": "\n".join(map(row, things)),
        "<!--@TAGS-->": " ".join(f'<span class="in">{a(t)}{f" {count(t)}" if count(t) > 1 else ""}</span>' for t in order),
        "<!--@PH_TAGS-->": " ".join(f'<span class="in">{a(t)}</span>' for t in order),
        "<!--@TAG_PAGES-->": "\n\n".join(pages),
        "<!--@AUTO-->": (f' To let Claude update it by itself: Add, Add marketplace, <code>{repo_name(meta)}</code>, then turn on Sync automatically.'
                         if is_main_site(meta) else ""),
        "@@CLAUDE_FILE@@": reuse_file(meta, "agent-skill"),
        "@@GEMINI_FILE@@": reuse_file(meta, "gemini-skill"),
        "@@CHATGPT_FILE@@": reuse_file(meta, "chatgpt-plugin"),
        "@@REPO@@": meta["project"]["repository"],
    }.items():
        page = page.replace(key, value)
    return with_counter(meta, page)


def render_version(meta: dict) -> str:
    """Η σελίδα που διαβάζει ο εγκατεστημένος βοηθός για να δει αν βγήκε νεότερη έκδοση."""
    title = f'{meta["plugin"]["display_name"]} {meta["version"]}'
    return f"""<!DOCTYPE html>
<html lang="el">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>{title}</title>
<link rel="icon" href="../icon.svg" type="image/svg+xml">
<style>body{{max-width:640px;margin:0 auto;padding:40px 20px;font:18px/1.6 system-ui,sans-serif;color:#1b2a41;background:#fff}}h1{{font-size:28px;line-height:1.2}}a{{color:#2450a6}}.b{{display:inline-block;margin:0 10px 10px 0;padding:10px 18px;border-radius:8px;background:#2450a6;color:#fff;font-weight:650;text-decoration:none}}</style>
</head>
<body>
<h1>{title}</h1>
<p>Αυτή είναι η τελευταία έκδοση. Κατεβάστε την για το AI σας:<br><span lang="en">This is the latest version. Download it for your AI:</span></p>
<p>{render_get(meta, "../", "b")}</p>
<p><a href="../#ph">Τα βήματα</a> · <a href="{meta["project"]["repository"]}/blob/main/CHANGELOG.md">Τι άλλαξε</a></p>
</body>
</html>
"""


def write_site(meta: dict) -> Path:
    """Χτίζει το _site/ (GitHub Pages): σελίδα, γραμματοσειρές, λήψεις, πινακοθήκη."""
    site = ROOT / "_site"
    if site.exists():
        shutil.rmtree(site)
    (site / "downloads").mkdir(parents=True)
    (site / "index.html").write_text(render_site(meta), encoding="utf-8", newline="\n")
    (site / "voithos.js").write_text(
        "window.VOITHOS = " + json.dumps(one_click_text(meta), ensure_ascii=False) + ";\n", encoding="utf-8", newline="\n")
    if meta["project"].get("counter_url"):
        shutil.copy2(ROOT / "metritis/metritis.js", site / "metritis.js")
    shutil.copytree(ROOT / "site" / "fonts", site / "fonts")
    shutil.copy2(ROOT / "site" / "share.png", site / "share.png")
    shutil.copy2(ROOT / "assets/icon.svg", site / "icon.svg")
    shutil.copy2(ROOT / "site/icon-180.png", site / "icon-180.png")
    # Ένα QR για κάθε διεύθυνση, φτιαγμένο μία φορά (διόρθωση λαθών M). Το <title> του γράφει πού οδηγεί.
    shutil.copy2(ROOT / "site" / ("qr.svg" if is_main_site(meta) else "qr-preview.svg"), site / "qr.svg")
    (site / "sitemap.xml").write_text(render_sitemap(meta), encoding="utf-8", newline="\n")
    for channel, builder in PACKAGES.items():
        (site / "downloads" / package_name(meta, channel)).write_bytes(zip_bytes(builder(meta)))
    (site / "downloads" / reuse_file(meta, "agent-skill")).write_bytes(zip_bytes(pkg_agent_skill(meta)))
    (site / "ekdosi").mkdir()
    (site / "ekdosi/index.html").write_text(render_version(meta), encoding="utf-8", newline="\n")
    (site / "diy").mkdir()
    (site / "diy/index.html").write_text(render_diy(meta), encoding="utf-8", newline="\n")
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
                page.write_text(with_example_head(meta, item, read_text(page)), encoding="utf-8", newline="\n")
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
