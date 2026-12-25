"""
Tests d'autenticació i permisos: login/logout, validació del testimoni,
rols i gestió d'usuaris entre institucions.

No importa main.py (que carrega el .env i crea els usuaris inicials): munta
l'app mínima de suport_api amb els routers d'auth i d'usuaris i les
dependències reals de permisos. Tot passa sobre l'auth.db i les institucions
temporals que prepara el conftest.
"""

from datetime import UTC, timedelta
from pathlib import Path

import jwt
import pytest
from fastapi import Depends
from suport_api import CONTRASENYA, client_per, crea_app, crea_usuari, entra, nova_institucio
from suport_noms import unic
from suport_rellotge import ARA

import auth.services as serveis_auth
import rellotge
from auth.dependencies import require_admin, require_super_admin, require_user
from auth.domain import UsuariActual
from auth.repositories import UserRepository
from auth.security import ALGORISME, create_access_token, decode_access_token, hash_password, verify_password
from config import settings
from config.auth import get_config_auth
from database import AuthSessionLocal
from errors_domini import NoAutenticat, NoTrobat
from rate_limit import limiter
from usuaris.router import router as usuaris_router


def _app():
    app = crea_app(usuaris_router)

    @app.get("/prova/user")
    def nomes_user(u=Depends(require_user)):
        return {"username": u.username, "institucio": u.institucio}

    @app.get("/prova/admin")
    def nomes_admin(u=Depends(require_admin)):
        return {"username": u.username}

    @app.get("/prova/super")
    def nomes_super(u=Depends(require_super_admin)):
        return {"username": u.username}

    return app


APP = _app()


def _nova_institucio():
    # Sense prioritats: aquí només calen la carpeta i el gestor.db
    return nova_institucio(prioritats=None)


def _usuari_db(username):
    with AuthSessionLocal() as db:
        return UserRepository.get_by_username(db, username)


@pytest.fixture(autouse=True)
def _limiter_net():
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture
def client():
    return client_per(APP)


@pytest.fixture
def escenari():
    """Dues institucions, cadascuna amb un admin i un usuari, i un superadmin."""
    sufix = unic()
    a, b = _nova_institucio(), _nova_institucio()
    noms = {
        "super": f"super_{sufix}",
        "admin_a": f"admin_a_{sufix}",
        "user_a": f"usuari_a_{sufix}",
        "admin_b": f"admin_b_{sufix}",
        "user_b": f"usuari_b_{sufix}",
    }
    ids = {
        "super": crea_usuari(noms["super"], a, "super_admin"),
        "admin_a": crea_usuari(noms["admin_a"], a, "admin"),
        "user_a": crea_usuari(noms["user_a"], a, "user"),
        "admin_b": crea_usuari(noms["admin_b"], b, "admin"),
        "user_b": crea_usuari(noms["user_b"], b, "user"),
    }
    return {"a": a, "b": b, "noms": noms, "ids": ids}


def _login(client, username, password=CONTRASENYA):
    return client.post("/api/login", json={"username": username, "password": password})


def _entra(client, escenari, qui):
    return entra(client, escenari["noms"][qui])


def _signat(payload):
    return jwt.encode(payload, get_config_auth().secret_key, algorithm=ALGORISME)


def _posa_token(client, payload):
    client.cookies.set(get_config_auth().cookie_name, _signat(payload))


# ---------------------------------------------------------------- contrasenyes


def test_hash_i_verificacio_de_contrasenya():
    h = hash_password("secret")
    assert h.startswith("$argon2")
    assert verify_password("secret", h)
    assert not verify_password("una-altra", h)


def test_hash_malmes_no_llanca_sino_que_retorna_false():
    assert verify_password("secret", "no-es-un-hash") is False


# ----------------------------------------------------------------------- login


def test_login_correcte_posa_cookie_httponly_amb_les_dades_del_usuari(client, escenari):
    resp = _login(client, escenari["noms"]["admin_a"])
    assert resp.status_code == 200
    cookie = resp.headers["set-cookie"]
    assert cookie.startswith(f"{get_config_auth().cookie_name}=")
    assert "HttpOnly" in cookie
    assert "samesite=lax" in cookie.lower()

    payload = decode_access_token(client.cookies[get_config_auth().cookie_name])
    assert payload["sub"] == escenari["noms"]["admin_a"]
    assert payload["institucio"] == escenari["a"]
    assert payload["role"] == "admin"
    assert "exp" in payload


def test_login_amb_contrasenya_incorrecta_o_usuari_inexistent_dona_el_mateix_error(client, escenari):
    dolenta = _login(client, escenari["noms"]["user_a"], "incorrecta")
    inexistent = _login(client, "no_existeix", "incorrecta")
    assert dolenta.status_code == inexistent.status_code == 401
    # Mateix missatge: no es pot saber si l'usuari existeix.
    assert dolenta.json() == inexistent.json()
    assert get_config_auth().cookie_name not in client.cookies


