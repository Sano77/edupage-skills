#!/usr/bin/env python3
"""Denná kontrola EduPage pre obe deti, s e-mailom keď niečo pribudne.

Spustí edupage_daemon.py --check pre každé dieťa zvlášť (vlastná
subdoména, vlastný stavový súbor) a výsledky pošle e-mailom. Keď nie je
nič nové, nepošle nič — ale zlyhanie pošle vždy, aby sa nestalo, že
kontrola ticho nebeží týždne.
"""
import html
import json
import os
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

try:  # .env potrebujeme aj tu, nielen v daemone — kvôli menu v hlavičke
    from dotenv import load_dotenv
    load_dotenv(REPO / ".env")
except Exception:
    pass
PYBIN = REPO / ".venv" / "bin" / "python"
DAEMON = REPO / "automation" / "edupage_daemon.py"

CONFIG = Path(__file__).resolve().parent / "children.json"

if not CONFIG.exists():
    sys.exit(
        f"Chýba {CONFIG}.\n"
        f"Skopíruj {CONFIG.with_name('children.example.json')} a vyplň svoje údaje.\n"
        "Súbor je v .gitignore, takže sa nedostane do repozitára."
    )

_cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
SMTP = Path(_cfg["smtp_script"]).expanduser()
PRIJEMCA = _cfg["recipient"]
DETI = [
    (d["name"], d.get("class", ""), d["url"], d.get("state_file") or f"state-{d['name']}.json")
    for d in _cfg["children"]
]


def skontroluj(url: str, state: str, trieda: str = ""):
    """Vráti (vystup, chyba). Chyba je None, keď beh prešiel."""
    env = dict(os.environ, SILENT_NO_CHANGE="true")
    try:
        r = subprocess.run(
            [str(PYBIN), str(DAEMON), "--check",
             "--url", url, "--state-file", str(REPO / state),
             *(["--class", trieda] if trieda else [])],
            capture_output=True, text=True, env=env, cwd=str(REPO), timeout=180,
        )
    except subprocess.TimeoutExpired:
        return "", "beh trval viac ako 180 s a bol ukončený"
    except Exception as e:
        return "", f"skript sa nepodarilo spustiť: {e!r}"

    if r.returncode != 0:
        detail = (r.stderr or r.stdout or "").strip() or f"návratový kód {r.returncode}"
        return "", detail
    return r.stdout.strip(), None


def posli(predmet: str, telo: str) -> int:
    """Pošle e-mail. Vráti návratový kód send_smtp_to.py."""
    riadky = "\n".join(
        f"<div>{html.escape(x) or '&nbsp;'}</div>" for x in telo.splitlines()
    )
    doc = (
        '<html><body style="font-family:-apple-system,Segoe UI,sans-serif;'
        'font-size:15px;line-height:1.5">' + riadky + "</body></html>"
    )
    with tempfile.TemporaryDirectory() as d:
        h, t = Path(d) / "body.html", Path(d) / "body.txt"
        h.write_text(doc, encoding="utf-8")
        t.write_text(telo, encoding="utf-8")
        r = subprocess.run(
            ["/usr/bin/python3", str(SMTP), PRIJEMCA, predmet, str(h), str(t)],
            capture_output=True, text=True, timeout=120,
        )
    if r.returncode != 0:
        print("❌ e-mail sa neodoslal: "
              + (r.stderr.strip() or r.stdout.strip() or f"kód {r.returncode}"),
              file=sys.stderr)
    else:
        print(f"✉️  odoslané na {PRIJEMCA}")
    return r.returncode


def main() -> int:
    casti, chyby = [], []

    for meno, trieda, url, state in DETI:
        vystup, chyba = skontroluj(url, state, trieda)
        if chyba:
            chyby.append(f"⚠️ {meno} ({trieda}): {chyba}")
            continue
        if vystup:
            # daemon píše do hlavičky prihlasovací e-mail, nie meno dieťaťa
            login = os.environ.get("EDUPAGE_USERNAME")
            if login:
                vystup = vystup.replace(login, f"{meno} ({trieda})")
            casti.append(vystup)

    if not casti and not chyby:
        print("nič nové")
        return 0

    telo = "\n\n".join(chyby + casti)
    print(telo)

    dnes = date.today().strftime("%d.%m.%Y")
    predmet = f"EduPage – {'problém pri kontrole' if chyby else 'novinky'} ({dnes})"
    return posli(predmet, telo)


if __name__ == "__main__":
    sys.exit(main())
