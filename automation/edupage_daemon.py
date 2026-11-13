#!/usr/bin/env python3
"""
EduPage Headless Engine & Monitor
---------------------------------
Autonómny CLI skript pre čítanie a monitorovanie EduPage konta cez API.
Nevyžaduje spustený prehliadač ani Claude in Chrome.

Podporované príkazy:
  --check       (predvolené) Skontroluje nové známky a písomky, porovná so stavom a vypíše diff do konzoly.
  --summary     Vypíše kompletný prehľad (najbližšie písomky, rozvrh, úlohy, známky).
  --ics         Vygeneruje iCalendar súbor (edupage-events.ics) s blížiacimi sa písomkami.
  --dry-run     Vykoná kontrolu, ale neuloží zmeny do stavového súboru.
  --state-file  Cesta k JSON súboru so stavom (predvolené: edupage-notify-state.json).
"""

import os
import sys
import re
import json
import getpass
import argparse
from datetime import datetime, date, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

def extract_subdomain(url_or_subdomain: str) -> str:
    """Extrahuje subdoménu z plnej URL alebo vráti zadaný reťazec."""
    if not url_or_subdomain:
        return ""
    val = url_or_subdomain.strip()
    if not val.startswith("http://") and not val.startswith("https://") and "/" in val:
        val = "https://" + val
    if val.startswith("http://") or val.startswith("https://"):
        parsed = urlparse(val)
        host = parsed.netloc or parsed.path
        # Odstranenie portu ak existuje
        host = host.split(":")[0]
        # Napr. skola.edupage.org -> skola
        parts = host.split(".")
        if "edupage" in parts:
            idx = parts.index("edupage")
            if idx > 0:
                return parts[idx - 1]
        return parts[0]
    # Ak bola zadana priamo napr. s koncovkou edupage.org
    if ".edupage.org" in val:
        return val.replace(".edupage.org", "").split(".")[-1]
    return val

# Načítanie .env premenných ak existujú
def load_env(env_path: Path):
    if not env_path.exists():
        return
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip("\"'")
                if k not in os.environ:
                    os.environ[k] = v
    except Exception as e:
        print(f"⚠️ Varovanie: Nepodarilo sa načítať .env: {e}", file=sys.stderr)


