"""Prova l'executable acabat de fer, com qui l'obre per primer cop (només llibreria estàndard).

python executable/prova.py <executable>
"""

import base64
import contextlib
import hmac
import http.cookiejar
import json
import os
import re
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

PORT = "8579"
WEB = f"http://127.0.0.1:{PORT}"
XML = Path(__file__).resolve().parents[1] / "data" / "exemple" / "teachers.xml"
DIA, EXAMENS = "2026-11-17", ["2026-11-30", "2026-12-01"]
navegador = urllib.request.build_opener(
    urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
)


def demana(metode, ruta, dades=None, tipus="application/json", **capcaleres):
    cos = dades if isinstance(dades, bytes) or dades is None else json.dumps(dades).encode()
    peticio = urllib.request.Request(WEB + ruta, cos, {"Content-Type": tipus, **capcaleres}, method=metode)  # noqa: S310 — adreça fixa
    with navegador.open(peticio, timeout=150) as resposta:
        contingut = resposta.read()
        return json.loads(contingut) if "json" in resposta.headers["Content-Type"] else (resposta.headers, contingut)


def obre(executable, dades):
    # BROWSER: a Linux, que no obri cap finestra
    return subprocess.Popen(  # noqa: S603 — el que diu qui la llança
        [executable], env={**os.environ, "DATA_DIR": str(dades), "GESTOR_PORT": PORT, "BROWSER": "true"}
    )


def engega(executable, dades):
    proces = obre(executable, dades)
    for _ in range(120):
        try:
            demana("GET", "/api/health")
            return proces
        except OSError:
            assert proces.poll() is None, "s'ha tancat sol"
            time.sleep(0.5)
    raise AssertionError("no respon")


def entra(dades):
    """L'enllaç amb què el programa obre el navegador; sense, o amb un altre, no s'hi entra."""
    secretes = dict(linia.split("=", 1) for linia in (dades / "gestor.env").read_text("utf-8").splitlines())
    b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=")  # noqa: E731
    cos = b64(b'{"alg":"HS256","typ":"JWT"}') + b"." + b64(json.dumps({"exp": int(time.time()) + 60}).encode())
    for clau, codi in (("una-altra", 401), (secretes["SECRET_KEY"] + "-enllac", 200)):
        firma = b64(hmac.new(clau.encode(), cos, "sha256").digest())
        demana("GET", f"/entra?clau={(cos + b'.' + firma).decode()}")
        try:
            demana("GET", "/api/users/profile")
            assert codi == 200, "ha entrat sense permís"
        except urllib.error.HTTPError as e:
            assert e.code == codi


def pestanya(missatge, origen=WEB):
    """Una pàgina oberta que diu `missatge` i es tanca; False si no s'hi pot connectar."""
    with socket.create_connection(("127.0.0.1", int(PORT)), timeout=10) as canal:
        canal.sendall(
            f"GET /pestanya HTTP/1.1\r\nHost: 127.0.0.1:{PORT}\r\nOrigin: {origen}\r\nUpgrade: websocket\r\n"
            "Connection: Upgrade\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: MDEyMzQ1Njc4OTAxMjM0NQ==\r\n\r\n".encode()
        )
        if b" 101 " not in canal.recv(1000).split(b"\r\n")[0]:
            return False
        canal.sendall(bytes([0x81, 0x80 | len(missatge), 0, 0, 0, 0]) + missatge.encode())  # text, màscara zero
        time.sleep(0.5)
    return True


def fes_un_dia():
    # Les pantalles: la pàgina, una adreça interna i el programa amb el seu tipus
    for ruta in ("/", "/vigilancies"):
        assert b'<div id="app">' in demana("GET", ruta)[1]
    script = re.search(rb'src="(/assets/[^"]+\.js)"', demana("GET", "/")[1])[1].decode()
    assert demana("GET", script)[0]["Content-Type"].startswith("text/javascript")
    assert demana("GET", "/teachers.xml")[1] == XML.read_bytes(), "falta l'horari d'exemple"
    try:
        demana("GET", "/", Host="una-altra.example")
        raise AssertionError("accepta el nom d'una altra web")
    except urllib.error.HTTPError as e:
        assert e.code == 400
    print("pantalles: bé")

    limit = "limit-de-la-prova"
    cos = (
        (
            f'--{limit}\r\nContent-Disposition: form-data; name="data_inici"\r\n\r\n2026-09-01\r\n--{limit}\r\n'
            'Content-Disposition: form-data; name="file"; filename="teachers.xml"\r\nContent-Type: application/xml\r\n\r\n'
        ).encode()
        + XML.read_bytes()
        + f"\r\n--{limit}--\r\n".encode()
    )
    demana("POST", "/api/files/upload-xml", cos, f"multipart/form-data; boundary={limit}")
    demana("POST", "/api/cursos", {"nom": "2026-2027", "data_inici": "2026-09-01"})
    demana("PUT", "/api/prioritats/desar-tot", {
        "ordre_categories": [["alliberat"], ["Guàrdia"]], "pesos": {"alliberat": 1, "Guàrdia": 1},
        "categories_actives": [True, True],
    })  # fmt: skip
    absencia = {"hores_absencia": ["09:00", "10:00", "11:30", "12:30"], "hores_servei": [], "updated_at_map": {}}
    demana("PUT", f"/api/substitucions/{DIA}/absencies/Prof%2028", absencia)
    demana("POST", f"/api/substitucions/{DIA}/generar?regenerar_tot=false")
    files = demana("GET", f"/api/substitucions/{DIA}")
    files = files if isinstance(files, list) else files["substitucions"]
    assert any(f["substitut"] for f in files), "cap substitut"
    print("substitucions:", len(files))

    # Els documents: el PDF (lletra, icones i idioma), i l'ODT i el DOCX (plantilles de les llibreries)
    for format_pdf in ("hores", "dia"):
        assert demana("GET", f"/api/pdf/complete/{DIA}?format={format_pdf}")[1].startswith(b"%PDF")
    tria = demana("GET", f"/api/ordre-guardies?data={DIA}")
    activitats = [a for c in tria["categories"] for a in c["activitats"]]
    for format_full in ("odt", "docx"):
        full = demana("POST", f"/api/ordre-guardies/exporta?data={DIA}&format={format_full}",
                      {"activitats": activitats, "professors": tria["professors"]})[1]  # fmt: skip
        assert full.startswith(b"PK")
    print("PDF, ODT i DOCX: bé")

    propostes = demana("GET", "/api/config/importar-assignacions/preview")["propostes"]
    propostes = [p for p in propostes if p["nivell"] == "2-BAT" and p["assignatura"] in ("Anglès", "Història")]
    demana("POST", "/api/config/importar-assignacions", {"propostes": propostes, "overwrite": True})
    hores = {h: {"a": True, "i": True} for h in ("09:00", "11:30")}
    demana("PUT", "/api/scheduler/config", {
        "nivells_actius": ["2-BAT"], "durada_titular": 1, "durada_examen": 1,
        "alliberaments_per_nivell": {"2-BAT": {"dates": EXAMENS, "config": dict.fromkeys(EXAMENS, hores)}},
    })  # fmt: skip
    for motor in ("v2-backtrack", "v2", "v3"):
        demana("POST", "/api/scheduler/generate", {
            "data_inici": EXAMENS[0], "data_final": EXAMENS[1], "selected_dates": EXAMENS,
            "dies_utilitzar": ["Dilluns", "Dimarts"], "motor": motor, "random_seed": 1,
        })  # fmt: skip
        print("planificador:", motor)


