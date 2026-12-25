"""
Les peces dels PDF que es poden provar sense BD ni PDF (pdf/generacio.py,
pdf/disponibles.py i pdf/icones.py).
"""

import re
from datetime import date
from pathlib import Path

import pytest
from reportlab.lib import colors

from horari.domain import Dia
from horari.lector import GestorHorariWeb
from pdf import disponibles, generacio
from pdf.domain import IntervalNoValid
from pdf.engine import PDFCompletExporter
from pdf.files import VigilanciaPdf
from pdf.icones import _ICONES, amb_gravetat, amb_icones
from substitucions import domain
from substitucions.files import FilaSubstitucio
from vigilancies.files import FilaVigilancia


def test_dates_de_l_interval():
    assert generacio.dates_de_l_interval(date(2026, 3, 6), date(2026, 3, 9), False) == [
        date(2026, 3, 6),
        date(2026, 3, 9),
    ]
    assert generacio.dates_de_l_interval(date(2026, 3, 6), date(2026, 3, 8), True) == [
        date(2026, 3, 6),
        date(2026, 3, 7),
        date(2026, 3, 8),
    ]
    with pytest.raises(IntervalNoValid):
        generacio.dates_de_l_interval(date(2026, 3, 9), date(2026, 3, 6), True)
    # Codex V12: el bucle passava un dia de la data final (amb date.max desbordava)
    assert generacio.dates_de_l_interval(date.max, date.max, True) == [date.max]


def test_titol_de_l_interval():
    assert generacio.titol_de_l_interval(date(2026, 3, 2), date(2026, 3, 6), []) == "02/03/2026 - 06/03/2026"
    assert (
        generacio.titol_de_l_interval(date(2026, 3, 2), date(2026, 3, 6), ["1-ESO", "2-BAT"])
        == "02/03/2026 - 06/03/2026 (1-ESO - 2-BAT)"
    )


def test_els_dies_sense_data_queden_al_final_en_l_ordre_d_entrada(tmp_path):
    exportador = PDFCompletExporter(export_dir=str(tmp_path), institucio="prova")
    vigilancies = [
        VigilanciaPdf(hora="08:00", dia_interval="Sense data"),
        VigilanciaPdf(dia_interval="Dia buit", data=date(2026, 4, 1), dia_buit=True),
        VigilanciaPdf(hora="08:00", dia_interval="Dia anterior", data=date(2026, 3, 31)),
        VigilanciaPdf(hora="08:00", dia_interval="Tampoc té data"),
    ]
    per_dia, ordre = exportador._sort_vigilancies_by_date(vigilancies)
    assert ordre == ["Dia anterior", "Dia buit", "Sense data", "Tampoc té data"]
    assert per_dia["Dia buit"] == {}


def test_vigilancies_dels_nivells_en_l_ordre_de_la_pantalla():
    per_nivell = {
        "2-BAT": [{"hora": "10:00", "ordre": 1, "grups": "2-BAT-A"}],
        "1-ESO": [{"hora": "08:00", "ordre": 0, "grups": "1-ESO-A"}],
        "": [{"hora": "09:00", "ordre": 0, "grups": "Antic"}],
    }

    per_nivell = {nivell: [FilaVigilancia(**v) for v in files] for nivell, files in per_nivell.items()}

    assert [v.grups for v in generacio.vigilancies_dels_nivells(per_nivell, [])] == [
        "1-ESO-A",
        "Antic",
        "2-BAT-A",
    ]
    assert [v.grups for v in generacio.vigilancies_dels_nivells(per_nivell, ["2-BAT"])] == ["2-BAT-A"]
    assert [v.grups for v in generacio.vigilancies_dels_nivells(per_nivell, ["2-BAT"], inclou_sense_nivell=True)] == [
        "Antic",
        "2-BAT-A",
    ]
    assert [v.grups for v in generacio.vigilancies_dels_nivells(per_nivell, ["2-BAT"], inclou_sense_nivell=False)] == [
        "2-BAT-A"
    ]
    # Codex V10: la pantalla amb només «Sense nivell» triat envia nivells buits
    # i inclou_sense_nivell=true; abans sortien també tots els nivells amb nom
    assert [v.grups for v in generacio.vigilancies_dels_nivells(per_nivell, [], inclou_sense_nivell=True)] == ["Antic"]


