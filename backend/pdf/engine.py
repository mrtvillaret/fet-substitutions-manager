"""
Exportador de PDF combinat: Substitucions + Vigilàncies organitzat per hores
VERSIÓ OPTIMITZADA I AMB FORMAT DE CONFLICTES MILLORAT
"""

import logging
import re
from collections import defaultdict
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import cast

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.platypus.doctemplate import LayoutError

import rellotge
from configuracio.services import cami_logo
from dates import data_compacta
from i18n_setup import translate as _
from pdf.estils import PDFStyleFactory
from pdf.files import SubstitucioPdf, VigilanciaPdf
from pdf.icones import amb_icones
from pdf.text import _text
from pdf.validacions import hora_de_l_avis, ordre_de_l_horari
from substitucions.files import FilaSubstitucio
from vigilancies.files import FilaVigilancia

from .taula import PER_DEFECTE, SUBSTITUCIONS, VIGILANCIES, contingut_del_dia


# PDF Constants
class PDFConstants:
    """Constants for PDF generation"""

    # Sizes
    TABLE_WIDTH = 16 * cm
    SPACER_NORMAL = 0.5 * cm
    SPACER_COMPACT = 0.2 * cm
    # Margins
    MARGIN_NORMAL = 1 * cm
    # La caixa del logo a la capçalera (els logos més petits, a la seva mida)
    LOGO_MAX_W = 6.5 * cm
    LOGO_MAX_H = 1.8 * cm
    MARGIN_COMPACT = 0.7 * cm
    MARGIN_COMPACT_SIDE = 0.8 * cm


log = logging.getLogger(__name__)


