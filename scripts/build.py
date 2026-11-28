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
import shutil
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
    flat = dist / prompt_file_name(meta)
    flat.write_text(universal_prompt(meta), encoding="utf-8", newline="\n")
    written.append(flat)
    sums = "".join(
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in sorted(written)
    )
    (dist / "SHA256SUMS.txt").write_text(sums, encoding="utf-8", newline="\n")
    return written


# ---------------------------------------------------------------- αρχική σελίδα
STATUS_BADGE = {
    "pilot-tested": ('ok', "Δοκιμάστηκε πιλοτικά"),
    "tested": ('ok', "Δοκιμασμένο"),
    "untested": ('new', "Νέο"),
}


def load_llms() -> list[dict]:
    return tomllib.loads(read_text(ROOT / "platforms" / "llms.toml"))["llm"]


def load_gallery(include_hidden: bool = False) -> list[dict]:
    """Οι προσομοιώσεις της πινακοθήκης. Όσες έχουν public = false δεν εμφανίζονται."""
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
    status_by_pkg = {ch["package"]: ch["status"] for ch in load_channels().values()}
    out = []

    def render(llm: dict) -> str:
        cls = "llm" if llm.get("main") else "llm secondary"
        opts = []
        for opt in llm["option"]:
            pkg = opt["package"]
            kind, label = STATUS_BADGE[status_by_pkg.get(pkg, "untested")]
            if opt.get("copy"):
                buttons = (
                    '<button class="btn small" type="button" data-copy-prompt>Αντιγραφή οδηγιών</button>'
                    f'<a class="btn small ghost" href="downloads/{prompt_file_name(meta)}" download>Λήψη .md</a>'
                )
            else:
                buttons = f'<a class="btn small" href="downloads/{package_name(meta, pkg)}" download>Λήψη ZIP</a>'
            steps = "".join(f"<li>{inline_md(s)}</li>" for s in opt["steps"])
            note = f'<p class="note">{inline_md(opt["note"])}</p>' if opt.get("note") else ""
            opts.append(
                '<div class="option">'
                f'<div class="option-title">{html.escape(opt["label"])}'
                f'<span class="badge {kind}">{label}</span></div>'
                f'<div class="option-buttons">{buttons}</div>'
                f'<details class="how"><summary>Πώς το φορτώνω</summary><ol>{steps}</ol>{note}</details>'
                '</div>'
            )
        return (
            f'<li class="{cls}"><div class="llm-head">'
            f'<div class="llm-name">{html.escape(llm["name"])}</div>'
            f'<div class="options">{"".join(opts)}</div></div></li>'
        )

    llms = load_llms()
    main_llms = [l for l in llms if l.get("main")]
    other = [l for l in llms if not l.get("main")]
    out.append('<ul class="llm-list">' + "".join(render(l) for l in main_llms) + "</ul>")
    if other:
        out.append('<p class="subhead">Άλλα εργαλεία</p>')
        out.append('<ul class="llm-list">' + "".join(render(l) for l in other) + "</ul>")
    return "\n".join(out)


def render_starters(meta: dict) -> str:
    return "\n".join(
        f'<div class="example"><q>{html.escape(p)}</q>'
        f'<button class="btn small ghost" type="button" data-copy-text="{html.escape(p, quote=True)}">Αντιγραφή</button></div>'
        for p in meta["plugin"]["default_prompts"]
    )


def render_feedback(meta: dict) -> str:
    url = meta["project"].get("feedback_form_url", "")
    email = meta["project"]["contact_email"]
    if url:
        sep = "&" if "?" in url else "?"
        embed = html.escape(f"{url}{sep}embedded=true", quote=True)
        return (
            '<div class="actions">'
            f'<button class="btn" type="button" id="open-form" data-src="{embed}" aria-expanded="false" aria-controls="form-frame">Συμπληρώστε τη φόρμα εδώ</button>'
            f'<a class="btn ghost" href="{html.escape(url, quote=True)}" target="_blank" rel="noopener">Άνοιγμα σε νέα καρτέλα</a>'
            '</div>'
            '<div id="form-frame" class="form-frame" hidden></div>'
        )
    return (
        '<div class="actions"><span class="btn" aria-disabled="true">Η φόρμα ανοίγει σύντομα</span></div>'
        f'<p style="margin-top:1rem">Μέχρι τότε, γράψτε μας τις παρατηρήσεις σας στο '
        f'<a href="{html.escape(mailto(meta, "Βοηθός Προσομοιώσεων: η γνώμη μου"), quote=True)}">{email}</a>.</p>'
    )


def mailto(meta: dict, subject: str) -> str:
    """mailto: προς την κύρια επαφή, με cc σε όλους τους cc_emails."""
    from urllib.parse import quote
    p = meta["project"]
    query = f"subject={quote(subject)}"
    if p.get("cc_emails"):
        query = "cc=" + ",".join(p["cc_emails"]) + "&" + query
    return f'mailto:{p["contact_email"]}?{query}'


def render_contacts(meta: dict) -> str:
    return "<br>".join(
        f'{html.escape(c["name"])}, <a href="mailto:{c["email"]}">{c["email"]}</a>'
        for c in meta["project"]["contacts"]
    )


