"""Τεστ αναπαραγωγιμότητας: python -m unittest discover -s tests"""
from __future__ import annotations

import hashlib
import io
import json
import sys
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build  # noqa: E402

RELEASES = json.loads((ROOT / "tests/fixtures/release-hashes.json").read_text(encoding="utf-8"))


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class ReleasedVersionsAreImmutable(unittest.TestCase):
    """Μια έκδοση που έχει δοθεί σε εκπαιδευτικούς δεν αλλάζει σιωπηλά.

    Αν το metadata.toml γράφει έκδοση που έχει ήδη κυκλοφορήσει, το πακέτο
    ChatGPT πρέπει να είναι byte προς byte ίδιο με εκείνο που μοιράστηκε.
    Για οποιαδήποτε αλλαγή περιεχομένου: νέα έκδοση + CHANGELOG.
    """

    def test_current_version_matches_release_if_released(self):
        meta = build.load_metadata()
        release = RELEASES.get(meta["version"])
        if release is None:
            self.skipTest(f"Η {meta['version']} δεν έχει κυκλοφορήσει ακόμη")
        files = build.pkg_chatgpt_plugin(meta)
        got = {name: sha(data) for name, data in files.items()}
        self.assertEqual(got, release["chatgpt_plugin_files"])


class BuildIsDeterministic(unittest.TestCase):
    def test_same_input_same_zip(self):
        meta = build.load_metadata()
        for channel, builder in build.PACKAGES.items():
            with self.subTest(channel=channel):
                self.assertEqual(build.zip_bytes(builder(meta)), build.zip_bytes(builder(meta)))


class PackagesCarryTheWholeProtocol(unittest.TestCase):
    """Κάθε πακέτο κειμένου πρέπει να μεταφέρει όλο το σώμα του SKILL.md."""

    def setUp(self):
        self.meta = build.load_metadata()
        self.body = build.skill_body(self.meta)
        self.checklist = (build.skill_dir(self.meta) / "references/quality-checklist.md").read_text(encoding="utf-8")

    def test_universal_prompt(self):
        text = build.universal_prompt(self.meta)
        self.assertIn(self.body.rstrip("\n"), text)
        self.assertIn(self.checklist.rstrip("\n"), text)

    def test_ollama(self):
        files = build.pkg_ollama(self.meta)
        self.assertIn(self.body.rstrip("\n"), files["Modelfile"].decode())

    def test_instruction_packages(self):
        for builder in (build.pkg_custom_gpt, build.pkg_gemini_gem):
            files = builder(self.meta)
            self.assertTrue(files["instructions.txt"].decode().endswith(self.body))
            self.assertEqual(files["knowledge/quality-checklist.md"].decode(), self.checklist)

    def test_agent_skill_zip_has_skill_folder_at_root(self):
        data = build.zip_bytes(build.pkg_agent_skill(self.meta))
        names = zipfile.ZipFile(io.BytesIO(data)).namelist()
        root = self.meta["skill"]["name"]
        self.assertIn(f"{root}/SKILL.md", names)
        self.assertTrue(all(n.startswith(f"{root}/") for n in names))


class FrontPage(unittest.TestCase):
    def test_every_download_link_exists_in_site(self):
        import re
        meta = build.load_metadata()
        page = build.render_site(meta)
        site = build.write_site(meta)
        links = set(re.findall(r'href="(downloads/[^"]+)"', page))
        self.assertTrue(links)
        for link in links:
            self.assertTrue((site / link).exists(), link)

    def test_main_llms_listed_and_prompt_embedded(self):
        meta = build.load_metadata()
        page = build.render_site(meta)
        for name in ("ChatGPT", "Claude", "Gemini"):
            self.assertIn(f'<div class="llm-name">{name}</div>', page)
        import html as h
        self.assertIn(h.escape(build.skill_body(meta).splitlines()[0]), page)


class SwarmContract(unittest.TestCase):
    """Το παράδειγμα του Συμβολαίου περνά τους στατικούς κανόνες· οι παραβιάσεις πιάνονται."""

    def setUp(self):
        import check_sim
        self.cs = check_sim
        self.html = (ROOT / "swarm" / "example" / "index.html").read_text(encoding="utf-8")

    def test_example_passes_static_rules(self):
        self.assertEqual(self.cs.static_checks(self.html), [])

    def test_violations_are_caught(self):
        cases = {
            '<script src="https://cdn.example.com/x.js"></script>': "εξωτερικό",
            "<script>fetch('/x')</script>": "fetch",
            "<script>localStorage.x=1</script>": "localStorage",
        }
        for snippet, word in cases.items():
            errs = self.cs.static_checks(self.html.replace("</body>", snippet + "</body>"))
            self.assertTrue(any(word in e for e in errs), (snippet, errs))
        self.assertTrue(self.cs.static_checks(self.html.replace('id="ai-simeiosi"', 'id="x"')))

    def test_library_page_builds(self):
        meta = build.load_metadata()
        page = build.render_library_page(meta)
        self.assertNotIn("@@", page)
        self.assertIn("Βιβλιοθήκη υπό έλεγχο", page)


if __name__ == "__main__":
    unittest.main()
