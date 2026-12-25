"""
Generador d'informe per professor en PDF.
Per a cada professor: grid horari amb absències i substitucions fetes.
"""

from collections import defaultdict
from datetime import date
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.platypus import (
    Flowable,
    HRFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

import rellotge
from dates import LABORABLES, nom_dia_setmana
from i18n_setup import setup_translation
from i18n_setup import translate as _
from pdf.dies import dies_capcalera
from pdf.estils import estil as _s
from pdf.informe_direccio import fila_de_targetes
from pdf.text import _text
from recomptes.services import cobertura
from textos import normalitzar_hora as _normalitzar_hora

C_NAVY = colors.HexColor("#1e3a5f")
C_TEAL = colors.HexColor("#16a085")
C_GREEN = colors.HexColor("#27ae60")
C_ORANGE = colors.HexColor("#e67e22")
C_RED = colors.HexColor("#c0392b")
C_PURPLE = colors.HexColor("#7c3aed")
C_GREY_BG = colors.HexColor("#f4f6f8")
C_GREY_MID = colors.HexColor("#bdc3c7")
C_GREY_TXT = colors.HexColor("#7f8c8d")
C_WHITE = colors.white
C_BLACK = colors.HexColor("#2c3e50")

PAGE_W = A4[0]
MARGIN = 1.5 * cm
CONTENT_W = PAGE_W - 2 * MARGIN

DIES_ORDRE = LABORABLES


def _fmt_data(d: date | None) -> str:
    return f"{d:%d/%m/%Y}" if d is not None else ""


def _dia_setmana(d: date | None) -> str:
    return nom_dia_setmana(d) if d is not None else ""


def _dia_curt(d: date) -> str:
    """El dia abreujat de les taules de detall, el mateix que a la graella (traduït): abans
    «Dim» per a dimarts i dimecres, i en català a tots els idiomes."""
    return dies_capcalera()[d.weekday()] if d.weekday() < 5 else _dia_setmana(d)[:3]


def _heatmap(value: int, max_val: int, base_color: tuple) -> colors.Color:
    """Interpolació blanc → color base segons intensitat"""
    if max_val == 0 or value == 0:
        return C_WHITE
    intensity = min(value / max_val, 1.0)
    r = 1.0 - intensity * (1.0 - base_color[0])
    g = 1.0 - intensity * (1.0 - base_color[1])
    b = 1.0 - intensity * (1.0 - base_color[2])
    return colors.Color(r, g, b)


# Base colors (r,g,b 0-1)
BASE_ORANGE = (0.902, 0.494, 0.133)  # #e67e22
BASE_TEAL = (0.086, 0.627, 0.522)  # #16a085


class DiagonalCell(Flowable):
    """
    Cel·la amb divisió diagonal:
      triangle sup-esq = absències (taronja)
      triangle inf-dret = substitucions (teal)
    """

    def __init__(self, width, height, val_abs, val_sub, max_abs, max_sub):
        super().__init__()
        self.width = width
        self.height = height
        self.val_abs = val_abs
        self.val_sub = val_sub
        self.max_abs = max_abs
        self.max_sub = max_sub

    def draw(self):
        c = self.canv
        w = float(self.width)
        h = float(self.height)
        va = self.val_abs
        vs = self.val_sub

        c_abs = _heatmap(va, self.max_abs, BASE_ORANGE)
        c_sub = _heatmap(vs, self.max_sub, BASE_TEAL)

        # Triangle superior-esquerra (absències)
        c.setFillColor(c_abs)
        p = c.beginPath()
        p.moveTo(0, 0)
        p.lineTo(0, h)
        p.lineTo(w, h)
        p.close()
        c.drawPath(p, fill=1, stroke=0)

        # Triangle inferior-dret (substitucions)
        c.setFillColor(c_sub)
        p = c.beginPath()
        p.moveTo(0, 0)
        p.lineTo(w, 0)
        p.lineTo(w, h)
        p.close()
        c.drawPath(p, fill=1, stroke=0)

        # Línia diagonal blanca
        c.setStrokeColor(C_WHITE)
        c.setLineWidth(0.8)
        c.line(0, 0, w, h)

        # Valor absències (cantonada sup-esq)
        if va > 0:
            lum = 0.299 * c_abs.red + 0.587 * c_abs.green + 0.114 * c_abs.blue
            c.setFillColor(C_WHITE if lum < 0.7 else C_BLACK)
            c.setFont("Helvetica-Bold", min(7, h * 0.35))
            c.drawString(2, h - 9, str(va))

        # Valor substitucions (cantonada inf-dret)
        if vs > 0:
            lum = 0.299 * c_sub.red + 0.587 * c_sub.green + 0.114 * c_sub.blue
            c.setFillColor(C_WHITE if lum < 0.7 else C_BLACK)
            c.setFont("Helvetica", min(7, h * 0.35))
            c.drawRightString(w - 2, 2, str(vs))


def _capçalera_professor(nom: str, periode: str, timestamp: str, hores_triades=None) -> list:
    hores = (
        f"<br/><font size='9' color='#a8c8e8'>{_('Hores')}: {_text(', '.join(hores_triades))}</font>"
        if hores_triades
        else ""
    )
    data = [
        [
            Paragraph(
                _text(nom),
                _s("pn", fontName="Helvetica-Bold", fontSize=18, textColor=C_WHITE, alignment=TA_LEFT, leading=22),
            ),
            Paragraph(
                f"{_('Informe individual de substitucions')}<br/>"
                f"<font size='9' color='#a8c8e8'>{_('Període')}: {periode}"
                f" &nbsp;|&nbsp; {_('Generat')}: {timestamp}</font>{hores}",
                _s(
                    "ps",
                    fontName="Helvetica",
                    fontSize=10,
                    textColor=colors.HexColor("#a8c8e8"),
                    alignment=TA_RIGHT,
                    leading=14,
                ),
            ),
        ]
    ]
    t = Table(data, colWidths=[CONTENT_W * 0.55, CONTENT_W * 0.45])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), C_NAVY),
                ("TOPPADDING", (0, 0), (-1, -1), 14),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
                ("LEFTPADDING", (0, 0), (-1, -1), 16),
                ("RIGHTPADDING", (0, 0), (-1, -1), 16),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return [t, Spacer(1, 0.4 * cm)]


