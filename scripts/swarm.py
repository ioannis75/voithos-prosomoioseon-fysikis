#!/usr/bin/env python3
"""Ορχηστρωτής σμήνους: κατάλογος → Σχεδιαστής → αυτόματος έλεγχος → Ελεγκτής → Βιβλιοθήκη.

Τρέχει όπου υπάρχει Python, Chromium και κλειδί API: τοπικά, στο GitHub Actions ή σε μηχανές boxd.

    python scripts/swarm.py --next 5                       # τα 5 πρώτα κατά προτεραιότητα χωρίς προσομοίωση
    python scripts/swarm.py --ids fys-lyk-a-004,xim-gym-b-002
    python scripts/swarm.py --next 40 --shard 3/8          # το 3ο από 8 κομμάτια (παράλληλες μηχανές)
    python scripts/swarm.py --next 5 --dry-run             # μόνο η επιλογή

Πάροχος (μεταβλητές περιβάλλοντος):
    SWARM_PROVIDER = anthropic (προεπιλογή) | openai     (openai = κάθε συμβατό API: OpenAI, OpenRouter,
                                                           DeepSeek, Mistral, Ollama με OPENAI_BASE_URL)
    SWARM_MODEL, SWARM_REVIEW_MODEL                       (ο Ελεγκτής μπορεί να είναι άλλο μοντέλο)
    ANTHROPIC_API_KEY | OPENAI_API_KEY, OPENAI_BASE_URL

Κάθε εκτέλεση γράφει library/runs/<χρονοσφραγίδα>.json με αποτέλεσμα και tokens ανά κλήση (κόστος).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys
import time
import tomllib
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_sim  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "library"
MAX_FIX_ROUNDS = 2


# ---------------------------------------------------------------- κατάλογος
def load_catalog() -> list[dict]:
    items = []
    for f in sorted((LIB / "catalog").glob("*.toml")):
        items += tomllib.loads(f.read_text(encoding="utf-8")).get("experiment", [])
    return items


def has_sim(entry_id: str) -> bool:
    return (LIB / "sims" / entry_id / "meta.toml").exists()


def select(catalog: list[dict], args) -> list[dict]:
    if args.ids:
        wanted = [i.strip() for i in args.ids.split(",") if i.strip()]
        by_id = {e["id"]: e for e in catalog}
        missing = [i for i in wanted if i not in by_id]
        if missing:
            sys.exit(f"άγνωστα id: {', '.join(missing)}")
        chosen = [by_id[i] for i in wanted]
    else:
        pool = [e for e in catalog if e.get("simulatable", True) and not has_sim(e["id"])]
        if args.subject:
            pool = [e for e in pool if e["subject"] == args.subject]
        pool.sort(key=lambda e: (e.get("priority", 3), e["id"]))
        chosen = pool[: args.next]
    if args.shard:
        k, n = (int(x) for x in args.shard.split("/"))
        chosen = [e for i, e in enumerate(chosen) if i % n == k - 1]
    return chosen


# ---------------------------------------------------------------- πάροχος
def call_llm(system: str, user: str, model: str, max_tokens: int) -> tuple[str, dict]:
    provider = os.environ.get("SWARM_PROVIDER", "anthropic")
    if provider == "anthropic":
        url = "https://api.anthropic.com/v1/messages"
        body = {"model": model, "max_tokens": max_tokens, "system": system,
                "messages": [{"role": "user", "content": user}]}
        headers = {"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01",
                   "content-type": "application/json"}
    else:
        url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/") + "/chat/completions"
        body = {"model": model, "max_tokens": max_tokens,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        headers = {"authorization": f"Bearer {os.environ.get('OPENAI_API_KEY', '')}", "content-type": "application/json"}
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                data = json.load(r)
            break
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 529) and attempt < 3:
                time.sleep(20 * (attempt + 1))
                continue
            raise
    if provider == "anthropic":
        text = "".join(b.get("text", "") for b in data["content"])
        u = data.get("usage", {})
        usage = {"in": u.get("input_tokens", 0), "out": u.get("output_tokens", 0)}
    else:
        text = data["choices"][0]["message"]["content"]
        u = data.get("usage", {})
        usage = {"in": u.get("prompt_tokens", 0), "out": u.get("completion_tokens", 0)}
    return text, usage


# ---------------------------------------------------------------- prompts
def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def skill_body() -> str:
    text = read(ROOT / "skills" / "physics-simulation-designer" / "SKILL.md")
    return text.split("---", 2)[2].strip() if text.startswith("---") else text


def designer_system() -> str:
    checklist = read(ROOT / "skills" / "physics-simulation-designer" / "references" / "quality-checklist.md")
    return "\n\n".join([skill_body(), checklist, read(ROOT / "swarm" / "roles" / "sxediastis.md"),
                        read(ROOT / "swarm" / "CONTRACT.md")])


def reviewer_system() -> str:
    checklist = read(ROOT / "skills" / "physics-simulation-designer" / "references" / "quality-checklist.md")
    return "\n\n".join([read(ROOT / "swarm" / "roles" / "elegktis.md"), checklist, read(ROOT / "swarm" / "CONTRACT.md")])


def entry_block(e: dict) -> str:
    return "Εγγραφή καταλόγου:\n```json\n" + json.dumps(e, ensure_ascii=False, indent=2) + "\n```"


HTML_RE = re.compile(r"```html\s*\n(.*?)```", re.S)
JSON_RE = re.compile(r"\{.*\}", re.S)


def extract_html(text: str) -> str | None:
    m = HTML_RE.search(text)
    if m:
        return m.group(1).strip()
    i = text.find("<!DOCTYPE html")
    return text[i:].strip() if i >= 0 else None


def parse_verdict(text: str) -> dict:
    m = JSON_RE.search(text)
    try:
        v = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        v = {}
    return v if v.get("verdict") in ("pass", "fail") else {"verdict": "fail", "must_fix": ["ο Ελεγκτής δεν έδωσε έγκυρο JSON"]}


# ---------------------------------------------------------------- ένα πείραμα
def toml_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def write_meta(e: dict, model: str, verdict: dict) -> None:
    notes = verdict.get("notes_for_teacher", "")
    fields = [
        ("id", e["id"]), ("title", e["title"]), ("subject", e["subject"]), ("level", e["level"]),
        ("grade", e["grade"]), ("track", e.get("track", "")), ("unit", e.get("unit", "")),
        ("status", "υπό έλεγχο"), ("generated_by", "σμήνος πρακτόρων"), ("model", model),
        ("generated_date", dt.date.today().isoformat()), ("skill_version", skill_version()),
        ("license", "CC-BY-4.0"), ("reviewer_verdict", verdict["verdict"]), ("reviewer_notes", notes),
        ("reviewed_by", ""), ("reviewed_date", ""),
    ]
    text = "".join(f"{k} = {toml_str(v)}\n" for k, v in fields)
    (LIB / "sims" / e["id"] / "meta.toml").write_text(text, encoding="utf-8")


def skill_version() -> str:
    return tomllib.loads(read(ROOT / "metadata.toml"))["version"]


def run_one(e: dict, model: str, review_model: str, log: dict) -> bool:
    out_dir = LIB / "sims" / e["id"]
    out_dir.mkdir(parents=True, exist_ok=True)
    html_path = out_dir / "index.html"
    calls = log.setdefault("calls", [])
    request = entry_block(e) + "\n\nΓράψε το πλήρες index.html σύμφωνα με το Συμβόλαιο."
    for round_ in range(MAX_FIX_ROUNDS + 1):
        text, usage = call_llm(designer_system(), request, model, 32000)
        calls.append({"role": "σχεδιαστής", "round": round_, **usage})
        html = extract_html(text)
        if not html:
            request = entry_block(e) + "\n\nΔεν βρέθηκε μπλοκ ```html. Δώσε ολόκληρο το index.html."
            continue
        html_path.write_text(html, encoding="utf-8")
        errors = check_sim.check(html_path)
        log.setdefault("auto_errors", []).append(errors)
        if errors:
            request = (entry_block(e) + "\n\nΤο προηγούμενο index.html απέτυχε στον αυτόματο έλεγχο:\n- "
                       + "\n- ".join(errors) + "\n\nΔιόρθωσε μόνο αυτά. Προηγούμενη έκδοση:\n```html\n" + html + "\n```")
            continue
        review_text, usage = call_llm(
            reviewer_system(),
            entry_block(e) + "\n\nΑυτόματος έλεγχος: πέρασε όλους τους κανόνες.\n\n```html\n" + html + "\n```",
            review_model, 8000)
        calls.append({"role": "ελεγκτής", "round": round_, **usage})
        verdict = parse_verdict(review_text)
        log.setdefault("verdicts", []).append(verdict)
        if verdict["verdict"] == "pass":
            write_meta(e, model, verdict)
            return True
        request = (entry_block(e) + "\n\nΟ Ελεγκτής ζητά διορθώσεις:\n- " + "\n- ".join(verdict.get("must_fix", []))
                   + "\n\nΔιόρθωσε στοχευμένα. Προηγούμενη έκδοση:\n```html\n" + html + "\n```")
    shutil.rmtree(out_dir)          # ό,τι δεν περνά δεν μπαίνει στη Βιβλιοθήκη
    return False


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ids")
    ap.add_argument("--next", type=int, default=5)
    ap.add_argument("--subject")
    ap.add_argument("--shard", help="k/n")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    chosen = select(load_catalog(), args)
    if args.dry_run or not chosen:
        for e in chosen:
            print(f"{e['id']}\t{e['subject']} {e['level']} {e['grade']}\t{e['title']}")
        return 0
    default = "claude-sonnet-5-5" if os.environ.get("SWARM_PROVIDER", "anthropic") == "anthropic" else "gpt-4o"
    model = os.environ.get("SWARM_MODEL", default)
    review_model = os.environ.get("SWARM_REVIEW_MODEL", model)
    run = {"started": dt.datetime.now(dt.timezone.utc).isoformat(), "model": model,
           "review_model": review_model, "items": {}}
    ok = 0
    for e in chosen:
        log = run["items"].setdefault(e["id"], {})
        try:
            passed = run_one(e, model, review_model, log)
        except Exception as exc:  # ένα αποτυχημένο πείραμα δεν σταματά το σμήνος
            passed, log["error"] = False, repr(exc)[:300]
            shutil.rmtree(LIB / "sims" / e["id"], ignore_errors=True)
        log["result"] = "pass" if passed else "fail"
        ok += passed
        print(f"{'✓' if passed else '✗'} {e['id']}  {e['title']}", flush=True)
    run["finished"] = dt.datetime.now(dt.timezone.utc).isoformat()
    run["tokens"] = {k: sum(c[k] for it in run["items"].values() for c in it.get("calls", [])) for k in ("in", "out")}
    (LIB / "runs").mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S") + (f"-shard{args.shard.replace('/', 'of')}" if args.shard else "")
    (LIB / "runs" / f"{stamp}.json").write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{ok}/{len(chosen)} πέρασαν · tokens εισόδου {run['tokens']['in']}, εξόδου {run['tokens']['out']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