class EdupageClient:
    """Wrapper okolo edupage-api s fallbackom pre prípadné chýbajúce závislosti."""
    def __init__(self, username, password, subdomain):
        self.username = username
        self.password = password
        self.subdomain = subdomain
        self.session = None

    def connect(self):
        try:
            from edupage_api import Edupage
        except ImportError:
            raise RuntimeError(
                "Knižnica 'edupage-api' nie je nainštalovaná.\n"
                "Nainštalujte ju príkazom: pip install edupage-api python-dotenv"
            )

        self.session = Edupage()
        self.session.login(self.username, self.password, self.subdomain)
        return self.session

    EXAM_TYPES = {"sexam", "exam", "testing"}

    def _subject_name(self, pid):
        if not pid:
            return ""
        try:
            from edupage_api.dbi import DbiHelper
            return DbiHelper(self.session).fetch_subject_name(int(pid)) or str(pid)
        except Exception:
            return str(pid)

    def _read_grades(self):
        """Číta známky zo surových dát.

        edupage_api.Grades.get_grades() na tomto konte padá: 'udalostid' je v JSON
        číslo, ale kľúče vsetkyUdalosti['edupage'] sú reťazce, takže lookup vráti
        None a parser spadne na .get('p_meno'). Preto si dáta spracujeme sami.
        """
        from edupage_api.grades import Grades
        gd = Grades(self.session)._Grades__get_grade_data()
        events = (gd.get("vsetkyUdalosti") or {}).get("edupage") or {}
        out = []
        for g in gd.get("vsetkyZnamky") or []:
            ev = events.get(str(g.get("udalostid"))) or {}
            out.append({
                "subject": self._subject_name(g.get("predmetid")),
                "date": (g.get("datum") or "")[:10],
                "value": g.get("data"),
                "title": ev.get("p_meno") or "",
                "signed_by_parent": bool(g.get("podpisane_rodic")),
            })
        return out

    def _read_tests(self):
        """Písomky a skúšania z timeline: EventType.EVENT s typ sexam/exam/testing."""
        out = []
        for n in self.session.get_notifications() or []:
            if not str(getattr(n, "event_type", "")).endswith("EVENT"):
                continue
            ad = n.additional_data if isinstance(n.additional_data, dict) else {}
            if ad.get("typ") not in self.EXAM_TYPES:
                continue
            when = n.event_time.date().isoformat() if n.event_time else (ad.get("dateto") or "")
            out.append({
                "subject": self._subject_name(ad.get("subjectid")),
                "due_date": when,
                "date": when,
                "title": (ad.get("name") or (n.text or "")).strip(),
            })
        return out

    def _read_timetable(self, day):
        """Rozvrh na daný deň.

        Rodičovské konto vlastný rozvrh nemá — edupage-api to rieši cez
        switch_to_child(). Po načítaní sa prepneme späť na rodiča, aby to
        neovplyvnilo ďalšie volania.
        """
        data = getattr(self.session, "data", None) or {}
        child_ids = data.get("parentStudentids") or []
        is_parent = "Rodic" in str(self.session.get_user_id() or "")

        if is_parent and child_ids:
            self.session.switch_to_child(child_ids[0])
            try:
                return self.session.get_my_timetable(day)
            finally:
                # switch_to_parent() v edupage-api 0.13.3 skladá rid bez role
                # ("edupage;{subdomain};{username}" namiesto "...;rodic"),
                # EduPage ho odmietne a metóda hodí UnknownServerError bez
                # textu. Rozvrh je posledné čítanie, takže návrat na rodiča
                # nie je kritický — zlyhanie nesmie zhodiť už načítané dáta.
                try:
                    self.session.switch_to_parent()
                except Exception as e:
                    print(
                        f"\u26a0\ufe0f N\u00e1vrat na rodi\u010dovsk\u00e9 konto zlyhal ({e!r}), "
                        "pokra\u010dujem.",
                        file=sys.stderr,
                    )

        return self.session.get_my_timetable(day)

    def fetch_data(self):
        """Získa známky, písomky a úlohy cez API."""
        if not self.session:
            self.connect()

        grades = []
        tests = []
        homework = []
        timetable = None

        # 1. Známky
        try:
            grades = self._read_grades()
        except Exception as e:
            print(f"⚠️ Nepodarilo sa načítať známky: {e}", file=sys.stderr)

        # 2. Písomky a testy
        try:
            homework = self._read_tests()
        except Exception as e:
            print(f"⚠️ Nepodarilo sa načítať testy: {e}", file=sys.stderr)

        # 3. Rozvrh na dnes
        try:
            timetable = self._read_timetable(date.today())
        except Exception as e:
            print(f"\u26a0\ufe0f Nepodarilo sa na\u010d\u00edta\u0165 rozvrh: {e}", file=sys.stderr)
            timetable = None

        return {
            "grades": grades,
            "homework": homework,
            "timetable": timetable
        }