@pytest.mark.parametrize("cas", ["inexistent", "desactivat", "contrasenya dolenta"])
def test_el_login_sempre_comprova_una_contrasenya(client, escenari, monkeypatch, cas):
    # Sense rellotge: si el login d'un usuari inexistent o desactivat no
    # calculés cap Argon2, respondria abans i el temps diria qui existeix.
    comprovacions = []
    real = serveis_auth.verify_password
    monkeypatch.setattr(serveis_auth, "verify_password", lambda *a: comprovacions.append(a) or real(*a))
    nom = {"inexistent": "no_existeix", "contrasenya dolenta": escenari["noms"]["user_a"]}.get(cas)
    if cas == "desactivat":
        nom = "desactivat_" + escenari["a"]
        crea_usuari(nom, escenari["a"], active=False)
    assert _login(client, nom, "incorrecta").status_code == 401
    assert len(comprovacions) == 1


@pytest.mark.parametrize(
    "dades",
    [{"active": False}, {"role": None}, {"role": "convidat"}],
    ids=["desactivat", "sense_rol", "rol_desconegut"],
)
def test_login_d_usuari_desactivat_o_sense_rol_valid_es_rebutja(client, escenari, dades):
    # En crear-lo, un rol None pren el valor per defecte: es buida després
    crea_usuari("rebutjat_" + escenari["a"], escenari["a"])
    with AuthSessionLocal() as db:
        usuari = UserRepository.get_by_username(db, "rebutjat_" + escenari["a"])
        UserRepository.update(db, usuari, **dades)
        db.commit()
        try:
            assert _login(client, "rebutjat_" + escenari["a"]).status_code == 401
        finally:  # un usuari sense rol vàlid trencaria la llista d'usuaris dels altres tests
            db.delete(usuari)
            db.commit()


def test_login_limitat_a_5_intents_per_minut_i_usuari(client, escenari):
    for _ in range(5):
        assert _login(client, escenari["noms"]["user_a"], "incorrecta").status_code == 401
    assert _login(client, escenari["noms"]["user_a"]).status_code == 429
    # Des de la mateixa IP, un altre usuari encara pot entrar
    assert _login(client, escenari["noms"]["admin_a"]).status_code == 200


def test_el_429_diu_quants_segons_cal_esperar(client, escenari):
    for _ in range(5):
        _login(client, escenari["noms"]["user_a"], "incorrecta")
    resp = _login(client, escenari["noms"]["user_a"])
    assert resp.status_code == 429
    assert 1 <= int(resp.headers["Retry-After"]) <= 60
    assert resp.json() == {"error": "Rate limit exceeded: 5 per 1 minute"}  # com el del decorador


def _prova_30_usuaris(client):
    for i in range(30):
        assert _login(client, f"no_existeix_{i}", "incorrecta").status_code == 401


def test_login_limitat_a_30_intents_per_minut_i_ip(client, escenari):
    # Qui prova molts usuaris des d'una IP topa amb el límit de la IP
    _prova_30_usuaris(client)
    resp = _login(client, escenari["noms"]["user_a"])
    assert resp.status_code == 429 and 1 <= int(resp.headers["Retry-After"]) <= 60


def test_canviar_x_forwarded_for_no_salta_el_limit_de_login(client, escenari):
    # Una connexió que no ve d'un proxy intern: la capçalera s'ignora.
    _prova_30_usuaris(client)
    resp = client.post(
        "/api/login",
        json={"username": escenari["noms"]["user_a"], "password": CONTRASENYA},
        headers={"X-Forwarded-For": "203.0.113.7"},
    )
    assert resp.status_code == 429


def _peticio(client_host, x_forwarded_for=None):
    from starlette.requests import Request

    capcaleres = [(b"x-forwarded-for", x_forwarded_for.encode())] if x_forwarded_for else []
    return Request({"type": "http", "headers": capcaleres, "client": (client_host, 1234)})


@pytest.mark.parametrize(
    "client_host, xff, esperat",
    [
        ("93.184.216.34", None, "93.184.216.34"),  # directe, sense proxy
        ("93.184.216.34", "1.2.3.4", "93.184.216.34"),  # directe: la capçalera no es creu
        ("172.18.0.5", "198.51.100.20", "198.51.100.20"),  # Caddy: un sol valor
        ("172.18.0.5", "1.2.3.4, 198.51.100.20", "198.51.100.20"),  # nginx: el client n'ha posat un de fals
        ("127.0.0.1", "198.51.100.20", "198.51.100.20"),  # proxy a la mateixa màquina
        ("172.18.0.5", None, "172.18.0.5"),  # proxy sense capçalera
    ],
)
def test_ip_del_client_per_al_limit(client_host, xff, esperat):
    from rate_limit import get_client_ip

    assert get_client_ip(_peticio(client_host, xff)) == esperat


@pytest.mark.parametrize("ruta", ["/api/logout", "/api/users/profile/tancar-altres-sessions"])
def test_sortir_o_tancar_sessions_des_d_un_altre_origen_del_mateix_lloc_es_rebutja(client, escenari, ruta):
    # Codex (seguretat, 7): sense cos, i amb la galeta SameSite=Lax, una pàgina
    # d'un altre subdomini del mateix domini (p. ex. un altre servei) les podia fer
    escola = _dispositiu(escenari, "user_a")
    _entra(client, escenari, "user_a")
    resp = client.post(ruta, headers={"Sec-Fetch-Site": "same-site"})
    assert resp.status_code == 403
    assert resp.json()["codi"] == "origen_no_permes"
    assert client.get("/prova/user").status_code == 200
    assert escola.get("/prova/user").status_code == 200
    # Des de la mateixa web (o sense la capçalera, fora d'un navegador), sí
    assert client.post(ruta, headers={"Sec-Fetch-Site": "same-origin"}).status_code == 200


