"""L'«Ordre de guàrdies» (ordre_guardies/): l'ordre de les activitats, les
abreviatures proposades, la tria d'activitats i de professors, els valors per
defecte (només un admin) i l'exportació en HTML, ODT i DOCX. Amb l'horari d'exemple."""

import io
import re
from datetime import date
from fractions import Fraction as F
from types import SimpleNamespace as Fila

import pytest
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.text.paragraph import Paragraph
from fastapi import Depends
from odfdo import Document as DocumentOdt
from suport_api import client_per, crea_app, crea_usuari, entra, nova_institucio
from suport_noms import unic

from auth.dependencies import get_current_user
from database import get_data_db_session
from horari.domain import Dia
from models import AssignaturaPrioritat, CategoriaPrioritat, OrdreGuardiesActivitat, QuotaCandidat, Substitucio
from ordre_guardies.domain import abreviatures_proposades, disponibles, ordre_de_les_activitats, proposa
from ordre_guardies.render import _xifra
from ordre_guardies.router import router
from rate_limit import limiter

APP = crea_app()
APP.include_router(router, dependencies=[Depends(get_current_user)])  # com a main.py
DATA = "2026-04-20"
URL = f"/api/ordre-guardies?data={DATA}"
PRIORITATS = [
    ("Alliberats", ["alliberat"]),
    ("Guàrdies", [("Guàrdia", 3), ("Reforç", 5)]),
    ("Altres", [("Pares", 2), ("Alumnes", 2), ("E.F.", 1)]),  # E.F., a l'horari només amb grup
]


# ------------------------------------------------------------ regles, sense BD


def test_l_ordre_es_el_de_prioritats_amb_el_pes_de_mes_a_menys_i_alfabetic():
    categories = [
        Fila(id=1, nom="Alliberats", activa=True),
        Fila(id=2, nom="B", activa=True),
        Fila(id=3, nom="C", activa=False),
    ]
    assignatures = [
        Fila(assignatura="alliberat", categoria_id=1, pes=1),
        Fila(assignatura="Guàrdia", categoria_id=2, pes=3),
        Fila(assignatura="Reforç", categoria_id=2, pes=5),
        Fila(assignatura="Zeta", categoria_id=3, pes=None),  # sense pes: 1
        Fila(assignatura="Àlex", categoria_id=3, pes=1),  # l'accent, al lloc de la «a»
        Fila(assignatura="Beta", categoria_id=3, pes=2),
    ]
    ordre = ordre_de_les_activitats(categories, assignatures)
    assert [(a.nom, a.categoria, a.activa, a.pes) for a in ordre] == [
        ("Reforç", "B", True, 5),
        ("Guàrdia", "B", True, 3),
        ("Beta", "C", False, 2),
        ("Àlex", "C", False, 1),
        ("Zeta", "C", False, 1),
    ]
    # L'ordre desat mana dins de cada categoria; una sense posició (nova) va darrere de
    # l'última que, per pes i nom, li va davant. Les categories no es mouen.
    posicions = {"Guàrdia": 0, "Reforç": 1, "Zeta": 2, "Beta": 3}
    assert [a.nom for a in ordre_de_les_activitats(categories, assignatures, posicions)] == [
        "Guàrdia",
        "Reforç",
        "Zeta",
        "Beta",
        "Àlex",
    ]
    posicions = {"Zeta": 0, "Àlex": 1}  # Beta (pes 2), nova: no n'hi ha cap davant
    assert [a.nom for a in ordre_de_les_activitats(categories, assignatures, posicions)][2:] == ["Beta", "Zeta", "Àlex"]


def test_l_abreviatura_proposada_i_el_desempat_per_hores():
    assert [proposa(n) for n in ("Guàrdia", "Coord. Digital", "Guàrdia-IOC", "Equip 1")] == ["G", "CD", "G-IOC", "E1"]
    # Totes dues serien «P»: la curta, per a la que té més hores
    assert abreviatures_proposades(["Pares", "Primària"], {"Pares": 16, "Primària": 36}) == {
        "Primària": "P",
        "Pares": "Par",
    }
    # Codex (revisió 5, I1.13): la proposada, també dins del límit de 12 de la tria
    assert abreviatures_proposades(["Guàrdia - Coordinació Digital"], {}) == {
        "Guàrdia - Coordinació Digital": "G-Coordinaci"
    }