def test_linies_dels_disponibles_amb_els_absents_i_els_ocupats_ratllats_i_el_motiu():
    linies = disponibles.linies_de_l_hora(
        [("Prof 3", "Guàrdia", ""), ("Prof 1", "Guàrdia", ""), ("Prof 2", "Guàrdia", ""), ("Prof 4", "Guàrdia", "")],
        motius={"Prof 2": ["absent"], "Prof 3": ["substitueix"], "Prof 4": ["substitueix", "vigila"]},
    )

    assert len(linies) == 1
    assert "Prof 1, " in linies[0]
    assert '<strike><font color="#b16105">Prof 2</font></strike> <font color="#b16105">(absent)</font>' in linies[0]
    assert (
        '<strike><font color="#6d7787">Prof 3</font></strike> <font color="#6d7787">(substitueix)</font>' in linies[0]
    )
    assert (
        '<strike><font color="#6d7787">Prof 4</font></strike> <font color="#6d7787">(substitueix, vigila)</font>'
        in (linies[0])
    )


def test_els_colors_del_pdf_de_disponibles_tenen_prou_contrast():
    # Codex (revisió 5, I2.14): els ocupats (2,54:1), els absents (3,19:1) i les etiquetes de
    # categoria (2,56:1) no arribaven al 4,5:1 sobre blanc del text de 9 punts
    from pdf.taula import PER_DEFECTE

    def lluminancia(color):
        canals = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canals]
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    for clau in ("absent_color", "busy_color", "category_color"):
        assert 1.05 / (lluminancia(PER_DEFECTE[clau]) + 0.05) >= 4.5, clau


def test_els_noms_i_el_tipus_dels_disponibles_s_escriuen_com_a_text():
    # Codex (revisió 5, I2.1): venen de l'XML i de Prioritats, i el Paragraph els interpretava
    linies = disponibles.linies_de_l_hora(
        [("<b>Prof</b>", "<i>G</i>", ""), ("<b>Absent</b>", "<i>G</i>", "")], motius={"<b>Absent</b>": ["absent"]}
    )
    assert "<b>" not in linies[0] and "<i>" not in linies[0]
    assert (
        "&lt;b&gt;Prof&lt;/b&gt;" in linies[0]
        and "&lt;b&gt;Absent" in linies[0]
        and "(&lt;i&gt;G&lt;/i&gt; [" in linies[0]
    )


def test_motius_del_dia_absents_substituts_i_vigilants(monkeypatch):
    files = [
        FilaSubstitucio(hora="10:00", professor_absent="Prof 1", substitut="Prof 5", tipus_absencia="ABSENCIA"),
        # Prof 2 vigila i Prof 6 li cobreix la classe; Prof 3 substitueix i Prof 7 li fa la guàrdia
        FilaSubstitucio(hora="10:00", professor_absent="Prof 2", substitut="Prof 6", tipus_absencia="VIGILANCIA"),
        FilaSubstitucio(hora="10:00", professor_absent="Prof 3", substitut="Prof 7", tipus_absencia="ENCADENADA"),
        FilaSubstitucio(hora="10:00", professor_absent="Prof 8", substitut="Prof 3", tipus_absencia="ABSENCIA"),
        FilaSubstitucio(hora="11:00", professor_absent="Prof 9", substitut="Prof 5", tipus_absencia="SERVEI"),
    ]
    vigilancies = {
        "1-ESO": [FilaVigilancia(hora="10:00", vigilant="Prof 2"), FilaVigilancia(hora="10:00", vigilant="Prof 5")]
    }
    monkeypatch.setattr(domain.SubstitucioRepository, "get_by_date", lambda *_: files)
    monkeypatch.setattr(domain.VigilanciaRepository, "get_by_date", lambda *_: vigilancies)
    monkeypatch.setattr(domain.AlliberatsDelDia, "get_by_date", lambda *_: {})

    motius = disponibles.motius_del_dia(domain.DiaEscolar(None, Dia(date(2026, 4, 20), "prova")))

    # Absents, només els de DiaEscolar.absents_per_hora (absència o servei): Prof 2,
    # que vigila, i Prof 3, que substitueix, no ho són.
    assert motius == {
        "10:00": {
            "Prof 1": ["absent"],
            "Prof 8": ["absent"],
            "Prof 5": ["substitueix", "vigila"],
            "Prof 6": ["substitueix"],
            "Prof 7": ["substitueix"],
            "Prof 3": ["substitueix"],
            "Prof 2": ["vigila"],
        },
        "11:00": {"Prof 9": ["absent"], "Prof 5": ["substitueix"]},
    }