def test_un_login_incomplet_dona_422_sense_tornar_la_contrasenya(client):
    # Codex (seguretat, 11): el 422 de FastAPI torna el cos rebut («input»)
    resp = client.post("/api/login", json={"password": "contrasenya-secreta"})
    assert resp.status_code == 422
    assert resp.json() == {"detail": [{"type": "missing", "loc": ["body", "username"], "msg": "Field required"}]}


def test_logout_esborra_la_cookie(client, escenari):
    _entra(client, escenari, "user_a")
    resp = client.post("/api/logout")
    assert resp.status_code == 200
    assert get_config_auth().cookie_name not in client.cookies
    assert client.get("/prova/user").status_code == 401


# --------------------------------------------------------- validació del token


def test_sense_cookie_dona_401(client, escenari):
    assert client.get("/prova/user").status_code == 401


def test_cada_401_diu_el_text_i_el_codi_i_sense_capcaleres_d_autenticacio(client, escenari):
    respostes = {("No autenticat", "no_autenticat"): client.get("/prova/user")}
    respostes["Credencials incorrectes", "credencials_incorrectes"] = _login(
        client, escenari["noms"]["user_a"], "incorrecta"
    )
    client.cookies.set(get_config_auth().cookie_name, "no-es-un-token")
    respostes["Token invàlid", "token_invalid"] = client.get("/prova/user")
    sessio = {"uid": escenari["ids"]["user_a"], "sv": 0, "ini": ARA.timestamp()}
    _posa_token(client, {"sub": escenari["noms"]["user_a"], **sessio, "exp": ARA - timedelta(minutes=1)})
    respostes["Sessió caducada", "sessio_caducada"] = client.get("/prova/user")
    _posa_token(client, {"sub": "no_existeix", **sessio, "uid": -1, "exp": ARA + timedelta(minutes=5)})
    respostes["Usuari inactiu o inexistent", "usuari_inactiu"] = client.get("/prova/user")
    for (detail, codi), resp in respostes.items():
        assert (resp.status_code, resp.json()) == (401, {"detail": detail, "codi": codi, "params": {}})
        assert "www-authenticate" not in resp.headers


def _sense_uid(escenari, centre):
    # Els d'abans es buscaven pel nom: si l'usuari es reanomenava, la sessió
    # passava a qui prengués el nom. Ja no en queda cap de vàlid (duren com a
    # molt SESSIO_MAXIMA_HORES).
    return create_access_token({"sub": escenari["noms"]["user_a"], "institucio": escenari[centre], "role": "user"})


TESTIMONIS_QUE_NO_VALEN = {
    "no és un JWT": lambda e: "no-es-un-token",
    "signat amb una altra clau": lambda e: jwt.encode(
        {"sub": e["noms"]["super"], "institucio": e["a"], "role": "super_admin"},
        "una-clau-que-no-es-la-del-servidor",
        algorithm=ALGORISME,
    ),
    "caducat": lambda e: _signat(
        {"sub": e["noms"]["user_a"], "institucio": e["a"], "role": "user", "exp": ARA - timedelta(minutes=1)}
    ),
    "sense usuari": lambda e: _signat({"institucio": e["a"], "role": "admin", "exp": ARA + timedelta(minutes=5)}),
    # Signat amb la clau bona i d'un usuari actiu: sense "exp" valdria per sempre
    "sense caducitat": lambda e: _signat({"sub": e["noms"]["user_a"], "uid": e["ids"]["user_a"], "institucio": e["a"]}),
    "sense uid ni sv": lambda e: _sense_uid(e, "a"),
    "sense uid ni sv, d'un altre centre": lambda e: _sense_uid(e, "b"),
}


@pytest.mark.parametrize("testimoni", TESTIMONIS_QUE_NO_VALEN.values(), ids=TESTIMONIS_QUE_NO_VALEN)
def test_un_testimoni_que_no_val_dona_401(client, escenari, testimoni):
    client.cookies.set(get_config_auth().cookie_name, testimoni(escenari))
    resp = client.get("/prova/user")
    assert (resp.status_code, resp.json()) == (401, {"detail": "Token invàlid", "codi": "token_invalid", "params": {}})


@pytest.mark.parametrize("camp", ["exp", "sub", "uid", "sv", "ini"])
def test_decode_exigeix_els_camps_de_la_sessio(camp):
    payload = {"sub": "algu", "uid": 1, "sv": 0, "ini": ARA.timestamp(), "exp": ARA + timedelta(minutes=5)}
    del payload[camp]
    with pytest.raises(jwt.MissingRequiredClaimError):
        decode_access_token(_signat(payload))


@pytest.mark.parametrize(
    "canvi",
    [{"active": False}, {"role": None}, {"role": "convidat"}],
    ids=["desactivat", "sense_rol", "rol_desconegut"],
)
def test_usuari_desactivat_o_sense_rol_valid_despres_del_login_perd_l_acces(client, escenari, canvi):
    _entra(client, escenari, "user_a")
    with AuthSessionLocal() as db:
        u = UserRepository.get_by_username(db, escenari["noms"]["user_a"])
        UserRepository.update(db, u, **canvi)
        db.commit()
        try:
            resp = client.get("/prova/user")
            assert (resp.status_code, resp.json()["codi"]) == (401, "usuari_inactiu")
        finally:  # un usuari sense rol vàlid trencaria la llista d'usuaris dels altres tests
            UserRepository.update(db, u, active=True, role="user")
            db.commit()