def test_un_nom_amb_un_superindex_s_ordena_sense_error():
    # Codex (revisió 5, I1.10): «²» és un dígit per a isdigit() però no per a int(), i
    # l'exportació donava 500 amb un professor anomenat així
    from noms import ordre_alfabetic

    assert sorted(["Prof 10", "Prof ²", "Prof 2"], key=ordre_alfabetic) == ["Prof 2", "Prof 10", "Prof ²"]


# ------------------------------------------------------------ per l'API


@pytest.fixture(autouse=True)
def _limiter_net():
    limiter.reset()
    yield


@pytest.fixture
def centre():
    nom = nova_institucio(amb_xml=True, prioritats=PRIORITATS)
    with get_data_db_session(nom) as db:
        db.query(CategoriaPrioritat).filter_by(nom="Altres").update({"activa": False})
        db.commit()
    return nom


def _client(centre, rol):
    nom = f"{rol}_{unic()}"
    crea_usuari(nom, centre, rol)
    return entra(client_per(APP), nom)


def _tria(dialeg, treu_activitats=(), treu_professors=(), abreviatures=None):
    abreviatures = abreviatures or {}
    return {
        "activitats": [
            {
                "nom": a["nom"],
                "abreviatura": abreviatures.get(a["nom"], a["abreviatura"]),
                "surt": a["nom"] not in treu_activitats,
            }
            for c in dialeg["categories"]
            for a in c["activitats"]
        ],
        "professors": [{"nom": p["nom"], "surt": p["nom"] not in treu_professors} for p in dialeg["professors"]],
    }


def test_el_dialeg_dona_les_activitats_en_ordre_amb_les_hores_i_els_professors_de_l_horari(centre):
    dialeg = _client(centre, "user").get(URL).json()
    assert [(c["nom"], c["activa"], [a["nom"] for a in c["activitats"]]) for c in dialeg["categories"]] == [
        ("Guàrdies", True, ["Reforç", "Guàrdia"]),
        ("Altres", False, ["Alumnes", "Pares"]),
    ]
    activitats = {a["nom"]: a for c in dialeg["categories"] for a in c["activitats"]}
    # Les hores són les de «disponible»: sense grup. E.F. (totes amb grup) en té 0 i no hi és; només es compta
    hores = {"Reforç": 28, "Guàrdia": 40, "Alumnes": 28, "Pares": 16}
    assert dialeg["amagades"] == 1
    assert {n: a["hores"] for n, a in activitats.items()} == hores
    assert all(a["surt"] and a["abreviatura"] == a["proposada"] for a in activitats.values())
    assert activitats["Pares"]["abreviatura"] == "P" and activitats["Guàrdia"]["abreviatura"] == "G"
    assert [p["nom"] for p in dialeg["professors"]] == Dia.de_text(DATA, centre).horari.professors
    assert all(p["surt"] for p in dialeg["professors"])


def _html(client, tria):
    resposta = client.post(f"/api/ordre-guardies/exporta?data={DATA}&format=html", json=tria)
    assert resposta.status_code == 200, resposta.text
    assert resposta.headers["content-disposition"] == f'attachment; filename="ordre_guardies_{DATA}.html"'
    return resposta.text


def test_les_activitats_i_els_professors_no_marcats_no_surten_a_cap_franja(centre):
    client = _client(centre, "user")
    dialeg = client.get(URL).json()
    tots = _html(client, _tria(dialeg, abreviatures={"Guàrdia": "GU"}))
    assert "<b>GU</b> Guàrdia" in tots and "<b>R</b> Reforç" in tots
    primer = dialeg["professors"][0]["nom"]
    assert f">{primer}</td>" in tots
    sense = _html(client, _tria(dialeg, treu_activitats={"Reforç"}, treu_professors={primer}))
    assert "Reforç" not in sense and f">{primer}</td>" not in sense
    assert "<b>G</b> Guàrdia" in sense
    # Les inactives, en cursiva (també a la llegenda) i en negre com tot (direcció, 21/12)
    assert "<i class='manual'><b>P</b> Pares</i>" in sense
    assert ".manual { font-style: italic; }" in sense
    assert "th, td { padding: .15rem .4rem; vertical-align: middle;" in sense


