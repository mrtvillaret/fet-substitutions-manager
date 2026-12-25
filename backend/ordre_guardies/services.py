"""L'«Ordre de guàrdies»: què mostra el diàleg, els valors per defecte del centre
(només un admin els desa) i l'exportació (no desa res). Només llegeix l'horari
de la data (Dia.horari: només els que surten al gestor, i sense les
absències cobertes) i Prioritats."""

from collections import Counter

from sqlalchemy.orm import Session

from configuracio.repositories import ConfiguracioRepository
from errors_domini import NoValid
from horari.domain import Dia
from i18n_setup import idioma_actual
from i18n_setup import translate as _
from ordre_guardies import render
from ordre_guardies.domain import (
    A_MA,
    Activitat,
    abreviatures_proposades,
    disponibles,
    hores_setmanals,
    ordre_de_les_activitats,
    taula,
)
from ordre_guardies.repositories import OrdreGuardiesRepository
from prioritats.repositories import AssignaturaPrioritatRepository, CategoriaPrioritatRepository
from substitucions.quota import SaldoQuota
from substitucions.repositories import QuotaCandidatRepository, SubstitucioRepository

FORMATS = {
    "odt": "application/vnd.oasis.opendocument.text",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "html": "text/html; charset=utf-8",
}


def _activitats(db: Session, posicions: dict[str, int]) -> list[Activitat]:
    return ordre_de_les_activitats(
        CategoriaPrioritatRepository.ordenades(db), AssignaturaPrioritatRepository.totes(db), posicions
    )


def dialeg(db: Session, dia: Dia) -> dict:
    """Les activitats de Prioritats per categories (amb les hores de la setmana,
    l'abreviatura i si surten) i els professors de l'horari, en l'ordre de l'XML.
    El que no s'ha desat mai surt, amb l'abreviatura proposada. Les activitats
    sense cap hora a la setmana (i les categories que es queden buides) no hi
    són, només quantes n'hi ha: no surten a la taula, i el que tenen desat no
    es toca (es desa només el que envia el diàleg)."""
    horari = dia.horari
    desades = OrdreGuardiesRepository.activitats(db)
    activitats = _activitats(db, {nom: p for nom, (_a, _s, p) in desades.items() if p is not None})
    noms = [a.nom for a in activitats]
    hores = hores_setmanals(horari, set(noms))
    proposades = abreviatures_proposades(noms, hores)
    categories: list[dict] = []
    for activitat in (a for a in activitats if hores[a.nom]):
        if not categories or categories[-1]["posicio"] != activitat.posicio_categoria:
            categories.append(
                {
                    "posicio": activitat.posicio_categoria,
                    "nom": activitat.categoria,
                    "activa": activitat.activa,
                    "activitats": [],
                }
            )
        abreviatura, surt, _posicio = desades.get(activitat.nom, (proposades[activitat.nom], True, None))
        categories[-1]["activitats"].append(
            {
                "nom": activitat.nom,
                "pes": activitat.pes,
                "hores": hores[activitat.nom],
                "abreviatura": abreviatura,
                "proposada": proposades[activitat.nom],
                "surt": surt,
            }
        )
    professors_desats = OrdreGuardiesRepository.professors(db)
    return {
        "categories": categories,
        "professors": [{"nom": p, "surt": professors_desats.get(p, True)} for p in horari.professors],
        "amagades": sum(1 for nom in noms if not hores[nom]),
    }


