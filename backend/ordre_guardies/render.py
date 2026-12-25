"""L'«Ordre de guàrdies» en HTML, ODT i DOCX (A4 horitzontal o vertical), a
partir de la Taula. Els textos ja arriben traduïts. Perquè es llegeixi bé
(direcció, 21/12): Verdana, tot a 9 pt com a mínim i en negre (fora de la
capçalera, blanca sobre fosc)."""

import html
import io
from dataclasses import dataclass
from fractions import Fraction

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from odfdo import Cell, Column, Element, Paragraph, Span, Table, XmlPart
from odfdo import Document as DocumentOdt

from ordre_guardies.domain import Taula


@dataclass(frozen=True)
class Textos:
    idioma: str
    titol: str
    subtitol: str
    nota: str
    fetes: str = ""  # la llegenda del «(n/total)», si la taula el porta
    tocava: str = ""  # la llegenda del «f / p (dif.)», si la taula el porta
    anteriors: str = ""  # la llegenda dels que ja no hi són, si la taula els porta
    ja_no: str = ""  # l'etiqueta del davant dels que ja no hi són, a cada franja


def _xifra(valor: Fraction, idioma: str, signe: bool = False) -> str:
    """Amb un decimal i la coma (el punt, en anglès); `signe`: + o − davant (0, sense)."""
    arrodonit = round(float(valor), 1) or 0.0  # sense «-0.0»
    text = f"{arrodonit:+.1f}" if signe and arrodonit else f"{arrodonit:.1f}"
    return text if idioma == "en" else text.replace(".", ",")


def _fetes(cella, idioma: str) -> str:
    """« (n/total)»: les substitucions fetes aquest curs a la franja i en total; i
    « f / p (dif.)»: les fetes i la part de la quota a la franja."""
    text = f" ({cella.fetes[0]}/{cella.fetes[1]})" if cella.fetes else ""
    if cella.tocava:
        fetes, part = cella.tocava
        text += f" {fetes} / {_xifra(part, idioma)} ({_xifra(fetes - part, idioma, signe=True)})"
    return text


def a_html(taula: Taula, textos: Textos) -> str:
    e = html.escape
    files_html = []
    for hora, files in taula.blocs:
        for i, fila in enumerate(files):
            tds = [f"<th rowspan='{len(files)}'>{e(hora)}</th>"] if i == 0 else []
            bloc = " bloc" if i == 0 else ""
            for cella in fila:
                if cella is None:
                    tds.append(f"<td class='nom{bloc}'></td><td class='abr{bloc}'></td>")
                    continue
                sep = " sep" if cella.separa and i else ""
                estil = "manual" if cella.manual else f"p{cella.nivell}"
                anotacio = _fetes(cella, textos.idioma)
                etiqueta = f"<span class='ja-no'>{e(textos.ja_no)}</span><br>" if cella.primer_ja_no else ""
                tds.append(
                    f"<td class='nom {estil}{bloc}{sep}'>{etiqueta}{e(cella.professor)}"
                    + (f"<span class='fetes'>{e(anotacio)}</span>" if anotacio else "")
                    + "</td>"
                    f"<td class='abr {estil}{bloc}{sep}'>{e(cella.abreviatura)}</td>"
                )
            files_html.append(f"<tr>{''.join(tds)}</tr>")
        files_html.append("</tbody><tbody>")
    llegenda = "<br>".join(
        " · ".join(
            (f"<i class='manual'><b>{e(a)}</b> {e(n)}</i>" if m else f"<b>{e(a)}</b> {e(n)}") for a, n, m in grup
        )
        for grup in taula.llegenda
    )
    capcalera = "".join(f"<th colspan='2'>{e(d)}</th>" for d in taula.dies)
    cos = "\n".join(files_html[:-1])
    return f"""<!doctype html>
<html lang="{e(textos.idioma)}"><head><meta charset="utf-8"><title>{e(textos.titol)}</title>
<style>
  body {{ font-family: Verdana, "DejaVu Sans", sans-serif; margin: 1.5rem; color: #000; }}
  h1 {{ font-size: 14pt; margin: 0 0 .25rem; }}
  p {{ margin: .25rem 0 1rem; font-size: 9pt; }}
  table {{ border-collapse: collapse; width: 100%; }}
  th, td {{ padding: .15rem .4rem; vertical-align: middle; font-size: 9pt; }}
  thead th {{ background: #2c3e50; color: #fff; border: 1px solid #808080; }}
  tbody th {{ background: #e9ecef; white-space: nowrap; vertical-align: top; border: 1px solid #808080; border-top: 2px solid #000; }}
  td.nom {{ border-left: 1px solid #808080; }}
  td.abr {{ border-right: 1px solid #808080; font-weight: 700; white-space: nowrap; }}
  td.bloc {{ border-top: 2px solid #000; }}
  td.sep {{ border-top: 1px solid #808080; }}
  tbody tr:last-child td {{ border-bottom: 2px solid #000; }}
  .p0 {{ font-weight: 600; }}
  .manual {{ font-style: italic; }}
  .fetes, .ja-no {{ font-weight: normal; font-style: normal; }}
  .llegenda {{ margin-top: 1rem; line-height: 1.6; }}
  tbody {{ break-inside: avoid; }}
  @media print {{ body {{ margin: 0; }} }}
</style></head><body>
<h1>{e(textos.titol)}</h1>
<p>{e(textos.subtitol)}</p>
<table>
<thead><tr><th></th>{capcalera}</tr></thead>
<tbody>
{cos}
</tbody></table>
<p class="llegenda">{llegenda}</p>
{"".join(f"<p>{e(text)}</p>" for text in (textos.fetes, textos.tocava, textos.anteriors) if text)}
<p><i class="manual">{e(textos.nota)}</i></p>
</body></html>
"""