def test_el_rol_surt_de_la_bd_i_no_del_token(client, escenari):
    # Un token vàlid d'un usuari normal que diu "admin" no dona permisos d'admin.
    client.cookies.set(
        get_config_auth().cookie_name,
        create_access_token(
            {
                "sub": escenari["noms"]["user_a"],
                "uid": escenari["ids"]["user_a"],
                "sv": 0,
                "ini": rellotge.ara(UTC).timestamp(),  # després de crear l'usuari
                "institucio": escenari["a"],
                "role": "super_admin",
            }
        ),
    )
    assert client.get("/prova/user").status_code == 200
    assert client.get("/prova/admin").status_code == 403
    assert client.get("/prova/super").status_code == 403


# ------------------------------------------- la sessió identifica l'usuari per l'id


def test_la_sessio_d_un_usuari_esborrat_no_val_per_a_un_de_nou_amb_el_mateix_nom(client, escenari):
    _entra(client, escenari, "user_a")
    with AuthSessionLocal() as db:
        UserRepository.delete(db, UserRepository.get_by_id(db, escenari["ids"]["user_a"]))
        db.commit()
    crea_usuari(escenari["noms"]["user_a"], escenari["a"])  # el mateix nom, un altre usuari
    assert client.get("/prova/user").status_code == 401


def test_la_sessio_no_passa_a_qui_pren_el_nom_d_un_usuari_reanomenat(client, escenari):
    _entra(client, escenari, "user_a")
    nom = escenari["noms"]["user_a"]
    with AuthSessionLocal() as db:
        UserRepository.update(db, UserRepository.get_by_id(db, escenari["ids"]["user_a"]), username=nom + "_vell")
        db.commit()
    crea_usuari(nom, escenari["a"], "admin")
    resp = client.get("/prova/user")
    # La sessió continua sent del primer usuari (ara amb el nom nou), no de l'admin nou
    assert resp.status_code == 200 and resp.json()["username"] == nom + "_vell"
    assert client.get("/prova/admin").status_code == 403


def test_la_sessio_d_un_usuari_esborrat_no_val_per_al_nou_que_rep_el_seu_id(client, escenari):
    # Codex (seguretat, 1): sense AUTOINCREMENT, SQLite torna a donar l'id més alt
    # si s'esborra; el testimoni vell (uid, sv 0, el mateix centre) valia per al nou
    nom = f"darrer_{unic()}"
    vell = crea_usuari(nom, escenari["a"])
    entra(client, nom)
    with AuthSessionLocal() as db:
        UserRepository.delete(db, UserRepository.get_by_id(db, vell))
        db.commit()
    assert crea_usuari(f"nou_{unic()}", escenari["a"], "admin") == vell
    assert client.get("/prova/admin").status_code == 401


def test_un_admin_que_es_reanomena_conserva_la_sessio(client, escenari):
    _entra(client, escenari, "admin_a")
    nou = escenari["noms"]["admin_a"] + "_nou"
    assert client.put(f"/api/users/{escenari['ids']['admin_a']}", json={"username": nou}).status_code == 200
    resp = client.get("/prova/admin")
    assert resp.status_code == 200 and resp.json()["username"] == nou


def test_institucio_inactiva_bloqueja_els_seus_usuaris(client, escenari):
    _entra(client, escenari, "user_a")
    settings.set_institucio_activa(escenari["a"], False)
    try:
        assert client.get("/prova/user").status_code == 403
    finally:
        settings.set_institucio_activa(escenari["a"], True)
    assert client.get("/prova/user").status_code == 200


# ------------------------------------------------------------------------ rols


@pytest.mark.parametrize(
    "qui, user, admin, super_",
    [
        ("user_a", 200, 403, 403),
        ("admin_a", 200, 200, 403),
        ("super", 200, 200, 200),
    ],
)
def test_permisos_per_rol(client, escenari, qui, user, admin, super_):
    _entra(client, escenari, qui)
    assert client.get("/prova/user").status_code == user
    assert client.get("/prova/admin").status_code == admin
    assert client.get("/prova/super").status_code == super_


# ------------------------------------------------------------ gestió d'usuaris


def test_admin_nomes_veu_usuaris_de_la_seva_institucio_i_no_el_superadmin(client, escenari):
    _entra(client, escenari, "admin_a")
    resp = client.get("/api/users")
    assert resp.status_code == 200
    noms = {u["username"] for u in resp.json()}
    assert noms == {escenari["noms"]["admin_a"], escenari["noms"]["user_a"]}


def test_superadmin_veu_usuaris_de_totes_les_institucions(client, escenari):
    _entra(client, escenari, "super")
    noms = {u["username"] for u in client.get("/api/users").json()}
    assert set(escenari["noms"].values()) <= noms


def test_admin_crea_usuari_a_la_seva_institucio(client, escenari):
    _entra(client, escenari, "admin_a")
    nou = "nou_" + escenari["a"]
    resp = client.post("/api/users", json={"username": nou, "password": "prou-llarga-de-sobres"})
    assert resp.status_code == 200
    assert resp.json()["institucio"] == escenari["a"]
    assert resp.json()["role"] == "user"