class StateManager:
    """Správa stavu edupage-notify-state.json kompatibilná so špecifikáciou edupage-notify."""
    def __init__(self, filepath: Path):
        self.filepath = filepath
        self.state = self._load()

    def _load(self):
        if not self.filepath.exists():
            return {"children": {}}
        try:
            with open(self.filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {"children": {}}

    def save(self):
        try:
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(self.state, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Chyba pri ukladaní stavu: {e}", file=sys.stderr)

    def diff_and_update(self, child_key: str, current_grades: list, current_tests: list):
        """
        Vypočíta zmeny (nové známky, nové testy).
        Formát záznamov:
          grade: 'Predmet|Dátum|Hodnota'
          test:  'Predmet|Dátum|Názov'
        """
        is_first_run = child_key not in self.state["children"]
        prev_data = self.state["children"].get(child_key, {"grades": [], "tests": []})

        prev_grades = set(prev_data.get("grades", []))
        prev_tests = set(prev_data.get("tests", []))

        curr_grade_keys = [self._format_grade_key(g) for g in current_grades]
        curr_test_keys = [self._format_test_key(t) for t in current_tests]

        if is_first_run:
            new_grades = []
            new_tests = []
        else:
            new_grades = [g for g, k in zip(current_grades, curr_grade_keys) if k not in prev_grades]
            new_tests = [t for t, k in zip(current_tests, curr_test_keys) if k not in prev_tests]

        # Aktualizácia vnútornej štruktúry
        self.state["children"][child_key] = {
            "grades": curr_grade_keys,
            "tests": curr_test_keys,
            "lastChecked": datetime.now().isoformat()
        }

        return is_first_run, new_grades, new_tests

    @staticmethod
    def _format_grade_key(grade):
        if isinstance(grade, dict):
            subj = grade.get("subject", "Neznámy")
            dt = grade.get("date", "")
            val = grade.get("value", "")
            return f"{subj}|{dt}|{val}"
        # Objekt z edupage-api
        subj = getattr(grade, "subject", "")
        dt = getattr(grade, "date", "")
        val = getattr(grade, "grade", getattr(grade, "value", ""))
        return f"{subj}|{dt}|{val}"

    @staticmethod
    def _format_test_key(test):
        if isinstance(test, dict):
            subj = test.get("subject", "Neznámy")
            dt = test.get("date", test.get("due_date", ""))
            top = test.get("title", test.get("topic", ""))
            return f"{subj}|{dt}|{top}"
        subj = getattr(test, "subject", "")
        dt = getattr(test, "due_date", getattr(test, "date", ""))
        top = getattr(test, "title", getattr(test, "topic", ""))
        return f"{subj}|{dt}|{top}"


# Jazykové preklady pre konzolové výstupy (SK / EN)
MESSAGES = {
    "sk": {
        "title_notify": "🔔 EduPage – {date}",
        "first_run": "ℹ️ Sledovanie nastavené, počiatočný stav bol úspešne uložený.",
        "next_test": "📌 Najbližšia písomka / úloha: {test}",
        "nothing_new": "nič nové",
        "new_grade": "🆕 Nová známka: {subject} {value} ({date})",
        "new_grade_t": "🆕 Nová známka: {subject} {value} – {title} ({date})",
        "new_test": "🆕 Nový test / DÚ: {subject} – {title} ({date})",
        "title_summary": "📚 EduPage Súhrn – {date}",
        "section_hw": "📝 Písomky a domáce úlohy:",
        "no_hw": "  (žiadne nadchádzajúce úlohy)",
        "due": "termín",
        "section_tt": "🗓️ Rozvrh dnes:",
        "no_tt": "  (rozvrh nie je k dispozícii)",
        "tt_err": "  (údaje rozvrhu sa nepodarilo formátovať)",
        "section_grades": "📊 Posledné známky (spolu {count} záznamov):",
        "classroom": "učebňa",
        "cal_created": "📅 Kalendár úspešne vygenerovaný: {path}",
        "err_no_creds": "❌ Chyba: Chýbajú prihlasovacie údaje alebo URL školy!",
        "err_conn": "❌ Chyba pripojenia k EduPage: {err}",
        "setup_title": "🔧 EduPage Headless Setup (prvé spustenie):",
        "prompt_url": "Zadajte URL školy (napr. https://mojaskola.edupage.org alebo subdoménu): ",
        "prompt_user": "Zadajte EduPage prihlasovacie meno (email): ",
        "prompt_pass": "Zadajte EduPage heslo (zostane skryté): ",
        "prompt_save": "Chcete tieto údaje bezpečne uložiť do {filename}? [Y/n]: ",
        "saved_ok": "✅ Údaje boli bezpečne uložené do {path}.",
    },
    "en": {
        "title_notify": "🔔 EduPage – {date}",
        "first_run": "ℹ️ Watch setup complete, baseline state saved.",
        "next_test": "📌 Next upcoming test / homework: {test}",
        "nothing_new": "nothing new",
        "new_grade": "🆕 New grade: {subject} {value} ({date})",
        "new_grade_t": "🆕 New grade: {subject} {value} – {title} ({date})",
        "new_test": "🆕 New test / homework: {subject} – {title} ({date})",
        "title_summary": "📚 EduPage Summary – {date}",
        "section_hw": "📝 Tests and homework:",
        "no_hw": "  (no upcoming tasks)",
        "due": "due",
        "section_tt": "🗓️ Today's timetable:",
        "no_tt": "  (timetable not available)",
        "tt_err": "  (failed to parse timetable data)",
        "section_grades": "📊 Recent grades (total {count} records):",
        "classroom": "room",
        "cal_created": "📅 Calendar successfully generated: {path}",
        "err_no_creds": "❌ Error: Missing credentials or school URL!",
        "err_conn": "❌ Connection error to EduPage: {err}",
        "setup_title": "🔧 EduPage Headless Setup (first run):",
        "prompt_url": "Enter school URL (e.g. https://mojaskola.edupage.org or subdomain): ",
        "prompt_user": "Enter EduPage username (email): ",
        "prompt_pass": "Enter EduPage password (hidden): ",
        "prompt_save": "Do you want to safely save credentials into {filename}? [Y/n]: ",
        "saved_ok": "✅ Credentials safely saved to {path}.",
    }
}

def get_text(key: str, lang: str = "sk", **kwargs) -> str:
    lang = lang.lower() if lang else "sk"
    if lang not in MESSAGES:
        lang = "en" if lang.startswith("en") else "sk"
    template = MESSAGES.get(lang, MESSAGES["sk"]).get(key, MESSAGES["sk"].get(key, ""))
    return template.format(**kwargs) if kwargs else template


def generate_ics(tests: list, output_path: Path, lang: str = "sk"):
    """Vygeneruje štandardný .ics súbor s blížiacimi sa testami a úlohami."""
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//EduPage Headless Engine//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH"
    ]
    for idx, item in enumerate(tests):
        title = item.get("title") if isinstance(item, dict) else getattr(item, "title", "Test")
        subject = item.get("subject") if isinstance(item, dict) else getattr(item, "subject", "School")
        dt = item.get("due_date", item.get("date")) if isinstance(item, dict) else getattr(item, "due_date", getattr(item, "date", None))
        
        if not dt:
            continue

        dt_str = str(dt).replace("-", "")[:8]
        desc = f"Písomka / úloha: {subject}" if lang == "sk" else f"Test / homework: {subject}"
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:edupage-test-{idx}-{dt_str}@local",
            f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
            f"DTSTART;VALUE=DATE:{dt_str}",
            f"SUMMARY:📝 {subject}: {title}",
            f"DESCRIPTION:{desc}",
            "STATUS:CONFIRMED",
            "END:VEVENT"
        ])
    lines.append("END:VCALENDAR")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\r\n".join(lines) + "\r\n")
    print(get_text("cal_created", lang, path=output_path))


