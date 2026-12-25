# FET Substitutions Manager

**Teacher cover, substitutions and exam invigilation manager**

> **Open-source** web app to organise **teacher cover / substitutions** and
> **exam invigilation** in a school: automatic, fair duty assignment, PDF reports
> and timetable import from [FET](https://lalescu.ro/liviu/fet/).
> Independent project, not affiliated with the authors of FET.

[Català](README.md) · [Castellano](README.es.md) · **English**

**[▶ Try the demo](https://demo.gestor.alienamrt.org)** (user `admin_demo`, password `demo1234`) · **⬇ Download it for [Windows](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/GestorSubstitucions-windows.exe) or [Linux](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/GestorSubstitucions-linux.tar.gz)** (for a single computer)

[![License: AGPL v3+](https://img.shields.io/badge/License-AGPLv3%2B-blue.svg)](LICENSE)
![Stack](https://img.shields.io/badge/FastAPI-Vue%203-009688)
![Self-hosted](https://img.shields.io/badge/self--hosted-Docker%20%2B%20Caddy-2496ED)

<!--
  Keywords (for search discovery):
  teacher cover supervision · substitute teacher scheduling · relief teacher ·
  exam invigilation scheduler · invigilation rota · teacher absence management ·
  gestión de guardias y sustituciones · gestió de guàrdies i substitucions.
-->

If you are looking for **cover supervision software**, a **substitute teacher
scheduler** or a tool to build a fair **exam invigilation rota**, this project
covers the whole workflow in a single, self-hostable, free application.

## How to try it

- **The demo**, nothing to install: [demo.gestor.alienamrt.org](https://demo.gestor.alienamrt.org). Log in with `user_demo` or `admin_demo` (to see the admin features), password `demo1234`. It resets daily at 4:00.
  > ⚠️ The demo is **public and shared**: other people may be using it at the same time and can see whatever you enter. Do not upload timetables or real personal data from your school.
- **On your computer**, with Windows or Linux: the whole program, for one person and with no password. See [On your computer](#on-your-computer).
- **The full installation**, to use it in your school: see [Production deployment](#production-deployment). To try it on your own computer first, see [Quick local test](#quick-local-test).

### On your computer

The same manager as on the server, with statistics and the exam planner, but for one person. It opens in your browser and the data does not leave your computer.

- **Windows** (10 or later, 64-bit): download [the installer](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/GestorSubstitucions-windows.exe) and open it. You don't need to be an administrator. The program is not signed, so Windows may say it doesn't recognise the publisher: press "More info" and "Run anyway". You will find it on the desktop and in the Start menu, where you can also uninstall it. If you'd rather not install anything, download [the ZIP](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/GestorSubstitucions-windows.zip), extract it and open `GestorSubstitucions.exe`.
- **Linux** (64-bit, Ubuntu 22.04 or equivalent onwards): download [the package](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/GestorSubstitucions-linux.tar.gz), extract it and open `GestorSubstitucions` from a terminal.

The first time, upload your FET timetable. If you only want to try it, choose "Try it with a sample timetable"; later, to start again with your own, close the program and delete the data folder (see below).

To update it, install the new version over the old one or, with the ZIP or the package, replace the program folder: your data is kept, because it is stored separately, in `%LOCALAPPDATA%\GestorSubstitucions\dades` (Windows) or `~/.local/share/gestor-substitucions` (Linux). To back it up, close the program and copy that folder. Uninstalling the program does not delete it.

## Help

The help is inside the program, under the **?** button in the top bar (on a phone, in the menu). You can also download it as a PDF: [Catalan](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/ajuda-ca.pdf) · [Spanish](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/ajuda-es.pdf) · [English](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/ajuda-en.pdf) · [Italian](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/ajuda-it.pdf).

---

## Screenshots

| Daily substitutions | Invigilation & groups | Exam planner |
|---|---|---|
| ![Substitutions view](docs/img/en/substitucions.png) | ![Invigilation view](docs/img/en/vigilancies.png) | ![Exam planner](docs/img/en/planificador.png) |

| Absence sheet | Weekly duty roster | Statistics |
|---|---|---|
| ![Absence sheet with the status of each hour](docs/img/en/absencies.png) | ![Weekly duty roster dialog](docs/img/en/ordre-guardies.png) | ![Statistics](docs/img/en/estadistiques.png) |

Also on mobile:

<img src="docs/img/en/mobil.png" width="240" alt="Substitutions on a phone">

> _Screenshots use the sample institution (`Prof 1`, `Prof 2`…); no real data._

---

## Features

- **Daily substitutions**: you enter who is absent and the program proposes who covers each class. You can always change it by hand
- **Absences of several days**: entered in one go, with the same hours every day
- **Covered absences**: if an absent teacher's classes are already covered in the timetable, they are left out of everything on those days: they do not cover, need no cover and do not invigilate
- **"Do not substitute"**: the activities that need no cover, with the date from which each change applies
- **Sharing by what is due to each person**: each substitution counts as a part for everyone who could have done it, and the person chosen is the one who has done fewer than their due in that slot (weekday and hour)
- **Exam invigilation** and groups without class
- **PDFs** of substitutions, of invigilation, of several days, and reports for the school management
- **Statistics** on absences, substitutions and invigilation
- **Weekly duty roster** (Ordre de guàrdies), exportable as ODT, DOCX or HTML
- **Exam planner**: finds a day and time for each exam, with three calculation methods to choose from
- **Timetable from FET** (XML from _Free Timetabling Software_), with dated versions, change
  comparison and CSV export of the differences
- **Timetable days in almost any language**: the program recognises them by name
- **More than one school** in a single installation, each with its own database
- **Three roles**: user (`user`), school administrator (`admin`) and administrator of all schools (`super_admin`)
- **Four languages**: Catalan, Spanish, English and Italian

## Architecture

**Stack:** FastAPI + Vue 3 + PrimeVue 4 · SQLite · Docker + Caddy

### Topology (runtime)

```
Caddy (reverse proxy + HTTPS)
  ├── /api/*  →  backend:8000  (FastAPI)
  └── /*      →  frontend:80   (Vue 3 + Nginx)

data/
  ├── auth.db          # Global users
  └── {institution}/
      ├── gestor.db    # School data
      └── *.xml        # School's FET timetable (PDFs are not stored: they are generated and sent)
```

The session expires after 1 h of inactivity (it is renewed while you work) and at most 24 h after
logging in. In the frontend, API calls are only in `src/api/`, and `src/versioApp.js` checks
`version.json` to announce new versions.

The backend and frontend modules, the rules and the generation flow are described in
[ARQUITECTURA.md](ARQUITECTURA.md) (in Catalan).

---

## Quick local test

To try the app with the bundled sample data, without Docker or a domain.

**Requirements:** Python 3.13 or later (Docker and CI use 3.13) and Node.js 24 (or 22, from 22.13)

### 1. Clone

```bash
git clone https://github.com/mrtvillaret/fet-substitutions-manager.git
cd fet-substitutions-manager
```

### 2. Backend

```bash
cd backend
python3 -m venv venv
source venv/bin/activate        # Linux/macOS
# venv\Scripts\activate         # Windows
pip install -r requirements.txt

cp .env.example .env
# Edit .env: set absolute paths in DATA_DIR and AUTH_DB_PATH pointing to
# {project path}/data and {project path}/data/auth.db. Passwords
# (ADMIN_PASSWORD and those of the sample users) must be 12 to 128 characters long

uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

The backend automatically creates the databases (`auth.db` and
`data/{APP_INSTITUCIO}/gestor.db`) on first start and, if there are no users
yet, a super_admin from `ADMIN_USERNAME`/`ADMIN_PASSWORD` in `.env`.

API at `http://localhost:8000` · Docs at `http://localhost:8000/docs`
(only with `ENVIRONMENT=development`; in any other environment they are not published).

### 3. Frontend

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173` and log in as `super_admin` with the password set in
`ADMIN_PASSWORD` in the backend `.env` (`prova-local-superadmin`, unless you changed it).

- **If port 8000 is taken**, start the backend on another one (`--port 8001`) and the frontend with
  `VITE_API_TARGET=http://localhost:8001 npm run dev`. If 5173 is taken, Vite picks another
  port and prints it in the terminal.
- If `npm ci` warns that it blocked the `esbuild` install script, you can ignore it.

### 4. Load the sample data

Once inside, go to **Settings** (the gear icon) **> System & Files > FET timetable (.xml or .fet)** and upload
`data/exemple/teachers.xml`, a sample timetable generated with FET. Until then, the app warns that the XML is missing.

To see it work, choose a weekday. In **Substitutions**, click **New**, add an absence and close the window. Then click **Generate pending**.

### 5. Tests (optional)

```bash
cd backend
pip install -r requirements-dev.txt
# the PDF tests need pdftotext (Debian/Ubuntu: sudo apt-get install poppler-utils)
pytest tests/
```

Over 2,900 tests on temporary institutions with the sample timetable; most of
them go through the API and check what is stored in the database. The
scheduler regression tests also use the sample timetable.

---

## Local Docker (no domain)

To try it with Docker without configuring a domain or HTTPS, there is a
`docker-compose.local.yml.example` that starts only backend + frontend (no Caddy)
and serves the app at `http://localhost:8080`.

```bash
cp .env.example .env
cp docker-compose.local.yml.example docker-compose.local.yml
# The backend runs as UID 10001 and must be able to write to data/
sudo chown -R 10001:10001 data
# Without sudo (deleting data/ later will also have to be done with Docker):
# docker run --rm -v "$PWD/data:/d" alpine chown -R 10001:10001 /d
# Edit .env: generate SECRET_KEY (openssl rand -hex 32), set COOKIE_SECURE=false
# (required for plain HTTP), a non-obvious ADMIN_USERNAME and an ADMIN_PASSWORD

docker compose -f docker-compose.local.yml up --build -d
```

Open `http://localhost:8080`.

> ⚠️ This mode has no HTTPS; local development only. **Do not use in production**,
> tokens travel in clear text.

---

## Production deployment

Recommended with Docker + Caddy (automatic HTTPS). You will need:

- A server with Docker and Docker Compose
- A domain pointing to the server

### 1. Clone and configure

```bash
git clone https://github.com/mrtvillaret/fet-substitutions-manager.git
cd fet-substitutions-manager

cp .env.example .env
cp Caddyfile.example Caddyfile
cp docker-compose.yml.example docker-compose.yml
# The backend runs as UID 10001 and must be able to write to data/
sudo chown -R 10001:10001 data
# Without sudo (deleting data/ later will also have to be done with Docker):
# docker run --rm -v "$PWD/data:/d" alpine chown -R 10001:10001 /d
```

Edit `.env`:

```env
# Required, at least 32 characters. Generate it with: openssl rand -hex 32
SECRET_KEY=
# Short school name, without spaces or accents; the same in both
APP_INSTITUCIO=school_name
ADMIN_INSTITUCIO=school_name
# Required on first start. The name must not be obvious (admin, root, super_admin...
# are rejected); the password, 12 characters or more
ADMIN_USERNAME=
ADMIN_PASSWORD=
```

Edit `Caddyfile` and replace `el-teu-domini.exemple.com` with your real domain
(with DNS already pointing to the server).

### 2. Start

```bash
docker compose up --build -d
```

Caddy obtains the TLS certificate automatically. The app will be at
`https://{your-domain}`.

The application **will not start** without `SECRET_KEY`, or, on a new
installation (no users yet), without `ADMIN_USERNAME` or `ADMIN_PASSWORD`. None has a default
value, on purpose: no installation should end up exposed with credentials that
are published in this repository. If super_admin access is lost, it can be
recovered with `ADMIN_PASSWORD_RECUPERACIO` (see `.env.example`), which must be
removed from the environment after use. The initial and recovery passwords must be
12 to 128 characters long and cannot be the user name, the school name or one of
the most common passwords.

### 3. First login

- Log in with the user name and password you set in `ADMIN_USERNAME` and `ADMIN_PASSWORD`
- **Change the password** immediately from Profile
- As the school has no timetable yet, the setup assistant opens by itself: upload the timetable from
  [FET](https://lalescu.ro/liviu/fet/) (the teachers XML or a `.fet` with everything fixed), choose the teachers and say
  which activities (duties, support...) cover lessons. You can change everything later in Settings
- To add another school, create it in Settings > Institutions and, in Settings > Users, create a user
  with the Administrator role. When they log in, the same assistant opens

### Access log

`Caddyfile.example` enables an access log with truncated IP addresses and without
the query or the names in the URI, and keeps at most 10 rotated files for 30 days
(configurable).

### Updates

```bash
cd /path/to/project
git pull
docker compose up --build -d
```

If the new version includes a schema migration, the pending databases cannot be
used until they are migrated (if it is the authentication one, the backend will not
start). With the backend stopped, back up `data/` and use `scripts.migra_esquemes`,
listing every database with `--auth` and `--data` (`--comprova`, then
`--aplica --backup-dir`; see
«Esquemes i configuració persistent» in [ARQUITECTURA.md](ARQUITECTURA.md), in Catalan).

---

## Project structure

```
fet-substitutions-manager/
├── backend/
│   ├── main.py                # FastAPI app + startup
│   ├── substitucions/, vigilancies/, grups/, horari/, pdf/...
│   │                          # One package per module: router, schemas, services, repositories
│   ├── planificador/          # Exam planner (motor/: the engine)
│   ├── config/                # Configuration, constants, settings
│   ├── schema_migrations/     # Schema migrations (Alembic)
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── App.vue
│   │   ├── views/             # SubstitucionsView, VigilanciesView, SchedulerView...
│   │   ├── components/        # Dialogs, navbar, etc.
│   │   ├── ajuda/             # Help text and screenshots, ca/es/en/it
│   │   └── locales/           # Translations ca/es/en/it
│   ├── Dockerfile
│   └── package.json
├── data/
│   └── exemple/
│       └── teachers.xml       # Sample timetable generated with FET
├── scripts/
│   ├── setup-server.sh        # Initial server setup
│   └── sync-server.sh.example # Server sync script
├── docker-compose.yml.example      # Docker Compose template (copy to docker-compose.yml)
├── docker-compose.local.yml.example # Template for local testing without a domain
├── Caddyfile.example          # Caddy template (copy to Caddyfile)
└── .env.example               # Environment variables template (copy to .env)
```

---

## Sample data

The `data/exemple/` directory includes a `teachers.xml`: a sample timetable
generated with [FET](https://lalescu.ro/liviu/fet/).

---

## Backups

All data lives in the `./data/` folder. Make periodic copies of this folder with
your preferred tool (cron + rsync, rclone to a cloud, etc.).

```bash
# Minimal rsync example
rsync -a /path/to/project/data/ /backup/gestor-data/
```

---

## Made with AI

A project by Martí Villaret Ausellé, developed with AI (Claude Code).
The translations and the help were also made with AI and may contain mistakes: any correction is welcome,
in [Issues](https://github.com/mrtvillaret/fet-substitutions-manager/issues).

The program itself does not use AI: it assigns cover with rules and calculations, and sends no data to any AI service.

---

## License

Released under the [GNU Affero General Public License, version 3 or later](LICENSE).

Copyright (C) 2026 Martí Villaret Ausellé.
