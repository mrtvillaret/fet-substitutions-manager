"""
Les activitats de l'horari vigent per a la configuració: a Prioritats, en
afegir a «No substituir» una activitat que té grup, la pantalla avisa que
aquell grup quedarà sense professor quan qui la fa falti (l'hora no surt a
Substitucions).
"""

from fastapi import Depends
from suport_api import client_per, crea_app, crea_usuari, entra, nova_institucio
from suport_noms import unic

from auth.dependencies import get_current_user
from horari import router as horari
from rate_limit import limiter

APP = crea_app()
APP.include_router(horari.router, dependencies=[Depends(get_current_user)])


def test_detectar_diu_quines_activitats_tenen_grup_a_l_horari_vigent():
    limiter.reset()
    centre = nova_institucio(amb_xml=True)
    usuari = f"admin_{unic()}"
    crea_usuari(usuari, centre, "admin")
    client = entra(client_per(APP), usuari)

    resposta = client.get("/api/horari/assignatures/detectar", params={"data": "2026-04-20"})

    assert resposta.status_code == 200, resposta.text
    dades = resposta.json()
    assert "Català" in dades["amb_grup"]
    assert "Guàrdia" in dades["assignatures"] and "Guàrdia" not in dades["amb_grup"]
    assert set(dades["amb_grup"]) <= set(dades["assignatures"]) | {""}
    assert dades["amb_grup"] == sorted(dades["amb_grup"])


def test_una_absencia_coberta_no_treu_activitats_del_cataleg():
    # Codex V2: la vista del dia ja no té qui té una absència coberta, i les
    # activitats que només feia ell (Història, Prof 9) desapareixien
    from datetime import date

    from absencia_coberta.repositories import AbsenciaCobertaRepository
    from database import get_data_db_session
    from horari.domain import Dia
    from horari.services import assignatures

    centre = nova_institucio(amb_xml=True)
    dia = date(2026, 4, 20)
    abans = assignatures(Dia.del_centre(dia, centre))
    assert "Història" in abans["assignatures"]
    with get_data_db_session(centre) as db:
        AbsenciaCobertaRepository.create(db, "Prof 9", dia, dia)
        db.commit()
    assert assignatures(Dia.del_centre(dia, centre)) == abans
