"""
Generador d'informe de direcció en PDF
Informe complet d'absències, substitucions i vigilàncies
"""

from datetime import date
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

import rellotge
from i18n_setup import setup_translation
from i18n_setup import translate as _
from pdf.dies import dies_capcalera
from pdf.estils import estil as _s
from pdf.text import _text

# Paleta de colors moderna
C_NAVY = colors.HexColor("#1e3a5f")
C_BLUE = colors.HexColor("#2980b9")
C_TEAL = colors.HexColor("#16a085")
C_GREEN = colors.HexColor("#27ae60")
C_ORANGE = colors.HexColor("#e67e22")
C_RED = colors.HexColor("#c0392b")
C_GREY_BG = colors.HexColor("#f4f6f8")
C_GREY_MID = colors.HexColor("#bdc3c7")
C_GREY_TXT = colors.HexColor("#7f8c8d")
C_WHITE = colors.white
C_BLACK = colors.HexColor("#2c3e50")

PAGE_W = A4[0]
MARGIN = 1.5 * cm
CONTENT_W = PAGE_W - 2 * MARGIN


STYLES = {
    "title": _s("title", fontName="Helvetica-Bold", fontSize=22, textColor=C_WHITE, alignment=TA_LEFT, leading=28),
    "subtitle": _s(
        "subtitle",
        fontName="Helvetica",
        fontSize=11,
        textColor=colors.HexColor("#a8c8e8"),
        alignment=TA_LEFT,
        leading=16,
    ),
    "section": _s(
        "section",
        fontName="Helvetica-Bold",
        fontSize=13,
        textColor=C_NAVY,
        alignment=TA_LEFT,
        leading=18,
        spaceBefore=8,
    ),
    "note": _s("note", fontName="Helvetica-Oblique", fontSize=8, textColor=C_GREY_TXT, alignment=TA_LEFT, leading=11),
    "footer": _s("footer", fontName="Helvetica", fontSize=8, textColor=C_GREY_TXT, alignment=TA_CENTER, leading=11),
}


def _table_style_base(header_color=C_NAVY, row_alt=C_GREY_BG):
    return TableStyle(
        [
            # Capçalera
            ("BACKGROUND", (0, 0), (-1, 0), header_color),
            ("TEXTCOLOR", (0, 0), (-1, 0), C_WHITE),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 8.5),
            ("ALIGN", (0, 0), (-1, 0), "CENTER"),
            ("TOPPADDING", (0, 0), (-1, 0), 7),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 7),
            # Files
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 8.5),
            ("TOPPADDING", (0, 1), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            # Línies
            ("LINEBELOW", (0, 0), (-1, 0), 0.5, header_color),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [C_WHITE, row_alt]),
            ("GRID", (0, 0), (-1, -1), 0.3, C_GREY_MID),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
    )


# Els colors de fons dels degradats, en RGB de 0 a 1 (literals: calculats a
# partir de C_ORANGE i companyia, els decimals i el PDF canviarien)
TARONJA = (0.902, 0.494, 0.133)  # #e67e22
BLAU = (0.161, 0.502, 0.725)  # #2980b9
VERD_BLAVOS = (0.086, 0.627, 0.522)  # #16a085


# Els estils dels textos de les taules, un per combinació (abans se'n creava un
# de nou a cada cel·la); el nom intern no surt al PDF
_ESTILS: dict[tuple, ParagraphStyle] = {}


def _estil(mida: float, interlineat: float, color=None, alineacio=TA_CENTER, negreta: bool = False) -> ParagraphStyle:
    """L'estil d'un text de taula, creat una sola vegada per combinació."""
    clau = (mida, interlineat, None if color is None else color.hexval(), alineacio, negreta)
    if clau not in _ESTILS:
        propietats = {
            "fontName": "Helvetica-Bold" if negreta else "Helvetica",
            "fontSize": mida,
            "alignment": alineacio,
            "leading": interlineat,
        }
        if color is not None:
            propietats["textColor"] = color
        _ESTILS[clau] = _s(f"text_{len(_ESTILS)}", **propietats)
    return _ESTILS[clau]


def _degradat(valor: int, maxim: int, base_rgb: tuple[float, float, float]) -> colors.Color:
    """De blanc (0) a `base_rgb` (el màxim), en proporció al valor."""
    if maxim == 0 or valor == 0:
        return C_WHITE
    intensitat = min(valor / maxim, 1.0)
    r, g, b = (1.0 - intensitat * (1.0 - base) for base in base_rgb)
    return colors.Color(r, g, b)


