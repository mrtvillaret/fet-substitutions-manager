# pyinstaller executable/gestor.spec  (després de `VITE_PROGRAMA_LOCAL=1 npm run build` a frontend/)
import json
import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

ARREL = Path(SPECPATH).parent
BACKEND = ARREL / "backend"
FORA = {"tests", "venv", "__pycache__"}

# Els fitxers que el backend llegeix del disc, al mateix lloc relatiu
dades = [(str(ARREL / "frontend" / "dist"), "web"), (str(ARREL / "data" / "exemple" / "teachers.xml"), "web")]
dades += [(str(f), ".") for f in [ARREL / "LICENSE"] if f.exists()]
for f in BACKEND.rglob("*"):
    relatiu = f.relative_to(BACKEND)
    if f.is_file() and not FORA & set(relatiu.parts) and (
        relatiu.parts[0] == "schema_migrations" or f.suffix in {".json", ".mo", ".png"} or f.name == "contrasenyes_conegudes.txt"
    ):
        dades.append((str(f), str(relatiu.parent)))
dades += collect_data_files("odfdo") + collect_data_files("docx")
# Les llicències de les llibreries de Python
for linia in (BACKEND / "requirements.txt").read_text(encoding="utf-8").splitlines():
    if nom := linia.split("#")[0].split("==")[0].split("[")[0].strip():
        dades += copy_metadata(nom, recursive=True)
# La de Python mateix, que a Windows inclou les d'OpenSSL i les altres que porta
python = [f for f in (Path(sys.base_prefix) / "LICENSE.txt", Path(os.__file__).parent / "LICENSE.txt") if f.exists()]
dades.append((str(python[0]), "llicencies/Python"))
# I les de les pantalles, que en compilar-les es perden
MODULS = ARREL / "frontend"
for cami, paquet in json.loads((MODULS / "package-lock.json").read_text(encoding="utf-8"))["packages"].items():
    nom = cami.split("node_modules/")[-1]
    if not nom or paquet.get("dev") or paquet.get("optional") or nom in {"agent-base", "https-proxy-agent"}:  # només per a Node
        continue
    # @vue/devtools-api no en porta el text: és MIT i dels mateixos autors que Vue
    carpeta = MODULS / ("node_modules/vue" if nom == "@vue/devtools-api" else cami)
    textos = [f for f in carpeta.iterdir() if f.name.lower().startswith(("license", "licence", "copying", "notice"))]
    if not textos:
        raise SystemExit(f"Falta la llicència de {nom}")
    dades += [(str(f), f"llicencies/{nom}") for f in textos]

# Les migracions d'Alembic es carreguen pel camí: PyInstaller no veu què importen
a = Analysis(
    [str(ARREL / "executable" / "gestor.py")],
    pathex=[str(BACKEND)],
    datas=dades,
    hiddenimports=collect_submodules("uvicorn") + ["alembic.context", "alembic.op", "logging.config"],
    excludes=["tkinter", "readline", "setuptools"],
)
exe = EXE(
    PYZ(a.pure),
    a.scripts,
    exclude_binaries=True,
    name="GestorSubstitucions",
    console=False,  # només compta a Windows: sense finestra de terminal
    icon=str(ARREL / "frontend" / "public" / "favicon.png"),
)
COLLECT(exe, a.binaries, a.datas, name="GestorSubstitucions")