# -------------------------------------------------------- PDF de disponibles


def _horari_amb_dies(tmp_path, dies):
    """Un XML amb un professor que fa una classe diferent cada dia (l'assignatura és el nom del dia)."""
    cos = "".join(
        f'<Day name="{dia}"><Hour name="09:00"><Activity id="{i}" /><Subject name="{dia}" />'
        f'<Students name="1-ESO-A" /></Hour></Day>'
        for i, dia in enumerate(dies, start=1)
    )
    fitxer = tmp_path / "horari.xml"
    fitxer.write_text(f'<Teachers_Timetable><Teacher name="Prof 1">{cos}</Teacher></Teachers_Timetable>')
    return GestorHorariWeb(str(fitxer))


@pytest.mark.parametrize(
    ("dies", "esperat"),
    [
        # Desordenats: es busca pel nom, no per la posició (també el PDF de disponibles).
        (["Dimarts", "Dilluns", "Dimecres"], ["Dilluns", "Dimarts", "Dimecres", None, None]),
        # Sense el dimecres: el dijous dona les classes del dijous, i el dimecres cap.
        (["Dilluns", "Dimarts", "Dijous", "Divendres"], ["Dilluns", "Dimarts", None, "Dijous", "Divendres"]),
        # Sense accents ni majúscules, en un altre idioma.
        (["LUNES", "Martes", "Miércoles", "jueves", "Viernes"], ["LUNES", "Martes", "Miércoles", "jueves", "Viernes"]),
        # Cap nom reconegut: per posició, com sempre; el que no hi és, sense classes.
        (["Dia 1", "Dia 2", "Dia 3"], ["Dia 1", "Dia 2", "Dia 3", None, None]),
        # Algun nom reconegut: la posició ja no compta i els altres queden sense classes.
        (["Dilluns", "Dia 2"], ["Dilluns", None, None, None, None]),
    ],
    ids=["desordenats", "sense_dimecres", "castella", "noms_no_reconeguts", "mixt"],
)
def test_el_dia_xml_es_busca_pel_nom_i_no_per_la_posicio(tmp_path, dies, esperat):
    horari = _horari_amb_dies(tmp_path, dies)
    for index, dia_esperat in enumerate(esperat):
        nom = horari.get_dia_name(index)
        activitat = horari.get_activitat(nom, "09:00", "Prof 1")
        assert (activitat or {}).get("assignatura") == dia_esperat, (index, nom)
        if dia_esperat is None:
            assert nom not in horari.dies  # un dia sense classes, mai un altre de l'XML
    assert not {horari.get_dia_name(5), horari.get_dia_name(6)} & set(horari.dies)  # cap de setmana: sense classes
    with pytest.raises(ValueError):
        horari.get_dia_name(7)


def test_el_dia_que_falta_surt_en_l_idioma_de_l_xml(tmp_path):
    horari = _horari_amb_dies(tmp_path, ["Lunedì", "Martedì"])
    assert [horari.get_dia_name(i) for i in (0, 2, 5)] == ["Lunedì", "Mercoledì", "Sabato"]