def _linia_hores(hores_triades) -> str:
    """La línia de la capçalera amb les hores del filtre (si n'hi ha)."""
    if not hores_triades:
        return ""
    return f"<br/><font size='9' color='#a8c8e8'>{_('Hores')}: {_text(', '.join(hores_triades))}</font>"


def _header_block(
    nom_centre: str,
    data_inici: date,
    data_final: date,
    timestamp: str,
    logo_path: str | None = None,
    hores_triades=None,
) -> list:
    """Bloc de capçalera amb fons fosc, logo opcional i nom del centre"""

    text_cell = [
        Paragraph(_("Informe de Substitucions"), STYLES["title"]),
        Paragraph(
            f"<font size='13'><b>{_text(nom_centre)}</b></font><br/>"
            f"<font size='9' color='#a8c8e8'>{_('Període')}: {data_inici:%d/%m/%Y} – {data_final:%d/%m/%Y}"
            f" &nbsp;|&nbsp; {_('Generat')}: {timestamp}</font>"
            f"{_linia_hores(hores_triades)}",
            STYLES["subtitle"],
        ),
    ]

    if logo_path and Path(logo_path).exists():
        MAX_H = 1.8 * cm
        MAX_W = 4.0 * cm
        from PIL import Image as PILImage  # noqa: PLC0415 — Pillow només es carrega quan l’informe té logo.

        with PILImage.open(logo_path) as pil_img:
            img_w, img_h = pil_img.size
        aspect = img_w / img_h
        # Escalar preservant proporció dins dels límits màxims
        logo_h = MAX_H
        logo_w_img = logo_h * aspect
        if logo_w_img > MAX_W:
            logo_w_img = MAX_W
            logo_h = MAX_W / aspect
        logo_img = Image(logo_path, width=logo_w_img, height=logo_h)
        logo_img.hAlign = "CENTER"
        logo_w = logo_w_img + 0.6 * cm
        header_data = [[logo_img, text_cell]]
        col_w = [logo_w, CONTENT_W - logo_w]
        style_extra = [("VALIGN", (0, 0), (0, 0), "MIDDLE")]
    else:
        header_data = [[text_cell]]
        col_w = [CONTENT_W]
        style_extra = []

    t = Table(header_data, colWidths=col_w)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), C_NAVY),
                ("TOPPADDING", (0, 0), (-1, -1), 18),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 18),
                ("LEFTPADDING", (0, 0), (-1, -1), 20),
                ("RIGHTPADDING", (0, 0), (-1, -1), 20),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                *style_extra,
            ]
        )
    )
    return [t, Spacer(1, 0.5 * cm)]


def _kpi_cards(stats: dict) -> list:
    """Fila de targetes KPI"""
    total_abs = stats["total_absencies"]
    total_serv = stats["total_serveis"]
    total_baixa = stats["total_baixes"]
    total_subs = stats["total_substitucions"]
    cobertura = stats["cobertura_pct"]
    dies_actius = stats["dies_actius"]

    targetes = [
        (
            Paragraph(str(num), _estil(24, 28, color=color, negreta=True)),
            Paragraph(lbl, _estil(7.5, 10, color=C_GREY_TXT)),
            color,
        )
        for num, lbl, color in [
            (total_abs, _("Absències"), C_ORANGE),
            (total_serv, _("Serveis"), C_BLUE),
            (total_baixa, _("Absències cobertes"), C_RED),
            (total_subs, _("Amb substitut"), C_TEAL),
            (f"{cobertura:.0f}%", _("Cobertura"), C_GREEN),
            (dies_actius, _("Dies amb incid."), C_NAVY),
        ]
    ]
    return fila_de_targetes(targetes, marge=0.15 * cm, farciment=10)