def _test_date(t) -> str:
    """Dátum testu ako YYYY-MM-DD; neznámy dátum ide na koniec zoznamu."""
    if isinstance(t, dict):
        return t.get("due_date") or t.get("date") or "9999-12-31"
    return getattr(t, "due_date", None) or getattr(t, "date", None) or "9999-12-31"


def _test_label(t) -> str:
    subj = t.get("subject") if isinstance(t, dict) else getattr(t, "subject", "")
    top = t.get("title") if isinstance(t, dict) else getattr(t, "title", "")
    return f"{subj} – {top} ({_test_date(t)})".strip(" –")


def _urgency(date_str: str) -> str:
    """🔴 dnes/zajtra, 🟡 do 7 dní, inak bez označenia."""
    try:
        delta = (date.fromisoformat(date_str) - date.today()).days
    except Exception:
        return ""
    if 0 <= delta <= 1:
        return "🔴 "
    if 1 < delta <= 7:
        return "🟡 "
    return ""


def print_console_notification(child_name: str, school: str, is_first: bool, new_grades: list, new_tests: list, silent_no_change: bool, lang: str = "sk"):
    """Vypíše prehľadnú notifikáciu v štýle edupage-notify do konzoly."""
    today_str = date.today().strftime("%d.%m.%Y")
    
    if is_first:
        print("\n" + get_text("title_notify", lang, date=today_str))
        print(f"👤 {child_name} – {school}")
        print(get_text("first_run", lang))
        if new_tests:
            najblizsi = min(new_tests, key=_test_date)
            print(get_text("next_test", lang, test=_test_label(najblizsi)))
        return

    if not new_grades and not new_tests:
        if not silent_no_change:
            print("\n" + get_text("title_notify", lang, date=today_str))
            print(f"👤 {child_name} – {school}")
            print(get_text("nothing_new", lang))
        return

    print("\n" + get_text("title_notify", lang, date=today_str))
    print(f"👤 {child_name} – {school}")

    # Testy idú navrchu — pri nich sa rodič potrebuje zariadiť.
    for t in sorted(new_tests, key=_test_date):
        subj = t.get("subject") if isinstance(t, dict) else getattr(t, "subject", "")
        top = t.get("title") if isinstance(t, dict) else getattr(t, "title", getattr(t, "topic", ""))
        dt = _test_date(t)
        znak = _urgency(dt)
        riadok = get_text("new_test", lang, subject=subj, title=top, date=dt)
        # pri 🔴/🟡 je 🆕 navyše — naliehavosť už hovorí, že je to nové
        print(znak + riadok.removeprefix("🆕 ") if znak else riadok)

    for g in new_grades:
        subj = g.get("subject") if isinstance(g, dict) else getattr(g, "subject", "")
        val = g.get("value") if isinstance(g, dict) else getattr(g, "grade", getattr(g, "value", ""))
        dt = g.get("date") if isinstance(g, dict) else getattr(g, "date", "")
        top = g.get("title") if isinstance(g, dict) else getattr(g, "title", "")
        key = "new_grade_t" if top else "new_grade"
        print(get_text(key, lang, subject=subj, value=val, date=dt, title=top))


