"""
Les taules de detall de l'informe individual de professors (pdf/informe_professors.py),
sense generar el PDF: els textos llargs fan salt de línia dins de la columna.
"""

from datetime import date

import pytest
from reportlab.platypus import Paragraph, Table

from pdf.informe_professors import _taula_absencies, _taula_substitucions_fetes
from substitucions.files import FilaSubstitucio

# Codex V14: un grup de diversos grups (com «2-BAT-A,2-BAT-B» de l'XML d'exemple),
# una assignatura i un nom llargs envaïen les columnes del costat
FILA = FilaSubstitucio(
    data=date(2026, 4, 20),
    hora="10:00",
    professor_absent="Maria Dolors Puigdomènech i Vilaseca",
    grup="2-BAT-A,2-BAT-B",
    assignatura="CiènciesMonContemporani i Història del Món",
    tipus_absencia="ABSENCIA",
    substitut="Maria Dolors Puigdomènech i Vilaseca",
)


@pytest.mark.parametrize("taula, columnes", [(_taula_absencies, (3, 4, 6)), (_taula_substitucions_fetes, (3, 4, 5))])
def test_els_textos_llargs_del_detall_caben_a_la_columna(taula, columnes):
    (t,) = [e for e in taula([FILA]) if isinstance(e, Table)]
    fila = t._cellvalues[1]
    for c in columnes:
        cella = fila[c]
        assert isinstance(cella, Paragraph)
        disponible = t._colWidths[c] - 12  # LEFTPADDING + RIGHTPADDING
        cella.wrap(disponible, 1000)
        assert max(cella.getActualLineWidths0()) <= disponible + 0.01, (c, cella.getPlainText())


# Codex V13: la graella podia ometre hores que sí que entren als totals
def _text(elems):
    return " ".join(e.getPlainText() for e in elems if isinstance(e, Paragraph))


def test_la_graella_avisa_de_les_hores_dels_totals_que_no_hi_surten():
    from pdf.informe_professors import _grid_horari

    dissabte = FilaSubstitucio(data=date(2026, 4, 25), hora="10:00", tipus_absencia="ABSENCIA")
    fora_de_l_horari = FilaSubstitucio(data=date(2026, 4, 20), hora="17:45", tipus_absencia="ABSENCIA")
    dins = FilaSubstitucio(data=date(2026, 4, 20), hora="10:00", tipus_absencia="ABSENCIA")
    assert "no surten a la graella" not in _text(_grid_horari([dins], [], ["10:00"]))
    assert "2 de les hores dels totals no surten a la graella" in _text(
        _grid_horari([dins, dissabte, fora_de_l_horari], [], ["10:00"])
    )


def test_les_hores_dels_informes_son_les_de_tots_els_professors_de_l_xml():
    # Abans, les del primer professor que en tenia: una franja que només té un
    # altre professor no sortia a la graella
    from suport_api import nova_institucio

    from database import get_data_dir_for_institucio
    from horari.context import invalidar_horari
    from pdf.services import hores_xml

    centre = nova_institucio(amb_xml=True)
    (get_data_dir_for_institucio(centre) / "teachers.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?><Teachers_Timetable>'
        '<Teacher name="Prof 1"><Day name="Dilluns"><Hour name="8:00"><Subject name="Català"/></Hour></Day></Teacher>'
        '<Teacher name="Prof 2"><Day name="Dilluns"><Hour name="08:00"/><Hour name="15:00">'
        '<Subject name="Física"/></Hour></Day></Teacher></Teachers_Timetable>',
        encoding="utf-8",
    )
    invalidar_horari(centre)
    assert hores_xml(centre, date(2026, 4, 20)) == ["08:00", "15:00"]
