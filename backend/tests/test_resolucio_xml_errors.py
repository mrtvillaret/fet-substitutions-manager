"""Sense versió hi ha alternativa; un error de BD no és absència de dades."""

from datetime import date
from pathlib import Path

import pytest
from sqlalchemy.exc import OperationalError
from suport_api import XML_EXEMPLE, nova_institucio

from database import get_data_dir_for_institucio
from horari import context as horari_context
from horari import domain as horari_domain
from horari.domain import Dia

DATA = "2026-04-20"


@pytest.mark.parametrize("lectura", ["versio", "configuracio", "sessio"])
def test_un_error_de_bd_no_activa_cap_alternativa_xml(monkeypatch, lectura):
    centre = nova_institucio(amb_xml=True)

    def falla(*args, **kwargs):
        raise OperationalError("lectura de prova", {}, RuntimeError("BD simulada"))

    if lectura == "versio":
        monkeypatch.setattr(horari_context.XMLVersionRepository, "vigent", falla)
    elif lectura == "configuracio":
        monkeypatch.setattr(horari_context.XMLVersionRepository, "vigent", lambda *_: None)
        monkeypatch.setattr(horari_context.ConfiguracioRepository, "get", falla)
    else:
        monkeypatch.setattr(horari_context, "get_data_db_session", falla)
        monkeypatch.setattr(horari_domain, "get_data_db_session", falla)
    with pytest.raises(OperationalError, match="BD simulada"):
        _ = Dia(date.fromisoformat(DATA), centre).xml_path


def test_sense_versions_es_conserva_el_cami_de_configuracio(monkeypatch):
    centre = nova_institucio(amb_xml=True)
    assert Path(Dia(date.fromisoformat(DATA), centre).xml_path) == get_data_dir_for_institucio(centre) / "teachers.xml"


def test_un_centre_sense_xml_no_agafa_el_de_l_entorn(monkeypatch):
    # Codex (revisió 5, I3.1): APP_XML_PATH era l'alternativa global; si apuntava a
    # l'XML d'un altre centre, un centre sense XML en llegia el professorat
    monkeypatch.setenv("APP_XML_PATH", str(XML_EXEMPLE))
    assert Dia(date.fromisoformat(DATA), nova_institucio()).xml_path is None