class PDFCompletExporter:
    """Exportador de PDF combinat optimitzat"""

    def __init__(self, hores: list[str] | None = None, export_dir: str = "exports", *, institucio: str):
        if not institucio:
            raise ValueError("Cal indicar el centre per generar el PDF")
        self.institucio = institucio
        self.hores = hores if hores is not None else []
        self.hores_per_data: dict[date, list[str]] = {}
        self._data_interval_per_titol: dict[str, date] = {}
        self.export_dir = Path(export_dir)
        self.export_dir.mkdir(parents=True, exist_ok=True)
        self.styles = getSampleStyleSheet()
        self.custom_styles = PDFStyleFactory.get_standard_styles()

        # Els colors del perfil es llegeixen a cada PDF (_get_profile_colors)
        self.pdf_config = PDFStyleFactory._load_pdf_config()

        # Columnes opcionals i compressió: les tria qui crida (generacio._exportador)
        self.show_comments_column = False
        self.show_hours_column = False
        self._auto_compression_active = False
        self._pdf_type = ""

        # Espai per escriure a mà substitucions d'última hora: totes les hores
        # surten, amb files en blanc a la taula de substitucions.
        self.espai_a_ma = False
        # Hores on hi pot haver alguna substitució (les calcula qui crida, a
        # partir de l'horari): són les que surten amb files en blanc. None = totes.
        self.hores_amb_classe: set[str] | None = None
        # Format «taula del dia»: una sola taula, l'hora a la primera columna i
        # les vigilàncies dins de cada hora (en comptes d'una secció per hora)
        self.format_dia = False
        # Taula del dia: cada bloc d'hora, sencer a la mateixa pàgina (NOSPLIT); si un no hi cap, es torna
        # a generar amb els blocs partibles (exportar)
        self.blocs_partibles = False
        # Mida de la lletra de les taules (factor sobre la normal: 1, 1.2, 1.35)
        self.mida_lletra = 1.0
        # Interval: cada dia en una pàgina nova
        self.dia_per_pagina = False

    @staticmethod
    def _combinada(tipus_pdf: str, substitucions: Sequence[FilaSubstitucio]) -> bool:
        """Substitucions i vigilàncies a la mateixa taula: el PDF complet, i el
        de vigilàncies quan porta les substitucions de vigilància."""
        if tipus_pdf == "complet":
            return True
        return tipus_pdf in ("vigilancies", "vigilancies_interval") and bool(substitucions)

    @staticmethod
    def _tipus_sol(tipus_pdf: str):
        return SUBSTITUCIONS if tipus_pdf == "substitucions" else VIGILANCIES

    def _get_profile_colors(self):
        """Obté colors del perfil actual - sempre actualitzat"""
        return PDFStyleFactory.get_current_profile_colors()

    def _setup_document_config(self, tipus_pdf: str):
        """Setup document configuration"""
        self._pdf_type = tipus_pdf
        self.pdf_config = PDFStyleFactory._load_pdf_config()

    def _generate_filename(
        self, data: date | None, subs_reals: Sequence[FilaSubstitucio], vigilancies_reals: Sequence[FilaVigilancia]
    ) -> str:
        """Generate PDF filename"""
        timestamp = rellotge.ara().strftime("%y%m%d_%H%M%S")
        data_curta = data_compacta(data) if data is not None else rellotge.ara().strftime("%y%m%d")
        if subs_reals and vigilancies_reals:
            return f"{data_curta}_substitucions_vigilancies_{timestamp}.pdf"
        if subs_reals:
            return f"{data_curta}_substitucions_{timestamp}.pdf"
        if vigilancies_reals:
            return f"{data_curta}_vigilancies_{timestamp}.pdf"
        return f"{data_curta}_document_buit_{timestamp}.pdf"

    def _create_document(self, filename: str, compact_mode: bool):
        """Create and configure PDF document"""

        output_path = self.export_dir / filename
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Marges adaptats segons mode compacte
        if compact_mode:
            top_margin = bottom_margin = PDFConstants.MARGIN_COMPACT
            left_margin = right_margin = PDFConstants.MARGIN_COMPACT_SIDE
        else:
            top_margin = bottom_margin = PDFConstants.MARGIN_NORMAL
            left_margin = right_margin = PDFConstants.MARGIN_NORMAL

        return SimpleDocTemplate(
            str(output_path),
            pagesize=A4,
            topMargin=top_margin,
            bottomMargin=bottom_margin,
            leftMargin=left_margin,
            rightMargin=right_margin,
        ), output_path

    def _generate_titles(self, tipus_pdf: str, data_text: str):
        """Generate PDF titles"""

        # Títol principal
        if tipus_pdf == "substitucions":
            titol_principal = _("SUBSTITUCIONS")
        elif tipus_pdf == "complet":
            titol_principal = _("SUBSTITUCIONS I VIGILÀNCIES")
        else:  # vigilancies i vigilancies_interval
            titol_principal = _("VIGILÀNCIES")

        # Estil per al títol principal (12pt) - RESTAURAT ORIGINAL
        title_main_style = ParagraphStyle(
            "TitleMain",
            parent=self.custom_styles["title"],
            fontSize=12,
            alignment=1,  # Centrat
            spaceAfter=-25,  # Espai negatiu ajustat
        )

        # Estil per a la data (manté la mida original) - RESTAURAT ORIGINAL
        title_date_style = ParagraphStyle(
            "TitleDate",
            parent=self.custom_styles["title"],
            alignment=1,  # Centrat
            spaceBefore=-10,  # Espai negatiu ajustat abans
            spaceAfter=max(6, int(self.custom_styles["title"].spaceAfter * 0.6))
            if self._auto_compression_active
            else self.custom_styles["title"].spaceAfter,
        )

        # El títol de l'interval porta els nivells triats
        return [Paragraph(titol_principal, title_main_style), Paragraph(_text(data_text), title_date_style)]

    def exportar(
        self,
        substitucions: Sequence[FilaSubstitucio],
        vigilancies: Sequence[FilaVigilancia],
        data_text: str,
        *,
        tipus_pdf: str,
        conflictes: list[str] | None = None,
        data: date | None = None,
    ) -> str:
        """Genera PDF combinat organitzat per hores"""
        try:
            # Setup configuration
            compact_mode = self.pdf_config.get("single_page_mode", False)
            conflictes = conflictes or []

            self._setup_document_config(tipus_pdf)

            subs_reals = list(substitucions)
            vigilancies_reals = vigilancies

            # Create document
            filename = self._generate_filename(data, subs_reals, vigilancies_reals)
            doc, output_path = self._create_document(filename, compact_mode)

            # Generate content
            story = []
            titles = self._generate_titles(tipus_pdf, data_text)
            story.extend(titles)

            # Les dades ja s'han filtrat abans

            # Format especial per interval de vigilàncies
            if tipus_pdf == "vigilancies_interval":
                story.extend(
                    self._generar_contingut_interval_vigilancies(
                        cast(Sequence[VigilanciaPdf], vigilancies_reals), cast(Sequence[SubstitucioPdf], subs_reals)
                    )
                )
            else:
                # El format triat (taula del dia o una secció per hora), amb els
                # mateixos estils (pdf/taula.py)
                dades_per_hora = self._organitzar_dades_per_hora(subs_reals, vigilancies_reals)
                espai_a_ma = self.espai_a_ma and tipus_pdf != "vigilancies"
                story.extend(
                    contingut_del_dia(
                        self,
                        dades_per_hora,
                        espai_a_ma,
                        self._combinada(tipus_pdf, subs_reals),
                        self._tipus_sol(tipus_pdf),
                    )
                )

            # Resum simple amb compressió
            if self._auto_compression_active:
                story.append(Spacer(1, PDFConstants.SPACER_COMPACT))  # Espai reduït
            else:
                story.append(Spacer(1, PDFConstants.SPACER_NORMAL))
            # Resum coherent amb el tipus de PDF (no mostrar per intervals)
            if tipus_pdf != "vigilancies_interval":  # No mostrar resum per intervals
                if tipus_pdf == "substitucions":
                    resum = _("RESUM: {num} substitucions").format(num=len(subs_reals))
                elif tipus_pdf == "vigilancies":
                    resum = _("RESUM: {num} vigilàncies").format(num=len(vigilancies_reals))
                else:  # complet
                    resum = _("RESUM: {subs} substitucions, {vig} vigilàncies").format(
                        subs=len(subs_reals), vig=len(vigilancies_reals)
                    )
                story.append(Paragraph(resum, self.styles["Normal"]))

            # Secció de conflictes - SEMPRE en salt de pàgina (no compten per al càlcul de compressió)
            if conflictes:
                story.append(PageBreak())  # Salt de pàgina sempre per conflictes

                story.append(Paragraph(_("<b>CONFLICTES DETECTATS:</b>"), self.styles["Heading2"]))
                story.append(Spacer(1, 0.3 * cm))  # Espai normal (nova pàgina)
                story.append(self._crear_taula_conflictes(conflictes))

            # Peu de pàgina amb compressió
            if self._auto_compression_active:
                story.append(Spacer(1, PDFConstants.SPACER_COMPACT))  # Espai reduït abans del peu
            else:
                story.append(Spacer(1, PDFConstants.SPACER_NORMAL))
            footer = Paragraph(
                _("Generat el {data} a les {hora}").format(
                    data=rellotge.ara().strftime("%d/%m/%Y"), hora=rellotge.ara().strftime("%H:%M")
                ),
                self.styles["Normal"],
            )
            story.append(footer)

            # Genera PDF amb logo només a la primera pàgina
            doc.build(story, onFirstPage=self._add_logo_to_page)
            return filename

        except LayoutError:
            # Un bloc d'hora més alt que una pàgina (p. ex. 28 files amb lletra 1,35) no es pot posar enlloc
            if self.format_dia and not self.blocs_partibles:
                self.blocs_partibles = True
                return self.exportar(
                    substitucions, vigilancies, data_text, tipus_pdf=tipus_pdf, conflictes=conflictes, data=data
                )
            log.warning(_("❌ Error en generar PDF: {error}").format(error="LayoutError"), exc_info=True)
            return ""
        except Exception as e:
            log.warning(_("❌ Error en generar PDF: {error}").format(error=e), exc_info=True)
            return ""

    def _add_logo_to_page(self, canvas, doc):  # noqa: ARG002 (ReportLab crida onPage amb el document)
        """Afegeix logo al marge superior esquerre de cada pàgina si existeix"""
        try:
            from PIL import Image  # noqa: PLC0415 — El try del logo conserva la resta del PDF si falla la importació.

            # El generador indica explícitament de quin centre és el PDF.
            logo_path = cami_logo(self.institucio)
            if logo_path:
                # Carrega la imatge per obtenir les dimensions reals
                img = Image.open(logo_path)
                img_width_px, img_height_px = img.size

                # Converteix píxels a punts (72 DPI estàndard PDF)
                logo_width = img_width_px * 72 / img.info.get("dpi", (72, 72))[0]
                logo_height = img_height_px * 72 / img.info.get("dpi", (72, 72))[1]
                # Dins de la caixa de la capçalera, amb la mateixa proporció: un
                # logo de 1000 px sense DPI feia 1000 punts (l'A4 en fa 595)
                escala = min(1, PDFConstants.LOGO_MAX_W / logo_width, PDFConstants.LOGO_MAX_H / logo_height)
                logo_width, logo_height = logo_width * escala, logo_height * escala

                # Posició: 0.5cm del marge superior i esquerre
                x = 0.5 * cm
                y = A4[1] - logo_height - 0.5 * cm

                # Dibuixa el logo
                canvas.drawImage(
                    str(logo_path), x, y, width=logo_width, height=logo_height, preserveAspectRatio=True, mask="auto"
                )
        except Exception as e:
            # Si hi ha error, simplement no mostra el logo
            log.warning(f"⚠️ No s'ha pogut carregar el logo: {e}", exc_info=True)

    def _crear_taula_conflictes(self, conflictes: list[str]) -> Table:
        """Crea taula de conflictes amb millor format i text wrapping"""
        # Get current colors dynamically
        profile_colors = self._get_profile_colors()

        # Style for conflict content
        conflict_style = ParagraphStyle(
            "ConflictStyle",
            parent=self.styles["Normal"],
            fontSize=9,
            alignment=0,  # Left alignment
            fontName="Helvetica",
            textColor=colors.HexColor(profile_colors.get("conflict_color", PER_DEFECTE["conflict_color"])),
            leftIndent=20,
        )

        hour_style = ParagraphStyle(
            "HourStyle",
            parent=self.styles["Normal"],
            fontSize=10,
            alignment=0,
            fontName="Helvetica-Bold",
            textColor=colors.HexColor(profile_colors.get("hour_color", PER_DEFECTE["hour_color"])),
        )

        # Les files de títol d'hora (amb fons i més espai), anotades en afegir-les:
        # no es reconeixen pel text, que és traduït (HORA, HOUR, ORA)
        files_d_hora: list[int] = []
        # Per intervals, mantenir estructura original (ja agrupada per dies)
        if self._pdf_type == "vigilancies_interval":
            # Mantenir estructura original: no reagrupar per hora
            dades = []
            for conflicte in conflictes:
                if conflicte.endswith(":"):  # Títol del dia
                    day_style = ParagraphStyle(
                        "DayStyle",
                        parent=hour_style,
                        fontSize=11,
                        textColor=colors.HexColor("#2980b9"),
                        spaceBefore=8,
                        spaceAfter=4,
                    )
                    dades.append([Paragraph(_text(conflicte), day_style)])
                else:  # Conflicte individual, amb la icona com al PDF del dia
                    dades.append([Paragraph(amb_icones(_text(conflicte)), conflict_style)])
        else:
            # Per hores, en l'ordre de l'horari del dia (el mateix que la revisió):
            # cada hora amb el seu títol, i les línies sense repetir-la.
            per_hora: dict[str | None, list[str]] = {}
            for conflicte in sorted(conflictes, key=ordre_de_l_horari(self.hores)):
                per_hora.setdefault(hora_de_l_avis(conflicte, self.hores), []).append(conflicte)

            dades = []
            for hora, del_grup in per_hora.items():
                if hora is not None:
                    hora_text = amb_icones(_("🕐 HORA {hora}:").format(hora=_text(hora)))
                    files_d_hora.append(len(dades))
                    dades.append([Paragraph(hora_text, hour_style)])
                for c in del_grup:
                    if hora is not None:
                        c = re.sub(rf"^(\W*?\s*){re.escape(hora)}:\s*", r"\1", c, count=1)
                    dades.append([Paragraph(amb_icones(_text(c)), conflict_style)])

        # Crea taula amb millor amplada
        taula = Table(dades, colWidths=[PDFConstants.TABLE_WIDTH])

        # Aplica estils millorats
        estil = TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fdf2f2")),  # Light red background
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e74c3c")),  # Red grid
            ]
        )

        # Aplica estil especial per a les files d'hora
        for i in files_d_hora:
            estil.add("BACKGROUND", (0, i), (0, i), colors.HexColor("#fadbd8"))  # Slightly darker red
            estil.add("BOTTOMPADDING", (0, i), (0, i), 8)
            estil.add("TOPPADDING", (0, i), (0, i), 8)

        taula.setStyle(estil)
        return taula

    def _pot_tenir_substitucions(self, hora: str) -> bool:
        return self.hores_amb_classe is None or hora in self.hores_amb_classe

    def _organitzar_dades_per_hora(
        self, substitucions: Sequence[FilaSubstitucio], vigilancies: Sequence[FilaVigilancia]
    ) -> dict:
        """Organitza substitucions i vigilàncies per hora"""
        dades_per_hora: defaultdict[str, dict[str, list]] = defaultdict(
            lambda: {"substitucions": [], "vigilancies": []}
        )

        for sub in substitucions:
            if hora := sub.hora:
                dades_per_hora[hora]["substitucions"].append(sub)

        for vig in vigilancies:  # sense hora (de tot el dia), a la clau buida
            dades_per_hora[vig.hora or ""]["vigilancies"].append(vig)

        return dades_per_hora

    def _sort_vigilancies_by_date(self, vigilancies: Sequence[VigilanciaPdf]) -> tuple:
        """Sort vigilancies by date and return organized data"""
        vigilancies_per_dia: defaultdict[str, defaultdict[str, list[VigilanciaPdf]]] = defaultdict(
            lambda: defaultdict(list)
        )
        dates_per_titol: dict[str, date] = {}

        for vig in vigilancies:
            dia = vig.dia_interval
            data = vig.data
            hora = vig.hora
            if vig.dia_buit:
                if data is not None:
                    dates_per_titol[dia] = data
                # Ensure day exists even without hours
                _ = vigilancies_per_dia[dia]
                continue

            vigilancies_per_dia[dia][hora or ""].append(vig)  # sense hora, a la clau buida
            if data is not None:
                dates_per_titol[dia] = data

        dies_ordenats = sorted(vigilancies_per_dia, key=lambda dia: dates_per_titol.get(dia, date.max))
        self._data_interval_per_titol = dates_per_titol

        return vigilancies_per_dia, dies_ordenats

    def _generate_day_section(self, dia: str, hores_dia: dict, subs_dia: dict | None = None) -> list:
        """Un dia de l'interval: el títol i, a sota, el format triat."""

        data = self._data_interval_per_titol.get(dia)
        if data is not None and data in self.hores_per_data:
            self.hores = self.hores_per_data[data]

        comprimit = self._auto_compression_active
        dia_style = ParagraphStyle(
            "DiaInterval",
            parent=self.custom_styles["hora"],
            fontSize=self.custom_styles["hora"].fontSize + (1 if comprimit else 2),
            spaceBefore=8 if comprimit else 20,
            spaceAfter=6 if comprimit else 15,
            textColor=self.custom_styles["title"].textColor,  # el blau fosc del títol del PDF
        )
        story = [Paragraph(_text(dia), dia_style)]
        subs_dia = subs_dia or {}
        dades_per_hora = {
            hora: {"substitucions": subs_dia.get(hora, []), "vigilancies": hores_dia.get(hora, [])}
            for hora in set(hores_dia) | set(subs_dia)
        }
        story.extend(contingut_del_dia(self, dades_per_hora, False, bool(subs_dia), VIGILANCIES))
        return story

    def _generar_contingut_interval_vigilancies(
        self, vigilancies: Sequence[VigilanciaPdf], substitucions: Sequence[SubstitucioPdf] | None = None
    ) -> list:
        """Genera contingut per interval de vigilàncies: dies consecutius + format exacte"""

        story = []

        # Organize and sort vigilancies by date
        vigilancies_per_dia, dies_ordenats = self._sort_vigilancies_by_date(vigilancies)

        # Organize substitutions by date if provided
        substitucions_per_dia: dict[str, defaultdict[str, list]] = {}
        if substitucions:
            subs_per_dia: defaultdict[str, defaultdict[str, list]] = defaultdict(lambda: defaultdict(list))
            for sub in substitucions:
                dia = sub.dia_interval
                hora = sub.hora
                if dia and hora:
                    subs_per_dia[dia][hora].append(sub)
            substitucions_per_dia = dict(subs_per_dia)

        # Cada dia, amb el seu títol (i, si es demana, en una pàgina nova)

        for n, dia in enumerate(dies_ordenats):
            if n and self.dia_per_pagina:
                story.append(PageBreak())
            subs_dia: dict[str, list] = substitucions_per_dia.get(dia, {})
            story.extend(self._generate_day_section(dia, vigilancies_per_dia[dia], subs_dia))

            # Espai entre dies - aplicar compressió només si està activada
            if self._auto_compression_active:
                story.append(Spacer(1, 0.2 * cm))  # Reduït de 0.6 a 0.2
            else:
                story.append(Spacer(1, 0.6 * cm))  # Espai normal

        return story