def fila_de_targetes(targetes: list, marge: float, farciment: int) -> list:
    """Una fila de targetes (xifra, etiqueta i color de la ratlla de dalt) que
    ocupa l'amplada de la pàgina; també la fa servir l'informe de professors."""
    cel_les = []
    for num, etiqueta, color in targetes:
        targeta = Table([[num], [etiqueta]], colWidths=[(CONTENT_W / len(targetes)) - marge])
        targeta.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), C_GREY_BG),
                    ("TOPPADDING", (0, 0), (-1, -1), farciment),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), farciment),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("LINEABOVE", (0, 0), (-1, 0), 3, color),
                ]
            )
        )
        cel_les.append(targeta)
    t = Table([cel_les], colWidths=[(CONTENT_W / len(targetes))] * len(targetes), hAlign="LEFT")
    t.setStyle(
        TableStyle(
            [
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return [t, Spacer(1, 0.5 * cm)]


def _section_title(text: str) -> list:
    return [
        HRFlowable(width=CONTENT_W, thickness=0.5, color=C_GREY_MID, spaceAfter=4),
        Paragraph(text, STYLES["section"]),
        Spacer(1, 0.2 * cm),
    ]


def _taula_evolucio_mensual(per_mes: list) -> list:
    """Taula d'evolució mensual"""
    elems = _section_title(_("Evolució mensual"))

    headers = [_("Mes"), _("Absències"), _("Serveis"), _("Total incid."), _("Amb substitut"), _("Cobertura")]
    rows = [headers]
    tot_abs = tot_serv = tot_subs = 0
    for m in per_mes:
        total = m["absencies"] + m["serveis"]
        cob = f"{m['cobertura']:.0f}%" if total > 0 else "—"
        rows.append(
            [
                m["mes"],
                str(m["absencies"]),
                str(m["serveis"]),
                str(total),
                str(m["substitucions"]),
                cob,
            ]
        )
        tot_abs += m["absencies"]
        tot_serv += m["serveis"]
        tot_subs += m["substitucions"]

    tot_total = tot_abs + tot_serv
    tot_cob = f"{tot_subs / tot_total * 100:.0f}%" if tot_total > 0 else "—"
    rows.append([_("TOTAL"), str(tot_abs), str(tot_serv), str(tot_total), str(tot_subs), tot_cob])

    col_w = [3.8 * cm, 2.2 * cm, 2.2 * cm, 2.5 * cm, 2.8 * cm, 2.3 * cm]
    t = Table(rows, colWidths=col_w, hAlign="LEFT")
    st = _table_style_base(C_NAVY)
    for col in range(1, 6):
        st.add("ALIGN", (col, 1), (col, -1), "CENTER")
    # Fila TOTAL en negreta amb fons destacat
    last = len(rows) - 1
    st.add("BACKGROUND", (0, last), (-1, last), colors.HexColor("#d5e8f5"))
    st.add("FONTNAME", (0, last), (-1, last), "Helvetica-Bold")
    st.add("LINEABOVE", (0, last), (-1, last), 1, C_NAVY)
    t.setStyle(st)
    elems.append(t)
    elems.append(Spacer(1, 0.4 * cm))
    return elems


def _text_color_for_bg(bg: colors.Color) -> colors.Color:
    """Text blanc si el fons és fosc, negre si és clar"""
    luminance = 0.299 * bg.red + 0.587 * bg.green + 0.114 * bg.blue
    return C_WHITE if luminance < 0.65 else C_BLACK


def _guio() -> Paragraph:
    """Una cel·la de mes sense res: «—» gris."""
    return Paragraph("—", _estil(7, 9, color=C_GREY_MID))


def _cella_del_mes(abs_serv: tuple[int, int], fons) -> Paragraph:
    """Absències/serveis d'un professor en un mes («—» si no en té cap), amb
    el text blanc o negre segons el `fons` de la cel·la, com a les altres matrius."""
    a, s = abs_serv
    if a == 0 and s == 0:
        return _guio()
    a_str = f"<b>{a}</b>" if a > 0 else "0"
    color = C_BLACK if fons is None else _text_color_for_bg(fons)
    return Paragraph(f"{a_str}/{s}", _estil(7.5, 10, color=color))


def noms_curts_dels_mesos(mesos: list[str]) -> list[str]:
    """Les capçaleres de mesos («Setembre 2026» → «Set»). Si algun nom curt es
    repeteix (un interval de més de 12 mesos), totes porten l'any curt («Set 26»,
    «Set 27»). Totes les matrius de l'informe fan servir la mateixa llista de
    mesos (`mesos_ordenats`), i per tant tenen les mateixes capçaleres."""
    curts = [m.split()[0][:3] for m in mesos]
    if len(set(curts)) == len(curts):
        return curts
    return [f"{curt} {m.split()[-1][-2:]}" for curt, m in zip(curts, mesos, strict=True)]


def _matriu_mesos(
    etiqueta: str,
    mesos: list,
    files: list,
    *,
    nom_de,
    cella,
    fons,
    totals,
    titols_totals: list[str],
    amplada_nom: float,
    amplada_total: float,
    color_capcalera,
    estil_totals: list,
) -> Table:
    """Una matriu files × mesos amb columnes de total al final: la capçalera
    (l'etiqueta, els mesos curts i els títols dels totals), les amplades, la
    base de l'estil i el fons de degradat de cada cel·la. Cada taula en diu
    `cella(fila, mes)` (el Paragraph), `fons(fila, mes)` (el color o None),
    `totals(fila)` (els Paragraph de les columnes de total) i `estil_totals`
    (les ordres de TableStyle de la capçalera i de les columnes de total)."""
    mesos_curts = noms_curts_dels_mesos(mesos)
    titol_total = _estil(7, 9, color=C_WHITE, negreta=True)
    capcalera = (
        [Paragraph(etiqueta, _estil(7.5, 10, color=C_WHITE, alineacio=TA_LEFT, negreta=True))]
        + [Paragraph(mc, titol_total) for mc in mesos_curts]
        + [Paragraph(titol, titol_total) for titol in titols_totals]
    )
    rows = [capcalera]
    fons_cel_les = []  # el fons de degradat de cada cel·la, en el mateix recorregut que les files
    for r_idx, fila in enumerate(files, start=1):
        row = [Paragraph(_text(nom_de(fila)), _estil(7.5, 10, color=C_BLACK, alineacio=TA_LEFT))]
        for c_idx, mes in enumerate(mesos, start=1):
            row.append(cella(fila, mes))
            color = fons(fila, mes)
            if color is not None:
                fons_cel_les.append(("BACKGROUND", (c_idx, r_idx), (c_idx, r_idx), color))
        row.extend(totals(fila))
        rows.append(row)

    n_mesos = len(mesos)
    mes_w = (CONTENT_W - amplada_nom - len(titols_totals) * amplada_total) / n_mesos
    col_w = [amplada_nom] + [mes_w] * n_mesos + [amplada_total] * len(titols_totals)

    t = Table(rows, colWidths=col_w, hAlign="LEFT")
    st = TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), color_capcalera),
            ("TOPPADDING", (0, 0), (-1, 0), 5),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 5),
            ("TOPPADDING", (0, 1), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("GRID", (0, 0), (-1, -1), 0.3, C_GREY_MID),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [C_WHITE, C_GREY_BG]),
            *estil_totals,
            *fons_cel_les,
        ]
    )
    t.setStyle(st)
    return t


