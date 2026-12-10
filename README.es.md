# Gestor de Guardias, Sustituciones y Vigilancias de Exámenes

> Aplicación web **de código abierto**, desarrollada con **Claude Code**, para organizar las **guardias y sustituciones**
> del profesorado y las **vigilancias de exámenes** de un centro educativo: asignación
> automática y equitativa, informes en PDF e importación del horario desde
> [FET](https://lalescu.ro/liviu/fet/).

[Català](README.md) · **Castellano** · [English](README.en.md)

[![Licencia: AGPL v3+](https://img.shields.io/badge/Licencia-AGPLv3%2B-blue.svg)](LICENSE)
![Stack](https://img.shields.io/badge/FastAPI-Vue%203-009688)
![Self-hosted](https://img.shields.io/badge/self--hosted-Docker%20%2B%20Caddy-2496ED)

**Demo pública:** [demo.gestor.alienamrt.org](https://demo.gestor.alienamrt.org) — entra con `user_demo` o `admin_demo` (para ver las funciones de administración), contraseña `demo1234`. _La demo se reinicia cada día a las 4:00._

> ⚠️ La demo es **pública y compartida**: otras personas pueden estar trabajando a la vez y ver lo que introduzcáis. No subáis horarios ni datos personales reales de vuestro centro.

<!--
  Palabras clave (para descubrimiento en buscadores):
  gestión de guardias · sustituciones del profesorado · reparto de guardias ·
  vigilancias de exámenes · cobertura de ausencias · guardias docentes ·
  teacher cover / substitute scheduling · exam invigilation · cover supervision.
-->

Si buscas un **programa de guardias escolares**, un **gestor de sustituciones del
profesorado** o una herramienta para **repartir vigilancias de exámenes** de forma
justa, este proyecto cubre todo el flujo en una sola aplicación, autoalojable y gratuita.

---

## Capturas de pantalla

| Sustituciones diarias | Vigilancias y grupos | Planificador de exámenes |
|---|---|---|
| ![Vista de sustituciones](docs/img/substitucions.png) | ![Vista de vigilancias](docs/img/vigilancies.png) | ![Planificador de exámenes](docs/img/planificador.png) |

> _Capturas hechas con la institución de ejemplo (`Prof 1`, `Prof 2`…); ningún dato real._

---

## Funcionalidades

- **Guardias y sustituciones diarias** con asignación automática de sustitutos
- **Vigilancias de exámenes** y gestión de grupos sin clase
- **Reparto equitativo** de tareas según carga y restricciones configurables
- **Exportación a PDF** (sustituciones, vigilancias, intervalos, informes de dirección)
- **Planificador de exámenes** con optimización automática (3 motores de generación)
- **Importación de horario desde FET** (XML de _Free Timetabling Software_)
- **Multi-institución**: una base de datos por centro, autenticación global
- **Roles**: `super_admin`, `admin`, `user`
- **Multilingüe**: catalán, castellano, inglés e italiano

## Arquitectura

**Stack:** FastAPI + Vue 3 + PrimeVue 4 · SQLite · Docker + Caddy

### Topología (runtime)

```
Caddy (reverse proxy + HTTPS)
  ├── /api/*  →  backend:8000  (FastAPI)
  └── /*      →  frontend:80   (Vue 3 + Nginx)

data/
  ├── auth.db          # Usuarios globales
  └── {institucion}/
      ├── gestor.db    # Datos del centro
      └── *.xml        # Horario FET del centro (los PDF no se guardan: se generan y se envían)
```

### Backend (FastAPI)

- `main.py` — punto de entrada, registra los routers de cada módulo en `/api/*`
- Un paquete por módulo (`substitucions/`, `vigilancies/`, `grups/`, `horari/`,
  `pdf/`, `planificador/`, `auth/`, `usuaris/`...), cada uno con `router.py`
  (solo HTTP), `schemas.py`, `services.py` (reglas, sin HTTP) y
  `repositories.py` (consultas); el detalle y las reglas entre capas, en
  `ARQUITECTURA.md`
- `substitucions/domain.py` — `DiaEscolar`: el estado de un día leído una sola
  vez y la regla de cuándo un sustituto ya no puede serlo
- `planificador/motor/` — motor de planificación de exámenes con 3 estrategias
  (voraz v2, backtracking v2-backtrack, recocido simulado v3) y un modelo de
  restricciones configurable
- `pdf/` — PDF (sustituciones, vigilancias, intervalos, disponibles e
  informes de dirección y del profesorado)
- `models.py` — modelos SQLAlchemy; `schema_migrations/` — migraciones (Alembic)
- `auth/` — autenticación JWT con cookie httpOnly; la sesión caduca tras 1 h
  sin actividad (se renueva mientras se trabaja) y como máximo 24 h después
  de entrar
- `usuaris/` — gestión de usuarios (admin del centro y superadmin)
- `prioritats/` — orden y peso de las actividades para elegir sustitutos y
  «No sustituir»
- `absencia_coberta/` — ausencias cubiertas: un profesor ausente que tiene las
  clases cubiertas en el XML queda fuera del horario de los días de la ausencia
- `noms.py` — los nombres de profesores, asignaturas y aulas, sin espacios al
  principio ni al final (`migracions/noms_nets.py` adapta los datos guardados)

### Frontend (Vue 3)

- Sin Vue Router: la pantalla, la fecha de trabajo y el diálogo abierto van en
  la dirección (`src/adreca.js`), y «Atrás» y los enlaces directos funcionan
- 4 vistas principales: `SubstitucionsView`, `VigilanciesView`, `GrupsView`,
  `SchedulerView` (planificador de exámenes)
- Composables en `views/scheduler/use*.js` para la lógica de cada subárea
  del planificador (API, resultados, restricciones, franjas, incidencias)
- i18n con `vue-i18n`: traducciones en `locales/{ca,es,en,it}.json`
- Estado global (usuario, centro, fecha de trabajo) en `src/composables/`;
  llamadas HTTP solo en `src/api/`

### Reglas de funcionamiento

- Un profesor queda libre si su grupo está marcado sin clase a esa hora
  (exactamente, también las agrupaciones) o si él está liberado.
- Solo asignan sustitutos los botones «Generar pendientes», «Regenerar todo» y
  «Reasignar» (en la validación antes del PDF). Los cambios del día (liberados, ausencias, ausencias cubiertas)
  quitan los sustitutos que ya no pueden serlo y dejan la fila pendiente, con un
  aviso.
- Un profesor con una ausencia cubierta (tiene las clases cubiertas en el XML,
  por un sustituto o por otros profesores) queda fuera de todo durante el
  período: ni sustituye, ni es sustituido, ni vigila.

Para el mapa de dependencias completo, las reglas en detalle y el flujo de la
generación, ver [ARQUITECTURA.md](ARQUITECTURA.md) (en catalán).

---

## Prueba rápida en local

Para probar la aplicación con los datos de ejemplo incluidos, sin Docker ni dominio.

**Requisitos:** Python 3.13 (como mínimo 3.12) y Node.js 22 o superior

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
# Edita .env: pon rutas absolutas en DATA_DIR y AUTH_DB_PATH apuntando a
# {ruta del proyecto}/data y {ruta del proyecto}/data/auth.db

uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

El backend crea automáticamente las BD (`auth.db` y `data/{APP_INSTITUCIO}/gestor.db`)
en el primer arranque y, si aún no hay ningún usuario, un super_admin según
`ADMIN_USERNAME`/`ADMIN_PASSWORD` del `.env`.

API disponible en `http://localhost:8000` · Documentación en `http://localhost:8000/docs`
(solo con `ENVIRONMENT=development`; en cualquier otro entorno no se publica).

### 3. Frontend

En otra terminal:

```bash
cd frontend
npm install
npm run dev
```

Abre `http://localhost:5173` y entra con las credenciales `super_admin` definidas
en el `.env` del backend. El frontend en dev apunta al
backend mediante el proxy de Vite.

### 4. Cargar los datos de ejemplo

Una vez dentro, ve a **Configuración > Sistema y Archivos > Archivo XML de FET** y sube `data/exemple/teachers.xml`.
Es un horario de ejemplo generado con FET.

### 5. Pruebas (opcional)

```bash
cd backend
pip install -r requirements-dev.txt
# los tests de los PDF necesitan pdftotext (Debian/Ubuntu: sudo apt-get install poppler-utils)
pytest tests/
```

Más de 2.600 tests sobre instituciones temporales con el horario de ejemplo; la
mayoría pasan por la API y comprueban lo que queda guardado en la BD. Los de
regresión del planificador usan también el horario de ejemplo.

---

## Docker local (sin dominio)

Si quieres probarlo con Docker sin configurar dominio ni HTTPS, hay un
`docker-compose.local.yml.example` que levanta solo backend + frontend (sin Caddy)
y sirve la app en `http://localhost:8080`.

```bash
cp .env.example .env
cp docker-compose.local.yml.example docker-compose.local.yml
# El backend se ejecuta como UID 10001 y debe escribir en data/
sudo chown -R 10001:10001 data
# Edita .env: genera SECRET_KEY (openssl rand -hex 32), pon COOKIE_SECURE=false
# (necesario para HTTP plano) y una ADMIN_PASSWORD

docker compose -f docker-compose.local.yml up --build -d
```

Abre `http://localhost:8080`.

> ⚠️ Este modo no tiene HTTPS; solo para desarrollo local. **No usar en
> producción**, los tokens viajan en claro.

---

## Desplegar en producción

Recomendado con Docker + Caddy (HTTPS automático). Necesitarás:

- Un servidor con Docker y Docker Compose
- Un dominio apuntando al servidor

### 1. Clonar y configurar

```bash
git clone https://github.com/mrtvillaret/fet-substitutions-manager.git
cd fet-substitutions-manager

cp .env.example .env
cp Caddyfile.example Caddyfile
cp docker-compose.yml.example docker-compose.yml
# El backend se ejecuta como UID 10001 y debe escribir en data/
sudo chown -R 10001:10001 data
```

Edita el `.env`:

```env
SECRET_KEY=        # obligatoria — genérala con: openssl rand -hex 32
APP_INSTITUCIO=nombre_del_centro    # slug sin espacios/acentos
ADMIN_INSTITUCIO=nombre_del_centro  # idéntico a APP_INSTITUCIO
ADMIN_PASSWORD=una-contrasena-segura   # obligatoria en el primer arranque
```

Edita el `Caddyfile` y sustituye `el-teu-domini.exemple.com` por tu dominio real
(con DNS apuntando ya al servidor).

### 2. Arrancar

```bash
docker compose up --build -d
```

Caddy obtiene el certificado TLS automáticamente. La aplicación estará en
`https://{tu-dominio}`.

La aplicación **no arranca** si falta `SECRET_KEY` o, en una instalación nueva
(sin ningún usuario), `ADMIN_PASSWORD`. No tienen valor por defecto a propósito: así
ninguna instalación queda abierta con credenciales que constan en este repositorio.
Si se pierde el acceso del superadmin, se recupera con `ADMIN_PASSWORD_RECUPERACIO`
(ver `.env.example`), que hay que quitar del entorno después de usarla.

### 3. Primer acceso

- Entra como `super_admin` con la contraseña definida en `ADMIN_PASSWORD`
- **Cambia la contraseña** de inmediato desde Configuración > Usuarios
- Sube el XML de tu centro (generado por [FET](https://lalescu.ro/liviu/fet/))
  desde Configuración > Sistema y Archivos > Archivo XML de FET

### Registro de accesos

Si activáis el `access log` del proxy (ver `Caddyfile.example`), se guardan
direcciones IP. El ejemplo trae un plazo de conservación configurable.

### Actualizaciones

```bash
cd /ruta/al/proyecto
git pull
docker compose up --build -d
```

Si la nueva versión trae una migración de esquema, el backend no arranca hasta
que se migran las bases de datos: haced una copia de `data/` y usad
`scripts.migra_esquemes` (`--comprova` y después `--aplica --backup-dir`; véase
«Esquemes i configuració persistent» en [ARQUITECTURA.md](ARQUITECTURA.md), en catalán).

---

## Estructura del proyecto

```
fet-substitutions-manager/
├── backend/
│   ├── main.py                # App FastAPI + arranque
│   ├── substitucions/, vigilancies/, grups/, horari/, pdf/...
│   │                          # Un paquete por módulo: router, schemas, services, repositories
│   ├── planificador/          # Planificador de exámenes (motor/: el motor)
│   ├── config/                # Configuración, constantes, ajustes
│   ├── schema_migrations/     # Migraciones del esquema (Alembic)
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── App.vue
│   │   ├── views/             # SubstitucionsView, VigilanciesView, SchedulerView...
│   │   ├── components/        # Diálogos, barra de navegación, etc.
│   │   └── locales/           # Traducciones ca/es/en/it
│   ├── Dockerfile
│   └── package.json
├── data/
│   └── exemple/
│       └── teachers.xml       # Horario de ejemplo generado con FET
├── scripts/
│   ├── setup-server.sh        # Preparación inicial del servidor
│   └── sync-server.sh.example # Script de sincronización con el servidor
├── docker-compose.yml.example      # Plantilla Docker Compose (copiar a docker-compose.yml)
├── docker-compose.local.yml.example # Plantilla para pruebas locales sin dominio
├── Caddyfile.example          # Plantilla Caddy (copiar a Caddyfile)
└── .env.example               # Plantilla de variables de entorno (copiar a .env)
```

---

## Datos de ejemplo

El directorio `data/exemple/` incluye un `teachers.xml`: un horario de ejemplo
generado con [FET](https://lalescu.ro/liviu/fet/).

---

## Copias de seguridad

Todos los datos están en la carpeta `./data/`. Haz copias periódicas de esta carpeta
con la herramienta que prefieras (cron + rsync, rclone a la nube, etc.).

```bash
# Ejemplo mínimo con rsync
rsync -a /ruta/al/proyecto/data/ /backup/gestor-data/
```

---

## Licencia

Publicado bajo la [GNU Affero General Public License, versión 3 o posterior](LICENSE).

Copyright (C) 2026 Martí Villaret Ausellé.
