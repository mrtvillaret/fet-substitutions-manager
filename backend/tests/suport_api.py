"""
Utilitats compartides pels tests d'API: app mínima amb els routers que calguin,
institucions temporals (opcionalment amb l'XML d'exemple) i usuaris de prova.
Tot viu dins del DATA_DIR temporal que prepara el conftest.
"""

import functools
import shutil
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from slowapi.errors import RateLimitExceeded
from suport_noms import unic

from auth.dependencies import nomes_des_de_la_mateixa_web
from auth.repositories import UserRepository
from auth.router import router as auth_router
from auth.security import hash_password, registra_renovacio_sessio
from configuracio.repositories import ConfiguracioRepository
from database import (
    AuthSessionLocal,
    create_auth_tables,
    get_data_db_session,
    get_data_dir_for_institucio,
)
from errors_servidor import registra_gestors_errors
from models import AssignaturaPrioritat, CategoriaPrioritat
from rate_limit import limit_superat, limiter

CONTRASENYA = "contrasenya-de-prova"
XML_EXEMPLE = Path(__file__).resolve().parents[2] / "data" / "exemple" / "teachers.xml"


def crea_app(*routers):
    app = FastAPI(dependencies=[Depends(nomes_des_de_la_mateixa_web)])  # com a main.py
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, limit_superat)
    registra_gestors_errors(app)
    registra_renovacio_sessio(app)  # com a main.py
    app.include_router(auth_router)
    for router in routers:
        app.include_router(router)
    return app


def client_per(app):
    # https: la cookie de sessió es marca Secure i el client només la retorna per https.
    return TestClient(app, base_url="https://testserver")


# Categories de prioritat mínimes perquè hi hagi substituts disponibles: primer
# els professors amb el grup alliberat, després els que fan guàrdia.
PRIORITATS_PER_DEFECTE = [("Alliberats", ["alliberat"]), ("Guàrdies", ["Guàrdia"])]


def nova_institucio(amb_xml=False, prioritats=PRIORITATS_PER_DEFECTE):
    nom = f"centre_{unic()}"
    with get_data_db_session(nom) as db:  # crea la carpeta i el gestor.db
        if amb_xml:
            shutil.copy(XML_EXEMPLE, get_data_dir_for_institucio(nom) / "teachers.xml")
            ConfiguracioRepository.set(db, "xml_horari_path", "teachers.xml")
        for ordre, (categoria, assignatures) in enumerate(prioritats or [], start=1):
            cat = CategoriaPrioritat(nom=categoria, ordre=ordre, activa=True)
            db.add(cat)
            db.flush()
            for i, assignatura in enumerate(assignatures):
                # Cada assignatura pot ser un nom o un parell (nom, pes)
                nom_assig, pes = assignatura if isinstance(assignatura, tuple) else (assignatura, 1)
                db.add(AssignaturaPrioritat(assignatura=nom_assig, categoria_id=cat.id, pes=pes, ordre=i))
        db.commit()
    return nom


@functools.cache
def _prepara_usuaris():
    """Un cop per procés de tests: l'esquema de l'auth.db i el hash (Argon2, lent a
    propòsit) de la contrasenya de prova, el mateix per a tots els usuaris de prova."""
    create_auth_tables()
    return hash_password(CONTRASENYA)


def crea_usuari(username, institucio, role="user", active=True):
    password_hash = _prepara_usuaris()
    with AuthSessionLocal() as db:
        user = UserRepository.create(
            db=db,
            username=username,
            password_hash=password_hash,
            institucio=institucio,
            role=role,
            active=active,
        )
        db.commit()
        return user.id


def entra(client, username, password=CONTRASENYA):
    resp = client.post("/api/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return client


def streams_pdf(contingut: bytes) -> list:
    """Les ordres de dibuix d'un PDF de reportlab (streams descomprimits), en
    text: per comprovar colors, lletres i posicions sense cap llibreria."""
    import base64
    import re
    import zlib

    sortida = []
    for m in re.finditer(rb"<<(.*?)>>\s*stream\r?\n(.*?)endstream", contingut, re.S):
        dades, filtres = m.group(2), m.group(1)
        try:
            if b"ASCII85Decode" in filtres:
                dades = base64.a85decode(dades.strip(), adobe=True)
            if b"FlateDecode" in filtres:
                dades = zlib.decompress(dades)
        except (ValueError, zlib.error):
            continue
        sortida.append(dades.decode("latin-1"))
    return sortida


def text_pdf(contingut: bytes) -> list:
    """Els textos dibuixats en un PDF de reportlab (operadors Tj), en ordre."""
    import re

    return [t for s in streams_pdf(contingut) for t in re.findall(r"\((.*?)(?<!\\)\)\s*Tj", s)]
