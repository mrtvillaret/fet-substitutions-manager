# FET Substitutions Manager

**Gestor de guardias, sustituciones y vigilancias de exámenes**

> Aplicación web **de código abierto** para organizar las **guardias y sustituciones**
> del profesorado y las **vigilancias de exámenes** de un centro educativo: asignación
> automática y equitativa, informes en PDF e importación del horario desde
> [FET](https://lalescu.ro/liviu/fet/).
> Proyecto independiente, no vinculado a los autores de FET.

[Català](README.md) · **Castellano** · [English](README.en.md)

**[▶ Prueba la demo](https://demo.gestor.alienamrt.org)** (usuario `admin_demo`, contraseña `demo1234`) · **⬇ Descárgalo para [Windows](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/GestorSubstitucions-windows.exe) o [Linux](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/GestorSubstitucions-linux.tar.gz)** (para un solo ordenador)

[![Licencia: AGPL v3+](https://img.shields.io/badge/Licencia-AGPLv3%2B-blue.svg)](LICENSE)
![Stack](https://img.shields.io/badge/FastAPI-Vue%203-009688)
![Self-hosted](https://img.shields.io/badge/self--hosted-Docker%20%2B%20Caddy-2496ED)

<!--
  Palabras clave (para descubrimiento en buscadores):
  gestión de guardias · sustituciones del profesorado · reparto de guardias ·
  vigilancias de exámenes · cobertura de ausencias · guardias docentes ·
  teacher cover / substitute scheduling · exam invigilation · cover supervision.
-->

Si buscas un **programa de guardias escolares**, un **gestor de sustituciones del
profesorado** o una herramienta para **repartir vigilancias de exámenes** de forma
justa, este proyecto cubre todo el flujo en una sola aplicación, autoalojable y gratuita.

## Cómo probarlo

- **La demo**, sin instalar nada: [demo.gestor.alienamrt.org](https://demo.gestor.alienamrt.org). Entra con `user_demo` o con `admin_demo` (para ver las funciones de administración), contraseña `demo1234`. Se reinicia cada día a las 4:00.
  > ⚠️ La demo es **pública y compartida**: otras personas pueden estar trabajando a la vez y ver lo que introduzcáis. No subáis horarios ni datos personales reales de vuestro centro.
- **En tu ordenador**, con Windows o Linux: el programa entero, para una sola persona y sin contraseña. Véase [En tu ordenador](#en-tu-ordenador).
- **La instalación completa**, para usarlo en el centro: véase [Desplegar en producción](#desplegar-en-producción). Para probarla antes en tu ordenador, [Prueba rápida en local](#prueba-rápida-en-local).

### En tu ordenador

El mismo gestor que en el servidor, con las estadísticas y el planificador de exámenes, pero para una sola persona. Se abre en el navegador y los datos no salen del ordenador.

- **Windows** (10 o posterior, 64 bits): descarga [el instalador](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/GestorSubstitucions-windows.exe) y ábrelo. No hace falta ser administrador. El programa no está firmado, y Windows puede decir que no conoce al editor: pulsa «Más información» y «Ejecutar de todas formas». Lo encontrarás en el escritorio y en el menú Inicio, donde también está cómo desinstalarlo. Si no quieres instalar nada, descarga [el ZIP](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/GestorSubstitucions-windows.zip), descomprímelo y abre `GestorSubstitucions.exe`.
- **Linux** (64 bits, desde Ubuntu 22.04 o equivalente): descarga [el paquete](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/GestorSubstitucions-linux.tar.gz), descomprímelo y abre `GestorSubstitucions` desde un terminal.

La primera vez, sube el horario de FET. Si solo lo quieres probar, elige «Pruébalo con un horario de ejemplo»; después, para empezar de nuevo con el tuyo, cierra el programa y borra la carpeta de datos (está aquí abajo).

Para actualizarlo, instala la versión nueva encima o, con el ZIP o el paquete, cambia la carpeta del programa: los datos se conservan, porque están aparte, en `%LOCALAPPDATA%\GestorSubstitucions\dades` (Windows) o en `~/.local/share/gestor-substitucions` (Linux). Para hacer una copia, cierra el programa y copia esa carpeta. Desinstalar el programa no la borra.

## Ayuda

La ayuda está dentro del programa, en el botón **?** de la barra de arriba (en el móvil, en el menú). También la puedes descargar en PDF: [catalán](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/ajuda-ca.pdf) · [castellano](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/ajuda-es.pdf) · [inglés](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/ajuda-en.pdf) · [italiano](https://github.com/mrtvillaret/fet-substitutions-manager/releases/latest/download/ajuda-it.pdf).

---

## Capturas de pantalla

| Sustituciones diarias | Vigilancias y grupos | Planificador de exámenes |
|---|---|---|
| ![Vista de sustituciones](docs/img/es/substitucions.png) | ![Vista de vigilancias](docs/img/es/vigilancies.png) | ![Planificador de exámenes](docs/img/es/planificador.png) |

| Hoja de ausencias | Orden de guardias | Estadísticas |
|---|---|---|
| ![Hoja de ausencias con el estado de cada hora](docs/img/es/absencies.png) | ![Diálogo del Orden de guardias](docs/img/es/ordre-guardies.png) | ![Estadísticas](docs/img/es/estadistiques.png) |

También desde el móvil:

<img src="docs/img/es/mobil.png" width="240" alt="Sustituciones en el móvil">

> _Capturas hechas con la institución de ejemplo (`Prof 1`, `Prof 2`…); ningún dato real._

---

## Funcionalidades

- **Sustituciones de cada día**: apuntas quién falta y el programa propone quién cubre cada clase. Siempre lo puedes cambiar a mano
- **Ausencias de varios días**: se apuntan de una sola vez, con las mismas horas cada día
- **Ausencias cubiertas**: si un ausente ya tiene las clases cubiertas en el horario, durante esos días no aparece en ningún sitio: ni sustituye, ni hay que sustituirle, ni vigila
- **«No sustituir»**: las actividades que no hace falta cubrir, con la fecha desde la que vale cada cambio
- **Reparto según lo que toca a cada cual**: cada sustitución cuenta una parte para cada persona que podía hacerla, y se elige a quien ha hecho menos de las que le tocaban en esa franja (día de la semana y hora)
- **Vigilancias de exámenes** y grupos sin clase
- **PDF** de sustituciones, de vigilancias, de varios días e informes para la dirección
- **Estadísticas** de ausencias, sustituciones y vigilancias
- **Orden de guardias** semanal, exportable en ODT, DOCX o HTML
- **Planificador de exámenes**: busca día y hora para cada examen, con tres métodos de cálculo a elegir
- **Horario desde FET** (XML de _Free Timetabling Software_), con versiones por fechas, comparación
  de cambios y exportación de las diferencias en CSV
- **Días del horario en casi cualquier idioma**: el programa los reconoce por el nombre
- **Más de un centro** en una sola instalación, cada uno con su base de datos
- **Tres roles**: usuario (`user`), administrador del centro (`admin`) y administrador de todos los centros (`super_admin`)
- **Cuatro idiomas**: catalán, castellano, inglés e italiano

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

La sesión caduca tras 1 h sin actividad (se renueva mientras se trabaja) y, como máximo, 24 h
después de entrar. En el frontend, las llamadas a la API están solo en `src/api/`, y
`src/versioApp.js` consulta `version.json` para avisar de versiones nuevas.

Los módulos del backend y del frontend, las reglas de funcionamiento y el flujo de la generación
están en [ARQUITECTURA.md](ARQUITECTURA.md) (en catalán).

---

## Prueba rápida en local

Para probar la aplicación con los datos de ejemplo incluidos, sin Docker ni dominio.

**Requisitos:** Python 3.13 o posterior (Docker y la CI usan la 3.13) y Node.js 24 (o 22, a partir de la 22.13)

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
# {ruta del proyecto}/data y {ruta del proyecto}/data/auth.db. Las contraseñas
# (ADMIN_PASSWORD y las de los usuarios de muestra) deben tener de 12 a 128 caracteres

uvicorn main:app --reload --host 127.0.0.1 --port 8000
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
npm ci
npm run dev
```

Abre `http://localhost:5173` y entra con el usuario `super_admin` y la contraseña de
`ADMIN_PASSWORD` del `.env` del backend (`prova-local-superadmin`, si no la has cambiado).

- **Si el puerto 8000 está ocupado**, arranca el backend en otro (`--port 8001`) y el frontend con
  `VITE_API_TARGET=http://localhost:8001 npm run dev`. Si el 5173 está ocupado, Vite elige
  otro y lo escribe en el terminal.
- Si `npm ci` avisa de que ha bloqueado el script de instalación de `esbuild`, puedes ignorarlo.

### 4. Cargar los datos de ejemplo

Una vez dentro, ve a **Configuración** (la rueda dentada) **> Sistema y Archivos > Horario de FET (.xml o .fet)** y sube
`data/exemple/teachers.xml`, un horario de ejemplo generado con FET. Hasta entonces, la aplicación avisa de que falta el XML.

Para ver cómo funciona, elige un día laborable. En **Sustituciones**, pulsa **Nueva**, añade una ausencia y cierra la ventana. Después, pulsa **Generar pendientes**.

### 5. Pruebas (opcional)

```bash
cd backend
pip install -r requirements-dev.txt
# los tests de los PDF necesitan pdftotext (Debian/Ubuntu: sudo apt-get install poppler-utils)
pytest tests/
```

Más de 2.900 tests sobre instituciones temporales con el horario de ejemplo; la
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
# Sin sudo (después, para borrar data/ también habrá que hacerlo con Docker):
# docker run --rm -v "$PWD/data:/d" alpine chown -R 10001:10001 /d
# Edita .env: genera SECRET_KEY (openssl rand -hex 32), pon COOKIE_SECURE=false
# (necesario para HTTP plano), un ADMIN_USERNAME no evidente y una ADMIN_PASSWORD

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
# Sin sudo (después, para borrar data/ también habrá que hacerlo con Docker):
# docker run --rm -v "$PWD/data:/d" alpine chown -R 10001:10001 /d
```

Edita el `.env`:

```env
# Obligatoria, mínimo 32 caracteres. Genérala con: openssl rand -hex 32
SECRET_KEY=
# El nombre corto del centro, sin espacios ni acentos; el mismo en ambos
APP_INSTITUCIO=nombre_del_centro
ADMIN_INSTITUCIO=nombre_del_centro
# Obligatorios en el primer arranque. El nombre, que no sea evidente (admin, root,
# super_admin... no se aceptan); la contraseña, de 12 caracteres o más
ADMIN_USERNAME=
ADMIN_PASSWORD=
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
(sin ningún usuario), `ADMIN_USERNAME` o `ADMIN_PASSWORD`. No tienen valor por defecto a propósito: así
ninguna instalación queda abierta con credenciales que constan en este repositorio.
Si se pierde el acceso del superadmin, se recupera con `ADMIN_PASSWORD_RECUPERACIO`
(ver `.env.example`), que hay que quitar del entorno después de usarla. La
contraseña inicial y la de recuperación deben tener de 12 a 128 caracteres y no pueden
ser el nombre del usuario ni el del centro ni de las más conocidas.

### 3. Primer acceso

- Entra con el usuario y la contraseña que has puesto en `ADMIN_USERNAME` y `ADMIN_PASSWORD`
- **Cambia la contraseña** de inmediato desde Perfil
- Como el centro todavía no tiene horario, se abre solo el asistente de puesta en marcha: sube el horario de
  [FET](https://lalescu.ro/liviu/fet/) (el XML de los profesores o un `.fet` con todo fijado), elige los docentes e
  indica qué actividades (guardias, refuerzos...) cubren clases. Después, todo se puede cambiar en Configuración
- Para añadir otro centro, créalo en Configuración > Instituciones y, en Configuración > Usuarios, crea un
  usuario con el rol Administrador. Cuando entre, se le abrirá el mismo asistente

### Registro de accesos

`Caddyfile.example` activa un registro de accesos (`access log`) con las direcciones IP
recortadas y sin la query ni los nombres de la URI, y conserva como máximo 10 ficheros
rotados durante 30 días (configurable).

### Actualizaciones

```bash
cd /ruta/al/proyecto
git pull
docker compose up --build -d
```

Si la nueva versión trae una migración de esquema, las bases de datos pendientes no
se pueden usar hasta que se migran (si es la de autenticación, el backend no arranca).
Con el backend parado, haced una copia de `data/` y usad `scripts.migra_esquemes`
indicando todas las BD con `--auth` y `--data` (`--comprova` y después
`--aplica --backup-dir`; véase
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
│   │   ├── ajuda/             # Texto y capturas de la ayuda, ca/es/en/it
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

## Hecho con IA

Un proyecto de Martí Villaret Ausellé, desarrollado con IA (Claude Code).
También se han hecho con IA las traducciones y la ayuda, y puede haber errores: cualquier corrección es bienvenida,
en [Issues](https://github.com/mrtvillaret/fet-substitutions-manager/issues).

El programa en sí no usa IA: asigna las sustituciones con reglas y cálculos, y no envía datos a ningún servicio de IA.

---

## Licencia

Publicado bajo la [GNU Affero General Public License, versión 3 o posterior](LICENSE).

Copyright (C) 2026 Martí Villaret Ausellé.