@pytest.mark.parametrize(
    ("dies", "esperat"),
    [
        # Sense dimecres: el PDF se'l salta (abans hi sortia, i també el dilluns següent).
        (["Dilluns", "Dimarts", "Dijous", "Divendres"], [20, 21, 23, 24]),
        (["Dimarts", "Dilluns", "Dimecres", "Dijous", "Divendres"], [20, 21, 22, 23, 24]),
        # Cap nom reconegut: per posició, com get_dia_name.
        (["Dia 1", "Dia 2", "Dia 3"], [20, 21, 22]),
    ],
    ids=["sense_dimecres", "setmana_sencera", "noms_no_reconeguts"],
)
def test_el_pdf_de_disponibles_fa_els_dies_que_te_l_xml(tmp_path, monkeypatch, dies, esperat):
    horari = _horari_amb_dies(tmp_path, dies)
    monkeypatch.setattr(disponibles, "Dia", lambda data, institucio: type("D", (), {"horari": horari})())
    assert [d.day for d in disponibles.dies_laborables("prova", date(2026, 4, 20))] == esperat  # 20/04: dilluns
    # Des d'un dijous continua la setmana següent amb els mateixos dies.
    assert len(disponibles.dies_laborables("prova", date(2026, 4, 23))) == len(esperat)


def test_el_pdf_de_disponibles_sense_horari_fa_5_laborables(monkeypatch):
    def sense_horari(data, institucio):
        raise FileNotFoundError

    monkeypatch.setattr(disponibles, "Dia", sense_horari)
    dies = disponibles.dies_laborables("prova", date(2026, 4, 23))
    assert [d.isoformat() for d in dies] == ["2026-04-23", "2026-04-24", "2026-04-27", "2026-04-28", "2026-04-29"]


# ----------------------------- icones dels avisos (substitueixen els emojis)


def test_cada_icona_existeix():
    carpeta = Path(__file__).resolve().parents[1] / "pdf" / "icones"
    assert all((carpeta / fitxer).is_file() for fitxer in _ICONES.values())


def test_els_emojis_coneguts_es_canvien_per_la_imatge_i_la_resta_no():
    text = amb_icones("🕐 HORA 09:00: ⚠️ avís ❌ 🏫 aula 🙂")
    assert text.count("<img ") == 4
    assert "🙂" in text and "🕐" not in text
    assert amb_icones("sense cap emoji") == "sense cap emoji"


def test_la_icona_de_l_avis_al_pdf_segueix_la_gravetat_i_el_text_no_la_porta():
    # La pantalla mostra la gravetat amb la seva icona: el text dels avisos no du ❌ ni ⚠️
    fonts = [Path(__file__).resolve().parents[1] / f for f in ("vigilancies/analisi.py", "pdf/validacions.py")]
    assert not [linia for font in fonts for linia in font.read_text().splitlines() if re.search(r'\("(❌|⚠️)', linia)]
    # Al PDF, la de la gravetat, si l'avís no en porta una del seu tipus (mai dues)
    assert amb_gravetat("10:00: Prof 1 absent", True) == "❌ 10:00: Prof 1 absent"
    assert amb_gravetat("10:00: Prof 1 té classe", False) == "⚠️ 10:00: Prof 1 té classe"
    assert amb_gravetat("🏫 10:00: sense aula", True) == "🏫 10:00: sense aula"
    assert amb_gravetat("• 10:00: Prof 2 disponible", False) == "• 10:00: Prof 2 disponible"


def test_l_estil_de_les_capcaleres_d_hora_dels_avisos_no_depen_del_text_traduit(monkeypatch):
    # Codex V9: el fons es posava a les files que contenien «HORA»: un avís amb
    # «HORARI» el rebia i, en anglès (HOUR) o italià (ORA), les capçaleres no
    from pdf import engine

    exportador = PDFCompletExporter(["10:00", "11:00"], "/tmp", institucio="cap")
    avisos = ["10:00: Prof 1 vigila a l'AULA HORARI-2", "11:00: un altre avís"]

    def files_amb_fons():
        taula = exportador._crear_taula_conflictes(avisos)
        fons = colors.HexColor("#fadbd8")
        return sorted(c[1][1] for c in taula._bkgrndcmds if c[0] == "BACKGROUND" and c[3] == fons)

    assert files_amb_fons() == [0, 2]
    monkeypatch.setattr(engine, "_", lambda text: text.replace("HORA", "HOUR"))
    assert files_amb_fons() == [0, 2]