def _taula_matriu_professors_mesos(
    per_professor_mes_abs: dict, per_professor_mes_serv: dict, mesos: list, professors: list
) -> list:
    """Matriu heatmap professors × mesos amb absències (taronja) i serveis (blau)"""
    elems = _section_title(_("Evolució d'absències per professor i mes"))

    if not mesos:
        return elems

    max_abs = max((v for d in per_professor_mes_abs.values() for v in d.values()), default=1) or 1
    max_serv = max((v for d in per_professor_mes_serv.values() for v in d.values()), default=1) or 1

    totals_de = {p["nom"]: p for p in professors}

    def mes_de(p, mes):
        return per_professor_mes_abs.get(p["nom"], {}).get(mes, 0), per_professor_mes_serv.get(p["nom"], {}).get(mes, 0)

    def fons(p, mes):
        # El que és més gran domina: taronja per absències, blau per serveis
        a, s = mes_de(p, mes)
        if a > 0 and a >= s:
            return _degradat(a, max_abs, TARONJA)
        if s > 0:
            return _degradat(s, max_serv, BLAU)
        return None

    def totals(p):
        return [
            Paragraph(
                str(p["absencies"]) if p["absencies"] else "—",
                _estil(7.5, 10, color=C_BLACK, negreta=True),
            ),
            Paragraph(
                str(p["serveis"]) if p["serveis"] else "—",
                _estil(7.5, 10, color=C_BLACK, negreta=True),
            ),
            Paragraph(str(p["total"]), _estil(7.5, 10, color=C_BLACK, negreta=True)),
        ]

    elems.append(
        _matriu_mesos(
            _("Professor/a"),
            mesos,
            # Els primers professors de la llista, en el mateix ordre (pdf/services: MAX_PROFESSORS_PER_MES)
            [totals_de[nom] for nom in per_professor_mes_abs],
            nom_de=lambda p: p["nom"],
            cella=lambda p, mes: _cella_del_mes(mes_de(p, mes), fons(p, mes)),
            fons=fons,
            totals=totals,
            # Absències + serveis: el que decideix l'ordre de les files
            titols_totals=[_("Abs"), _("Serv"), _("Total")],
            amplada_nom=3.8 * cm,
            amplada_total=1.0 * cm,
            color_capcalera=C_NAVY,
            estil_totals=[
                ("BACKGROUND", (-3, 0), (-1, 0), C_ORANGE),
                ("BACKGROUND", (-3, 1), (-3, -1), colors.HexColor("#fff0e0")),
                ("BACKGROUND", (-2, 1), (-2, -1), colors.HexColor("#e8f4fb")),
                ("LINEABOVE", (0, -1), (-1, -1), 0.5, C_GREY_MID),
            ],
        )
    )
    elems.append(Spacer(1, 0.2 * cm))
    elems.append(
        Paragraph(
            f'<font color="#{C_ORANGE.hexval()[2:]}">■</font> {_("Absències")} &nbsp;&nbsp; '
            f'<font color="#{C_BLUE.hexval()[2:]}">■</font> {_("Serveis")} &nbsp;&nbsp; '
            f"{_('Cada cel·la: absències/serveis')} &nbsp;&nbsp; "
            f"{_('Intensitat de color: proporció respecte al màxim del curs')}",
            STYLES["note"],
        )
    )
    elems.append(Spacer(1, 0.4 * cm))
    return elems


