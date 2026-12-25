# FET Substitutions Manager

**Gestor de guàrdies, substitucions i vigilàncies d'exàmens**

> Aplicació web **de codi obert** per organitzar les **guàrdies i substitucions**
> del professorat i les **vigilàncies d'exàmens** d'un centre educatiu: assignació
> automàtica i equitativa, informes en PDF i importació de l'horari des de
> [FET](https://lalescu.ro/liviu/fet/).
> Projecte independent, no vinculat als autors de FET.

**Català** · [Castellano](README.es.md) · [English](README.en.md)

**[▶ Prova la demo](https://demo.gestor.alienamrt.org)** (usuari `admin_demo`, contrasenya `demo1234`) · **⬇ Baixa'l per a [Windows](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/GestorSubstitucions-windows.exe) o [Linux](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/GestorSubstitucions-linux.tar.gz)** (per a un sol ordinador)

[![Llicència: AGPL v3+](https://img.shields.io/badge/Llic%C3%A8ncia-AGPLv3%2B-blue.svg)](LICENSE)
![Stack](https://img.shields.io/badge/FastAPI-Vue%203-009688)
![Self-hosted](https://img.shields.io/badge/self--hosted-Docker%20%2B%20Caddy-2496ED)

<!--
  Paraules clau (per a la descoberta a cercadors):
  gestió de guàrdies · substitucions del professorat · vigilàncies d'exàmens ·
  cobertura d'absències · guardias y sustituciones · reparto de guardias ·
  teacher cover / substitute scheduling · exam invigilation · cover supervision.
-->

Si busques un **programa de guàrdies escolars**, un **gestor de substitucions de
professorat** o una eina per **repartir vigilàncies d'exàmens** de manera justa,
aquest projecte cobreix tot el flux en una sola aplicació, autoallotjable i gratuïta.

## Com provar-lo

- **La demo**, sense instal·lar res: [demo.gestor.alienamrt.org](https://demo.gestor.alienamrt.org). Entra amb `user_demo` o amb `admin_demo` (per veure les funcions d'administració), contrasenya `demo1234`. Es reinicia cada dia a les 4:00.
  > ⚠️ La demo és **pública i compartida**: altres persones hi poden estar treballant alhora i veure el que hi introduïu. No hi pugeu horaris ni dades personals reals del vostre centre.
- **Al teu ordinador**, amb Windows o Linux: el programa sencer, per a una sola persona i sense contrasenya. Vegeu [Al teu ordinador](#al-teu-ordinador).
- **La instal·lació completa**, per fer-lo servir al centre: vegeu [Desplegar en producció](#desplegar-en-producció). Per provar-la abans al teu ordinador, [Prova ràpida en local](#prova-ràpida-en-local).

### Al teu ordinador

El mateix gestor que al servidor, amb les estadístiques i el planificador d'exàmens, però per a una sola persona. S'obre al navegador i les dades no surten de l'ordinador.

- **Windows** (10 o posterior, 64 bits): baixa [l'instal·lador](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/GestorSubstitucions-windows.exe) i obre'l. No cal ser administrador. El programa no està signat, i Windows pot dir que no en coneix l'editor: prem «Més informació» i «Executa igualment». El trobaràs a l'escriptori i al menú d'inici, on també hi ha com desinstal·lar-lo. Si no vols instal·lar res, baixa [el ZIP](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/GestorSubstitucions-windows.zip), descomprimeix-lo i obre `GestorSubstitucions.exe`.
- **Linux** (64 bits, des d'Ubuntu 22.04 o equivalent): baixa [el paquet](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/GestorSubstitucions-linux.tar.gz), descomprimeix-lo i obre `GestorSubstitucions` des d'un terminal.

El primer cop, puja-hi l'horari de FET. Si només el vols provar, tria «Prova'l amb un horari d'exemple»; després, per començar de nou amb el teu, tanca el programa i esborra la carpeta de dades (és aquí sota).

Per actualitzar-lo, instal·la la versió nova al damunt o, amb el ZIP o el paquet, canvia la carpeta del programa: les dades es conserven, perquè són a part, a `%LOCALAPPDATA%\GestorSubstitucions\dades` (Windows) o a `~/.local/share/gestor-substitucions` (Linux). Per fer-ne una còpia, tanca el programa i copia aquesta carpeta. Desinstal·lar el programa no l'esborra.

## Ajuda

L'ajuda és dins del programa, al botó **?** de la barra de dalt (al mòbil, al menú). També la pots baixar en PDF: [català](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/ajuda-ca.pdf) · [castellà](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/ajuda-es.pdf) · [anglès](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/ajuda-en.pdf) · [italià](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/ajuda-it.pdf).

---

## Captures de pantalla

| Substitucions diàries | Vigilàncies i grups | Planificador d'exàmens |
|---|---|---|
| ![Vista de substitucions](docs/img/ca/substitucions.png) | ![Vista de vigilàncies](docs/img/ca/vigilancies.png) | ![Planificador d'exàmens](docs/img/ca/planificador.png) |

| Full d'absències | Ordre de guàrdies | Estadístiques |
|---|---|---|
| ![Full d'absències amb l'estat de cada hora](docs/img/ca/absencies.png) | ![Diàleg de l'Ordre de guàrdies](docs/img/ca/ordre-guardies.png) | ![Estadístiques](docs/img/ca/estadistiques.png) |

També des del mòbil:

<img src="docs/img/ca/mobil.png" width="240" alt="Substitucions al mòbil">

> _Captures fetes amb la institució d'exemple (`Prof 1`, `Prof 2`…); cap dada real._

---

## Funcionalitats

- **Substitucions de cada dia**: apuntes qui falta i el programa proposa qui cobreix cada classe. Sempre ho pots canviar a mà
- **Absències de diversos dies**: s'apunten d'un sol cop, amb les mateixes hores cada dia
- **Absències cobertes**: si un absent ja té les classes cobertes a l'horari, durant aquells dies no surt enlloc: ni substitueix, ni se l'ha de substituir, ni vigila
- **«No substituir»**: les activitats que no cal cobrir, amb la data des de la qual val cada canvi
- **Repartiment pel que toca a cadascú**: cada substitució compta una part per a cada persona que la podia fer, i es tria qui n'ha fet menys de les que li tocaven en aquella franja (dia de la setmana i hora)
- **Vigilàncies d'exàmens** i grups sense classe
- **PDF** de substitucions, de vigilàncies, d'uns quants dies i informes per a la direcció
- **Estadístiques** d'absències, substitucions i vigilàncies
- **Ordre de guàrdies** setmanal, exportable en ODT, DOCX o HTML
- **Planificador d'exàmens**: busca dia i hora per a cada examen, amb tres mètodes de càlcul per triar
- **Horari des de FET** (XML de _Free Timetabling Software_), amb versions per dates, comparació
  de canvis i exportació de les diferències en CSV
- **Dies de l'horari en gairebé qualsevol idioma**: el programa els reconeix pel nom
- **Més d'un centre** en una sola instal·lació, cadascun amb la seva base de dades
- **Tres rols**: usuari (`user`), administrador del centre (`admin`) i administrador de tots els centres (`super_admin`)
- **Quatre idiomes**: català, castellà, anglès i italià

## Arquitectura

**Stack:** FastAPI + Vue 3 + PrimeVue 4 · SQLite · Docker + Caddy

### Topologia (runtime)

```
Caddy (reverse proxy + HTTPS)
  ├── /api/*  →  backend:8000  (FastAPI)
  └── /*      →  frontend:80   (Vue 3 + Nginx)

data/
  ├── auth.db          # Usuaris globals
  └── {institucio}/
      ├── gestor.db    # Dades del centre
      └── *.xml        # Horari FET del centre (els PDF no es desen: es generen i s'envien)
```

La sessió caduca després d'1 h sense activitat (es renova mentre s'hi treballa) i, com a màxim,
24 h després d'entrar. Al frontend, les crides a l'API són només a `src/api/`, i `src/versioApp.js`
consulta `version.json` per avisar de versions noves.

Els mòduls del backend i del frontend, les regles de funcionament i el flux de la generació són
a [ARQUITECTURA.md](ARQUITECTURA.md).

---

## Prova ràpida en local

Per provar l'aplicació amb les dades d'exemple incloses, sense Docker ni domini.

**Requisits:** Python 3.13 o posterior (Docker i la CI fan servir la 3.13) i Node.js 24 (o 22, a partir de la 22.13)

### 1. Clonar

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
# Edita .env: posa rutes absolutes a DATA_DIR i AUTH_DB_PATH apuntant a
# {ruta del projecte}/data i {ruta del projecte}/data/auth.db. Les contrasenyes
# (ADMIN_PASSWORD i les dels usuaris de mostra) han de tenir de 12 a 128 caràcters

uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

El backend crea automàticament les BDs (`auth.db` i `data/{APP_INSTITUCIO}/gestor.db`)
a la primera arrencada i, si encara no hi ha cap usuari, un super_admin segons
`ADMIN_USERNAME`/`ADMIN_PASSWORD` del `.env`.

API disponible a `http://localhost:8000` · Documentació a `http://localhost:8000/docs`
(només amb `ENVIRONMENT=development`; en qualsevol altre entorn no es publica).

### 3. Frontend

En una altra terminal:

```bash
cd frontend
npm ci
npm run dev
```

Obre `http://localhost:5173` i entra amb l'usuari `super_admin` i la contrasenya
d'`ADMIN_PASSWORD` del `.env` del backend (`prova-local-superadmin`, si no l'has canviada).

- **Si el port 8000 està ocupat**, arrenca el backend en un altre (`--port 8001`) i el frontend amb
  `VITE_API_TARGET=http://localhost:8001 npm run dev`. Si el 5173 està ocupat, Vite en tria un
  altre i l'escriu al terminal.
- Si `npm ci` avisa que ha bloquejat l'script d'instal·lació d'`esbuild`, pots ignorar-ho.

### 4. Carregar les dades d'exemple

Un cop dins, ves a **Configuració** (la roda dentada) **> Sistema i Fitxers > Horari de FET (.xml o .fet)** i puja
`data/exemple/teachers.xml`, un horari d'exemple generat amb FET. Fins llavors, l'aplicació avisa que falta l'XML.

Per veure com funciona, tria un dia laborable. A **Substitucions**, prem **Nova**, afegeix-hi una absència i tanca la finestra. Després, prem **Genera pendents**.

### 5. Proves (opcional)

```bash
cd backend
pip install -r requirements-dev.txt
# els tests dels PDF necessiten pdftotext (Debian/Ubuntu: sudo apt-get install poppler-utils)
pytest tests/
```

Més de 2.900 tests sobre institucions temporals amb l'horari d'exemple; la
majoria passen per l'API i comproven el que queda desat a la BD. Els de
regressió del planificador fan servir també l'horari d'exemple.

---

## Docker local (sense domini)

Si vols provar-ho amb Docker sense haver de configurar un domini ni HTTPS, hi ha un
`docker-compose.local.yml.example` que aixeca només backend + frontend (sense Caddy)
i serveix l'app a `http://localhost:8080`.

```bash
cp .env.example .env
cp docker-compose.local.yml.example docker-compose.local.yml
# El backend s'executa com a UID 10001 i ha d'escriure a data/
sudo chown -R 10001:10001 data
# Sense sudo (després, per esborrar data/ també caldrà fer-ho amb Docker):
# docker run --rm -v "$PWD/data:/d" alpine chown -R 10001:10001 /d
# Edita .env: genera SECRET_KEY (openssl rand -hex 32), posa COOKIE_SECURE=false
# (cal per a HTTP sense xifrar), un ADMIN_USERNAME no evident i una ADMIN_PASSWORD

docker compose -f docker-compose.local.yml up --build -d
```

Obre `http://localhost:8080`.

> ⚠️ Aquest mode no té HTTPS; només per a desenvolupament local. **No usar en
> producció**, els tokens viatgen en clar.

---

## Desplegar en producció

Recomanat amb Docker + Caddy (HTTPS automàtic). Et caldrà:

- Un servidor amb Docker i Docker Compose
- Un domini apuntant al servidor

### 1. Clonar i configurar

```bash
git clone https://github.com/mrtvillaret/fet-substitutions-manager.git
cd fet-substitutions-manager

cp .env.example .env
cp Caddyfile.example Caddyfile
cp docker-compose.yml.example docker-compose.yml
# El backend s'executa com a UID 10001 i ha d'escriure a data/
sudo chown -R 10001:10001 data
# Sense sudo (després, per esborrar data/ també caldrà fer-ho amb Docker):
# docker run --rm -v "$PWD/data:/d" alpine chown -R 10001:10001 /d
```

Edita el `.env`:

```env
# Obligatòria, mínim 32 caràcters. Genera-la amb: openssl rand -hex 32
SECRET_KEY=
# El nom curt del centre, sense espais ni accents; el mateix a tots dos
APP_INSTITUCIO=nom_del_centre
ADMIN_INSTITUCIO=nom_del_centre
# Obligatoris a la primera arrencada. El nom, que no sigui evident (admin, root,
# super_admin... no s'accepten); la contrasenya, de 12 caràcters o més
ADMIN_USERNAME=
ADMIN_PASSWORD=
```

Edita el `Caddyfile` i substitueix `el-teu-domini.exemple.com` pel teu domini real
(amb DNS apuntant ja al servidor).

### 2. Arrencar

```bash
docker compose up --build -d
```

Caddy obté el certificat TLS automàticament. L'aplicació estarà a
`https://{el-teu-domini}`.

L'aplicació **no arrenca** si falta `SECRET_KEY` o, en una instal·lació nova
(sense cap usuari), `ADMIN_USERNAME` o `ADMIN_PASSWORD`. No tenen valor per defecte a propòsit: així
cap instal·lació queda oberta amb credencials que consten en aquest repositori.
Si es perd l'accés del superadmin, es recupera amb `ADMIN_PASSWORD_RECUPERACIO`
(vegeu `.env.example`), que cal treure de l'entorn després de fer-la servir. La
contrasenya inicial i la de recuperació han de tenir de 12 a 128 caràcters i no poden
ser el nom de l'usuari ni el del centre ni de les més conegudes.

### 3. Primer accés

- Entra amb l'usuari i la contrasenya que has posat a `ADMIN_USERNAME` i `ADMIN_PASSWORD`
- **Canvia la contrasenya** immediatament des de Perfil
- Com que el centre encara no té horari, s'obre sol l'assistent de posada en marxa: puja-hi l'horari de
  [FET](https://lalescu.ro/liviu/fet/) (l'XML dels professors o un `.fet` amb tot fixat), tria els docents i digues
  quines activitats (guàrdies, reforços...) cobreixen classes. Després, tot es pot canviar a Configuració
- Per afegir un altre centre, crea'l a Configuració > Institucions i, a Configuració > Usuaris, crea-hi un
  usuari amb el rol Administrador. Quan hi entri, se li obrirà el mateix assistent

### Registre d'accessos

`Caddyfile.example` activa un registre d'accessos (`access log`) amb les adreces IP
escapçades i sense la query ni els noms de la URI, i en conserva com a màxim 10 fitxers
rotats durant 30 dies (configurable).

### Actualitzacions

```bash
cd /ruta/al/projecte
git pull
docker compose up --build -d
```

Si la versió nova porta una migració d'esquema, les bases de dades pendents no es
poden fer servir fins que es migren (si és la d'autenticació, el backend no arrenca).
Amb el backend aturat, feu una còpia de `data/` i feu servir `scripts.migra_esquemes`
indicant totes les BD amb `--auth` i `--data` (`--comprova` i després
`--aplica --backup-dir`; vegeu
«Esquemes i configuració persistent» a [ARQUITECTURA.md](ARQUITECTURA.md)).

---

## Estructura del projecte

```
fet-substitutions-manager/
├── backend/
│   ├── main.py                # FastAPI app + startup
│   ├── substitucions/, vigilancies/, grups/, horari/, pdf/...
│   │                          # Un paquet per mòdul: router, schemas, services, repositories
│   ├── planificador/          # Planificador d'exàmens (motor/: el motor)
│   ├── config/                # Configuració, constants, settings
│   ├── schema_migrations/     # Migracions de l'esquema (Alembic)
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── App.vue
│   │   ├── views/             # SubstitucionsView, VigilanciesView, SchedulerView...
│   │   ├── components/        # Dialogs, navbar, etc.
│   │   ├── ajuda/             # Text i captures de l'ajuda, ca/es/en/it
│   │   └── locales/           # Traduccions ca/es/en/it
│   ├── Dockerfile
│   └── package.json
├── data/
│   └── exemple/
│       └── teachers.xml       # Horari d'exemple generat amb FET
├── scripts/
│   ├── setup-server.sh        # Preparació inicial del servidor
│   └── sync-server.sh.example # Script de sincronització al servidor
├── docker-compose.yml.example      # Plantilla Docker Compose (copia a docker-compose.yml)
├── docker-compose.local.yml.example # Plantilla per a proves locals sense domini
├── Caddyfile.example          # Plantilla Caddy (copia a Caddyfile)
└── .env.example               # Plantilla variables d'entorn (copia a .env)
```

---

## Dades d'exemple

El directori `data/exemple/` inclou un `teachers.xml`: un horari d'exemple
generat amb [FET](https://lalescu.ro/liviu/fet/).

---

## Backups

Totes les dades es troben a la carpeta `./data/`. Fes còpies periòdiques d'aquesta carpeta amb l'eina que prefereixis (cron + rsync, rclone a un núvol, etc.).

```bash
# Exemple mínim amb rsync
rsync -a /ruta/al/projecte/data/ /backup/gestor-data/
```

---

## Fet amb IA

Un projecte de Martí Villaret Ausellé, desenvolupat amb IA (Claude Code).
També s'han fet amb IA les traduccions i l'ajuda, i hi pot haver errors: qualsevol correcció és benvinguda,
a [Issues](https://github.com/mrtvillaret/fet-substitutions-manager/issues).

El programa en si no fa servir IA: assigna les substitucions amb regles i càlculs, i no envia dades a cap servei d'IA.

---

## Llicència

Publicat sota la [GNU Affero General Public License, versió 3 o posterior](LICENSE).

Copyright (C) 2026 Martí Villaret Ausellé.
