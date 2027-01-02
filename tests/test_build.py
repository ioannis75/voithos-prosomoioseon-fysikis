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
        # Ύλη ψάχνει μόνο όταν η προσομοίωση είναι για σχολικό μάθημα.
        self.assertIn("Μόνο για σχολικό μάθημα", text)
        self.assertIn("Σε κάθε άλλη χρήση μην αναφέρεις ύλη", text)
        # Πάνω από 10.000 χαρακτήρες το ChatGPT κάνει την επικόλληση συνημμένο, ακόμη κι αν μετρηθεί διπλή η αλλαγή γραμμής.
        self.assertLess(len(text) + text.count("\n"), 10_000)
        self.assertEqual(text.count(build.load_metadata()["project"]["feedback_form_short"]), 1)
        self.assertNotIn("{", text)

    def test_main_llms_listed(self):
        page = build.render_site(build.load_metadata())
        for name in ("ChatGPT", "Claude", "Gemini"):
            self.assertIn(f'data-llm="{name}"', page)
            self.assertIn(f'data-ph="{name}"', page)
            self.assertIn(f'data-get="{name}"', page)

    def test_skill_packages_have_the_shape_each_llm_asks(self):
        """Claude: ένας φάκελος με το όνομα του skill, ή plugin με .claude-plugin/ στη ρίζα. Gemini: SKILL.md στη ρίζα."""
        meta = build.load_metadata()
        self.assertIn("SKILL.md", build.pkg_gemini_skill(meta))
        skill = zipfile.ZipFile(build.write_site(meta) / "downloads" / build.reuse_file(meta, "agent-skill")).namelist()
        self.assertEqual([n for n in skill if n.endswith("SKILL.md")], [f'{meta["skill"]["name"]}/SKILL.md'])
        self.assertEqual({n.split("/")[0] for n in skill}, {meta["skill"]["name"]})
        plugin = build.pkg_claude_plugin(meta)
        manifest = json.loads(plugin[".claude-plugin/plugin.json"])
        self.assertIn(manifest["icon"].removeprefix("./"), plugin)
        self.assertIn(f'skills/{meta["skill"]["name"]}/SKILL.md', plugin)
        # Γράφοντας /ph πρέπει να βρίσκεται.
        self.assertTrue(meta["skill"]["name"].startswith("ph"))

    def test_one_name_everywhere(self):
        """Το ίδιο όνομα σε κάθε πακέτο και σελίδα, και κανένα από τα παλιά. Οι δημιουργοί μέσα σε κάθε skill."""
        meta = build.load_metadata()
        name, title = meta["skill"]["name"], meta["plugin"]["display_name"]
        self.assertEqual(name, meta["plugin"]["name"])
        self.assertEqual(name, title.lower().replace(" ", "-"))
        for text in build.manifests(meta).values():
            self.assertNotRegex(text, r'"displayName": "(?!%s")' % title)
        texts = {"σελίδα": build.render_site(meta), "άλλη σελίδα": build.render_diy(meta), "κουμπί": build.one_click_text(meta)}
        for channel, builder in build.PACKAGES.items():
            files = builder(meta)
            texts[channel] = "\n".join([*files, *(d.decode() for n, d in files.items() if not n.endswith(".png"))])
            if channel == "chatgpt-plugin":  # το εσωτερικό όνομα δεν φαίνεται σε κανέναν
                texts[channel] = texts[channel].replace(f'"name": "{meta["plugin"]["chatgpt_id"]}"', "")
            if any(n.endswith("SKILL.md") for n in files):
                for author in meta["project"]["authors"]:
                    self.assertIn(author, texts[channel], channel)
        # Μία μόνο φορά, στα βήματα του Claude: τι κάνει όποιος βλέπει και το παλιό όνομα δίπλα στο νέο.
        self.assertEqual(texts["σελίδα"].count("physics-simulation-designer"), 1)
        texts["σελίδα"] = texts["σελίδα"].replace("physics-simulation-designer", "")
        for where, text in texts.items():
            with self.subTest(where=where):
                self.assertIn(title, text)
                self.assertNotRegex(text, r"physics-simulation-designer|physics-helper|(?<!ioannis75/)(?<!github\.io/)voithos-prosomoioseon-fysikis")

    def test_new_version_takes_the_place_of_the_old(self):
        """Κανείς δεν σβήνει τον παλιό: ίδιο εσωτερικό όνομα στο ChatGPT, και όλοι μαθαίνουν αν βγήκε νεότερη."""
        import copy
        meta = build.load_metadata()
        for name in ("plugin.json", ".codex-plugin/plugin.json"):
            self.assertEqual(json.loads(build.pkg_chatgpt_plugin(meta)[name])["name"], "voithos-prosomoioseon-fysikis")
        page = (build.write_site(meta) / "ekdosi/index.html").read_text(encoding="utf-8")
        self.assertIn(f'{meta["plugin"]["display_name"]} {meta["version"]}', page)
        url = meta["project"]["site_url"] + "ekdosi/"
        for text in (build.skill_body(meta), build.universal_prompt(meta), build.split_for_custom_gpt(meta)[1]):
            self.assertIn(url, text)
        self.assertNotIn("## Νεότερη έκδοση", build.one_click_text(meta))
        self.assertIn(f'LATEST = "{meta["version"]}"', build.render_site(meta))
        preview = copy.deepcopy(meta)
        preview["project"]["site_url"] += "preview/"
        for render in (build.render_site, build.render_diy):
            self.assertIn("Upload new version", render(meta))
            self.assertIn("Add marketplace", render(meta))
            self.assertNotIn("Add marketplace", render(preview))

    def test_other_site_connects_every_tag(self):
        """LLM hacker DIY: κάθε #ετικέτα έχει σελίδα και κάθε αρχείο που δίνει υπάρχει."""
        import re
        meta = build.load_metadata()
        page, site = build.render_diy(meta), build.write_site(meta)
        ids = re.findall(r'<section id="([^"]+)"', page)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(re.findall(r'href="#([^"]+)"', page)) - set(ids), set())
        for link in set(re.findall(r'href="\.\./([^"]+)"', page)):
            self.assertTrue((site / link).exists(), link)
        self.assertNotRegex(page, r"@@[A-Z_]+@@|<!--@")
        # Η ελληνική σελίδα δεν την αναφέρει.
        for text in (build.render_site(meta), build.render_version(meta)):
            self.assertNotRegex(text, r"(?i)diy|hack")

    def test_counter_only_when_it_has_an_address_and_then_the_page_says_so(self):
        import copy
        meta = copy.deepcopy(build.load_metadata())
        for url in ("", "https://example.test/exec"):
            meta["project"]["counter_url"] = url
            for page, note in ((build.render_site(meta), "χωρίς cookies"), (build.render_diy(meta), "No cookies")):
                self.assertEqual("metritis.js" in page, bool(url))
                self.assertEqual(note in page, bool(url))
                self.assertNotIn("@COUNTER", page)

    def test_qr_opens_the_page_it_is_on(self):
        import copy
        for suffix in ("", "preview/"):
            meta = copy.deepcopy(build.load_metadata())
            meta["project"]["site_url"] += suffix
            svg = (build.write_site(meta) / "qr.svg").read_text(encoding="utf-8")
            self.assertIn(f'<title>{meta["project"]["site_url"]}</title>', svg)

    def test_second_calculation_only_when_asked(self):
        """Ο αυτόματος αυτοέλεγχος βγήκε, γιατί καθυστερούσε την παράδοση."""
        meta = build.load_metadata()
        for text in (build.skill_body(meta), build.one_click_text(meta), build.universal_prompt(meta), build.custom_gpt_instructions(meta), build.render_site(meta)):
            self.assertNotRegex(text, "(?i)αυτοέλεγχ|τρεις τιμές")
        steps = build.reference(meta, "quality-checklist.md").split("## Όταν ζητηθεί έλεγχος\n")[1]
        self.assertTrue(steps.startswith("Μόνο αν το ζητήσει ο χρήστης"))
        self.assertIn("Σημεία ελέγχου βάλε μόνο αν τα ζητήσει ο χρήστης", build.reference(meta, "eidi-xrisis.md"))


class CanBeShared(unittest.TestCase):
    def test_every_sitemap_page_describes_itself(self):
        """Κάθε σελίδα του sitemap υπάρχει και έχει περιγραφή, διεύθυνση και εικόνα κοινοποίησης."""
        import re
        meta = build.load_metadata()
        site, base = build.write_site(meta), meta["project"]["site_url"]
        local = lambda url: site / url.removeprefix(base)
        urls = re.findall(r"<loc>(.+?)</loc>", (site / "sitemap.xml").read_text(encoding="utf-8"))
        self.assertEqual(len(urls), 1 + len(build.listed_examples()))
        for url in urls:
            with self.subTest(url=url):
                page = (local(url) / "index.html").read_text(encoding="utf-8")
                self.assertEqual(re.findall(r'rel="canonical" href="(.+?)"', page), [url])
                self.assertEqual(page.count('name="description"'), 1)
                self.assertTrue(local(re.search(r'og:image" content="(.+?)"', page).group(1)).is_file())


if __name__ == "__main__":
    unittest.main()
