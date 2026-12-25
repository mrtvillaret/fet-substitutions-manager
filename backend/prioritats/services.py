"""Regles de les prioritats: les categories i les assignatures (amb el seu pes)
que fan servir el motor de substitucions i el de vigilàncies per triar
substituts, «No substituir» (amb vigència per dates), i la seva càrrega a
memòria (config.constants)."""

from datetime import date, timedelta

from sqlalchemy.orm import Session

import rellotge
from errors_domini import Conflicte, MissingXmlError, NoTrobat, NoValid
from horari.domain import Dia
from ordre_guardies.domain import disponibles
from prioritats.memoria import carrega_prioritats as carrega_prioritats
from prioritats.repositories import AssignaturaPrioritatRepository, CategoriaPrioritatRepository, NoSubstituirRepository
from substitucions.reconciliacio import treu_substituts_no_valids
from substitucions.repositories import SubstitucioRepository


def llista_categories(db: Session) -> list[dict]:
    return CategoriaPrioritatRepository.get_all(db)


def llista_assignatures(db: Session, dia: Dia) -> list[dict]:
    """Les assignatures de Prioritats, cadascuna amb `a_l_horari`: si la té algun
    professor de l'horari de la data, amb grup o sense (la pantalla posa en gris
    les que no). Sense horari a la data, totes hi són (no se'n sap res)."""
    assignatures = AssignaturaPrioritatRepository.get_all(db)
    try:
        horari = dia.horari
    except MissingXmlError:
        return [{**a, "a_l_horari": True} for a in assignatures]
    noms = {a["assignatura"] for a in assignatures}
    a_l_horari = {nom for *_franja, nom in disponibles(horari, noms, tambe_amb_grup=True)}
    return [{**a, "a_l_horari": a["assignatura"] in a_l_horari} for a in assignatures]


def desa_totes(db: Session, ordre_categories: list[list[str]], pesos: dict, categories_actives: list[bool]) -> None:
    """Substitueix totes les categories i assignatures per les d'`ordre_categories`
    (una llista d'assignatures per categoria, en ordre de prioritat). Les
    llistes buides es salten. La categoria es diu com la seva assignatura o,
    si en té més, com les dues primeres; sense estat a `categories_actives`,
    és activa, i les assignatures d'una categoria activa s'assignen soles."""
    CategoriaPrioritatRepository.esborra_totes(db)
    for cat_ordre, assignatures in enumerate(ordre_categories):
        if not assignatures:
            continue
        nom = assignatures[0] if len(assignatures) == 1 else ", ".join(assignatures[:2])
        activa = categories_actives[cat_ordre] if cat_ordre < len(categories_actives) else True
        cat_id = CategoriaPrioritatRepository.create(db, nom, ordre=cat_ordre, activa=activa)
        for assig_ordre, assignatura in enumerate(assignatures):
            AssignaturaPrioritatRepository.create(
                db, assignatura, cat_id, pes=pesos.get(assignatura, 1), ordre=assig_ordre, auto_assignada=activa
            )
    db.commit()
    carrega_prioritats(db)


def llista_no_substituir(db: Session) -> dict:
    """Les activitats vigents avui (`assignatures`, en l'ordre en què es van
    afegir) i les entrades que valen avui o més endavant, amb les seves dates
    (`entrades`): així la pantalla diu quan comença o acaba cadascuna."""
    avui = rellotge.avui()
    vigencia = NoSubstituirRepository.vigencia(db)
    entrades = sorted(
        (e for e in vigencia.entrades if not e.acaba_abans_de(avui)),
        key=lambda e: (e.assignatura, e.vigent_des_de is not None, e.vigent_des_de or date.min),
    )
    return {
        "assignatures": [e.assignatura for e in vigencia.entrades if e.vigent_a(avui)],
        "entrades": [
            {"assignatura": e.assignatura, "vigent_des_de": e.vigent_des_de, "vigent_fins_a": e.vigent_fins_a}
            for e in entrades
        ],
    }


def afegeix_no_substituir(db: Session, assignatura: str | None, data: date | None = None) -> int:
    """Una entrada nova que val des de `data` (per defecte avui). Els dies
    d'abans no canvien. No es pot solapar amb cap altra entrada de la mateixa
    activitat. El text buit s'accepta (hi ha activitats sense nom a l'XML)."""
    if assignatura is None:
        raise NoValid("Assignatura requerida", codi="assignatura_requerida")
    des_de = data or rellotge.avui()
    for fila in NoSubstituirRepository.de_l_activitat(db, assignatura):
        if fila.vigent_fins_a is not None and fila.vigent_fins_a < des_de:
            continue
        if fila.vigent_des_de is None or fila.vigent_des_de <= des_de:
            raise Conflicte(
                "L'assignatura ja és a «No substituir»",
                codi="no_substituir_repetida",
                params={"assignatura": assignatura},
            )
        inici_formatat = fila.vigent_des_de.strftime("%d/%m/%Y")
        raise Conflicte(
            f"L'activitat ja té un període a «No substituir» que comença el {inici_formatat}: "
            "per afegir-la abans d'aquesta data, anul·leu primer aquell període",
            codi="no_substituir_solapada",
            params={"assignatura": assignatura, "data": fila.vigent_des_de.isoformat(), "inici": inici_formatat},
        )
    no_subst_id = NoSubstituirRepository.create(db, assignatura, vigent_des_de=des_de)
    # Les entrades noves són obertes. Treure una activitat n'escurça la vigència.
    inici = max(des_de, rellotge.avui())
    for dia in sorted(SubstitucioRepository.dates_entre(db, inici, date.max)):
        treu_substituts_no_valids(db, dia)
    db.commit()
    carrega_prioritats(db)
    return no_subst_id


def no_cobreix_les_hores_sense_activitat(db: Session) -> None:
    """Amb el primer horari d'un centre, les hores sense activitat no s'han de
    cobrir. A Prioritats es pot treure, i no es torna a posar. No fa commit."""
    if not NoSubstituirRepository.de_l_activitat(db, ""):
        NoSubstituirRepository.create(db, "")


def treu_no_substituir(db: Session, assignatura: str, data: date | None = None) -> None:
    """Treu l'entrada que val a `data` (per defecte avui): la fila no
    s'esborra, s'hi posa la data de fi (el dia abans) i els dies d'abans no
    canvien. Si aquella entrada encara no havia començat (comença justament
    `data`), no ha valgut mai cap dia: s'esborra. Les altres entrades de
    l'activitat (p. ex. un període futur programat) no es toquen; per
    anul·lar-ne una de futura, es treu des de la seva data d'inici."""
    des_de = data or rellotge.avui()
    vigent = next(
        (
            fila
            for fila in NoSubstituirRepository.de_l_activitat(db, assignatura)
            if NoSubstituirRepository.entrada(fila).vigent_a(des_de)
        ),
        None,
    )
    if vigent is None:
        raise NoTrobat("Assignatura no trobada", codi="assignatura_no_trobada")
    if vigent.vigent_des_de is not None and vigent.vigent_des_de >= des_de:
        NoSubstituirRepository.delete(db, vigent)
    else:
        NoSubstituirRepository.tanca(db, vigent, des_de - timedelta(days=1))
    db.commit()
    carrega_prioritats(db)
