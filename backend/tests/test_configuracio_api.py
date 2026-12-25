"""
Configuració del centre (/api/settings): què es desa, qui ho pot desar i què
en surt.
"""

from datetime import date

import pytest
from suport_api import client_per, crea_app, crea_usuari, entra, nova_institucio
from suport_noms import unic

from configuracio import router as configuracio
from configuracio.repositories import ConfiguracioRepository
from database import get_data_db_session
from horari import context as horari_context
from models import Professor, Substitucio, Vigilancia
from rate_limit import limiter

APP = crea_app(configuracio.router)
URL = "/api/settings"
DILLUNS = "2026-04-20"


@pytest.fixture(autouse=True)
def _limiter_net():
    limiter.reset()
    yield


def _client(centre, rol="admin"):
    nom = f"{rol}_{unic()}"
    crea_usuari(nom, centre, rol)
    return entra(client_per(APP), nom)


def test_desar_la_configuracio_amb_el_camp_institucio_nomes_canvia_l_idioma():
    # La pantalla envia sempre el camp institucio (el centre de qui desa): el
    # superadmin que desava des d'un altre centre canviava el per defecte del servidor
    centre = nova_institucio()

    resposta = _client(centre, "super_admin").put(URL, json={"institucio": centre, "idioma": "es"})

    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["changed"] == ["Idioma → es"]


def test_desar_la_configuracio_no_escriu_a_la_bd_del_centre_per_defecte(monkeypatch):
    # Abans, en desar l'idioma, les dates o els docents, es tornava a llegir
    # la configuració del centre per defecte del servidor i s'hi escrivien les
    # claus que hi faltaven
    centre, per_defecte = nova_institucio(amb_xml=True), nova_institucio()
    monkeypatch.setenv("APP_INSTITUCIO", per_defecte)
    with get_data_db_session(per_defecte) as db:
        abans = ConfiguracioRepository.get_all_as_dict(db)

    cos = {"idioma": "es", "data_inici_estadistiques": "2026-09-01", "docents_fora": ["Prof 9"]}
    resposta = _client(centre).put(URL, json=cos)

    assert resposta.status_code == 200, resposta.text
    with get_data_db_session(per_defecte) as db:
        assert ConfiguracioRepository.get_all_as_dict(db) == abans
    with get_data_db_session(centre) as db:
        assert ConfiguracioRepository.get(db, "idioma") == "es"


def test_canviar_els_docents_del_gestor_nomes_buida_l_horari_del_centre():
    # Abans es buidava la memòria cau de l'horari de tots els centres
    centre, altre = nova_institucio(amb_xml=True), nova_institucio(amb_xml=True)
    del_centre, de_l_altre = (
        horari_context.get_horari(centre, data_iso=date.fromisoformat(DILLUNS)),
        horari_context.get_horari(altre, data_iso=date.fromisoformat(DILLUNS)),
    )

    resposta = _client(centre).put(URL, json={"docents_fora": ["Prof 13", " Prof 13 ", ""]})

    assert resposta.status_code == 200, resposta.text
    assert horari_context.get_horari(altre, data_iso=date.fromisoformat(DILLUNS)) is de_l_altre
    nou = horari_context.get_horari(centre, data_iso=date.fromisoformat(DILLUNS))
    assert nou is not del_centre and "Prof 13" not in nou.professors
    assert len(nou.professors) == len(del_centre.professors) - 1 and "Prof 13" in nou.tots_professors
    assert _client(centre).get(URL).json()["docents_fora"] == ["Prof 13"]  # nets i sense repetits
    with get_data_db_session(centre) as db:  # els actius, sense esperar la sincronització de l'endemà
        assert {p.nom for p in db.query(Professor).filter_by(actiu=True)} == set(nou.professors)


def _config_del_centre(centre, clau):
    with get_data_db_session(centre) as db:
        return ConfiguracioRepository.get(db, clau)


def test_desar_la_configuracio_es_tot_o_res():
    # L'admin no pot canviar el nom visible: abans, l'idioma (enviat al
    # mateix temps) ja s'havia desat quan arribava el 403
    centre = nova_institucio()

    resposta = _client(centre).put(URL, json={"idioma": "en", "institucio_display_name": "Nom nou"})

    assert resposta.status_code == 403
    assert _config_del_centre(centre, "idioma") is None
    assert _config_del_centre(centre, "institucio_display_name") is None