def _kpi_professor(abs_count, serv_count, cobertes, pendents, subs_fetes) -> list:
    targetes = [
        (
            Paragraph(
                str(num),
                _s("kn", fontName="Helvetica-Bold", fontSize=20, textColor=color, alignment=TA_CENTER, leading=24),
            ),
            Paragraph(
                lbl, _s("kl", fontName="Helvetica", fontSize=7, textColor=C_GREY_TXT, alignment=TA_CENTER, leading=10)
            ),
            color,
        )
        for num, lbl, color in [
            (abs_count, _("Absències"), C_ORANGE),
            (serv_count, _("Serveis"), C_PURPLE),
            (cobertes, _("Amb substitut"), C_GREEN),
            (pendents, _("Pendents"), C_RED),
            (subs_fetes, _("Subs. fetes"), C_TEAL),
        ]
    ]
    return fila_de_targetes(targetes, marge=0.2 * cm, farciment=8)


def _grid_horari(absencies: list, subs_fetes: list, hores_xml: list[str] | None) -> list:
    """
    Grid horari (hores × dies) amb cel·les diagonals:
      triangle sup-esq = absències (taronja)
      triangle inf-dret = substitucions fetes (teal)
    Comptatge agregat per (dia_setmana, hora) sobre tot el període.
    """
    elems = [
        HRFlowable(width=CONTENT_W, thickness=0.5, color=C_GREY_MID, spaceAfter=4),
        Paragraph(
            _("Distribució per dia i hora"),
            _s("sec", fontName="Helvetica-Bold", fontSize=11, textColor=C_NAVY, leading=16),
        ),
        Spacer(1, 0.15 * cm),
        Paragraph(
            f'<font color="#e67e22">▲ {_("Absències (triangle sup)")}</font>'
            "&nbsp;&nbsp;&nbsp;"
            f'<font color="#16a085">▼ {_("Substitucions fetes (triangle inf)")}</font>'
            f"&nbsp;&nbsp; — {_('Intensitat: proporció respecte al màxim del curs')}",
            _s("leg", fontName="Helvetica", fontSize=7.5, textColor=C_GREY_TXT, leading=11),
        ),
        Spacer(1, 0.25 * cm),
    ]

    # Comptatge per (dia, hora)
    abs_grid: defaultdict[tuple[str, str], int] = defaultdict(int)
    sub_grid: defaultdict[tuple[str, str], int] = defaultdict(int)

    for a in absencies:
        dia = _dia_setmana(a.data)
        hora = _normalitzar_hora(a.hora or "")
        if dia in DIES_ORDRE and hora:
            abs_grid[(dia, hora)] += 1

    for s in subs_fetes:
        dia = _dia_setmana(s.data)
        hora = _normalitzar_hora(s.hora or "")
        if dia in DIES_ORDRE and hora:
            sub_grid[(dia, hora)] += 1

    # Sempre mostrar totes les hores del XML (visió completa de l'horari)
    if hores_xml:
        hores_ordre = hores_xml
    else:
        hores_presents = set(abs_grid.keys()) | set(sub_grid.keys())
        hores_ordre = sorted({h for _, h in hores_presents}, key=lambda h: (1, h) if h == "Pati" else (0, h))

    if not hores_ordre:
        elems.append(
            Paragraph(
                _("Cap dada disponible."),
                _s("nd", fontName="Helvetica-Oblique", fontSize=8, textColor=C_GREY_TXT, leading=12),
            )
        )
        return elems

    max_abs = max(abs_grid.values(), default=1) or 1
    max_sub = max(sub_grid.values(), default=1) or 1

    # Dimensions de la cel·la
    hora_w = 1.6 * cm
    cell_w = (CONTENT_W - hora_w) / len(DIES_ORDRE)
    cell_h = 1.1 * cm

    # Capçalera
    header_data = [
        Paragraph(
            _("Hora"),
            _s("hh", fontName="Helvetica-Bold", fontSize=8, textColor=C_WHITE, alignment=TA_CENTER, leading=10),
        )
    ] + [
        Paragraph(
            d,
            _s("dh", fontName="Helvetica-Bold", fontSize=8, textColor=C_WHITE, alignment=TA_CENTER, leading=10),
        )
        for d in dies_capcalera()  # abans _(dia)[:3]: «Dimarts» i «Dimecres» sortien tots dos «Dim»
    ]

    rows = [header_data]
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), C_NAVY),
        ("TOPPADDING", (0, 0), (-1, 0), 5),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 1), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 0),
        ("GRID", (0, 0), (-1, -1), 0.5, C_GREY_MID),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#eaf0f8")),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("ROWBACKGROUNDS", (1, 1), (-1, -1), [C_WHITE, colors.HexColor("#fafbfc")]),
    ]

    for hora in hores_ordre:
        row = [
            Paragraph(
                _text(hora),
                _s("hr", fontName="Helvetica-Bold", fontSize=7.5, textColor=C_NAVY, alignment=TA_CENTER, leading=10),
            )
        ]
        for dia in DIES_ORDRE:
            va = abs_grid.get((dia, hora), 0)
            vs = sub_grid.get((dia, hora), 0)
            if va == 0 and vs == 0:
                row.append("")  # cel·la buida però amb requadre visible
            else:
                row.append(DiagonalCell(cell_w, cell_h, va, vs, max_abs, max_sub))
        rows.append(row)

    col_w = [hora_w] + [cell_w] * len(DIES_ORDRE)
    row_h = [0.55 * cm] + [cell_h] * len(hores_ordre)

    t = Table(rows, colWidths=col_w, rowHeights=row_h, hAlign="LEFT")
    t.setStyle(TableStyle(style_cmds))
    elems.append(t)
    # Les files que compten als totals però no hi tenen cel·la (cap de setmana,
    # sense hora o d'una franja que no és a l'horari): una nota, només si n'hi ha
    a_la_graella = set(hores_ordre)
    fora = sum(
        1
        for f in (*absencies, *subs_fetes)
        if _dia_setmana(f.data) not in DIES_ORDRE or _normalitzar_hora(f.hora or "") not in a_la_graella
    )
    if fora:
        elems.append(Spacer(1, 0.1 * cm))
        elems.append(
            Paragraph(
                _(
                    "{n} de les hores dels totals no surten a la graella (cap de setmana o franja que no és a l'horari)."
                ).format(n=fora),
                _s("fora", fontName="Helvetica-Oblique", fontSize=7.5, textColor=C_GREY_TXT, leading=11),
            )
        )
    elems.append(Spacer(1, 0.4 * cm))
    return elems