@pytest.mark.parametrize(
    "canvis, esperat",
    [
        ({"institucio": "b"}, 403),
        ({"role": "super_admin"}, 403),
        ({"role": "rol_inventat"}, 400),
        ({"institucio": "no_existeix"}, 400),
    ],
)
def test_admin_no_pot_crear_usuaris_fora_del_seu_abast(client, escenari, canvis, esperat):
    _entra(client, escenari, "admin_a")
    if canvis.get("institucio") == "b":
        canvis = {**canvis, "institucio": escenari["b"]}
    body = {"username": "prova_" + unic(), "password": "x", **canvis}
    assert client.post("/api/users", json=body).status_code == esperat


def test_no_es_poden_crear_dos_usuaris_amb_el_mateix_nom(client, escenari):
    _entra(client, escenari, "admin_a")
    body = {"username": escenari["noms"]["user_a"], "password": "x"}
    assert client.post("/api/users", json=body).status_code == 409


@pytest.mark.parametrize("qui", ["user_b", "super", "inexistent"])
def test_admin_no_pot_editar_ni_desactivar_usuaris_de_fora_del_seu_centre_i_no_sap_si_hi_son(client, escenari, qui):
    # Codex (seguretat, 8): abans, 403 per a un de fora i 404 per a un que no hi
    # és: un admin podia saber quins ids hi ha als altres centres
    _entra(client, escenari, "admin_a")
    user_id = escenari["ids"].get(qui, 2**31)
    for resp in (client.put(f"/api/users/{user_id}", json={"active": False}), client.delete(f"/api/users/{user_id}")):
        assert resp.status_code == 404
        assert resp.json()["codi"] == "usuari_no_trobat"
    assert _usuari_db(escenari["noms"]["user_b"]).active is True


@pytest.mark.parametrize(
    "metode, ruta", [("put", "/api/users/{}"), ("delete", "/api/users/{}"), ("delete", "/api/users/{}/hard")]
)
@pytest.mark.parametrize("user_id", [2**63, 0])
def test_un_id_d_usuari_fora_del_rang_dona_422(client, escenari, metode, ruta, user_id):
    # Codex (seguretat, 12): un enter massa gran per a SQLite donava un 500
    _entra(client, escenari, "super")
    resp = client.request(metode.upper(), ruta.format(user_id), json={"active": False} if metode == "put" else None)
    assert resp.status_code == 422, resp.text


def test_admin_no_pot_traslladar_usuaris_ni_fer_superadmins(client, escenari):
    _entra(client, escenari, "admin_a")
    id_a = escenari["ids"]["user_a"]
    assert client.put(f"/api/users/{id_a}", json={"institucio": escenari["b"]}).status_code == 403
    assert client.put(f"/api/users/{id_a}", json={"role": "super_admin"}).status_code == 403
    u = _usuari_db(escenari["noms"]["user_a"])
    assert (u.institucio, u.role) == (escenari["a"], "user")


def test_un_superadmin_no_s_edita_ni_es_treu_a_si_mateix_pero_pot_treure_un_altre(client, escenari):
    altre = f"super2_{escenari['a']}"
    id_altre = crea_usuari(altre, escenari["a"], "super_admin")
    _entra(client, escenari, "admin_a")
    assert client.delete(f"/api/users/{id_altre}").status_code == 404  # un admin no veu els superadmins
    _entra(client, escenari, "super")
    id_super = escenari["ids"]["super"]
    for id_ in (id_super, id_altre):
        resposta = client.put(f"/api/users/{id_}", json={"role": "user"})
        assert (resposta.status_code, resposta.json()["codi"]) == (403, "superadmin_no_editable")
    assert client.delete(f"/api/users/{id_super}").json()["codi"] == "desactivar_se"
    assert client.delete(f"/api/users/{id_super}/hard").json()["codi"] == "esborrar_se"
    assert client.delete(f"/api/users/{id_altre}").status_code == 200
    assert _usuari_db(altre).active is False
    assert client.delete(f"/api/users/{id_altre}/hard").status_code == 200
    assert _usuari_db(altre) is None


def test_admin_desactiva_usuari_de_la_seva_institucio(client, escenari):
    _entra(client, escenari, "admin_a")
    assert client.delete(f"/api/users/{escenari['ids']['user_a']}").status_code == 200
    assert _usuari_db(escenari["noms"]["user_a"]).active is False


def test_nomes_el_superadmin_pot_esborrar_usuaris_definitivament(client, escenari):
    id_a = escenari["ids"]["user_a"]
    _entra(client, escenari, "admin_a")
    assert client.delete(f"/api/users/{id_a}/hard").status_code == 403
    _entra(client, escenari, "super")
    assert client.delete(f"/api/users/{id_a}/hard").status_code == 200
    assert _usuari_db(escenari["noms"]["user_a"]) is None


# ---------------------------------------------------------------------- perfil