def _taula_matriu_substitucions_mesos(per_substitut_mes: dict, mesos: list, professors_subs: list) -> list:
    """Matriu heatmap substituts × mesos"""
    elems = _section_title(_("Evolució de substitucions fetes per professor i mes"))
    elems.append(
        Paragraph(
            _(
                "Totes les hores amb substitut de la pantalla Substitucions, de qualsevol tipus. No és la cobertura de les absències."
            ),
            STYLES["note"],
        )
    )
    elems.append(Spacer(1, 0.15 * cm))

    if not mesos or not per_substitut_mes:
        return elems

    max_val = max((v for d in per_substitut_mes.values() for v in d.values()), default=1) or 1

    totals_subs = {p["nom"]: p for p in professors_subs}

    def valor(p, mes):
        return per_substitut_mes.get(p["nom"], {}).get(mes, 0)

    def cella(p, mes):
        val = valor(p, mes)
        return Paragraph(f"<b>{val}</b>", _estil(7.5, 10, color=C_NAVY, negreta=True)) if val else _guio()

    elems.append(
        _matriu_mesos(
            _("Professor/a"),
            mesos,
            # Els primers substituts de la llista, en el mateix ordre (pdf/services: MAX_PROFESSORS_PER_MES)
            [totals_subs[nom] for nom in per_substitut_mes],
            nom_de=lambda p: p["nom"],
            cella=cella,
            fons=lambda p, mes: _degradat(valor(p, mes), max_val, VERD_BLAVOS) if valor(p, mes) > 0 else None,
            totals=lambda p: [Paragraph(str(p["total"]), _estil(7.5, 10, color=C_TEAL, negreta=True))],
            titols_totals=[_("Total")],
            amplada_nom=3.8 * cm,
            amplada_total=1.2 * cm,
            color_capcalera=C_TEAL,
            estil_totals=[("BACKGROUND", (-1, 1), (-1, -1), colors.HexColor("#e0f5f1"))],
        )
    )
    elems.append(Spacer(1, 0.2 * cm))
    elems.append(Paragraph(_("Intensitat de color: proporció respecte al màxim del curs"), STYLES["note"]))
    elems.append(Spacer(1, 0.4 * cm))
    return elems


def _color_cobertura(pct: int) -> colors.Color:
    """Verd si alta cobertura, vermell si baixa"""
    if pct >= 90:
        return colors.HexColor("#27ae60")
    if pct >= 70:
        return colors.HexColor("#e67e22")
    return colors.HexColor("#c0392b")