def print_summary(data: dict, child_name: str, school: str, lang: str = "sk"):
    """Vypíše celkový súhrn účtu."""
    today_str = date.today().strftime("%d.%m.%Y")
    print("\n" + get_text("title_summary", lang, date=today_str))
    print(f"👤 {child_name} – {school}\n")

    # Písomky / DÚ
    homework = data.get("homework", [])
    print(get_text("section_hw", lang))
    if not homework:
        print(get_text("no_hw", lang))
    else:
        for hw in homework:
            subj = hw.get("subject") if isinstance(hw, dict) else getattr(hw, "subject", "")
            title = hw.get("title") if isinstance(hw, dict) else getattr(hw, "title", "")
            due = hw.get("due_date") if isinstance(hw, dict) else getattr(hw, "due_date", "")
            due_label = get_text("due", lang)
            print(f"  • {subj}: {title} ({due_label}: {due})")

    # Rozvrh
    print("\n" + get_text("section_tt", lang))
    tt = data.get("timetable")
    if not tt:
        print(get_text("no_tt", lang))
    else:
        try:
            room_label = get_text("classroom", lang)
            for lesson in tt.lessons:
                start = lesson.start_time.strftime("%H:%M") if lesson.start_time else "?"
                end = lesson.end_time.strftime("%H:%M") if lesson.end_time else "?"
                subj = getattr(lesson.subject, "name", None) or "\u2014"
                rooms = ", ".join(
                    r.name for r in (lesson.classrooms or []) if getattr(r, "name", None)
                )
                room = f" ({room_label} {rooms})" if rooms else ""
                note = " \u274c zru\u0161en\u00e1" if lesson.is_cancelled else ""
                print(f"  {start} - {end}: {subj}{room}{note}")
        except Exception as e:
            print(get_text("tt_err", lang) + f" [{e}]")

    # Známky
    grades = data.get("grades", [])
    print("\n" + get_text("section_grades", lang, count=len(grades)))
    for g in grades[:5]:
        subj = g.get("subject") if isinstance(g, dict) else getattr(g, "subject", "")
        val = g.get("value") if isinstance(g, dict) else getattr(g, "grade", getattr(g, "value", ""))
        dt = g.get("date") if isinstance(g, dict) else getattr(g, "date", "")
        print(f"  • {subj}: {val} ({dt})")