def test_canvi_de_contrasenya_demana_la_contrasenya_actual(client, escenari):
    nom = escenari["noms"]["user_a"]
    _entra(client, escenari, "user_a")
    malament = {"current_password": "incorrecta", "new_password": "nova"}
    assert client.put("/api/users/profile/password", json=malament).status_code == 400

    be = {"current_password": CONTRASENYA, "new_password": "nova-contrasenya"}
    assert client.put("/api/users/profile/password", json=be).status_code == 200
    assert _login(client, nom, CONTRASENYA).status_code == 401
    assert _login(client, nom, "nova-contrasenya").status_code == 200


def test_nomes_el_superadmin_pot_canviar_d_institucio(client, escenari):
    _entra(client, escenari, "admin_a")
    body = {"institucio": escenari["b"]}
    assert client.post("/api/users/profile/institucio", json=body).status_code == 403

    _entra(client, escenari, "super")
    assert client.post("/api/users/profile/institucio", json=body).status_code == 200
    assert client.get("/prova/user").json()["institucio"] == escenari["b"]


def test_canviar_d_institucio_no_modifica_la_institucio_desada_del_superadmin(client, escenari):
    nom = escenari["noms"]["super"]
    _entra(client, escenari, "super")
    client.post("/api/users/profile/institucio", json={"institucio": escenari["b"]})
    body = {"current_password": CONTRASENYA, "new_password": CONTRASENYA}
    assert client.put("/api/users/profile/password", json=body).status_code == 200
    assert _usuari_db(nom).institucio == escenari["a"]


def test_superadmin_no_pot_canviar_a_una_institucio_inexistent_ni_inactiva(client, escenari):
    _entra(client, escenari, "super")
    resp = client.post("/api/users/profile/institucio", json={"institucio": "no_existeix"})
    assert resp.status_code == 400 and resp.json()["codi"] == "institucio_inexistent"
    settings.set_institucio_activa(escenari["b"], False)
    try:
        resp = client.post("/api/users/profile/institucio", json={"institucio": escenari["b"]})
        assert resp.status_code == 403 and resp.json()["codi"] == "institucio_inactiva"
    finally:
        settings.set_institucio_activa(escenari["b"], True)


# ------------------------------------------------- delegació del login


@pytest.fixture
def delegacio(config_auth_de_prova):
    config_auth_de_prova(LOGIN_DELEGACIO_USUARIS="user_demo,admin_demo", LOGIN_DELEGACIO_URL="/demo/")


# Una demo en un subdomini: el frontend hi porta l'usuari sense enviar-hi la contrasenya
@pytest.mark.parametrize("url", ["/demo/", "https://demo.gestor.exemple/"])
def test_login_d_un_usuari_delegat_indica_on_ha_d_anar_sense_obrir_sessio(client, escenari, config_auth_de_prova, url):
    config_auth_de_prova(LOGIN_DELEGACIO_USUARIS="user_demo", LOGIN_DELEGACIO_URL=url)
    resp = client.post("/api/login", json={"username": "user_demo", "password": "qualsevol"})
    assert resp.status_code == 200
    assert resp.json() == {"ok": False, "redirect": url}
    assert get_config_auth().cookie_name not in client.cookies


def test_un_nom_delegat_queda_reservat_encara_que_existeixi_aqui(client, escenari, delegacio):
    crea = AuthSessionLocal()
    try:
        UserRepository.create(
            db=crea,
            username="admin_demo",
            password_hash=hash_password(CONTRASENYA),
            institucio=escenari["a"],
            role="admin",
            active=True,
        )
        crea.commit()
    finally:
        crea.close()
    resp = _login(client, "admin_demo")
    assert resp.json()["redirect"] == "/demo/"
    assert get_config_auth().cookie_name not in client.cookies


def test_la_resta_d_usuaris_entren_com_sempre_amb_delegacio_activa(client, escenari, delegacio):
    resp = _login(client, escenari["noms"]["user_a"])
    assert resp.json() == {"ok": True}
    assert client.get("/prova/user").status_code == 200


def test_sense_configuracio_no_hi_ha_delegacio(client, escenari):
    resp = client.post("/api/login", json={"username": "user_demo", "password": "x"})
    assert resp.status_code == 401


def _importa_config_amb_delegacio(url):
    import os
    import subprocess
    import sys

    entorn = {**os.environ, "LOGIN_DELEGACIO_USUARIS": "user_demo", "LOGIN_DELEGACIO_URL": url}
    return subprocess.run(
        [sys.executable, "-c", "import config.auth"],
        env=entorn,
        cwd=str(Path(__file__).resolve().parents[1]),
        capture_output=True,
        text=True,
    )


@pytest.mark.parametrize("url", ["http://demo.exemple", "//una-altra-web.exemple", "demo/", "javascript:alert(1)"])
def test_la_url_de_delegacio_ha_de_ser_una_ruta_o_una_adreca_https(url):
    res = _importa_config_amb_delegacio(url)
    assert res.returncode != 0
    assert "LOGIN_DELEGACIO_URL" in res.stderr


@pytest.mark.parametrize("url", ["/demo/", "https://demo.gestor.exemple/"])
def test_la_delegacio_pot_ser_al_mateix_domini_o_a_un_subdomini(url):
    assert _importa_config_amb_delegacio(url).returncode == 0


# ------------------------------------------------------ nom de la galeta


