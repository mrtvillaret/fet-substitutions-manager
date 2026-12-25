"""La manca d'XML conserva la resposta pública en moure l'error al domini."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from suport_api import client_per, crea_usuari, entra, nova_institucio
from suport_main import app_sencera

from errors_domini import MissingXmlError


@pytest.mark.parametrize("xml_path", [None, "/fitxer/inexistent.xml"])
def test_missing_xml_conserva_la_resposta_http(xml_path):
    app = FastAPI(exception_handlers=app_sencera().exception_handlers)

    @app.get("/prova")
    def prova():
        raise MissingXmlError("centre_de_prova", xml_path)

    resposta = TestClient(app).get("/prova")
    assert resposta.status_code == 400
    assert resposta.json() == {
        "detail": "Cal pujar un fitxer XML d'horari per a la institució centre_de_prova.",
        "codi": "xml_missing",
        "params": {"institucio": "centre_de_prova"},
        "xml_missing": True,
        "institucio": "centre_de_prova",
    }


def test_missing_xml_es_un_error_de_domini_amb_context():
    from errors_domini import ErrorDeDomini, MissingXmlError

    error = MissingXmlError("centre_de_prova", None)
    assert isinstance(error, ErrorDeDomini)
    assert error.codi == "xml_missing"
    assert error.params == {"institucio": "centre_de_prova"}
    assert (error.institucio, error.xml_path) == ("centre_de_prova", None)


def test_les_pantalles_d_un_centre_sense_xml_avisen_al_registre_sense_traca(caplog):
    # El primer dia, abans de pujar l'XML, és un cas esperat: una línia d'avís, sense traça sencera
    institucio = nova_institucio(amb_xml=False)
    crea_usuari(f"u_{institucio}", institucio)
    client = entra(client_per(app_sencera()), f"u_{institucio}")
    for ruta in ("/api/vigilancies/2026-04-20", "/api/pdf/2026-04-20/validacions"):
        assert client.get(ruta).status_code == 200
    avisos = [r for r in caplog.records if r.levelname == "WARNING"]
    assert avisos
    assert [r.getMessage() for r in avisos if r.exc_info] == []