def _taula_impacte_per_grup(grups_data: dict) -> list:
    """Absències i cobertura de cada grup, sense nivells d'exàmens."""
    elems = _section_title(_("Impacte per grup"))
    grups = grups_data["grups_ordenats"]
    rows = [[_("Grup"), _("Absències"), _("Amb substitut"), _("Pendents"), _("Cobertura")]]
    for grup in grups:
        rows.append(
            [
                grup["nom"],
                str(grup["absencies"]),
                str(grup["cobertes"]),
                str(grup["pendents"]),
                f"{grup['pct']}%",
            ]
        )
    tot_abs = sum(grup["absencies"] for grup in grups)
    tot_cob = sum(grup["cobertes"] for grup in grups)
    tot_pen = tot_abs - tot_cob
    tot_pct = round(tot_cob / tot_abs * 100) if tot_abs else 0
    rows.append([_("Total amb grup"), str(tot_abs), str(tot_cob), str(tot_pen), f"{tot_pct}%"])

    taula = Table(rows, colWidths=[4 * cm, 3 * cm, 3.2 * cm, 2.5 * cm, 3 * cm], hAlign="LEFT")
    estil = _table_style_base(C_NAVY)
    for col in range(1, 5):
        estil.add("ALIGN", (col, 1), (col, -1), "CENTER")
    for r_idx, grup in enumerate(grups, start=1):
        estil.add("TEXTCOLOR", (4, r_idx), (4, r_idx), _color_cobertura(grup["pct"]))
        estil.add("FONTNAME", (4, r_idx), (4, r_idx), "Helvetica-Bold")
    last = len(rows) - 1
    estil.add("BACKGROUND", (0, last), (-1, last), colors.HexColor("#d5e8f5"))
    estil.add("FONTNAME", (0, last), (-1, last), "Helvetica-Bold")
    estil.add("LINEABOVE", (0, last), (-1, last), 1, C_NAVY)
    estil.add("TEXTCOLOR", (4, last), (4, last), _color_cobertura(tot_pct))
    taula.setStyle(estil)
    elems.append(taula)
    elems.append(Spacer(1, 0.3 * cm))
    elems.append(
        Paragraph(
            '<font color="#27ae60">■ ≥90%</font>  '
            '<font color="#e67e22">■ 70-89%</font>  '
            '<font color="#c0392b">■ &lt;70%</font>',
            STYLES["note"],
        )
    )
    elems.append(Spacer(1, 0.4 * cm))
    return elems


def _taula_matriu_grups_mesos(grups_data: dict) -> list:
    """Matriu heatmap grups × mesos"""
    elems = _section_title(_("Evolució d'absències per grup i mes"))

    per_grup_mes = grups_data["per_grup_mes"]
    mesos = grups_data["mesos"]
    grups_ordenats = grups_data["grups_ordenats"]

    if not mesos or not grups_ordenats:
        return elems

    max_val = max((v for d in per_grup_mes.values() for v in d.values()), default=1) or 1

    def valor(g, mes):
        return per_grup_mes.get(g["nom"], {}).get(mes, 0)

    def cella(g, mes):
        val = valor(g, mes)
        if not val:
            return _guio()
        # El text, blanc o negre segons el fons
        tc = _text_color_for_bg(_degradat(val, max_val, TARONJA))
        return Paragraph(f'<font color="{tc.hexval()}"><b>{val}</b></font>', _estil(7.5, 10, negreta=True))

    elems.append(
        _matriu_mesos(
            _("Grup"),
            mesos,
            grups_ordenats,
            nom_de=lambda g: g["nom"],
            cella=cella,
            fons=lambda g, mes: _degradat(valor(g, mes), max_val, TARONJA) if valor(g, mes) > 0 else None,
            totals=lambda g: [Paragraph(str(g["absencies"]), _estil(7.5, 10, color=C_NAVY, negreta=True))],
            titols_totals=[_("Tot.")],
            amplada_nom=2.8 * cm,
            amplada_total=1.0 * cm,
            color_capcalera=C_NAVY,
            estil_totals=[
                ("BACKGROUND", (-1, 1), (-1, -1), colors.HexColor("#eaf0f8")),
                ("FONTNAME", (-1, 1), (-1, -1), "Helvetica-Bold"),
            ],
        )
    )
    elems.append(Spacer(1, 0.2 * cm))
    elems.append(Paragraph(_("Intensitat de color: proporció d'absències respecte al màxim del curs"), STYLES["note"]))
    elems.append(Spacer(1, 0.4 * cm))
    return elems