def test_el_nom_de_la_galeta_es_configurable(client, escenari, config_auth_de_prova):
    config_auth_de_prova(COOKIE_NAME="gestor_token_demo")
    _entra(client, escenari, "user_a")
    assert "gestor_token_demo" in client.cookies
    assert "gestor_token" not in client.cookies
    assert client.get("/prova/user").status_code == 200
    token = client.cookies.get("gestor_token_demo")
    client.cookies.clear()
    client.cookies.set("gestor_token", token)  # mateix testimoni, nom antic: no val
    assert client.get("/prova/user").status_code == 401


# ------------------------------------------------- contrasenya mínima


@pytest.mark.parametrize(
    "contrasenya, codi",
    [
        ("onze-lletre", "contrasenya_curta"),
        ("x" * 129, "contrasenya_llarga"),
        ("Password1234", "contrasenya_coneguda"),  # sense distingir majúscules
        ("QWERTYUIOP123", "contrasenya_coneguda"),
        ("{nom}", "contrasenya_com_el_nom"),
        ("{centre}", "contrasenya_com_el_nom"),
    ],
)
def test_una_contrasenya_nova_ha_de_tenir_12_caracters_i_no_ser_de_les_conegudes(client, escenari, contrasenya, codi):
    # Decidit per l'usuari (Codex, seguretat, 13): mínim 12, sense regles de composició
    _entra(client, escenari, "admin_a")
    nom = "nou_" + escenari["a"]
    cos = {"username": nom, "password": contrasenya.format(nom=nom.upper(), centre=escenari["a"])}
    resp = client.post("/api/users", json=cos)
    assert resp.status_code == 400 and resp.json()["codi"] == codi
    assert _usuari_db(nom) is None


def test_una_frase_amb_espais_i_accents_val_com_a_contrasenya(client, escenari):
    _entra(client, escenari, "admin_a")
    nom = "frase_" + escenari["a"]
    assert client.post("/api/users", json={"username": nom, "password": "el gat menja préssec"}).status_code == 200
    assert _login(client_per(APP), nom, "el gat menja préssec").status_code == 200


def test_no_es_pot_posar_una_contrasenya_curta_en_editar_un_usuari(client, escenari):
    _entra(client, escenari, "admin_a")
    resp = client.put(f"/api/users/{escenari['ids']['user_a']}", json={"password": "curta"})
    assert resp.status_code == 400
    assert _login(client, escenari["noms"]["user_a"]).status_code == 200  # no ha canviat


def test_no_es_pot_canviar_la_propia_contrasenya_per_una_de_curta(client, escenari):
    _entra(client, escenari, "user_a")
    body = {"current_password": CONTRASENYA, "new_password": "curta"}
    assert client.put("/api/users/profile/password", json=body).status_code == 400
    assert _login(client, escenari["noms"]["user_a"]).status_code == 200


def test_no_es_pot_endevinar_la_contrasenya_des_del_canvi_de_contrasenya(client, escenari):
    """Amb una sessió robada no s'hi poden provar contrasenyes sense límit."""
    _entra(client, escenari, "user_a")
    body = {"current_password": "incorrecta", "new_password": "nova-contrasenya"}
    codis = [client.put("/api/users/profile/password", json=body).status_code for _ in range(6)]
    assert codis == [400] * 5 + [429]


# ------------------------------------------- tancar sessions a distància


def _dispositiu(escenari, qui):
    """Un altre navegador (un altre dispositiu) amb sessió del mateix usuari."""
    return _entra(client_per(APP), escenari, qui)


def test_canviar_la_contrasenya_tanca_les_altres_sessions_pero_no_la_propia(client, escenari):
    escola = _dispositiu(escenari, "user_a")
    _entra(client, escenari, "user_a")  # "casa"
    body = {"current_password": CONTRASENYA, "new_password": "nova-contrasenya"}
    assert client.put("/api/users/profile/password", json=body).status_code == 200

    assert escola.get("/prova/user").status_code == 401  # la de l'escola queda tancada
    assert client.get("/prova/user").status_code == 200  # qui l'ha canviada continua dins


def test_si_un_admin_canvia_la_contrasenya_d_un_usuari_se_li_tanquen_les_sessions(client, escenari):
    usuari = _dispositiu(escenari, "user_a")
    _entra(client, escenari, "admin_a")
    resp = client.put(f"/api/users/{escenari['ids']['user_a']}", json={"password": "nova-contrasenya"})
    assert resp.status_code == 200
    assert usuari.get("/prova/user").status_code == 401
    assert client.get("/prova/admin").status_code == 200  # l'admin no es veu afectat


def test_un_admin_no_es_canvia_la_seva_contrasenya_des_d_usuaris(client, escenari):
    # Codex (seguretat, 2): amb una sessió d'admin robada, s'hi podia posar una
    # contrasenya nova sense saber l'actual (i tancar les altres sessions). La
    # pròpia es canvia des del perfil, que demana l'actual.
    altre = _dispositiu(escenari, "admin_a")
    _entra(client, escenari, "admin_a")
    resp = client.put(f"/api/users/{escenari['ids']['admin_a']}", json={"password": "nova-contrasenya"})
    assert resp.status_code == 403
    assert resp.json()["codi"] == "contrasenya_propia_al_perfil"
    assert _login(client_per(APP), escenari["noms"]["admin_a"]).status_code == 200  # la de sempre
    assert altre.get("/prova/admin").status_code == 200