def gallery_href(item: dict) -> str:
    return item["url"] if item.get("url") else f'gallery/{item["slug"]}/'


def render_gallery_cards(items: list[dict]) -> str:
    cards = []
    for i in items:
        thumb = ROOT / "gallery" / i["slug"] / "thumb.jpg"
        img = (
            f'<a class="thumb" href="{html.escape(gallery_href(i), quote=True)}" target="_blank" rel="noopener" tabindex="-1" aria-hidden="true">'
            f'<img src="gallery/{i["slug"]}/thumb.jpg" alt="" width="640" height="400" loading="lazy"></a>'
            if thumb.exists() else ""
        )
        cards.append(
            f'<li>{img}<strong>{html.escape(i["title"])}</strong>'
            f'<span class="meta">{html.escape(i["topic"])}</span>'
            f'<span class="meta">{html.escape(i["level"])}. Με {html.escape(i["llm"])}, από {html.escape(i["author"])}</span>'
            f'<a class="open" href="{html.escape(gallery_href(i), quote=True)}" target="_blank" rel="noopener">Άνοιγμα προσομοίωσης</a>'
            + (f'<a class="open" href="gallery/{i["slug"]}/{html.escape(i["worksheet"], quote=True)}" target="_blank" rel="noopener">Φύλλο εργασίας</a>'
               if i.get("worksheet") else "")
            + "</li>"
        )
    return '<ul class="gallery">' + "".join(cards) + "</ul>"


def render_gallery() -> str:
    items = load_gallery()
    creators = [i for i in items if i.get("group") == "creators"]
    teachers = [i for i in items if i.get("group", "teachers") == "teachers"]
    out = []
    if creators:
        out.append('<h3 class="gal-sub">Όσο αναπτύσσαμε τον βοηθό</h3>')
        out.append('<p class="prose muted">Προσομοιώσεις που φτιάξαμε για τα εργαστήρια του ΕΜΠ και για συνέδρια. Από αυτές προέκυψαν οι κανόνες του βοηθού.</p>')
        out.append(render_gallery_cards(creators))
    out.append('<h3 class="gal-sub">Από εκπαιδευτικούς</h3>')
    if teachers:
        out.append(render_gallery_cards(teachers))
    else:
        out.append(
            '<div class="empty"><strong>Η δική σας μπορεί να είναι η πρώτη.</strong> '
            "Φτιάξατε με τον βοηθό μια προσομοίωση που σας άρεσε; Στη φόρμα μπορείτε να μας δώσετε σύνδεσμο "
            "(π.χ. από το Google Drive) ή να μας στείλετε το αρχείο HTML με email. Πείτε μας αν θέλετε να φαίνεται "
            "με το όνομά σας ή ανώνυμα. Την ελέγχουμε και την προσθέτουμε.</div>"
        )
    return "\n".join(out)


def prompt_file_name(meta: dict) -> str:
    return f'{meta["plugin"]["name"]}-{meta["version"]}-prompt-ekkinisis.md'


def render_site(meta: dict) -> str:
    page = read_text(ROOT / "site" / "index.html")
    replacements = {
        "<!--@LLM_LIST-->": render_llm_list(meta),
        "<!--@STARTERS-->": render_starters(meta),
        "<!--@GALLERY-->": render_gallery(),
        "@@FEEDBACK@@": render_feedback(meta),
        "@@PROMPT@@": html.escape(universal_prompt(meta)),
        "@@VERSION@@": meta["version"],
        "@@SITE_URL@@": meta["project"]["site_url"],
        "@@REPO@@": meta["project"]["repository"],
        "@@CONTACT_NAME@@": html.escape(meta["project"]["contact_name"]),
        "@@CONTACTS@@": render_contacts(meta),
        "@@CONTACT_EMAIL@@": meta["project"]["contact_email"],
        "@@MAILTO_SIM@@": html.escape(mailto(meta, "Βοηθός Προσομοιώσεων: η προσομοίωσή μου"), quote=True),
    }
    for key, value in replacements.items():
        page = page.replace(key, value)
    return page


def write_site(meta: dict) -> Path:
    """Χτίζει το _site/ (GitHub Pages): σελίδα, γραμματοσειρές, λήψεις, πινακοθήκη."""
    site = ROOT / "_site"
    if site.exists():
        shutil.rmtree(site)
    (site / "downloads").mkdir(parents=True)
    (site / "index.html").write_text(render_site(meta), encoding="utf-8", newline="\n")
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
            shutil.copy2(src / "index.html", dest / "index.html")
        if item.get("worksheet"):
            shutil.copy2(src / item["worksheet"], dest / item["worksheet"])
    (site / ".nojekyll").write_text("", encoding="utf-8")
    return site


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-dist", action="store_true", help="μόνο manifests, χωρίς dist/ και _site/")
    args = ap.parse_args(argv)
    meta = load_metadata()
    for rel in write_manifests(meta):
        print(f"ενημερώθηκε  {rel}")
    if not args.no_dist:
        for p in write_dist(meta):
            print(f"δημιουργήθηκε dist/{p.name}  ({p.stat().st_size:,} bytes)")
        site = write_site(meta)
        print(f"δημιουργήθηκε {site.name}/ (αρχική σελίδα)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