def _comprova(db: Session, dia: Dia, activitats: list, professors: list) -> list[Activitat]:
    """Les activitats de Prioritats, si la tria només en porta de Prioritats i de
    l'horari, i cap abreviatura buida; dins de cada categoria, en l'ordre de la tria."""
    de_prioritats = _activitats(db, {t.nom: i for i, t in enumerate(activitats)})
    # Repetit, l'exportació agafava la primera tria i els valors desats, l'última
    for tria in (activitats, professors):
        if len({t.nom for t in tria}) < len(tria):
            raise NoValid("Hi ha noms repetits a la tria", codi="ordre_guardies_nom_repetit")
    if {t.nom for t in activitats} - {a.nom for a in de_prioritats}:
        raise NoValid("Hi ha activitats que no són a Prioritats", codi="ordre_guardies_activitat_desconeguda")
    if {t.nom for t in professors} - set(dia.horari.professors):
        raise NoValid("Hi ha professors que no són a l'horari", codi="ordre_guardies_professor_desconegut")
    if any(not t.abreviatura for t in activitats):
        raise NoValid("Cada activitat ha de tenir una abreviatura", codi="ordre_guardies_abreviatura_buida")
    return de_prioritats


def desa_per_defecte(db: Session, dia: Dia, activitats: list, professors: list) -> None:
    """Els valors per defecte del centre (la ruta exigeix un admin)."""
    _comprova(db, dia, activitats, professors)
    OrdreGuardiesRepository.desa(
        db,
        [(t.nom, t.abreviatura, t.surt, i) for i, t in enumerate(activitats)],
        [(t.nom, t.surt) for t in professors],
    )
    db.commit()


def _fetes_per_activitat(horari, noms: set[str], fetes, candidats) -> Counter[tuple[str, int, str, str]]:
    """{(professor, dia de la setmana, hora, activitat): fetes}. L'activitat és la que
    tenia aquell dia (la dels candidats desats); si no n'era (triat a mà), la que té
    ara a la franja, l'última que hi va tenir o, si no n'hi ha cap, A_MA."""
    del_dia = {(d, hora, professor): activitat for d, hora, professor, activitat, _pes in candidats}
    de_la_franja = {(d.weekday(), hora, p): activitat for (d, hora, p), activitat in del_dia.items()}
    setmana = {horari.get_dia_name(d): d for d in range(7)}
    de_la_franja |= {(setmana[dia], hora, p): activitat for dia, hora, p, activitat in disponibles(horari, noms)}
    return Counter(
        (p, d.weekday(), hora, del_dia.get((d, hora, p)) or de_la_franja.get((d.weekday(), hora, p), A_MA))
        for d, hora, p in fetes
    )


def _activitats_d_abans(
    db: Session, triades: dict[str, str], de_prioritats: list[Activitat], noms: set[str]
) -> tuple[list[Activitat], dict[str, str]]:
    """Les activitats `noms`, que ja no són a l'horari de la data (el diàleg no les
    dona), amb l'abreviatura desada o la proposada; el nom, si ja la porta una altra.
    Les que ja no són a Prioritats, al final."""
    ultima = max((a.posicio_categoria for a in de_prioritats), default=0) + 1
    de_prioritats = [a for a in de_prioritats if a.nom in noms]
    alienes = sorted(noms - {a.nom for a in de_prioritats} - {A_MA})
    abans = de_prioritats + [Activitat(nom, "", ultima, True, 1) for nom in alienes]
    desades = {nom: abreviatura for nom, (abreviatura, *_) in OrdreGuardiesRepository.activitats(db).items()}
    usades, abreviatures = set(triades.values()), {}
    for nom, proposada in abreviatures_proposades([a.nom for a in abans], {}).items():
        abreviatura = desades.get(nom, proposada)
        abreviatures[nom] = nom if abreviatura in usades else abreviatura
        usades.add(abreviatures[nom])
    if A_MA in noms:
        abans.append(Activitat(A_MA, "", ultima + 1, True, 1))
        abreviatures[A_MA] = "–"
    return abans, abreviatures


