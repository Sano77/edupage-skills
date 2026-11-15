<p align="center">
  <img src="plugins/edupage/assets/icon.png" alt="EduPage Assistent" width="240">
</p>

# EduPage skills pre Claude

> **Pre rodičov / for parents:** jednoduchý návod je v [docs/pre-rodicov.md](docs/pre-rodicov.md) · [English](docs/for-parents.md) · [Čeština](docs/pro-rodice.md)

Tri skills pre rodičov: **edupage-reader** (prehľad, testy, ospravedlnenky), **edupage-report** (súhrnné reporty a stránka triedy) a **edupage-notify** (upozornenia na nové známky a testy). Celý obsah: [CONTENTS.md](CONTENTS.md).

Skill, ktorý z rodičovského účtu v [EduPage](https://www.edupage.org) vytiahne to dôležité: **najbližšie testy a písomky**, domáce úlohy, rozvrh, správy od učiteľov a akcie školy. Funguje pre viac detí, aj keď každé chodí na inú školu.

Claude číta EduPage cez **Claude in Chrome** v tvojom prihlásenom prehliadači. Heslo nikam neukladá a nič neodošle (ospravedlnenka, odpoveď učiteľke…) bez tvojho výslovného „áno“.

![Ukážka súhrnu](docs/ukazka-suhrnu.png)

## Čo vie

- 🔴/🟡 testy a písomky navrchu, aj tie ohlásené len v správe učiteľky
- denný / týždenný súhrn za každé dieťa zvlášť
- „čo má zajtra?“, „kedy končí?“ z rozvrhu
- kalendár akcií a prázdnin, export do `.ics`
- ospravedlnenky, odhlásenie obeda, odpovede na správy (vždy s potvrdením)
- viac detí a viac škôl na jednom EduPage konte (prepínanie bez hesla), počet detí nie je obmedzený
- odpovedá v jazyku, v akom sa pýtaš (slovensky, česky, anglicky…)

## Súhrnné reporty (edupage-report)

- **Rodinný report** – týždenný alebo mesačný, za každé dieťa zvlášť: testy s odpočtom, napísané testy, DÚ, akcie, dochádzka, voliteľne známky a na konci zoznam „čo treba urobiť“.
- **Stránka triedy** – zdieľateľný prehľad pre spolužiakov: najbližší test s odpočtom dní, počítadlo pri každom teste, zoznam po týždňoch a sekcia „Už bolo“. Obsahuje len údaje triedy, nikdy známky, dochádzku ani mená a kontakty.

Príklady: „Sprav týždenný report pre obe deti“, „Daj testy a akcie 4.A na stránku“.

## Upozornenia na nové známky a testy (edupage-notify)

Sleduje EduPage a dá vedieť, **len keď niečo pribudne** — nová známka alebo novo ohlásený test. Pamätá si, čo už hlásil, takže neotravuje opakovane. Najlepšie ako naplánovaná úloha poobede cez pracovné dni.

Príklady: „Upozorni ma, keď pribudne nová známka“, „Sleduj testy a daj vedieť večer predtým“.

![Ukážka notifikácie](docs/ukazka-notifikacie.png)

## Pre viac rodičov / nasadenie

Toto je navrhnuté tak, aby si to **každý rodič nastavil sám** a videl len svoje EduPage — žiadne heslá si navzájom nedávate. Hotový jednostranový návod, ktorý môžeš poslať komukoľvek: **[docs/pre-rodicov.md](docs/pre-rodicov.md)** (aj [English](docs/for-parents.md) a [Čeština](docs/pro-rodice.md)). Nápady do budúcna (vrátane možnej služby) sú v [ROADMAP.md](ROADMAP.md).

## Inštalácia

**Claude Code / Cowork (plugin):**

```
/plugin marketplace add sano77/edupage-skills
/plugin install edupage@edupage-skills
```

**Claude.ai / desktop app (len skill):** stiahni priečinok `plugins/edupage/skills/edupage-reader`, zabaľ ho do ZIP a nahraj v *Settings → Capabilities → Skills*.

Potrebuješ rozšírenie **Claude in Chrome** a byť v Chrome prihlásený do EduPage.

## Headless Engine (Automatizácia bez prehliadača)

Ak chceš EduPage monitorovať autonómne v príkazovom riadku bez nutnosti spusteného prehliadača Chrome:

1. Nainštaluj závislosti:
   ```bash
   pip install -r automation/requirements.txt
   ```
2. Vytvor si `.env` súbor (skopíruj `automation/.env.example` do `.env`):
   ```bash
   cp automation/.env.example .env
   ```
   A doplň prihlasovacie meno, heslo a celú URL školy (alebo subdoménu):
```env
EDUPAGE_USERNAME=rodic@example.com
EDUPAGE_PASSWORD=tajneheslo
EDUPAGE_URL=https://mojaskola.edupage.org
```

3. Spusti kontrolu alebo súhrn:
   ```bash
   python3 automation/edupage_daemon.py --check     # skontroluje a vypíše len novinky
   python3 automation/edupage_daemon.py --summary   # vypíše kompletný prehľad
   python3 automation/edupage_daemon.py --ics       # vygeneruje edupage-events.ics
   ```

Parametre je možné zadať aj priamo cez prepínače v CLI:
```bash
python3 automation/edupage_daemon.py --url "https://mojaskola.edupage.org" --username "..." --password "..."
```

### Denná kontrola viacerých detí s e-mailom

`edupage_daemon.py` rieši jednu školu na jeden beh. Ak máš viac detí (prípadne
na rôznych školách) a chceš výsledok dostať e-mailom, použi obálku
`automation/daily_check.py`.

1. Skopíruj vzor konfigurácie a vyplň ho:
   ```bash
   cp automation/children.example.json automation/children.json
   chmod 600 automation/children.json
   ```
   `children.json` je v `.gitignore` — mená detí, školy ani tvoj e-mail sa
   tak nedostanú do repozitára.

2. Spusti:
   ```bash
   .venv/bin/python automation/daily_check.py
   ```

Hlási nové známky, písomky, domáce úlohy, zverejnené platby a zmeny v rozvrhu
(suplovanie pre triedu dieťaťa — preto `class` v konfigurácii). Obed a rozvrh
na dnes nájdeš v `--summary`.

Každé dieťa sa kontroluje zvlášť a má vlastný stavový súbor, takže si stavy
neprepisujú. Keď nie je nič nové, skript nepošle nič. **Zlyhanie pošle vždy** —
aby sa nestalo, že kontrola ticho nebeží.

`smtp_script` v konfigurácii je cesta k vlastnému skriptu na odoslanie pošty
s rozhraním `send_smtp_to.py <prijemca> <predmet> <html_subor> [text_subor]`.


## Príklady

- „Čo je nové v EduPage?“
- „Aké testy majú deti tento týždeň?“
- „Čo má Janka zajtra?“
- „Napíš ospravedlnenku na piatok z rodinných dôvodov“

## Súkromie

Repozitár pri každom pushi kontroluje GitHub Actions (`scripts/privacy_check.py` + gitleaks): e-maily, telefóny, IBAN, rodné čísla, čísla OP, skutočné adresy škôl na EduPage, GPS v obrázkoch a súkromný zoznam slov uložený len ako kľúčované hashe.

Skill je napísaný po anglicky, aby ho mohli použiť rodičia kdekoľvek, ale odpovedá po slovensky, keď sa pýtaš po slovensky. Neobsahuje žiadne mená, školy ani prihlasovacie údaje – deti a školy si zistí z tvojho účtu pri prvom spustení. Údaje o deťoch zostávajú v tvojom chate.

---

## English

A Claude skill for parents using [EduPage](https://www.edupage.org) (common in Slovakia, Czechia and other countries). Through **Claude in Chrome** it reads your signed-in parent account and puts **upcoming tests first**, then homework, timetable, teacher messages and school events.

- any number of children, also at different schools on one account
- daily / weekly summary per child, "what's on tomorrow?", events calendar with `.ics` export
- absence excuses, cancelling lunch, replying to teachers – always shown first and sent only after your explicit "yes"
- a second skill, **edupage-report**, builds weekly/monthly family reports and a shareable class agenda page with a test countdown
- answers in your language; never stores passwords or children's data outside your chat

Install in Claude Code / Cowork:

```
/plugin marketplace add sano77/edupage-skills
/plugin install edupage@edupage-skills
```

### Headless Engine (Browserless Automation)

Run EduPage checks directly from the command line without keeping Chrome open (supports macOS, Linux and Windows):

1. Install dependencies:
   ```bash
   pip install -r automation/requirements.txt
   ```
2. Create your `.env` file (copy `automation/.env.example` to `.env`):
   - **macOS / Linux:** `cp automation/.env.example .env`
   - **Windows (PowerShell / CMD):** `copy automation\.env.example .env`
   
   Set your credentials and school URL:
   ```env
   EDUPAGE_USERNAME=parent@example.com
   EDUPAGE_PASSWORD=secretpassword
   EDUPAGE_URL=https://mojaskola.edupage.org
   ```
   *(Or just run the script directly — on first launch, it will ask for your URL and credentials interactively).*

3. Run checks:
   - **macOS / Linux:**
     ```bash
     python3 automation/edupage_daemon.py --check
     python3 automation/edupage_daemon.py --summary
     python3 automation/edupage_daemon.py --ics
     ```
   - **Windows:**
     ```cmd
     python automation\edupage_daemon.py --check
     python automation\edupage_daemon.py --summary
     python automation\edupage_daemon.py --ics
     ```

Or pass parameters directly via CLI:
```bash
python3 automation/edupage_daemon.py --url "https://mojaskola.edupage.org" --username "..." --password "..."
```

#### Daily check for several children, delivered by e-mail

`edupage_daemon.py` handles one school per run. For several children — possibly
at different schools — and e-mail delivery, use `automation/daily_check.py`.

Copy `automation/children.example.json` to `automation/children.json`, fill it
in and `chmod 600` it; the file is gitignored, so names, schools and your
e-mail address stay out of the repository. Then run
`.venv/bin/python automation/daily_check.py`.

It reports new grades, exams, homework, published payments and timetable
changes (substitutions for the child's own class — hence `class` in the
config). Lunch and today's timetable live in `--summary`.

Each child is checked separately with its own state file. Nothing is sent when
there is nothing new, but failures are always reported, so a silently broken
check cannot go unnoticed.

Try: *"What's new in EduPage?"*, *"Which tests do the kids have this week?"*, *"Excuse Friday's absence for family reasons."*

Neoficiálny projekt, nie je spojený so spoločnosťou asc Applied Software Consultants.

MIT License