def main():
    parser = argparse.ArgumentParser(description="EduPage Headless Engine & Monitor")
    parser.add_argument("--url", default=None, help="Celá URL školy (napr. https://mojaskola.edupage.org) alebo subdoména")
    parser.add_argument("--subdomain", default=None, help="Subdoména školy (napr. mojaskola)")
    parser.add_argument("--username", default=None, help="Prihlasovacie meno (alebo cez EDUPAGE_USERNAME)")
    parser.add_argument("--password", default=None, help="Heslo (alebo cez EDUPAGE_PASSWORD)")
    parser.add_argument("--lang", default=None, choices=["sk", "en"], help="Jazyk výstupu (sk / en)")
    parser.add_argument("--check", action="store_true", help="Skontroluje nové známky/písomky a vypíše zmeny")
    parser.add_argument("--summary", action="store_true", help="Vypíše kompletný súhrn")
    parser.add_argument("--ics", action="store_true", help="Vygeneruje kalendár edupage-events.ics")
    parser.add_argument("--dry-run", action="store_true", help="Neukladá aktualizovaný stav do JSON")
    parser.add_argument("--state-file", default=None, help="Cesta k stavovému súboru")
    parser.add_argument("--env-file", default=None, help="Cesta k .env súboru")
    args = parser.parse_args()

    # Default mód je --check
    if not args.summary and not args.ics:
        args.check = True

    # 1. Načítanie prostredia
    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent
    env_file = Path(args.env_file) if args.env_file else script_dir / ".env"
    if not env_file.exists():
        env_file = repo_root / ".env"

    load_env(env_file)

    username = args.username or os.environ.get("EDUPAGE_USERNAME")
    password = args.password or os.environ.get("EDUPAGE_PASSWORD")
    
    # Podpora pre --url, --subdomain, EDUPAGE_URL aj EDUPAGE_SUBDOMAIN
    raw_target = args.url or args.subdomain or os.environ.get("EDUPAGE_URL") or os.environ.get("EDUPAGE_SUBDOMAIN")
    subdomain = extract_subdomain(raw_target) if raw_target else None

    silent_no_change = os.environ.get("SILENT_NO_CHANGE", "false").lower() in ("true", "1", "yes")

    # Jazyk výstupu (predvolené SK alebo z prostredia/CLI)
    lang = (args.lang or os.environ.get("EDUPAGE_LANG") or "sk").lower()
    if lang not in ("sk", "en"):
        lang = "en" if lang.startswith("en") else "sk"

    # Interaktívne vyžiadanie chýbajúcich údajov, ak je skript spustený v termináli (tty)
    if sys.stdin.isatty() and (not username or not password or not subdomain):
        print(get_text("setup_title", lang))
        if not subdomain:
            prompt_url = input(get_text("prompt_url", lang)).strip()
            subdomain = extract_subdomain(prompt_url)
        if not username:
            username = input(get_text("prompt_user", lang)).strip()
        if not password:
            password = getpass.getpass(get_text("prompt_pass", lang)).strip()

        # Možnosť uložiť do .env
        if username and password and subdomain:
            save_ans = input(get_text("prompt_save", lang, filename=env_file.name)).strip().lower()
            if save_ans in ("", "y", "yes", "ano"):
                target_env = env_file if env_file.parent.exists() else (repo_root / ".env")
                try:
                    with open(target_env, "w", encoding="utf-8") as f:
                        f.write(f"# EduPage Credentials\n")
                        f.write(f"EDUPAGE_USERNAME={username}\n")
                        f.write(f"EDUPAGE_PASSWORD={password}\n")
                        f.write(f"EDUPAGE_URL=https://{subdomain}.edupage.org\n")
                        f.write(f"EDUPAGE_LANG={lang}\n")
                        f.write(f"SILENT_NO_CHANGE=false\n")
                    # Nastavenie bezpecnych prav len pre vlastnika na Unix/macOS systémoch
                    if os.name != "nt":
                        try:
                            os.chmod(target_env, 0o600)
                        except OSError:
                            pass
                    print(get_text("saved_ok", lang, path=target_env))
                except Exception as e:
                    print(f"⚠️ Error saving .env: {e}", file=sys.stderr)

    if not username or not password or not subdomain:
        print(get_text("err_no_creds", lang), file=sys.stderr)
        print("Zadajte ich cez prepínače (--url, --username, --password) alebo v .env súbore:", file=sys.stderr)
        print("  EDUPAGE_USERNAME=...\n  EDUPAGE_PASSWORD=...\n  EDUPAGE_URL=https://mojaskola.edupage.org", file=sys.stderr)
        sys.exit(1)

    # 2. Inicializácia klienta a zber dát
    client = EdupageClient(username, password, subdomain)
    try:
        data = client.fetch_data()
    except Exception as e:
        print(get_text("err_conn", lang, err=e), file=sys.stderr)
        sys.exit(1)

    child_key = f"{username} @ {subdomain}"

    # 3. Akcia --summary
    if args.summary:
        print_summary(data, username, f"{subdomain}.edupage.org", lang=lang)

    # 4. Akcia --ics
    if args.ics:
        ics_path = repo_root / "edupage-events.ics"
        generate_ics(data.get("homework", []), ics_path, lang=lang)

    # 5. Akcia --check (Diff a Notifikácia do konzoly)
    if args.check:
        state_path = Path(args.state_file) if args.state_file else (repo_root / "edupage-notify-state.json")
        manager = StateManager(state_path)

        is_first, new_grades, new_tests = manager.diff_and_update(
            child_key=child_key,
            current_grades=data.get("grades", []),
            current_tests=data.get("homework", [])
        )

        print_console_notification(
            child_name=username,
            school=f"{subdomain}.edupage.org",
            is_first=is_first,
            new_grades=new_grades,
            new_tests=new_tests,
            silent_no_change=silent_no_change,
            lang=lang
        )

        if not args.dry_run:
            manager.save()


if __name__ == "__main__":
    main()