def exporta(
    db: Session,
    dia: Dia,
    activitats: list,
    professors: list,
    orientacio: str,
    format: str,
    amb_fetes: bool = False,
    amb_tocava: bool = False,
    amb_anteriors: bool = False,
) -> tuple[bytes, str, str]:
    """(contingut, tipus, nom del fitxer) amb la tria rebuda; no desa res. `amb_fetes`:
    al costat de cada nom, les substitucions fetes aquest curs a la franja amb aquella
    activitat i en total. Només per al superadmin (ho comprova la ruta): `amb_tocava`,
    les fetes i la part de la quota a la franja amb aquella activitat, de tot el curs i
    sense tallar; `amb_anteriors`, al final de cada franja, els professors i activitats
    que hi han fet alguna substitució aquest curs i ara no hi són (amb `amb_tocava`,
    també els que hi podien optar i no n'han fet cap)."""
    de_prioritats = _comprova(db, dia, activitats, professors)
    triades = {t.nom: t.abreviatura for t in activitats if t.surt}
    if not triades:
        raise NoValid("Cal triar alguna activitat", codi="ordre_guardies_sense_activitats")
    professors_triats = {t.nom for t in professors if t.surt}
    if not professors_triats:
        raise NoValid("Cal triar algun professor", codi="ordre_guardies_sense_professors")
    mostrades = [a for a in de_prioritats if a.nom in triades]
    amb_dades = amb_fetes or amb_tocava or amb_anteriors
    fetes = SubstitucioRepository.fetes_del_curs(db, dia.data) if amb_dades else []
    candidats = QuotaCandidatRepository.del_curs(db, dia.data) if amb_dades else []
    per_activitat = _fetes_per_activitat(dia.horari, {a.nom for a in de_prioritats}, fetes, candidats)
    anteriors: dict[tuple[int, str], set[tuple[str, str]]] = {}
    if amb_anteriors:
        for professor, setmana, hora, activitat in per_activitat:
            anteriors.setdefault((setmana, hora), set()).add((professor, activitat))
        for data, hora, professor, activitat, _pes in candidats if amb_tocava else ():
            anteriors.setdefault((data.weekday(), hora), set()).add((professor, activitat))
        noms = {activitat for parelles in anteriors.values() for _p, activitat in parelles}
        abans, abreviatures = _activitats_d_abans(db, triades, de_prioritats, noms - {t.nom for t in activitats})
        mostrades = sorted(mostrades + abans, key=lambda a: a.posicio_categoria)
        triades |= abreviatures
    model = taula(
        dia.horari,
        mostrades,
        triades,
        professors_triats,
        (per_activitat, Counter(professor for *_, professor in fetes)) if amb_fetes else None,
        SaldoQuota(None, candidats, fetes, per_activitat=True) if amb_tocava else None,
        anteriors,
    )
    centre = ConfiguracioRepository.nom_visible_institucio(db, dia.institucio)
    textos = render.Textos(
        idioma=idioma_actual(),
        titol=_("Guàrdies i disponibilitats de la setmana"),
        subtitol=_("{centre} · horari vigent el {data} · a cada franja, per ordre de prioritat").format(
            centre=centre, data=dia.data.strftime("%d/%m/%Y")
        ),
        nota=_("En cursiva: no s'assignen automàticament (categoria desactivada), però es poden triar a mà."),
        fetes=_("(n/total): substitucions fetes aquest curs en aquesta franja amb aquesta activitat / en total")
        if amb_fetes
        else "",
        tocava=_(
            "f / p (dif.): substitucions fetes aquest curs en aquesta franja amb aquesta activitat, quan hi podia optar / les que "
            "li tocaven segons les vegades que hi podia optar i el pes (fetes − tocaven)"
        )
        if amb_tocava
        else "",
        anteriors=_(
            "«Ja no hi són», al final de cada franja: professors amb l'activitat que hi tenien quan hi podien "
            "substituir aquest curs, i que ara no hi tenen («–»: triats a mà, sense cap activitat de guàrdia)."
        )
        if amb_anteriors
        else "",
        ja_no=_("Ja no hi són:"),
    )
    contingut = (
        render.a_html(model, textos).encode()
        if format == "html"
        else {"odt": render.a_odt, "docx": render.a_docx}[format](model, textos, orientacio == "vertical")
    )
    return contingut, FORMATS[format], f"ordre_guardies_{dia.iso}.{format}"