def _taula_matriu_dia_hora(per_dia_hora: dict, per_hora: dict, hores_xml: list[str] | None = None) -> list:
    """Matriu hores × dies amb heatmap d'absències"""
    elems = _section_title(_("Distribució per dia de la setmana i hora"))

    # Claus canòniques neutres d'idioma (índex del dia, 0=dilluns) — coincideixen
    # amb les guardades a informes.py. La traducció es fa només a l'etiqueta mostrada.
    dies_ordre = list(range(5))
    dies_curt = dies_capcalera()

    # Usar ordre del XML si disponible, sinó ordenar cronològicament amb no-hora al final
    def _sort_key_hora(h):
        return (1, h) if not h[:2].replace(":", "").isdigit() else (0, h)

    if hores_xml:
        hores_ordre = [h for h in hores_xml if h in per_hora]
        # Hores a les dades però no al XML → afegir ordenades cronològicament
        hores_ordre += sorted([h for h in per_hora if h not in hores_ordre], key=_sort_key_hora)
    else:
        hores_ordre = sorted(per_hora.keys(), key=_sort_key_hora)

    # Màxim d'absències per normalitzar el heatmap
    max_abs = (
        max(
            (per_dia_hora.get((dia, hora), {}).get("absencies", 0) for dia in dies_ordre for hora in hores_ordre),
            default=1,
        )
        or 1
    )

    # Capçalera
    header_row = [
        Paragraph(
            _("Hora"),
            _estil(8, 10, color=C_WHITE, negreta=True),
        )
    ]
    for dc in dies_curt:
        header_row.append(Paragraph(dc, _estil(8, 10, color=C_WHITE, negreta=True)))

    rows = [header_row]

    for hora in hores_ordre:
        row = [
            Paragraph(
                _text(hora),
                _estil(8, 10, color=C_NAVY, negreta=True),
            )
        ]
        for dia in dies_ordre:
            d = per_dia_hora.get((dia, hora), {"absencies": 0, "substitucions": 0})
            abs_n = d["absencies"]
            sub_n = d["substitucions"]
            if abs_n == 0:
                cell_text = Paragraph(
                    "—",
                    _estil(8, 10, color=C_GREY_MID),
                )
            else:
                pct = round(sub_n / abs_n * 100) if abs_n > 0 else 0
                cell_text = Paragraph(
                    f'<font size="11" color="{C_NAVY.hexval()}"><b>{abs_n}</b></font>'
                    f'<br/><font size="7" color="#16a085">▶ {sub_n} ({pct}%)</font>',
                    _estil(8, 12),
                )
            row.append(cell_text)
        rows.append(row)

    # Fila de totals per dia
    total_row = [
        Paragraph(
            _("TOTAL"),
            _estil(7.5, 10, color=C_NAVY, negreta=True),
        )
    ]
    for dia in dies_ordre:
        tot_abs = sum(per_dia_hora.get((dia, h), {}).get("absencies", 0) for h in hores_ordre)
        tot_sub = sum(per_dia_hora.get((dia, h), {}).get("substitucions", 0) for h in hores_ordre)
        pct = round(tot_sub / tot_abs * 100) if tot_abs > 0 else 0
        total_row.append(
            Paragraph(
                f'<b>{tot_abs}</b><br/><font size="7" color="#16a085">{tot_sub} ({pct}%)</font>',
                _estil(8, 12, negreta=True),
            )
        )
    rows.append(total_row)

    # Amplades: hora + 5 dies
    hora_w = 1.8 * cm
    dia_w = (CONTENT_W - hora_w) / 5
    col_w = [hora_w] + [dia_w] * 5

    t = Table(rows, colWidths=col_w, hAlign="LEFT")

    st = TableStyle(
        [
            # Capçalera
            ("BACKGROUND", (0, 0), (-1, 0), C_NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), C_WHITE),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("ALIGN", (0, 0), (-1, 0), "CENTER"),
            ("TOPPADDING", (0, 0), (-1, 0), 6),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            # Columna hora
            ("BACKGROUND", (0, 1), (0, -2), colors.HexColor("#eaf0f8")),
            ("FONTNAME", (0, 1), (0, -2), "Helvetica-Bold"),
            # Fila total
            ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#d5e8f5")),
            ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
            ("LINEABOVE", (0, -1), (-1, -1), 1, C_NAVY),
            # General
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.3, C_GREY_MID),
            ("TOPPADDING", (0, 1), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 4),
        ]
    )

    # Heatmap: color de fons per cada cel·la de dades
    for r_idx, hora in enumerate(hores_ordre, start=1):
        for c_idx, dia in enumerate(dies_ordre, start=1):
            abs_n = per_dia_hora.get((dia, hora), {}).get("absencies", 0)
            bg = _degradat(abs_n, max_abs, TARONJA)
            st.add("BACKGROUND", (c_idx, r_idx), (c_idx, r_idx), bg)

    t.setStyle(st)
    elems.append(t)

    # Llegenda
    elems.append(Spacer(1, 0.2 * cm))
    elems.append(
        Paragraph(
            _(
                "Cada cel·la mostra: <b>absències totals</b> (fons: intensitat = més absències) "
                "i <font color='#16a085'>▶ amb substitut (%)</font>"
            ),
            STYLES["note"],
        )
    )
    elems.append(Spacer(1, 0.4 * cm))
    return elems