@pytest.mark.parametrize(
    "cos",
    [
        {"idioma": "xx"},
        {"data_inici_estadistiques": "no és una data"},
        {"data_final_estadistiques": "2027-02-30"},
        {"idioma": "es", "data_inici_estadistiques": "1/9/2026"},
    ],
)
def test_un_idioma_desconegut_o_una_data_mal_escrita_donen_400_i_no_es_desa_res(cos):
    centre = nova_institucio()

    resposta = _client(centre).put(URL, json=cos)

    assert resposta.status_code == 400, resposta.text
    for clau in ("idioma", "data_inici_estadistiques", "data_final_estadistiques"):
        assert _config_del_centre(centre, clau) is None


def test_els_idiomes_i_les_dates_valids_es_desen():
    centre = nova_institucio()
    cos = {"idioma": "it", "data_inici_estadistiques": "2026-09-01", "data_final_estadistiques": "2027-06-30"}

    assert _client(centre).put(URL, json=cos).status_code == 200
    assert [_config_del_centre(centre, clau) for clau in cos] == list(cos.values())


def test_no_es_poden_treure_tots_els_docents_del_gestor():
    centre = nova_institucio(amb_xml=True)
    tots = sorted(horari_context.get_horari(centre, data_iso=date.fromisoformat(DILLUNS)).tots_professors)
    resposta = _client(centre).put(URL, json={"docents_fora": tots})
    assert (resposta.status_code, resposta.json()["codi"]) == (400, "cap_docent_al_gestor")
    assert _config_del_centre(centre, "docents_fora") is None
    assert _client(centre).put(URL, json={"docents_fora": []}).status_code == 200  # hi surten tots


def test_no_es_pot_treure_un_docent_amb_feina_d_avui_endavant(monkeypatch):
    centre = nova_institucio(amb_xml=True)
    monkeypatch.setattr("configuracio.services.rellotge.avui", lambda: date.fromisoformat(DILLUNS))
    absent, substitut, vigilant, d_ahir, lliure = horari_context.get_horari(
        centre, data_iso=date.fromisoformat(DILLUNS)
    ).tots_professors[:5]
    with get_data_db_session(centre) as db:
        for dia, qui, per_qui in (
            ("2026-04-22", absent, None),
            ("2026-04-20", "Un altre", substitut),
            ("2026-04-19", d_ahir, d_ahir),
        ):
            db.add(Substitucio(data=date.fromisoformat(dia), hora="09:00", professor_absent=qui, substitut=per_qui))
        for dia, qui in (("2026-04-21", vigilant), ("2026-05-04", absent), ("2026-04-19", d_ahir)):
            db.add(
                Vigilancia(
                    data=date.fromisoformat(dia),
                    hora="09:00",
                    tipus="Prova",
                    grups="A",
                    aula="1",
                    nivell="1",
                    vigilant=qui,
                )
            )
        db.commit()
    client = _client(centre)

    resposta = client.put(URL, json={"idioma": "es", "docents_fora": [absent, substitut, vigilant, d_ahir, lliure]})
    assert (resposta.status_code, resposta.json()["codi"]) == (400, "docents_amb_feina")
    assert resposta.json()["params"] == {
        "docents": f"{absent} (22/04/2026), {substitut} (20/04/2026), {vigilant} (21/04/2026)"
    }
    assert _config_del_centre(centre, "idioma") is None  # tot o res
    assert client.put(URL, json={"docents_fora": [d_ahir, lliure]}).status_code == 200


def test_un_interval_d_estadistiques_invertit_dona_400_tambe_amb_una_sola_data():
    # Codex (revisió 5, I3.8): es desava, i després Estadístiques el rebutjava
    centre = nova_institucio()
    client = _client(centre)
    invertit = client.put(
        URL, json={"data_inici_estadistiques": "2026-09-06", "data_final_estadistiques": "2026-09-05"}
    )
    assert (invertit.status_code, invertit.json()["codi"]) == (400, "interval_informe_invertit")
    assert client.put(URL, json={"data_inici_estadistiques": "2026-09-06"}).status_code == 200
    nomes_final = client.put(URL, json={"idioma": "es", "data_final_estadistiques": "2026-09-05"})
    assert (nomes_final.status_code, nomes_final.json()["codi"]) == (400, "interval_informe_invertit")
    assert _config_del_centre(centre, "data_final_estadistiques") is None
    assert _config_del_centre(centre, "idioma") is None


def test_la_configuracio_no_diu_la_carpeta_del_servidor_ni_no_substituir():
    # La pantalla no feia servir cap dels dos camps, i data_dir era un camí del servidor
    cos = _client(nova_institucio()).get(URL).json()

    assert "data_dir" not in cos and "no_substituir" not in cos
    assert {"institucio", "idioma", "te_logo", "xml_missing", "docents_fora"} <= set(cos)
