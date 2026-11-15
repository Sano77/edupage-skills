<p align="center">
  <img src="plugins/edupage/assets/icon.png" alt="EduPage Assistant" width="240">
</p>

<h1 align="center">EduPage Skills for Claude</h1>

<p align="center">
  <a href="#-slovensky">🇸🇰 Slovensky</a> · <a href="#-english">🇬🇧 English</a> · <a href="docs/pre-rodicov.md">📖 Návod pre rodičov</a> · <a href="docs/for-parents.md">📖 Guide for Parents</a> · <a href="docs/pro-rodice.md">📖 Návod pro rodiče</a>
</p>

---

## 🇸🇰 Slovensky

Tri skills a autonómny engine pre rodičov používajúcich [EduPage](https://www.edupage.org):
1. **edupage-reader** – denný a týždenný prehľad, najbližšie testy, rozvrh, domáce úlohy, obedy a ospravedlnenky.
2. **edupage-report** – súhrnné rodinné reporty a zdieľateľná stránka triedy s odpočtom do testov.
3. **edupage-notify** – inteligentné upozornenia len na to, čo pribudlo (nové známky, písomky, úlohy, platby, suplovanie).

Kompletná štruktúra repozitára je popísaná v [CONTENTS.md](CONTENTS.md).

Skill vytiahne z rodičovského účtu v EduPage to najdôležitejšie: **najbližšie testy a písomky navrchu**, domáce úlohy, rozvrh, suplovanie, správy od učiteľov, platby a akcie školy. Funguje pre ľubovoľný počet detí, aj keď každé chodí na inú školu.

Podporuje dva režimy fungovania:
- **Cez prehliadač (Claude in Chrome):** Číta prihlásený EduPage priamo v tvojom prehliadači. Heslo nikam neukladá a nič neodošle (ospravedlnenka, odpoveď učiteľke, odhlásenie obeda) bez tvojho výslovného „áno“.
- **Headless Engine (bez prehliadača):** Samostatný Python CLI skript (`automation/edupage_daemon.py`), ktorý komunikuje priamo s EduPage API a dokáže bežať plne automaticky na pozadí (vrátane denného e-mailového súhrnu pre viac detí cez `daily_check.py`).

![Ukážka súhrnu](docs/ukazka-suhrnu.png)

### ✨ Čo dokáže

- 🔴/🟡 **Testy a písomky vždy navrchu** (🔴 dnes/zajtra, 🟡 do 7 dní) – vrátane testov ohlásených len v texte správy od učiteľky.
- **Denný a týždenný súhrn** za každé dieťa zvlášť.
- **Rozvrh a suplovanie** – odpovede na otázky *„čo má zajtra?“*, *„kedy končí?“*, zrušené hodiny a zmeny v rozvrhu.
- **Jedáleň a platby** – dnešný obed a novozverejnené predpisy platieb.
- **Kalendár akcií a prázdnin** s exportom do `.ics` (`edupage-events.ics`) a pripomienkou večer pred testom.
- **Interaktívne akcie** – ospravedlnenky, odhlásenie obeda, odpovede na správy (vždy najprv ukáže návrh a čaká na potvrdenie).
- **Viac detí a viac škôl** na jednom EduPage konte (prepínanie bez hesla alebo samostatné sledovanie cez konfiguráciu).
- **Viacjazyčnosť** – odpovedá v jazyku, v akom sa pýtaš (slovensky, česky, anglicky…).

### 📊 Súhrnné reporty (`edupage-report`)

- **Rodinný report (súkromný)** – týždenný alebo mesačný prehľad za každé dieťa zvlášť: blízke testy s odpočtom dní, už napísané testy, DÚ, školské akcie, dochádzka, voliteľne známky a na záver praktický zoznam *„Čo treba urobiť“* (podpísať, zaplatiť, priniesť).
- **Stránka triedy (zdieľateľná)** – moderná HTML stránka pre spolužiakov alebo ostatných rodičov: najbližší test s veľkým odpočtom dní, počítadlo pri každom teste, prehľad po týždňoch a sekcia *„Už bolo“*. **Prísne súkromie:** obsahuje výlučne údaje na úrovni triedy – nikdy nie známky, dochádzku, mená ani kontakty.

*Príklady:* „Sprav týždenný report pre obe deti“, „Daj testy a akcie 4.A na stránku“.

### 🔔 Upozornenia na novinky (`edupage-notify`)

Sleduje EduPage a ozve sa **len vtedy, keď niečo reálne pribudne**:
- 🆕 nová známka
- 🆕 novo ohlásený test alebo písomka
- 🆕 nová domáca úloha
- 🆕 zmena v rozvrhu (suplovanie pre triedu dieťaťa)
- 🆕 nový predpis platby

Pamätá si predchádzajúci stav v JSON súbore, takže neotravuje opakovane s tými istými položkami. Pri prvom spustení si ticho uloží východiskový stav (nespamuje históriou). Ak sa nepodarí pripojiť k EduPage, nezostane ticho, ale upozorní na výpadok kontroly.

![Ukážka notifikácie](docs/ukazka-notifikacie.png)

### 🚀 Inštalácia (Claude Plugin / Skill)

**Claude Code / Cowork (plugin):**

```bash
/plugin marketplace add sano77/edupage-skills
/plugin install edupage@edupage-skills
```

**Claude.ai / Desktop App (samostatný skill):**
Stiahni priečinok `plugins/edupage/skills/edupage-reader`, zabaľ ho do `.zip` a nahraj v *Settings → Capabilities → Skills*.

Pre režim v prehliadači potrebuješ rozšírenie **Claude in Chrome** a byť v Chrome prihlásený do EduPage.

### ⚙️ Headless Engine (Automatizácia bez prehliadača)

Ak chceš EduPage kontrolovať autonómne v príkazovom riadku (macOS, Linux, Windows) bez otvoreného prehliadača Chrome:

1. **Nainštaluj závislosti:**
   ```bash
   pip install -r automation/requirements.txt
   ```
2. **Nastav prihlasovacie údaje v `.env`** (alebo skript jednoducho spusti — pri prvom behu v termináli sa ťa na URL a prihlásenie interaktívne opýta a bezpečne ich uloží s právami `chmod 600`):
   ```env
   EDUPAGE_USERNAME=rodic@example.com
   EDUPAGE_PASSWORD=tajneheslo
   EDUPAGE_URL=https://mojaskola.edupage.org
   EDUPAGE_LANG=sk
   ```
3. **Spusti kontrolu alebo súhrn:**
   ```bash
   python3 automation/edupage_daemon.py --check     # skontroluje a vypíše len novinky (diff)
   python3 automation/edupage_daemon.py --summary   # vypíše kompletný prehľad (písomky, DÚ, rozvrh, obed, známky)
   python3 automation/edupage_daemon.py --ics       # vygeneruje kalendár edupage-events.ics
   ```

Parametre môžeš zadať aj priamo cez CLI prepínače:
```bash
python3 automation/edupage_daemon.py --url "https://mojaskola.edupage.org" --username "..." --password "..." --class "5.B" --lang sk
```

#### ✉️ Denná kontrola viacerých detí s odoslaním na e-mail (`daily_check.py`)

`edupage_daemon.py` kontroluje jednu školu na jeden beh. Ak máš viac detí (aj na rôznych školách) a chceš dostávať e-mailom súhrn zmien, použi `automation/daily_check.py`:

1. Skopíruj vzor konfigurácie a uprav ho:
   ```bash
   cp automation/children.example.json automation/children.json
   chmod 600 automation/children.json
   ```
   *(Súbor `children.json` je v `.gitignore` — mená detí, školy ani tvoj e-mail sa nedostanú do repozitára).*
2. Spusti dennú kontrolu:
   ```bash
   .venv/bin/python automation/daily_check.py
   ```

Každé dieťa má vlastný stavový súbor (`state-<meno>.json`). Keď nie je nič nové, skript nepošle žiadny e-mail. **Ak však kontrola zlyhá, chybové hlásenie pošle vždy**, aby sa nestalo, že monitorovanie ticho nefunguje.

### 🔒 Súkromie a bezpečnosť

- Repozitár neobsahuje žiadne osobné údaje, mená detí, školy ani prihlasovacie údaje.
- Každý push je automaticky kontrolovaný cez GitHub Actions (`scripts/privacy_check.py` + `gitleaks`): deteguje e-maily, telefónne čísla, IBAN, rodné čísla, čísla OP, reálne subdomény `*.edupage.org`, EXIF GPS súradnice v obrázkoch a súkromný zoznam slov uložený len ako kryptografické hashe (`.privacy-denylist.sha256`).
- Pre zdieľanie s inými rodičmi je pripravený jednoduchý návod v [docs/pre-rodicov.md](docs/pre-rodicov.md), kde si každý rodič nastaví vlastný účet bez zdieľania hesiel.

---

## 🇬🇧 English

Three Claude skills and a standalone headless automation engine for parents using [EduPage](https://www.edupage.org) (widely used by schools in Slovakia, Czechia, and over 150 countries):

1. **edupage-reader** – daily & weekly overview, upcoming exams first, timetable, homework, school canteen menu, and absence excuses.
2. **edupage-report** – comprehensive weekly/monthly family reports and a shareable class agenda web page with live exam countdowns.
3. **edupage-notify** – smart differential alerts that notify you **only when something new appears** (grades, announced exams, homework, payments, or timetable substitutions).

See [CONTENTS.md](CONTENTS.md) for the full repository architecture and [docs/for-parents.md](docs/for-parents.md) for a non-technical one-page parent guide.

### ✨ Key Features

- 🔴/🟡 **Exams & Tests First:** Always highlighted at the top of each child's overview (🔴 today/tomorrow, 🟡 within 7 days), including tests mentioned only inside teacher messages.
- **Multi-Child & Multi-School Support:** Works seamlessly for any number of children, even if they attend different schools.
- **Timetable & Substitutions:** Answers *"What does she have tomorrow?"*, *"When does school end?"*, and highlights cancelled or substituted lessons for the child's specific class.
- **Canteen & Payments:** Shows today's school lunch menu and newly published school fee/payment prescriptions.
- **Calendar Export (`.ics`):** Exports upcoming tests, homework, and school events into `edupage-events.ics` with an automatic reminder at 18:00 the evening before each test.
- **Safe Interactive Actions:** Drafts absence excuses, lunch cancellations, and replies to teachers — always displays the exact preview first and submits **only after your explicit confirmation**.
- **Two Execution Modes:**
  - **Browser Mode (`Claude in Chrome`):** Zero-credential setup using your already signed-in Chrome session.
  - **Headless Engine (`automation/`):** Fast, standalone Python CLI daemon speaking directly to the EduPage API, ideal for cron/launchd schedules and automated email digests.
- **Multilingual:** Responds in the language you ask in (English, Slovak, Czech, etc.).

### 📊 Summary Reports (`edupage-report`)

- **Family Report (Private):** Weekly or monthly breakdown per child — upcoming tests with day countdowns, completed tests, homework due dates, school events, attendance status, optional grades, and a prioritized *"To-Do for Parents"* checklist at the end.
- **Class Agenda Page (Shareable):** Generates a clean, self-contained HTML page (`assets/agenda-template.html`) for classmates and other parents featuring a countdown to the next exam, weekly agenda grouping, and an *"Already Done"* archive. **Strict privacy by design:** includes only class-level items — never grades, attendance, personal messages, names, or contact details.

*Examples:* *"Build a weekly report for both kids"*, *"Create a shareable class page with upcoming tests for 4.A"*.

### 🔔 Smart Differential Alerts (`edupage-notify`)

Monitors EduPage in the background and alerts you **only when new items appear** since the last check:
- 🆕 New grade posted
- 🆕 Newly announced exam or quiz
- 🆕 New homework assignment
- 🆕 Timetable change / substitution for the child's class
- 🆕 New payment / fee published

State is persisted locally per child (`edupage-notify-state.json` or `state-<child>.json`). On the first run, it silently records the baseline without flooding you with historical items. If EduPage is unreachable, it actively alerts you so a broken schedule never goes unnoticed.

### 🚀 Installation (Claude Plugin / Skill)

**Claude Code / Cowork (Plugin Marketplace):**

```bash
/plugin marketplace add sano77/edupage-skills
/plugin install edupage@edupage-skills
```

**Claude.ai / Desktop App (Standalone Skill):**
Download the `plugins/edupage/skills/edupage-reader` folder (and optionally `edupage-report` / `edupage-notify`), compress it into a `.zip` file, and upload it under *Settings → Capabilities → Skills*.

### ⚙️ Headless Engine (Browserless CLI & Automation)

Run EduPage checks directly from the terminal on **macOS, Linux, or Windows** without keeping Chrome open:

1. **Install Python dependencies:**
   ```bash
   pip install -r automation/requirements.txt
   ```
2. **Configure credentials in `.env`** (or simply run the script in a terminal — on first launch, it interactively prompts for your school URL and credentials and saves `.env` with `chmod 600` permissions):
   ```env
   EDUPAGE_USERNAME=parent@example.com
   EDUPAGE_PASSWORD=secretpassword
   EDUPAGE_URL=https://myschool.edupage.org
   EDUPAGE_LANG=en
   ```
3. **Run commands:**
   - **macOS / Linux:**
     ```bash
     python3 automation/edupage_daemon.py --check     # Check and print only new items (diff)
     python3 automation/edupage_daemon.py --summary   # Print full overview (exams, homework, timetable, lunch, grades)
     python3 automation/edupage_daemon.py --ics       # Generate edupage-events.ics calendar file
     ```
   - **Windows:**
     ```cmd
     python automation\edupage_daemon.py --check
     python automation\edupage_daemon.py --summary
     python automation\edupage_daemon.py --ics
     ```

You can also pass parameters directly via CLI flags:
```bash
python3 automation/edupage_daemon.py --url "https://myschool.edupage.org" --username "..." --password "..." --class "5.B" --lang en
```

#### ✉️ Daily Multi-Child Check with Email Delivery (`daily_check.py`)

`edupage_daemon.py` checks one school per execution. If you have multiple children (including at different schools) and want automated email notifications whenever something new appears, use the wrapper `automation/daily_check.py`:

1. Copy the example configuration and fill in your details:
   ```bash
   cp automation/children.example.json automation/children.json
   chmod 600 automation/children.json
   ```
   *(`children.json` is gitignored so child names, school URLs, and email addresses never enter the repository).*
2. Run the daily check (e.g., via `cron` or macOS `launchd`):
   ```bash
   .venv/bin/python automation/daily_check.py
   ```

Each child is checked independently with a separate state file. When nothing has changed, no email is sent. **Failures are always emailed** so a broken check never fails silently.

### 💬 Example Prompts in Claude

- *"What's new in EduPage?"*
- *"Which tests do the kids have this week?"*
- *"What does Emma have tomorrow and when does school end?"*
- *"Write an absence excuse for Friday due to family reasons."*
- *"Export upcoming exams to my calendar."*

### 🔒 Privacy & Security Guardrails

- **Zero personal data in repo:** The codebase contains no child names, school subdomains, or credentials.
- **Automated CI Privacy Scanner:** Every push is verified by GitHub Actions (`scripts/privacy_check.py` + `gitleaks`) blocking emails, phone numbers, IBANs, national IDs, real `*.edupage.org` subdomains, image EXIF GPS metadata, and a salted SHA-256 denylist (`.privacy-denylist.sha256`).

---

*Unofficial project, not affiliated with aSc Applied Software Consultants, s.r.o. / Neoficiálny projekt, nie je spojený so spoločnosťou aSc Applied Software Consultants, s.r.o.*

**License:** [MIT](LICENSE)