VORA, GRUIXUDA, SEPARA = "0.5pt solid #808080", "1.5pt solid #000000", "0.75pt solid #808080"


def _amplades(taula: Taula) -> list[float]:
    """Les amplades relatives de les columnes: l'hora i, per a cada dia, el nom i l'abreviatura."""
    dia = 26.0 / max(len(taula.dies), 1)
    return [1.7] + [w for _ in taula.dies for w in (dia * 0.72, dia * 0.28)]


def a_odt(taula: Taula, textos: Textos, vertical: bool = False) -> bytes:
    """La mateixa taula en ODT, A4 horitzontal o vertical: la fila dels dies es
    repeteix a cada pàgina i cada hora no es parteix (els paràgrafs de les seves
    files, amb «mantén amb el següent»). Una sola taula, amb una fila per posició,
    perquè es pugui seleccionar i canviar-ne la lletra de cop. Ocupa l'amplada entre
    marges, i s'hi ajusta si es canvia l'orientació o el paper. Els estils, en XML de l'ODF."""
    doc = DocumentOdt("text")
    for de_la_plantilla in doc.get_styles():  # sense els de la plantilla: només els d'aquí
        de_la_plantilla.delete()
    doc.body.clear()
    doc.del_part("Thumbnails/thumbnail.png")  # la miniatura de la plantilla, en blanc
    doc.manifest.del_full_path("Thumbnails/thumbnail.png")

    estil = doc.insert_style  # accepta l'XML com a text
    for a_styles_xml in (False, True):  # la lletra, declarada a content.xml i a styles.xml
        estil(
            '<style:font-face style:name="Verdana" svg:font-family="Verdana" style:font-family-generic="swiss"/>',
            default=a_styles_xml,
        )
    ample, alt = ("21cm", "29.7cm") if vertical else ("29.7cm", "21cm")
    estil(
        f'<style:page-layout style:name="A4"><style:page-layout-properties fo:page-width="{ample}" '
        f'fo:page-height="{alt}" style:print-orientation="{"portrait" if vertical else "landscape"}" '
        'fo:margin-top="1cm" fo:margin-bottom="1cm" fo:margin-left="1cm" fo:margin-right="1cm"/></style:page-layout>',
        automatic=True,
    )
    estil('<style:master-page style:name="Standard" style:page-layout-name="A4"/>')

    def par(nom, mida="9pt", negreta=False, cursiva=False, color="#000000", alinea="left", extra=""):
        estil(
            f'<style:style style:name="{nom}" style:family="paragraph"><style:text-properties fo:font-size="{mida}" '
            f'style:font-name="Verdana" fo:color="{color}" fo:font-weight="{"bold" if negreta else "normal"}" '
            f'fo:font-style="{"italic" if cursiva else "normal"}"/><style:paragraph-properties fo:text-align="{alinea}"'
            f"{extra}/></style:style>"
        )
        # El mateix, per a les files d'una hora menys l'última: canviar l'estil els canvia tots dos
        estil(
            f'<style:style style:name="{nom}K" style:family="paragraph" style:parent-style-name="{nom}">'
            '<style:paragraph-properties fo:keep-with-next="always"/></style:style>',
            automatic=True,
        )
        return nom

    estils_cella: dict = {}

    def cel_st(fons=None, top=None, left=VORA, right=VORA, bottom="none"):
        clau = (fons, top, left, right, bottom)
        if clau not in estils_cella:
            estils_cella[clau] = f"C{len(estils_cella)}"
            estil(
                f'<style:style style:name="{estils_cella[clau]}" style:family="table-cell"><style:table-cell-properties '
                f'fo:border-top="{top or "none"}" fo:border-bottom="{bottom}" fo:border-left="{left}" '
                f'fo:border-right="{right}" fo:padding="0.05cm" style:vertical-align="middle"'
                + (f' fo:background-color="{fons}"' if fons else "")
                + "/></style:style>",
                automatic=True,
            )
        return estils_cella[clau]

    p_titol = par("Titol", "14pt", True)
    p_sub = par("Subtitol", "9pt", extra=' fo:margin-bottom="0.2cm"')
    p_cap = par("Capcalera", "9pt", True, color="#ffffff", alinea="center")
    p_hora = par("Hora", "9pt", True)
    p_prof = par("Prof")
    p_prof0 = par("Prof0", negreta=True)
    p_profm = par("ProfM", cursiva=True)
    p_abr = par("Abr", negreta=True)
    p_abrm = par("AbrM", negreta=True, cursiva=True)
    p_lleg = par("Llegenda", extra=' fo:margin-top="0.1cm"')
    estil(
        '<style:style style:name="Fetes" style:family="text"><style:text-properties '
        'fo:font-weight="normal" fo:font-style="normal"/></style:style>'
    )
    estil(
        '<style:style style:name="Negreta" style:family="text"><style:text-properties fo:font-weight="bold"/></style:style>'
    )
    for xml in (
        '<style:style style:name="Taula" style:family="table"><style:table-properties style:rel-width="100%" '
        'table:align="margins"/></style:style>',
        '<style:style style:name="Fila" style:family="table-row"><style:table-row-properties '
        'fo:keep-together="always"/></style:style>',
    ):
        estil(xml, automatic=True)
    amplades = _amplades(taula)
    for n, amplada in enumerate(amplades):
        estil(
            f'<style:style style:name="Col{n}" style:family="table-column"><style:table-column-properties '
            f'style:rel-column-width="{round(amplada * 100)}*"/></style:style>',
            automatic=True,
        )

    doc.body.append(Paragraph(textos.titol, style=p_titol))
    doc.body.append(Paragraph(textos.subtitol, style=p_sub))

    def cel(text, estil_cella, p_estil, span=None):
        c = Cell(style=estil_cella)
        if span:
            c.set_attribute("table:number-columns-spanned", str(span))
        c.append(Paragraph(text, style=p_estil))
        return c

    def coberta():
        return Element.from_tag("table:covered-table-cell")

    # Perquè LibreOffice faci cas del «mantén amb el següent» a les files d'una taula
    ajustos = doc.get_part("settings.xml")
    if isinstance(ajustos, XmlPart):
        for ajust in ajustos.get_elements("//config:config-item[@config:name='TableRowKeep']"):
            ajust.text = "true"
    t = Table("Guardies", style="Taula")
    for n in range(len(amplades)):
        t.append(Column(style=f"Col{n}"))
    capcalera, fila = Element.from_tag("table:table-header-rows"), Element.from_tag("table:table-row")
    fila.append(cel("", cel_st("#2c3e50", VORA), p_cap))
    for dia in taula.dies:
        fila.append(cel(dia, cel_st("#2c3e50", VORA), p_cap, span=2))
        fila.append(coberta())
    capcalera.append(fila)
    t.append(capcalera)

    for hora, files in taula.blocs:
        for i, cel_les in enumerate(files):
            ultima = i == len(files) - 1
            segueix, baix = ("", GRUIXUDA) if ultima else ("K", "none")
            fila = Element.from_tag('<table:table-row table:style-name="Fila"/>')
            fila.append(cel("" if i else hora, cel_st("#e9ecef", bottom=baix), p_hora + segueix))
            for cella in cel_les:
                if cella is None:
                    fila.append(cel("", cel_st(None, right="none", bottom=baix), p_prof + segueix))
                    fila.append(cel("", cel_st(None, left="none", bottom=baix), p_prof + segueix))
                    continue
                top = SEPARA if cella.separa and i else None
                p_nom = p_profm if cella.manual else (p_prof0 if cella.nivell == 0 else p_prof)
                nom = cel(cella.professor, cel_st(None, top, right="none", bottom=baix), p_nom + segueix)
                if anotacio := _fetes(cella, textos.idioma):
                    nom.get_paragraph().append(Span(anotacio, style="Fetes"))
                if cella.primer_ja_no:
                    nom.insert(Paragraph(textos.ja_no, style=p_prof + segueix), position=0)
                fila.append(nom)
                p_abreviatura = p_abrm if cella.manual else p_abr
                fila.append(
                    cel(cella.abreviatura, cel_st(None, top, left="none", bottom=baix), p_abreviatura + segueix)
                )
            t.append(fila)
    doc.body.append(t)

    for grup in taula.llegenda:
        p = Paragraph(style=p_lleg)
        for k, (abreviatura, nom, manual) in enumerate(grup):
            if k:
                p.append(" · ")
            p.append(Span(abreviatura, style="Negreta"))
            p.append(f" {nom}" + (" (*)" if manual else ""))
        doc.body.append(p)
    for text in (textos.fetes, textos.tocava, textos.anteriors):
        if text:
            doc.body.append(Paragraph(text, style=p_lleg))
    doc.body.append(Paragraph("(*) " + textos.nota, style=p_lleg))
    sortida = io.BytesIO()
    doc.save(sortida)
    return sortida.getvalue()


