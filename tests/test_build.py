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

    def test_gem(self):
        files = build.pkg_gemini_gem(self.meta)
        self.assertTrue(files["instructions.txt"].decode().endswith(self.body))
        self.assertEqual(files["knowledge/quality-checklist.md"].decode(), self.checklist)

    def test_custom_gpt_loses_nothing(self):
        """Ό,τι δεν χωράει στις οδηγίες πρέπει να υπάρχει αυτούσιο στη Γνώση."""
        import re
        files = build.pkg_custom_gpt(self.meta)
        both = files["instructions.txt"].decode() + files["knowledge/grafimata-elegxos.md"].decode()
        for chunk in re.split(r"(?m)^(?=## )", self.body):
            self.assertIn(chunk, both)
        self.assertEqual(len(build.split_for_custom_gpt(self.meta)[1].split("\n## ")),
                         len(self.meta["skill"]["custom_gpt_moved_sections"]))

    def test_every_class_reaches_every_text_package(self):
        gem = build.pkg_gemini_gem(self.meta)["knowledge/yli.md"].decode()
        full = build.universal_prompt(self.meta)
        for text in build.yli_files().values():
            self.assertIn(text.rstrip("\n"), gem)
            self.assertIn(text.rstrip("\n"), full)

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

    def test_protocol_of_1_1_2_is_intact(self):
        """Κάθε ενότητα του πρωτοκόλλου 1.1.2 υπάρχει αυτούσια παντού, και τίποτα δεν την ακυρώνει."""
        import re
        meta = build.load_metadata()
        original = (ROOT / "tests/fixtures/protokollo-1.1.2.md").read_text(encoding="utf-8")
        sections = [c.strip() for c in re.split(r"(?m)^(?=## )", original) if c.startswith("## ")]
        self.assertGreater(len(sections), 10)
        texts = {"skill": build.skill_body(meta), "κουμπί": build.one_click_text(meta), "αρχείο": build.universal_prompt(meta)}
        for name, text in texts.items():
            for c in sections:
                self.assertIn(c, text, name)
            for banned in ("Μην κάνεις άλλες ερωτήσεις", "αρκούν για να ξεκινήσεις", "Σε ομιλία, άρθρο ή μελέτη παράλειψέ"):
                self.assertNotIn(banned, text, name)

    def test_one_click_text(self):
        text = build.one_click_text(build.load_metadata())
        self.assertNotIn("yli-", text)
        self.assertNotIn("χάρτη", text)
        self.assertNotIn("# Ύλη 2026-27", text)
        self.assertIn("iep.edu.gr", text)
        self.assertIn("μόνο όταν η προσομοίωση θα παρουσιαστεί στο πλαίσιο σχολικού μαθήματος", text)

    def test_main_llms_listed(self):
        page = build.render_site(build.load_metadata())
        for name in ("ChatGPT", "Claude", "Gemini"):
            self.assertIn(f"<summary>{name}</summary>", page)
            self.assertIn(f'data-llm="{name}"', page)


class CanBeFound(unittest.TestCase):
    """Ό,τι χρειάζεται μια μηχανή αναζήτησης για να βρει και να δείξει τη σελίδα."""

    @classmethod
    def setUpClass(cls):
        cls.meta = build.load_metadata()
        cls.site = build.write_site(cls.meta)
        cls.base = cls.meta["project"]["site_url"]

    def file_of(self, url):
        path = url.removeprefix(self.base)
        return self.site / (path + "index.html" if path == "" or path.endswith("/") else path)

    def test_every_sitemap_page_describes_itself(self):
        import re
        urls = re.findall(r"<loc>(.+?)</loc>", (self.site / "sitemap.xml").read_text(encoding="utf-8"))
        self.assertGreater(len(urls), 8)
        for url in urls:
            page = self.file_of(url).read_text(encoding="utf-8")
            with self.subTest(url=url):
                self.assertEqual(re.findall(r'rel="canonical" href="(.+?)"', page), [url])
                self.assertEqual(page.count('name="description"'), 1)
                self.assertTrue(self.file_of(re.search(r'og:image" content="(.+?)"', page).group(1)).exists())
                json.loads(re.search(r'(?s)application/ld\+json">(.+?)</script>', page).group(1))
                for alt in re.findall(r'hreflang="[a-z-]+" href="(https.+?)"', page):
                    self.assertTrue(self.file_of(alt).exists(), alt)

    def test_local_links_of_generated_pages_exist(self):
        import re
        for rel in ["index.html", *build.render_pages(self.meta)]:
            page = self.site / rel
            for link in re.findall(r'(?:href|src)="([^":#]+)"', page.read_text(encoding="utf-8")):
                target = page.parent / link
                self.assertTrue((target / "index.html" if link.endswith("/") else target).exists(), f"{rel} → {link}")

    def test_english_button_carries_the_same_protocol(self):
        el, en = (build.one_click_text(self.meta, h) for h in ("header.md", "header.en.md"))
        self.assertIn("in English", en)
        self.assertEqual(el.split("\n---\n", 1)[1], en.split("\n---\n", 1)[1])


if __name__ == "__main__":
    unittest.main()