def prova_versions(executable, dades):
    """Les dades d'una versió anterior s'adapten, amb còpia; les d'una de més nova no es toquen."""
    base, copies = dades / "centre" / "gestor.db", dades / "copia-abans-d-actualitzar"

    def sql(fitxer, *ordres):
        with contextlib.closing(sqlite3.connect(fitxer)) as con, con:
            return [con.execute(ordre).fetchall() for ordre in ordres][-1]

    actual = sql(base, "SELECT version_num FROM alembic_version")
    abans = sql(base, "SELECT * FROM substitucions ORDER BY id")
    for _ in range(2):  # el segon cop, la còpia nova pren el lloc de l'altra
        sql(base, "DROP TABLE quota_candidats", "UPDATE alembic_version SET version_num = '0008_ordre_guardies'")
        proces = engega(executable, dades)
        assert "Prof 28" in json.dumps(demana("GET", f"/api/substitucions/{DIA}"))
        proces.kill()
        proces.wait()
        assert sql(base, "SELECT version_num FROM alembic_version") == actual
        assert sql(base, "SELECT * FROM substitucions ORDER BY id") == abans
        [copia] = copies.glob("*.db")
        assert sql(copia, "SELECT version_num FROM alembic_version") == [("0008_ordre_guardies",)]
        assert sql(copia, "SELECT * FROM substitucions ORDER BY id") == abans
    sql(base, "UPDATE alembic_version SET version_num = '9999_del_futur'")
    proces = subprocess.run(  # noqa: S603
        [executable], env={**os.environ, "DATA_DIR": str(dades), "GESTOR_PORT": PORT, "BROWSER": "true"},
        stdin=subprocess.DEVNULL, capture_output=True, timeout=60, check=False,
    )  # fmt: skip
    assert proces.returncode == 1 and b"latest version" in proces.stdout, proces.stdout
    assert sql(base, "SELECT version_num FROM alembic_version") == [("9999_del_futur",)]
    assert len(list(copies.glob("*.db"))) == 1
    print("dades d'una altra versió: bé")


def obre_dos_alhora(executable, dades):
    """Dos dobles clics seguits: se'n queda un, i l'altre acaba bé."""
    processos = [obre(executable, dades) for _ in range(2)]
    for _ in range(120):
        acabats = [p for p in processos if p.poll() is not None]
        if acabats:
            break
        time.sleep(0.5)
    [segon] = acabats
    assert segon.returncode == 0
    processos.remove(segon)
    demana("GET", "/api/health")
    return processos[0]


def main():
    executable = str(Path(sys.argv[1]).resolve())
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporal:
        dades = Path(temporal) / "Dades de l'institut Núria"
        proces = engega(executable, dades)
        try:
            entra(dades)
            fes_un_dia()
            # Obrir-lo dues vegades no n'engega un segon
            segon = engega(executable, dades)
            assert segon.wait(60) == 0
        finally:
            proces.kill()
            proces.wait()
        # En tornar-lo a obrir, hi ha el que s'havia fet
        proces = obre_dos_alhora(executable, dades)
        try:
            assert "Prof 28" in json.dumps(demana("GET", f"/api/substitucions/{DIA}"))
            assert not pestanya("atura", "http://una-altra.example"), "accepta la pàgina d'una altra web"
            assert pestanya("res"), "no accepta les seves pàgines"
            time.sleep(12)
            assert proces.poll() is None, "s'atura amb una connexió tallada"
            assert pestanya("adeu")
            assert proces.wait(30) == 0
            proces = engega(executable, dades)
            assert pestanya("atura")
            assert proces.wait(10) == 0
            print("s'atura en tancar-lo: bé")
        finally:
            proces.kill()
            proces.wait()
        prova_versions(executable, dades)
    print("tot bé")


if __name__ == "__main__":
    main()