def test_l_exportacio_segueix_l_ordre_de_la_tria_dins_de_cada_categoria(centre):
    client = _client(centre, "user")
    tria = _tria(client.get(URL).json())
    # Primer les de «Altres» i, dins de «Guàrdies», Guàrdia abans que Reforç: les categories no es mouen
    tria["activitats"] = tria["activitats"][2:] + tria["activitats"][1::-1]
    html = _html(client, tria)
    assert "<b>G</b> Guàrdia · <b>R</b> Reforç<br>" in html


def test_l_odt_s_obre_i_porta_el_titol_i_la_llegenda(centre):
    client = _client(centre, "user")
    resposta = client.post(f"/api/ordre-guardies/exporta?data={DATA}", json=_tria(client.get(URL).json()))
    assert resposta.status_code == 200
    assert resposta.headers["content-type"] == "application/vnd.oasis.opendocument.text"
    document = DocumentOdt(io.BytesIO(resposta.content))
    text = _text(document)
    assert text[0] == "Guàrdies i disponibilitats de la setmana"
    assert any(t.startswith("R Reforç · G Guàrdia") for t in text)
    # A4 horitzontal i les taules, a l'amplada entre marges (s'ajusten si es gira el full)
    assert _atributs(document, "page-layout", "fo:page-width", "style:print-orientation") == {("29.7cm", "landscape")}
    assert _atributs(document, "table", "style:rel-width", "table:align") == {("100%", "margins")}
    # Centrat verticalment: si un nom o una abreviatura fa dues línies, la del costat no queda a dalt
    assert _atributs(document, "table-cell", "style:vertical-align") == {("middle",)}
    # Una sola taula (es pot seleccionar sencera i canviar-ne la lletra) amb cap hora partida:
    # totes les files d'una hora menys l'última segueixen amb la següent
    (taula,) = document.body.get_elements("//table:table")
    files = [
        [p.get_attribute("text:style-name") for p in f.get_paragraphs()] for f in taula.get_elements("table:table-row")
    ]
    segueix = [{nom.endswith("K") for nom in noms} for noms in files]
    assert {True} in segueix and all(len(s) == 1 for s in segueix) and segueix[-1] == {False}
    ajust = document.get_part("settings.xml").get_elements("//config:config-item[@config:name='TableRowKeep']")
    assert [e.text for e in ajust] == ["true"]
    # La vertical es tria en exportar i no es desa: la següent torna a ser horitzontal
    for orientacio, pagina in (("vertical", ("21cm", "portrait")), ("", ("29.7cm", "landscape"))):
        url = f"/api/ordre-guardies/exporta?data={DATA}" + (f"&orientacio={orientacio}" if orientacio else "")
        odt = DocumentOdt(io.BytesIO(client.post(url, json=_tria(client.get(URL).json())).content))
        assert _atributs(odt, "page-layout", "fo:page-width", "style:print-orientation") == {pagina}


def _text(document):
    return [p.text_recursive for p in document.body.get_paragraphs()]


def _atributs(document, propietats, *noms):
    """Els valors dels atributs de les `style:<propietats>-properties`, a content.xml i a styles.xml."""
    return {
        tuple(e.get_attribute(n) for n in noms)
        for part in ("content.xml", "styles.xml")
        for e in document.get_part(part).get_elements(f"//style:{propietats}-properties")
    }


