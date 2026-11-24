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

Χρήση:
  python scripts/build.py            # γράφει manifests και dist/
  python scripts/build.py --no-dist  # μόνο manifests
Μόνο βιβλιοθήκες της Python (3.11+), χωρίς εξαρτήσεις.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ZIP_DATE = (1980, 1, 1, 0, 0, 0)  # σταθερή ημερομηνία: ίδια είσοδος → ίδιο ZIP

KNOWLEDGE_PREFIX = (
    "Το αρχείο references/quality-checklist.md βρίσκεται στη Γνώση (Knowledge) "
    "με όνομα quality-checklist.md.\n\n"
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


def runtime_reference_appendix(meta: dict) -> str:
    parts = []
    for name in meta["skill"]["runtime_references"]:
        content = read_text(skill_dir(meta) / "references" / name).rstrip("\n")
        parts.append(f"\n\n---\n\n# Παράρτημα: references/{name}\n\n{content}\n")
    return "".join(parts)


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
    """Ίδια διάταξη με το ZIP της πιλοτικής 1.1.2."""
    m = manifests(meta)
    files: Files = {
        "plugin.json": m["plugin.json"].encode(),
        ".codex-plugin/plugin.json": m[".codex-plugin/plugin.json"].encode(),
        "README_EL.md": (ROOT / "platforms/chatgpt-plugin/README_EL.md").read_bytes(),
    }
    for f in skill_files(meta):
        files[f"skills/{f.relative_to(ROOT / 'skills').as_posix()}"] = f.read_bytes()
    return files


def pkg_agent_skill(meta: dict) -> Files:
    """Μόνο ο φάκελος του skill στη ρίζα του ZIP (απαίτηση του ανεβάσματος skill)."""
    return {f.relative_to(ROOT / "skills").as_posix(): f.read_bytes() for f in skill_files(meta)}


def instructions_with_knowledge(meta: dict) -> str:
    return KNOWLEDGE_PREFIX + skill_body(meta)


def knowledge_files(meta: dict) -> Files:
    return {
        f"knowledge/{name}": (skill_dir(meta) / "references" / name).read_bytes()
        for name in meta["skill"]["runtime_references"]
    }


def pkg_custom_gpt(meta: dict) -> Files:
    return {
        "instructions.txt": instructions_with_knowledge(meta).encode(),
        "conversation-starters.txt": ("\n".join(meta["plugin"]["default_prompts"]) + "\n").encode(),
        "ODIGIES_EL.md": (ROOT / "platforms/custom-gpt/ODIGIES_EL.md").read_bytes(),
        **knowledge_files(meta),
    }


def pkg_gemini_gem(meta: dict) -> Files:
    return {
        "instructions.txt": instructions_with_knowledge(meta).encode(),
        "ODIGIES_EL.md": (ROOT / "platforms/gemini-gem/ODIGIES_EL.md").read_bytes(),
        **knowledge_files(meta),
    }


def full_system_prompt(meta: dict) -> str:
    """Σώμα του SKILL.md με τα runtime references ως παραρτήματα."""
    return skill_body(meta).rstrip("\n") + runtime_reference_appendix(meta)


def universal_prompt(meta: dict) -> str:
    header = read_text(ROOT / "platforms/universal-prompt/header.md").format(version=meta["version"])
    return header + full_system_prompt(meta)


def pkg_universal_prompt(meta: dict) -> Files:
    return {
        "prompt-ekkinisis.md": universal_prompt(meta).encode(),
        "ODIGIES_EL.md": (ROOT / "platforms/universal-prompt/ODIGIES_EL.md").read_bytes(),
    }


def pkg_ollama(meta: dict) -> Files:
    system = full_system_prompt(meta)
    if '"""' in system:
        raise ValueError('Το κείμενο περιέχει """ και δεν χωράει σε Modelfile SYSTEM')
    template = read_text(ROOT / "platforms/ollama/Modelfile.template")
    modelfile = template.replace("{version}", meta["version"]).replace("{system}", system.rstrip("\n"))
    return {
        "Modelfile": modelfile.encode(),
        "system-prompt.md": system.encode(),
        "ODIGIES_EL.md": (ROOT / "platforms/ollama/ODIGIES_EL.md").read_bytes(),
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
    flat = dist / f'{meta["plugin"]["name"]}-{meta["version"]}-prompt-ekkinisis.md'
    flat.write_text(universal_prompt(meta), encoding="utf-8", newline="\n")
    written.append(flat)
    sums = "".join(
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in sorted(written)
    )
    (dist / "SHA256SUMS.txt").write_text(sums, encoding="utf-8", newline="\n")
    return written


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-dist", action="store_true", help="μόνο manifests, χωρίς dist/")
    args = ap.parse_args(argv)
    meta = load_metadata()
    for rel in write_manifests(meta):
        print(f"ενημερώθηκε  {rel}")
    if not args.no_dist:
        for p in write_dist(meta):
            print(f"δημιουργήθηκε dist/{p.name}  ({p.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