# Les mateixes vores que l'ODT, en vuitens de punt
VORA_DOCX, GRUIXUDA_DOCX, SEPARA_DOCX = (4, "808080"), (12, "000000"), (6, "808080")


def _xml(pare, etiqueta, **atributs):
    element = OxmlElement(f"w:{etiqueta}")
    for nom, valor in atributs.items():
        element.set(qn(f"w:{nom}"), str(valor))
    pare.append(element)
    return element


def _run_docx(paragraf, text, mida=9, negreta=False, cursiva=False, color="000000"):
    run = paragraf.add_run(text)
    run.font.size, run.bold, run.italic = Pt(mida), negreta, cursiva
    run.font.color.rgb = RGBColor.from_string(color)


def _cella_docx(
    cella,
    text,
    mida=9,
    negreta=False,
    cursiva=False,
    color="000000",
    fons=None,
    centre=False,
    fetes="",
    etiqueta="",
    segueix=False,
    **vores,
):
    """El text i l'aspecte d'una cel·la; `fetes`, sense negreta ni cursiva al darrere;
    `etiqueta`, en una línia al davant; `segueix`, a la mateixa pàgina que la fila
    següent; `vores`: top, left, bottom, right (sense, cap)."""
    if etiqueta:
        _run_docx(cella.paragraphs[0], etiqueta, mida)
        cella.paragraphs[0].runs[-1].add_break()
    _run_docx(cella.paragraphs[0], text, mida, negreta, cursiva, color)
    if fetes:
        _run_docx(cella.paragraphs[0], fetes, mida)
    if segueix:
        cella.paragraphs[0].paragraph_format.keep_with_next = True
    if centre:
        cella.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    propietats = cella._tc.get_or_add_tcPr()
    contorn = _xml(propietats, "tcBorders")
    for costat in ("top", "left", "bottom", "right"):
        if vora := vores.get(costat):
            _xml(contorn, costat, val="single", sz=vora[0], color=vora[1])
        else:
            _xml(contorn, costat, val="nil")
    if fons:
        _xml(propietats, "shd", val="clear", fill=fons)
    cella.vertical_alignment = WD_ALIGN_VERTICAL.CENTER  # com l'ODT; l'últim, per l'ordre de l'esquema