_ESTILS_CELLA: dict = {}


def _cella(text: str, color=colors.black) -> Paragraph:
    """Un text llarg (grup, assignatura, nom) que fa salt de línia dins de la
    columna, amb la lletra de la resta de la taula (Helvetica 8)."""
    clau = color.hexval()
    if clau not in _ESTILS_CELLA:
        _ESTILS_CELLA[clau] = _s(
            f"cella_{len(_ESTILS_CELLA)}", fontName="Helvetica", fontSize=8, leading=9.6, textColor=color
        )
    return Paragraph(_text(text), _ESTILS_CELLA[clau])


def _taula_absencies(absencies: list) -> list:
    TIPUS_LABELS = {
        "ABSENCIA": (_("Absència"), C_ORANGE),
        "SERVEI": (_("Servei"), C_PURPLE),
        "VIGILANCIA_ABSENT": (_("Vig. absent"), colors.HexColor("#2980b9")),
    }

    if not absencies:
        return [
            HRFlowable(width=CONTENT_W, thickness=0.5, color=C_GREY_MID, spaceAfter=4),
            Paragraph(
                _("Absències pròpies"), _s("s1", fontName="Helvetica-Bold", fontSize=11, textColor=C_NAVY, leading=16)
            ),
            Paragraph(
                _("Cap absència registrada."),
                _s("n1", fontName="Helvetica-Oblique", fontSize=8, textColor=C_GREY_TXT, leading=12),
            ),
            Spacer(1, 0.3 * cm),
        ]

    elems = [
        HRFlowable(width=CONTENT_W, thickness=0.5, color=C_GREY_MID, spaceAfter=4),
        Paragraph(
            _("Absències pròpies"), _s("s1", fontName="Helvetica-Bold", fontSize=11, textColor=C_ORANGE, leading=16)
        ),
        Spacer(1, 0.2 * cm),
    ]

    def finals(a, tipus_lbl):
        substitut = (a.substitut or "").strip()
        return [tipus_lbl, _cella(substitut or _("Pendent"), C_GREEN if substitut else C_RED)]

    elems.append(_taula_de_files(absencies, TIPUS_LABELS, C_ORANGE, [_("Tipus"), _("Substitut")], finals, 5))
    elems.append(Spacer(1, 0.4 * cm))
    return elems


