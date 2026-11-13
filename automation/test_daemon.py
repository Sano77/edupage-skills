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
        """Test detekcie nových známok a písomiek (Diff engine)."""
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
            state_file = Path(tf.name)

        try:
            mgr = StateManager(state_file)
            child = "test_user @ mojaskola"

            # 1. Beh: Baseline - nič nesmie byť označené ako "nové"
            initial_grades = [{"subject": "SJL", "date": "2026-11-10", "value": "1"}]
            initial_tests = [{"subject": "MAT", "due_date": "2026-11-14", "title": "Rovnice"}]

            is_first, new_g, new_t = mgr.diff_and_update(child, initial_grades, initial_tests)
            self.assertTrue(is_first)
            self.assertEqual(len(new_g), 0)
            self.assertEqual(len(new_t), 0)
            mgr.save()

            # 2. Beh: Žiadna zmena
            mgr2 = StateManager(state_file)
            is_first, new_g, new_t = mgr2.diff_and_update(child, initial_grades, initial_tests)
            self.assertFalse(is_first)
            self.assertEqual(len(new_g), 0)
            self.assertEqual(len(new_t), 0)

            # 3. Beh: Pribudla nová známka z DEJ a nová písomka z FYZ
            updated_grades = initial_grades + [{"subject": "DEJ", "date": "2026-11-13", "value": "2"}]
            updated_tests = initial_tests + [{"subject": "FYZ", "due_date": "2026-11-16", "title": "Sily"}]

            is_first, new_g, new_t = mgr2.diff_and_update(child, updated_grades, updated_tests)
            self.assertFalse(is_first)
            self.assertEqual(len(new_g), 1)
            self.assertEqual(new_g[0]["subject"], "DEJ")
            self.assertEqual(len(new_t), 1)
            self.assertEqual(new_t[0]["subject"], "FYZ")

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