def a_docx(taula: Taula, textos: Textos, vertical: bool = False) -> bytes:
    """La mateixa taula que l'ODT en DOCX (Word, Pages): la fila dels dies es
    repeteix a cada pàgina, cada hora no es parteix i tot és una sola taula, a
    l'amplada entre marges (100 %)."""
    doc = Document()
    seccio = doc.sections[0]
    seccio.orientation = WD_ORIENT.PORTRAIT if vertical else WD_ORIENT.LANDSCAPE
    seccio.page_width, seccio.page_height = (Cm(21), Cm(29.7)) if vertical else (Cm(29.7), Cm(21))
    seccio.top_margin = seccio.bottom_margin = seccio.left_margin = seccio.right_margin = Cm(1)
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = "Verdana", Pt(9)
    normal.paragraph_format.space_after = Pt(0)
    amplades = _amplades(taula)
    disponible = (21 if vertical else 29.7) - 2

    for text, mida, negreta in ((textos.titol, 14, True), (textos.subtitol, 9, False)):
        _run_docx(doc.add_paragraph(), text, mida, negreta)
    doc.paragraphs[-1].paragraph_format.space_after = Pt(6)

    t = doc.add_table(rows=1 + sum(len(files) for _, files in taula.blocs), cols=len(amplades))
    propietats = t._tbl.tblPr
    propietats.find(qn("w:tblW")).attrib.update({qn("w:type"): "pct", qn("w:w"): "5000"})
    # Word exigeix l'ordre de l'esquema: els marges, abans de tblLook
    marges = OxmlElement("w:tblCellMar")
    propietats.find(qn("w:tblLook")).addprevious(marges)
    for costat in ("left", "right"):
        _xml(marges, costat, w=28, type="dxa")  # 0,05 cm
    # La de la columna i la de cada cel·la: Word fa servir la de les cel·les
    for columna, amplada in zip(t.columns, amplades, strict=True):
        columna.width = Cm(disponible * amplada / sum(amplades))
        for cella in columna.cells:
            cella.width = columna.width

    capcalera, *files_taula = t.rows
    _xml(capcalera._tr.get_or_add_trPr(), "tblHeader")
    fosc = {"fons": "2c3e50", "top": VORA_DOCX, "left": VORA_DOCX, "right": VORA_DOCX}
    _cella_docx(capcalera.cells[0], "", **fosc)
    for d, dia in enumerate(taula.dies):
        cella = capcalera.cells[1 + 2 * d].merge(capcalera.cells[2 + 2 * d])
        _cella_docx(cella, dia, 9, True, color="ffffff", centre=True, **fosc)

    posicions = [(hora, files, i) for hora, files in taula.blocs for i in range(len(files))]
    for fila, (hora, files, i) in zip(files_taula, posicions, strict=True):
        _xml(fila._tr.get_or_add_trPr(), "cantSplit")
        cel_les_fila = fila.cells
        ultima = i == len(files) - 1
        comu = {"segueix": not ultima, "bottom": GRUIXUDA_DOCX if ultima else None}
        _cella_docx(cel_les_fila[0], "" if i else hora, 9, True, fons="e9ecef", left=VORA_DOCX, right=VORA_DOCX, **comu)
        for d, cella in enumerate(files[i]):
            nom, abr = cel_les_fila[1 + 2 * d], cel_les_fila[2 + 2 * d]
            if cella is None:
                _cella_docx(nom, "", left=VORA_DOCX, **comu)
                _cella_docx(abr, "", right=VORA_DOCX, **comu)
                continue
            estil = {"cursiva": cella.manual, "top": SEPARA_DOCX if cella.separa and i else None, **comu}
            _cella_docx(
                nom,
                cella.professor,
                negreta=cella.nivell == 0 and not cella.manual,
                fetes=_fetes(cella, textos.idioma),
                etiqueta=textos.ja_no if cella.primer_ja_no else "",
                left=VORA_DOCX,
                **estil,
            )
            _cella_docx(abr, cella.abreviatura, negreta=True, right=VORA_DOCX, **estil)

    for grup in taula.llegenda:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(3)
        for k, (abreviatura, nom, manual) in enumerate(grup):
            p.add_run(" · " if k else "")
            p.add_run(abreviatura).bold = True
            p.add_run(f" {nom}" + (" (*)" if manual else ""))
    for text in [t for t in (textos.fetes, textos.tocava, textos.anteriors) if t] + ["(*) " + textos.nota]:
        doc.add_paragraph(text).paragraph_format.space_before = Pt(3)
    sortida = io.BytesIO()
    doc.save(sortida)
    return sortida.getvalue()
