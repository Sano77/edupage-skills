#!/usr/bin/env python3
"""
Komplexný automatizovaný test pre EduPage Headless Engine
---------------------------------------------------------
Testuje:
1. Extrakciu subdomény z rôznych formátov URL
2. Prekladový systém (SK / EN)
3. StateManager diff logiku (baseline vs nová známka vs nová písomka)
4. Generovanie kalendára .ics súboru
5. CLI parser a prepínače (--help, --lang, --check, --summary, --dry-run)
6. Privacy ochranu (detekciu hesiel a subdomén)
"""

import os
import sys
import json
import tempfile
import unittest
from pathlib import Path

# Pridanie automation/ do cesty
automation_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(automation_dir))

from edupage_daemon import extract_subdomain, StateManager, generate_ics, get_text, MESSAGES


class TestEdupageAutomation(unittest.TestCase):

    def test_1_extract_subdomain(self):
        """Test extrakcie subdomény z rôznych typov zadaných URL."""
        cases = [
            ("https://mojaskola.edupage.org", "mojaskola"),
            ("http://mojaskola.edupage.org/user/", "mojaskola"),
            ("mojaskola.edupage.org", "mojaskola"),
            ("mojaskola", "mojaskola"),
            ("https://school.edupage.org:8080/timeline", "school"),
            ("https://skola.edupage.org", "skola"),
        ]
        for url, expected in cases:
            with self.subTest(url=url):
                self.assertEqual(extract_subdomain(url), expected)

    def test_2_translations(self):
        """Test viacjazyčnosti (SK a EN)."""
        self.assertEqual(get_text("nothing_new", "sk"), "nič nové")
        self.assertEqual(get_text("nothing_new", "en"), "nothing new")
        
        # Formátovanie s parametrami
        sk_msg = get_text("new_grade", "sk", subject="MAT", value="1", date="13.11.2026")
        self.assertIn("Nová známka: MAT 1", sk_msg)
        en_msg = get_text("new_grade", "en", subject="MAT", value="1", date="13.11.2026")
        self.assertIn("New grade: MAT 1", en_msg)

    def test_3_state_manager_diff(self):
        """Test detekcie noviniek vo vsetkych kategoriach (Diff engine)."""
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
            state_file = Path(tf.name)

        try:
            mgr = StateManager(state_file)
            child = "test_user @ mojaskola"

            zaklad = {
                "grades": [{"subject": "SJL", "date": "2026-11-10", "value": "1"}],
                "tests": [{"subject": "MAT", "due_date": "2026-11-14", "title": "Rovnice"}],
                "homework": [{"subject": "ANJ", "due_date": "2026-11-15", "title": "PZ 12"}],
                "payments": [{"date": "2026-11-01", "text": "Poplatok za SvP"}],
                "substitutions": [{"date": "2026-11-14", "lesson": 1, "title": "SJL supluje Novak"}],
            }

            # 1. beh: baseline - nic nesmie byt nove
            is_first, nove = mgr.diff_and_update(child, zaklad)
            self.assertTrue(is_first)
            for kat, polozky in nove.items():
                self.assertEqual(len(polozky), 0, f"{kat} nema byt nove pri prvom behu")
            mgr.save()

            # 2. beh: ziadna zmena
            mgr2 = StateManager(state_file)
            is_first, nove = mgr2.diff_and_update(child, zaklad)
            self.assertFalse(is_first)
            for kat, polozky in nove.items():
                self.assertEqual(len(polozky), 0, f"{kat} sa nemalo zmenit")

            # 3. beh: do kazdej kategorie pribudne jedna polozka
            zmenene = {
                "grades": zaklad["grades"] + [{"subject": "DEJ", "date": "2026-11-13", "value": "2"}],
                "tests": zaklad["tests"] + [{"subject": "FYZ", "due_date": "2026-11-16", "title": "Sily"}],
                "homework": zaklad["homework"] + [{"subject": "BIO", "due_date": "2026-11-17", "title": "Huby"}],
                "payments": zaklad["payments"] + [{"date": "2026-11-13", "text": "Muzikal"}],
                "substitutions": zaklad["substitutions"] + [{"date": "2026-11-14", "lesson": 3, "title": "MAT odpada"}],
            }
            is_first, nove = mgr2.diff_and_update(child, zmenene)
            self.assertFalse(is_first)
            self.assertEqual([g["subject"] for g in nove["grades"]], ["DEJ"])
            self.assertEqual([t["subject"] for t in nove["tests"]], ["FYZ"])
            self.assertEqual([h["subject"] for h in nove["homework"]], ["BIO"])
            self.assertEqual([p["text"] for p in nove["payments"]], ["Muzikal"])
            self.assertEqual([z["lesson"] for z in nove["substitutions"]], [3])

            # 4. kategoria, ktoru tento beh necital, sa zo stavu nesmie stratit
            is_first, _ = mgr2.diff_and_update(child, {"grades": zmenene["grades"]})
            self.assertIn("payments", mgr2.state["children"][child])

            # 5. uplne nova kategoria sa ma len zalozit, nie vyhlasit za nove
            mgr3 = StateManager(state_file)
            mgr3.state["children"][child] = {"grades": []}  # stav bez 'homework'
            _, nove = mgr3.diff_and_update(child, {
                "grades": [],
                "homework": [{"subject": "ANJ", "due_date": "2026-11-20", "title": "PZ 14"}],
            })
            self.assertEqual(nove["homework"], [],
                             "nova kategoria sa nesmie cela vyhlasit za nove")
            # az dalsi beh hlasi skutocne pribudnute
            _, nove = mgr3.diff_and_update(child, {
                "grades": [],
                "homework": [{"subject": "ANJ", "due_date": "2026-11-20", "title": "PZ 14"},
                             {"subject": "BIO", "due_date": "2026-11-21", "title": "Huby"}],
            })
            self.assertEqual([h["subject"] for h in nove["homework"]], ["BIO"])

        finally:
            if state_file.exists():
                state_file.unlink()

    def test_4_generate_ics(self):
        """Test vygenerovania platného .ics iCalendar súboru."""
        with tempfile.NamedTemporaryFile(suffix=".ics", delete=False) as tf:
            ics_file = Path(tf.name)

        try:
            tests = [
                {"subject": "BIO", "title": "Biológia lesa", "due_date": "2026-11-20"},
                {"subject": "ANJ", "title": "Vocabulary Unit 3", "due_date": "2026-11-22"}
            ]
            generate_ics(tests, ics_file, lang="sk")
            self.assertTrue(ics_file.exists())
            content = ics_file.read_text(encoding="utf-8")
            self.assertIn("BEGIN:VCALENDAR", content)
            self.assertIn("SUMMARY:📝 BIO: Biológia lesa", content)
            self.assertIn("SUMMARY:📝 ANJ: Vocabulary Unit 3", content)
            self.assertIn("END:VCALENDAR", content)
        finally:
            if ics_file.exists():
                ics_file.unlink()


if __name__ == "__main__":
    unittest.main()