def test_el_docx_s_obre_amb_la_capcalera_repetida_les_hores_senceres_i_l_orientacio_triada(centre):
    client = _client(centre, "user")
    tria = _tria(client.get(URL).json())
    for orientacio, ample in (("", 29.7), ("vertical", 21)):
        url = f"/api/ordre-guardies/exporta?data={DATA}&format=docx" + (
            f"&orientacio={orientacio}" if orientacio else ""
        )
        resposta = client.post(url, json=tria)
        assert resposta.status_code == 200
        assert resposta.headers["content-type"] == (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
        assert resposta.headers["content-disposition"] == f'attachment; filename="ordre_guardies_{DATA}.docx"'
        document = Document(io.BytesIO(resposta.content))
        seccio = document.sections[0]
        assert (round(seccio.page_width.cm, 1), seccio.orientation) == (
            ample,
            WD_ORIENT.PORTRAIT if orientacio else WD_ORIENT.LANDSCAPE,
        )
        assert document.paragraphs[0].text == "Guàrdies i disponibilitats de la setmana"
        assert any(p.text.startswith("R Reforç · G Guàrdia") for p in document.paragraphs)
        (taula,) = document.tables
        assert not taula._tbl.xpath(".//w:tbl")  # una sola taula: es pot seleccionar i canviar-ne la lletra de cop
        assert taula._tbl.xpath("./w:tblPr/w:tblW/@w:type") == ["pct"]  # a l'amplada entre marges
        capcalera, *files = taula.rows
        assert capcalera._tr.xpath("./w:trPr/w:tblHeader")  # la fila dels dies, a cada pàgina
        # Cap hora partida: totes les seves files menys l'última segueixen amb la següent
        assert all(fila._tr.xpath("./w:trPr/w:cantSplit") for fila in files)
        segueix = [{bool(c.paragraphs[0].paragraph_format.keep_with_next) for c in fila.cells} for fila in files]
        assert all(len(s) == 1 for s in segueix)
        hores = [bool(fila.cells[0].text) for fila in files]
        assert [s == {False} for s in segueix] == hores[1:] + [True]  # l'última, just abans de l'hora següent
        assert {c.vertical_alignment for f in files for c in f.cells} == {WD_ALIGN_VERTICAL.CENTER}


@pytest.mark.parametrize(
    "treu, codi",
    [("activitats", "ordre_guardies_sense_activitats"), ("professors", "ordre_guardies_sense_professors")],
)
def test_sense_cap_activitat_o_cap_professor_marcat_dona_400(centre, treu, codi):
    client = _client(centre, "user")
    tria = _tria(client.get(URL).json())
    for fila in tria[treu]:
        fila["surt"] = False
    resposta = client.post(f"/api/ordre-guardies/exporta?data={DATA}", json=tria)
    assert resposta.status_code == 400 and resposta.json()["codi"] == codi


def test_exportar_no_desa_res_i_nomes_un_admin_desa_els_valors_per_defecte(centre):
    usuari, admin = _client(centre, "user"), _client(centre, "admin")
    dialeg = usuari.get(URL).json()
    primer = dialeg["professors"][0]["nom"]
    tria = _tria(dialeg, treu_activitats={"Pares"}, treu_professors={primer}, abreviatures={"Guàrdia": "GU"})
    tria["activitats"][2:4] = tria["activitats"][3:1:-1]  # Altres: Pares, Alumnes
    _html(usuari, tria)
    assert usuari.get(URL).json() == dialeg
    assert usuari.put(URL, json=tria).status_code == 403
    assert admin.put(URL, json=tria).status_code == 200
    desat = usuari.get(URL).json()
    activitats = {a["nom"]: a for c in desat["categories"] for a in c["activitats"]}
    assert (activitats["Guàrdia"]["abreviatura"], activitats["Guàrdia"]["proposada"]) == ("GU", "G")
    assert not activitats["Pares"]["surt"] and activitats["Reforç"]["surt"]
    assert [p["nom"] for p in desat["professors"] if not p["surt"]] == [primer]
    assert [a["nom"] for a in desat["categories"][1]["activitats"]] == ["Pares", "Alumnes"]


def test_una_activitat_nova_de_prioritats_surt_marcada_amb_la_proposada(centre):
    admin = _client(centre, "admin")
    tria = _tria(admin.get(URL).json(), treu_activitats={"Pares"})
    tria["activitats"][2:4] = tria["activitats"][3:1:-1]  # Altres: Pares, Alumnes
    assert admin.put(URL, json=tria).status_code == 200
    with get_data_db_session(centre) as db:
        categoria = db.query(CategoriaPrioritat).filter_by(nom="Altres").one()
        db.add(AssignaturaPrioritat(assignatura="Reunió 1", categoria_id=categoria.id, pes=2, ordre=9))
        db.commit()
    dialeg = admin.get(URL).json()
    activitats = {a["nom"]: a for c in dialeg["categories"] for a in c["activitats"]}
    assert activitats["Reunió 1"]["surt"] and activitats["Reunió 1"]["abreviatura"] == "R1"
    assert not activitats["Pares"]["surt"]
    # Darrere de l'última desada que li va davant per pes i nom (Alumnes i Pares, pes 2)
    assert [a["nom"] for a in dialeg["categories"][1]["activitats"]] == ["Pares", "Alumnes", "Reunió 1"]


def test_una_activitat_sense_hores_no_surt_i_conserva_el_que_te_desat(centre):
    admin = _client(centre, "admin")
    tria = _tria(admin.get(URL).json())
    # Desada quan encara sortia (p. ex. amb un altre horari): abreviatura, tria i posició
    tria["activitats"].insert(2, {"nom": "E.F.", "abreviatura": "EF", "surt": False})
    assert admin.put(URL, json=tria).status_code == 200
    # El diàleg no la porta, i desar el que envia (sense ella) no la toca
    dialeg = admin.get(URL).json()
    assert "E.F." not in {a["nom"] for c in dialeg["categories"] for a in c["activitats"]}
    assert admin.put(URL, json=_tria(dialeg, treu_activitats={"Pares"})).status_code == 200
    with get_data_db_session(centre) as db:
        fila = db.get(OrdreGuardiesActivitat, "E.F.")
        assert (fila.abreviatura, fila.surt, fila.posicio) == ("EF", False, 2)
    # Tampoc no cal per exportar
    assert admin.post(f"/api/ordre-guardies/exporta?data={DATA}", json=_tria(dialeg)).status_code == 200


def test_amb_la_casella_cada_nom_porta_les_substitucions_fetes_a_la_franja_i_en_total(centre):
    horari = Dia.de_text(DATA, centre).horari
    dia, hora, professor, _ = next(f for f in disponibles(horari, {"Guàrdia"}) if f[0] == horari.get_dia_name(0))
    altra = next(h for h in horari.hores if h != hora)
    with get_data_db_session(centre) as db:
        for data, h in ((date(2026, 4, 13), hora), (date(2026, 4, 6), hora), (date(2026, 4, 14), altra)):
            db.add(Substitucio(data=data, hora=h, professor_absent="Absent inventat", substitut=professor))
        db.commit()
    client = _client(centre, "user")
    tria = _tria(client.get(URL).json())
    llegenda = "(n/total): substitucions fetes aquest curs en aquesta franja amb aquesta activitat / en total"
    sense = _html(client, tria)
    assert "class='fetes'" not in sense and llegenda not in sense
    resposta = client.post(f"/api/ordre-guardies/exporta?data={DATA}&format=html&fetes=true", json=tria)
    amb = resposta.text
    assert f">{professor}<span class='fetes'> (2/3)</span></td>" in amb  # dilluns a aquesta hora
    assert {total for _n, total in re.findall(rf">{professor}<span class='fetes'> \((\d+)/(\d+)\)", amb)} == {"3"}
    assert f"<p>{llegenda}</p>" in amb
    odt, docx = (
        client.post(f"/api/ordre-guardies/exporta?data={DATA}&format={f}&fetes=true", json=tria).content
        for f in ("odt", "docx")
    )
    for text in (
        "\n".join(_text(DocumentOdt(io.BytesIO(odt)))),
        "".join(Document(io.BytesIO(docx)).element.body.itertext()),
    ):
        assert llegenda in text and f"{professor} (2/3)" in text


@pytest.mark.parametrize("rol", ["user", "admin"])
@pytest.mark.parametrize("opcio", ["tocava", "anteriors"])
def test_el_que_tocava_i_els_que_ja_no_hi_son_nomes_per_al_superadmin(centre, rol, opcio):
    client = _client(centre, rol)
    tria = _tria(client.get(URL).json())
    resposta = client.post(f"/api/ordre-guardies/exporta?data={DATA}&format=html&{opcio}=true", json=tria)
    assert resposta.status_code == 403


def test_xifres_amb_un_decimal_coma_i_signe():
    assert [_xifra(F(29, 5), "ca"), _xifra(F(29, 5), "en"), _xifra(F(1, 5), "ca", signe=True)] == ["5,8", "5.8", "+0,2"]
    assert [_xifra(F(-1, 5), "es", signe=True), _xifra(F(-1, 100), "ca", signe=True)] == ["-0,2", "0,0"]


def test_el_superadmin_veu_el_que_tocava_i_els_que_ja_no_hi_son(centre):
    # La quota de la franja, de tot el curs i sense tallar: dos dilluns amb dos
    # candidats de guàrdia (part 1/2 cadascun i dia) i les dues de `professor`
    horari = Dia.de_text(DATA, centre).horari
    dia, hora, professor, _ = next(f for f in disponibles(horari, {"Guàrdia"}) if f[0] == horari.get_dia_name(0))
    sense_guardia = next(
        p for p in horari.professors if (dia, hora, p, "Guàrdia") not in disponibles(horari, {"Guàrdia"})
    )
    with get_data_db_session(centre) as db:
        for data in (date(2026, 4, 6), date(2026, 4, 13)):
            db.add(Substitucio(data=data, hora=hora, professor_absent="Absent inventat", substitut=professor))
            for candidat in (professor, "Prof inventat", sense_guardia):
                db.add(QuotaCandidat(data=data, hora=hora, professor=candidat, activitat="Guàrdia", pes=3))
        db.commit()
    client = _client(centre, "super_admin")
    # `sense_guardia` és a l'horari i no es tria: no hi surt
    tria = _tria(client.get(URL).json(), treu_professors={sense_guardia})
    url = f"/api/ordre-guardies/exporta?data={DATA}&tocava=true&anteriors=true"
    html_text = client.post(f"{url}&format=html", json=tria).text
    # Tres candidats cada dia: part 1/3 i dia
    assert f">{professor}<span class='fetes'> 2 / 0,7 (+1,3)</span>" in html_text
    assert re.search(
        r"<td class='nom p1[^']*'><span class='ja-no'>Ja no hi són:</span><br>Prof inventat"
        r"<span class='fetes'> 0 / 0,7 \(-0,7\)</span>",
        html_text,
    )
    assert html_text.count(">Prof inventat<") == 1  # només als dilluns a aquesta hora
    assert f">{sense_guardia}<span class='fetes'> 0 / 0,7" not in html_text
    for llegenda in ("f / p (dif.): substitucions fetes aquest curs", "«Ja no hi són», al final de cada franja"):
        assert llegenda in html_text
    odt, docx = (client.post(f"{url}&format={f}", json=tria).content for f in ("odt", "docx"))
    for text in (
        "\n".join(_text(DocumentOdt(io.BytesIO(odt)))),
        "".join(Document(io.BytesIO(docx)).element.body.itertext()),
    ):
        assert f"{professor} 2 / 0,7 (+1,3)" in text and "Prof inventat 0 / 0,7 (-0,7)" in text
        assert "Ja no hi són:" in text and "«Ja no hi són», al final de cada franja" in text
    _verdana_9pt_negra(html_text, DocumentOdt(io.BytesIO(odt)), Document(io.BytesIO(docx)))


def test_les_fetes_es_compten_per_activitat_i_no_se_n_perd_cap_si_canvia_l_horari(centre):
    # `professor` ara té Guàrdia: una feta amb Guàrdia i dues amb una activitat que ja no és
    # a l'horari; i una altra, triat a mà, en una hora que l'horari ja no té
    horari = Dia.de_text(DATA, centre).horari
    _dia, hora, professor, _ = next(f for f in disponibles(horari, {"Guàrdia"}) if f[0] == horari.get_dia_name(0))
    fetes = [
        (date(2026, 3, 23), hora, "Activitat antiga"),
        (date(2026, 3, 30), hora, "Activitat antiga"),
        (date(2026, 4, 13), hora, "Guàrdia"),
        (date(2026, 4, 13), "22:00", None),
    ]
    with get_data_db_session(centre) as db:
        for data, h, activitat in fetes:
            db.add(Substitucio(data=data, hora=h, professor_absent="Absent inventat", substitut=professor))
            if activitat:
                db.add(QuotaCandidat(data=data, hora=h, professor=professor, activitat=activitat, pes=3))
                db.add(QuotaCandidat(data=data, hora=h, professor="Sense cap feta", activitat=activitat, pes=3))
        db.commit()
    client = _client(centre, "super_admin")
    tria = _tria(client.get(URL).json())

    def files(opcions):
        """(xifres, abreviatura) de cada cel·la del professor amb alguna feta."""
        text = client.post(f"/api/ordre-guardies/exporta?data={DATA}&format=html&{opcions}", json=tria).text
        cel_les = re.findall(rf">{professor}<span class='fetes'> ([^<]*)</span></td><td class='abr[^>]*>([^<]*)<", text)
        return text, sorted(c for c in cel_les if not c[0].startswith(("(0", "0")))

    assert files("fetes=true")[1] == [("(1/4)", "G")]
    text, cel_les = files("fetes=true&anteriors=true")
    assert cel_les == [("(1/4)", "G"), ("(1/4)", "–"), ("(2/4)", "AA")]  # sumen les 4
    assert len(re.findall(r"<td class='abr[^>]*>–<", text)) == 1  # cap hora buida de l'horari
    assert "Sense cap feta" not in text and "<b>AA</b> Activitat antiga" in text and ">22:00</th>" in text
    # Amb el que tocava, la part també va per activitat, i hi surt qui hi podia optar sense fer-ne cap
    text, cel_les = files("tocava=true&anteriors=true")
    assert cel_les == [("1 / 0,5 (+0,5)", "G"), ("2 / 1,0 (+1,0)", "AA")]
    assert "Sense cap feta<span class='fetes'> 0 / 1,0 (-1,0)</span>" in text


def _verdana_9pt_negra(html_text, odt, docx):
    """Perquè es llegeixi bé (direcció, 21/12): Verdana, res per sota de 9 pt i tot en
    negre (només la capçalera, en blanc), sense ratllar."""
    assert 'font-family: Verdana, "DejaVu Sans", sans-serif' in html_text
    assert set(re.findall(r"font-size: ([^;]+);", html_text)) == {"9pt", "14pt"}
    assert set(re.findall(r"(?<!-)color: ([^;]+);", html_text)) == {"#000", "#fff"}
    assert "line-through" not in html_text
    assert _atributs(odt, "text", "style:font-name") <= {("Verdana",), (None,)}
    assert min(float(m[0][:-2]) for m in _atributs(odt, "text", "fo:font-size") if m[0]) == 9.0
    assert {m[0] for m in _atributs(odt, "text", "fo:color") if m[0]} == {"#000000", "#ffffff"}
    assert _atributs(odt, "text", "style:text-line-through-style") == {(None,)}
    assert docx.styles["Normal"].font.name == "Verdana"
    runs = [run for paragraf in _paragrafs_docx(docx) for run in paragraf.runs if run.text]
    assert min(run.font.size.pt for run in runs if run.font.size) == 9
    assert {str(run.font.color.rgb) for run in runs if run.font.color.rgb} == {"000000", "FFFFFF"}
    assert not any(run.font.strike for run in runs)


def _paragrafs_docx(document):
    """Tots els paràgrafs, també els de les taules de dins de les taules."""
    qn_p = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"
    return [Paragraph(p, document) for p in document.element.body.iter(qn_p)]


def _activitat_inventada(tria):
    tria["activitats"].append({"nom": "Inventada", "abreviatura": "I", "surt": True})


def _professor_inventat(tria):
    tria["professors"].append({"nom": "Prof inventat", "surt": True})


def _abreviatura_buida(tria):
    tria["activitats"][0]["abreviatura"] = "  "


def _professor_repetit(tria):
    # Codex (revisió 5, I1.14): l'exportació agafava el primer i els valors desats, l'últim
    tria["professors"].append({**tria["professors"][0], "surt": not tria["professors"][0]["surt"]})


def _abreviatura_amb_control(tria):
    # Codex (revisió 5, I1.11): es desava i a l'ODT sortia «�»
    tria["activitats"][0]["abreviatura"] = "G\x07"


@pytest.mark.parametrize(
    "canvi, codi",
    [
        (_activitat_inventada, "ordre_guardies_activitat_desconeguda"),
        (_professor_inventat, "ordre_guardies_professor_desconegut"),
        (_abreviatura_buida, "ordre_guardies_abreviatura_buida"),
        (_professor_repetit, "ordre_guardies_nom_repetit"),
        (_abreviatura_amb_control, None),
    ],
)
def test_una_tria_amb_noms_desconeguts_o_sense_abreviatura_dona_400_i_no_desa_res(centre, canvi, codi):
    admin = _client(centre, "admin")
    dialeg = admin.get(URL).json()
    tria = _tria(dialeg)
    canvi(tria)
    resposta = admin.put(URL, json=tria)
    assert (resposta.status_code, resposta.json().get("codi")) == ((400, codi) if codi else (422, None))
    assert admin.post(f"/api/ordre-guardies/exporta?data={DATA}", json=tria).status_code == resposta.status_code
    assert admin.get(URL).json() == dialeg