def generar_informe_pdf(
    dades: dict,
    nom_centre: str,
    data_inici: date,
    data_final: date,
    export_dir: str = "exports",
    logo_path: str | None = None,
    lang: str = "ca",
    hores_triades: list[str] | None = None,
) -> str:
    """
    Genera l'informe de direcció en PDF. Amb `hores_triades` (el filtre per
    hores), la capçalera diu quines són.
    `dades` és el que retorna pdf/services.py:dades_direccio. Se'n fan servir:
    stats, per_mes, professors_absencies, professors_substitucions, per_hora,
    per_dia_hora, per_professor_mes_abs, per_professor_mes_serv,
    per_substitut_mes, mesos_ordenats, hores_ordre i grups_data.
    """
    setup_translation(lang)
    export_path = Path(export_dir)
    export_path.mkdir(parents=True, exist_ok=True)

    ts = rellotge.ara().strftime("%y%m%d_%H%M%S")
    filename = export_path / f"informe_direccio_{ts}.pdf"

    timestamp = rellotge.ara().strftime("%d/%m/%Y %H:%M")

    doc = SimpleDocTemplate(
        str(filename),
        pagesize=A4,
        topMargin=MARGIN,
        bottomMargin=MARGIN,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        title=_("Informe de Substitucions"),
        author=nom_centre,
    )

    story = []

    # Capçalera
    story += _header_block(
        nom_centre, data_inici, data_final, timestamp, logo_path=logo_path, hores_triades=hores_triades
    )

    # KPIs
    story += _kpi_cards(dades["stats"])

    # Evolució mensual
    if dades.get("per_mes"):
        story += _taula_evolucio_mensual(dades["per_mes"])

    # Matriu professors × mesos (absències + serveis)
    if dades.get("per_professor_mes_abs") and dades.get("mesos_ordenats"):
        story.append(PageBreak())
        story += _taula_matriu_professors_mesos(
            dades["per_professor_mes_abs"],
            dades["per_professor_mes_serv"],
            dades["mesos_ordenats"],
            dades["professors_absencies"],
        )

    # Matriu substitucions × mesos
    if dades.get("per_substitut_mes") and dades.get("mesos_ordenats"):
        story.append(PageBreak())
        story += _taula_matriu_substitucions_mesos(
            dades["per_substitut_mes"],
            dades["mesos_ordenats"],
            dades["professors_substitucions"],
        )

    # Matriu dia × hora
    if dades.get("per_dia_hora"):
        story.append(PageBreak())
        story += _taula_matriu_dia_hora(
            dades["per_dia_hora"],
            dades.get("per_hora", {}),
            hores_xml=dades.get("hores_ordre"),
        )

    # Impacte per grup + matriu grups × mesos
    if dades.get("grups_data"):
        story.append(PageBreak())
        story += _taula_impacte_per_grup(dades["grups_data"])
        story.append(PageBreak())
        story += _taula_matriu_grups_mesos(dades["grups_data"])

    # Peu de pàgina
    story.append(Spacer(1, 0.5 * cm))
    story.append(HRFlowable(width=CONTENT_W, thickness=0.3, color=C_GREY_MID))
    story.append(Spacer(1, 0.2 * cm))
    story.append(
        Paragraph(
            _("Informe generat el {timestamp} · {nom_centre}").format(
                timestamp=timestamp, nom_centre=_text(nom_centre)
            ),
            STYLES["footer"],
        )
    )

    doc.build(story)
    return str(filename)