def _taula_substitucions_fetes(subs: list) -> list:
    # Totes les files amb substitut, de qualsevol tipus (FUNCIONAMENT.md, apartat 6)
    TIPUS_LABELS = {
        "ABSENCIA": (_("Absència"), C_ORANGE),
        "SERVEI": (_("Servei"), C_PURPLE),
        "VIGILANCIA_ABSENT": (_("Vig. absent"), colors.HexColor("#2980b9")),
        "ENCADENADA": (_("Encadenada"), colors.HexColor("#7f8c8d")),
        "VIGILANCIA": (_("Vigilància"), colors.HexColor("#b7950b")),
    }

    if not subs:
        return [
            HRFlowable(width=CONTENT_W, thickness=0.5, color=C_GREY_MID, spaceAfter=4),
            Paragraph(
                _("Substitucions fetes"), _s("s2", fontName="Helvetica-Bold", fontSize=11, textColor=C_NAVY, leading=16)
            ),
            Paragraph(
                _("Cap substitució feta."),
                _s("n2", fontName="Helvetica-Oblique", fontSize=8, textColor=C_GREY_TXT, leading=12),
            ),
            Spacer(1, 0.3 * cm),
        ]

    elems = [
        HRFlowable(width=CONTENT_W, thickness=0.5, color=C_GREY_MID, spaceAfter=4),
        Paragraph(
            _("Substitucions fetes"), _s("s2", fontName="Helvetica-Bold", fontSize=11, textColor=C_TEAL, leading=16)
        ),
        Paragraph(
            _(
                "Totes les hores amb substitut de la pantalla Substitucions, de qualsevol tipus. No és la cobertura de les absències."
            ),
            _s("n2", fontName="Helvetica-Oblique", fontSize=8, textColor=C_GREY_TXT, leading=12),
        ),
        Spacer(1, 0.2 * cm),
    ]

    def finals(s, tipus_lbl):
        return [_cella(s.professor_absent or "—"), tipus_lbl]

    elems.append(_taula_de_files(subs, TIPUS_LABELS, C_TEAL, [_("Professor absent"), _("Tipus")], finals, 6))
    elems.append(Spacer(1, 0.4 * cm))
    return elems