def test_editar_un_usuari_sense_canviar_la_contrasenya_no_li_tanca_la_sessio(client, escenari):
    usuari = _dispositiu(escenari, "user_a")
    _entra(client, escenari, "admin_a")
    client.put(f"/api/users/{escenari['ids']['user_a']}", json={"role": "user"})
    assert usuari.get("/prova/user").status_code == 200


@pytest.mark.parametrize(
    "canvis",
    [[{"role": "admin"}], [{"active": False}, {"active": True}], [{"institucio": "b"}]],
    ids=["rol", "reactivat", "centre"],
)
def test_canviar_el_rol_l_activacio_o_el_centre_d_un_usuari_li_tanca_les_sessions(client, escenari, canvis):
    # Codex (seguretat, 3): la sessió oberta continuava, amb el rol nou o
    # després d'una reactivació (si es desactivava per una sessió robada)
    usuari = _dispositiu(escenari, "user_a")
    entra(client, escenari["noms"]["super"])
    for canvi in canvis:
        canvi = {k: escenari["b"] if v == "b" else v for k, v in canvi.items()}
        assert client.put(f"/api/users/{escenari['ids']['user_a']}", json=canvi).status_code == 200
    assert usuari.get("/prova/user").status_code == 401


def test_tancar_les_altres_sessions(client, escenari):
    escola = _dispositiu(escenari, "user_a")
    _entra(client, escenari, "user_a")
    assert client.post("/api/users/profile/tancar-altres-sessions").status_code == 200
    assert escola.get("/prova/user").status_code == 401
    assert client.get("/prova/user").status_code == 200
    # Des de l'escola es pot tornar a entrar amb la contrasenya de sempre
    assert _login(escola, escenari["noms"]["user_a"]).status_code == 200
    assert escola.get("/prova/user").status_code == 200


@pytest.mark.parametrize("accio", ["tanca_altres_sessions", "canvia_contrasenya"])
def test_una_peticio_validada_abans_d_una_revocacio_no_obte_un_testimoni_nou(escenari, accio):
    # Codex (seguretat, 4): la sessió es valida abans d'obrir l'escriptura; si
    # entremig es revoca (contrasenya nova a un altre dispositiu), el servei
    # llegia la versió nova i en donava un testimoni que tornava a valer
    with AuthSessionLocal() as db:
        user = UserRepository.get_by_id(db, escenari["ids"]["user_a"])
        actual = UsuariActual(user.id, user.username, user.role, user.institucio, user.versio_sessio)
        UserRepository.update(db, user, versio_sessio=user.versio_sessio + 1)  # la revocació
        db.commit()
    arguments = {"canvia_contrasenya": (CONTRASENYA, "nova-contrasenya")}.get(accio, ())
    with AuthSessionLocal() as db, pytest.raises(NoAutenticat, match="Sessió tancada"):
        getattr(serveis_auth, accio)(db, actual, *arguments)


@pytest.mark.parametrize("accio", ["tanca_altres_sessions", "canvia_contrasenya"])
def test_un_usuari_esborrat_despres_de_validar_la_sessio_no_obte_un_testimoni_nou(escenari, accio):
    with AuthSessionLocal() as db:
        user = UserRepository.get_by_id(db, escenari["ids"]["user_a"])
        actual = UsuariActual(user.id, user.username, user.role, user.institucio, user.versio_sessio)
        UserRepository.delete(db, user)  # esborrat entre la validació i l'escriptura
        db.commit()
    arguments = {"canvia_contrasenya": (CONTRASENYA, "nova-contrasenya")}.get(accio, ())
    with AuthSessionLocal() as db, pytest.raises(NoTrobat) as error:
        getattr(serveis_auth, accio)(db, actual, *arguments)
    assert error.value.codi == "usuari_no_trobat"


def test_el_superadmin_conserva_la_institucio_activa_en_tancar_les_altres_sessions(client, escenari):
    _entra(client, escenari, "super")
    client.post("/api/users/profile/institucio", json={"institucio": escenari["b"]})
    assert client.post("/api/users/profile/tancar-altres-sessions").status_code == 200
    assert client.get("/prova/user").json()["institucio"] == escenari["b"]


def test_una_auth_db_antiga_rep_la_columna_nova_sense_perdre_usuaris(tmp_path):
    import sqlite3

    from sqlalchemy import create_engine
    from suport_database_antic import _ensure_users_versio_sessio_column

    ruta = tmp_path / "auth_antiga.db"
    con = sqlite3.connect(ruta)
    con.execute(
        "CREATE TABLE users (id INTEGER PRIMARY KEY, username VARCHAR, password_hash VARCHAR, "
        "institucio VARCHAR, role VARCHAR, active BOOLEAN, created_at DATETIME, updated_at DATETIME)"
    )
    con.execute(
        "INSERT INTO users (username, password_hash, institucio, role, active) VALUES ('antic', 'h', 'c', 'user', 1)"
    )
    con.commit()
    con.close()

    _ensure_users_versio_sessio_column(create_engine(f"sqlite:///{ruta}"))
    _ensure_users_versio_sessio_column(create_engine(f"sqlite:///{ruta}"))  # dues vegades: no falla

    con = sqlite3.connect(ruta)
    assert con.execute("SELECT username, versio_sessio FROM users").fetchall() == [("antic", 0)]
    con.close()