def _taula_de_files(files: list, tipus_labels: dict, color, capcaleres_finals: list, finals, col_tipus: int) -> Table:
    """La taula de les dues seccions: data, dia, hora, grup i assignatura, i
    les dues columnes de cada secció (`finals`); el tipus, en color i negreta."""
    rows = [[_("Data"), _("Dia"), _("Hora"), _("Grup"), _("Assignatura"), *capcaleres_finals]]
    style_cmds = []
    for r_idx, f in enumerate(sorted(files, key=lambda x: (x.data, x.hora)), start=1):
        tipus_lbl, tipus_color = tipus_labels.get(f.tipus_absencia, (f.tipus_absencia, C_GREY_TXT))
        rows.append(
            [
                _fmt_data(f.data),
                _dia_curt(f.data),
                f.hora,
                _cella(f.grup or "—"),
                _cella(f.assignatura or "—"),
                *finals(f, tipus_lbl),
            ]
        )
        style_cmds.append(("TEXTCOLOR", (col_tipus, r_idx), (col_tipus, r_idx), tipus_color))
        style_cmds.append(("FONTNAME", (col_tipus, r_idx), (col_tipus, r_idx), "Helvetica-Bold"))

    amples = [2.2 * cm, 4.3 * cm] if col_tipus == 5 else [4.3 * cm, 2.2 * cm]
    t = Table(rows, colWidths=[2.2 * cm, 1.0 * cm, 1.5 * cm, 1.8 * cm, 4.8 * cm, *amples], hAlign="LEFT")
    st = TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), color),
            ("TEXTCOLOR", (0, 0), (-1, 0), C_WHITE),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ALIGN", (0, 0), (-1, 0), "CENTER"),
            ("ALIGN", (0, 1), (2, -1), "CENTER"),
            *([("ALIGN", (6, 1), (6, -1), "CENTER")] if col_tipus == 6 else []),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("GRID", (0, 0), (-1, -1), 0.3, C_GREY_MID),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [C_WHITE, C_GREY_BG]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
    )
    for cmd in style_cmds:
        st.add(*cmd)
    t.setStyle(st)
    return t


def generar_informe_professors_pdf(
    professors_data: list,
    nom_centre: str,
    data_inici: date,
    data_final: date,
    hores_xml: list[str] | None = None,
    mostrar_taules: bool = False,
    export_dir: str = "exports",
    lang: str = "ca",
    hores_triades: list[str] | None = None,
) -> str:
    """Amb `hores_triades` (el filtre per hores), la capçalera de cada
    professor diu quines són."""
    setup_translation(lang)
    export_path = Path(export_dir)
    export_path.mkdir(parents=True, exist_ok=True)

    ts = rellotge.ara().strftime("%y%m%d_%H%M%S")
    filename = export_path / f"informe_professors_{ts}.pdf"

    periode = f"{_fmt_data(data_inici)} – {_fmt_data(data_final)}"
    timestamp = rellotge.ara().strftime("%d/%m/%Y %H:%M")

    doc = SimpleDocTemplate(
        str(filename),
        pagesize=A4,
        topMargin=MARGIN,
        bottomMargin=MARGIN,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        title=_("Informe individual de substitucions"),
        author=nom_centre,
    )

    story = []
    for i, p in enumerate(professors_data):
        if i > 0:
            story.append(PageBreak())

        nom = p["nom"]
        absencies = p["absencies"]
        subs_fetes = p["substitucions_fetes"]

        # Les absències i els serveis del professor (absencies_i_serveis): la
        # mateixa cobertura que l'informe de direcció
        c = cobertura(absencies)

        story += _capçalera_professor(nom, periode, timestamp, hores_triades)
        story += _kpi_professor(
            abs_count=c["absencies"],
            serv_count=c["serveis"],
            cobertes=c["cobertes"],
            pendents=c["a_cobrir"] - c["cobertes"],
            subs_fetes=len(subs_fetes),
        )
        story += _grid_horari(absencies, subs_fetes, hores_xml)
        if mostrar_taules:
            story += _taula_absencies(absencies)
            story += _taula_substitucions_fetes(subs_fetes)

    doc.build(story)
    return str(filename)
