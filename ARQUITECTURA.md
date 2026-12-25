# Arquitectura

Què és cada fila de substitució i què compta cada pantalla, PDF i informe:
[`FUNCIONAMENT.md`](FUNCIONAMENT.md).

## Mapa de dependències

### Capes del backend i peces compartides

El graf de dependències és acíclic, comptant també els imports interiors (no hi
ha cap import dinàmic). Ho comprova el guardià AST
`tests/test_dependencies_capes.py`, juntament amb les regles següents:

```mermaid
flowchart TD
    HTTP["router.py i pdf/informes.py"] --> CASOS["Serveis i casos d’ús"]
    CASOS --> DOMINI["Domini, lectures i factories del dia"]
    CASOS --> REPO["repositories.py"]
    DOMINI --> REPO
    REPO --> BASE["Base i configuració tècnica"]
    REPO --> FILES["Valors purs: files del domini"]
    DOMINI --> FILES
    HTTP --> TIPUS["Esquemes i dependències HTTP"]
    MOTOR["planificador/motor (peces pures)"] --> TEXTOS["textos.py: noms i hores purs"]
    BASE --> TEXTOS
```

- Base: `database`, `models`, `noms`, `parametres`, `rellotge` («avui» i l’hora
  local, sempre d’Europe/Madrid), errors,
  `i18n_setup` i `config/`; també `dates`, `ordre_curs`, `nivells` i `textos`,
  que només transformen valors. La validació d’esquemes de `database` és
  infraestructura de `schema_migrations/`, sense dependències del domini.
- Repositoris: base, altres repositoris i valors purs de `*/files.py`
  (dataclasses sense I/O). Cap horari, servei, ruta ni context de petició,
  tampoc a través de les vistes de `config.constants`. La puresa dels mòduls
  de files també té guardià.
- Domini i serveis: sense rutes. El domini no importa `services.py`; els
  serveis orquestren el domini i els repositoris. Els noms `generacio`,
  `disponibles`, `importacio`, `cost` i `publicacio` també són casos d’ús.
- Routers: HTTP, serveis, tipus i dependències. Les preferències i el recompte
  de vigilàncies sense nivell del PDF passen per `pdf/services.py`.
- Motor del planificador (`planificador/motor/`): les peces pures (regles, cost,
  disponibilitat, registre, sortida, model, catàleg, cost de la cerca i el
  contracte de les estratègies) no depenen de FastAPI, Pydantic, SQLAlchemy, la
  BD ni el context de petició; només d’elles mateixes, de les peces neutres de
  `planificador/compartit/` i de `textos.py`. La construcció del problema, el
  diagnòstic, els textos de l’anàlisi, el recàlcul i les estratègies depenen de
  `planificador.config` i no hi entren. L’informe de professors rep
  explícitament la funció d’abreviatures des de `planificador/analisi_nova.py`.

Peces compartides, cadascuna en un únic lloc:

| Peça | Ubicació | Consumidors |
|---|---|---|
| Nivell derivat del codi de grup | `nivells.py` | Propostes i ordre de cursos |
| Escapat de text ReportLab | `pdf/text.py` | Motor PDF i taules |
| Lectura i vista d’absències cobertes | `absencia_coberta/domain.py` | Horari i serveis |
| Alliberats efectius per dia i interval | `grups/lectures.py` | DiaEscolar, vigilàncies, PDF i recomptes |
| Neteja de substituts invàlids | `substitucions/reconciliacio.py` | Serveis d’absències i alliberaments |
| Noms i hores normalitzats | `textos.py` | Lectors XML, API i motor |
| Noms dels dies en cada idioma | `textos.index_dia` i `dies_setmana.json` (generat de Babel amb `scripts.genera_dies`) | Lector de l'XML i planificador |

Hi ha set imports interiors de producció: dos al PDF (Pillow quan hi
ha logo, al PDF combinat i a l’informe de direcció) i cinc al CLI
d’esborrat (després de validar arguments). Cada línia porta `noqa: PLC0415`
amb el motiu, que el guardià exigeix exactament. Als tests es permeten imports
locals per fixtures, monkeypatch i recàrregues amb entorn aïllat.

```
┌──────────────────────────────────────────────────────────────────┐
│                        FRONTEND (Vue 3)                          │
│                                                                  │
│  main.js → App.vue (i18n, PrimeVue 4) — navegació per tabs       │
│  adreca.js ← adreça per pantalla i diàleg (sense vue-router)     │
│                                                                  │
│  VISTES PRINCIPALS                                               │
│  ├── SubstitucionsView.vue                                       │
│  ├── VigilanciesView.vue                                         │
│  ├── GrupsView.vue                                               │
│  └── SchedulerView.vue                                           │
│        ├── SchedulerView.css                                     │
│        ├── useSchedulerApi.js           ← crides API             │
│        ├── useSchedulerResults.js       ← processa resultats     │
│        ├── useSchedulerIncidencies.js                            │
│        ├── useSchedulerRestrictions.js                           │
│        ├── useSchedulerSlotsConfig.js                            │
│        ├── useAlliberamentsPerNivell.js                          │
│        ├── incidencies.js / missatges.js ← incidències i         │
│        │                     diagnòstic com a dades, traduïts    │
│        ├── informesAnalisi.js   ← textos dels informes           │
│        ├── costos.js / costDesglossament.js ← costos             │
│        ├── restriccionsDesades.js / motors.js / duradaExamen.js  │
│        ├── dateUtils.js / idUtils.js / textUtils.js              │
│        ├── incidentFormatters.js                                 │
│        └── steps/: SchedulerDialogs, SchedulerStepConfig,        │
│                    SchedulerStepGroups,                          │
│                    SchedulerStepRestrictions,                    │
│                    SchedulerStepAnalysis, SchedulerStepResults   │
│                                                                  │
│  COMPONENTS                                                      │
│  ├── ConfiguracioDialog.vue                                      │
│  ├── ConfiguracioExamensDialog.vue                               │
│  ├── EstadistiquesDialog.vue                                     │
│  ├── PublicarVigilanciesDialog.vue                               │
│  ├── ProfileDialog.vue                                           │
│  ├── AjudaDialog.vue  ← text i captures a src/ajuda/, per idioma;│
│  │                      `npm run ajuda` les refà, i també el PDF │
│  ├── ConflicteDialog.vue                                         │
│  ├── HorariEditable.vue                                          │
│  ├── SlotDropZone.vue                                            │
│  └── config/: pestanyes de Configuració (Absències cobertes,     │
│               Prioritats, Grups i Abreviatures, Cursos, Usuaris, │
│               Gestió de dades...)                                │
│                                                                  │
│  substitutsTrets.js ← avís dels substituts trets per un canvi    │
│  dataTreball.js ← data de treball (data del calendari), store    │
│  dates.js       ← dataIso / dataAmbAny (mai toISOString)         │
│  locales/: ca.json, es.json, en.json, it.json                    │
│  i18n.js ← configuració vue-i18n                                 │
└────────────────────────┬─────────────────────────────────────────┘
                         │ HTTP (Vite proxy dev / Nginx prod)
                         ▼
┌──────────────────────────────────────────────────────────────────┐
│                    BACKEND (FastAPI)                             │
│                                                                  │
│  main.py  ← punt d'entrada, registra tots els routers            │
│                                                                  │
│  MÒDULS (vegeu «Estructura d'un mòdul»)                          │
│  ├── auth/               → entrar, sortir, perfil propi, cookie  │
│  │                         JWT i Depends de l'usuari i del rol   │
│  ├── usuaris/            → gestió d'usuaris (admin i superadmin) │
│  ├── prioritats/         → categories i pesos, «No substituir» i │
│  │                         la càrrega a memòria                  │
│  ├── grups/              → grups sense classe i professors i     │
│  │                         activitats alliberats per dia i per   │
│  │                         període, activitats alliberables i    │
│  │                         grups amagats i abreviatures de grups │
│  ├── absencia_coberta/   → absències cobertes (abans «baixes»):  │
│  │                         l'horari del dia ja no té l'absent    │
│  ├── vigilancies/        → vigilàncies: assignació per hora,     │
│  │                         ordre desat, ajuda del vigilant i     │
│  │                         afinitats entre nivells               │
│  ├── substitucions/      → absències, substitucions, encadenades,│
│  │                         generació (assignacio.py), regles del │
│  │                         dia (domain.py) i cobertures          │
│  ├── ordre_guardies/     → Ordre de guàrdies: taula setmanal i   │
│  │                         exportació (GET i PUT                 │
│  │                         /api/ordre-guardies, POST .../exporta)│
│  ├── pdf/                → PDF del dia, de vigilàncies, de       │
│  │                         disponibles i informes (/api/pdf/*,   │
│  │                         /api/informes/*); vegeu EXPORTACIÓ    │
│  ├── recomptes/          → els recomptes, en un sol lloc: els    │
│  │                         fan servir els informes i les         │
│  │                         Estadístiques (FUNCIONAMENT.md)       │
│  ├── estadistiques/      → pantalla Estadístiques                │
│  │                         (/api/estadistiques/*)                │
│  ├── configuracio/       → configuració del centre               │
│  │                         (/api/settings, idiomes) i el logo    │
│  ├── centres/            → centres (superadmin):                 │
│  │                         /api/settings/institucions            │
│  ├── horari/             → l'horari vigent (/api/horari/*,       │
│  │                         /api/config, /api/professors,         │
│  │                         /api/hores), pujada i versions de     │
│  │                         l'XML i diferències entre versions    │
│  ├── configuracio_examens/ → nivells, assignatures, grups,       │
│  │                         aules, titulars, importació i         │
│  │                         exportació (/api/config/*)            │
│  ├── cursos/             → cursos acadèmics                      │
│  ├── dades/              → governança de dades (RGPD): purga i   │
│  │                         reanomenar professors inactius        │
│  └── planificador/       → planificador d'exàmens                │
│                            (/api/scheduler/*, només admins)      │
│        ├── services.py      ← configuració, dates, restriccions, │
│        │                      fixats, costos, últim horari i     │
│        │                      avís de curs anterior              │
│        ├── config.py        ← ConfigPlanificador, durades        │
│        ├── generacio_nova.py ← generar (tres motors), precheck i │
│        │                       explicació del no viable          │
│        ├── analisi_nova.py  ← els tres informes de l'anàlisi     │
│        ├── compartit/       ← preparació de la petició i peces   │
│        │                      neutres (constants, dates, punts)  │
│        ├── motor/           ← model, regles, cost, diagnòstic,   │
│        │                      recàlcul i estratègies             │
│        ├── publicacio.py    ← publicar com a vigilàncies         │
│        ├── restriccions.py  ← llegir i desar les restriccions    │
│        ├── alliberaments.py ← hores marcades, dates i franges    │
│        ├── examens.py       ← «Assignatura (nivell)»             │
│        └── repositories.py  ← claus de configuració, restriccions│
│                               i costos                           │
│                                                                  │
│  CONTEXT DEL DIA                                                 │
│  ├── horari/domain.py       ← Dia: data, centre i XML vigent     │
│  ├── horari/context.py      ← resolució i memòria cau d’horaris  │
│  └── substitucions/context.py ← gestors nous per petició         │
│                                                                  │
│  CAPA DE LÒGICA DE NEGOCI                                        │
│  ├── horari/lector.py          ← GestorHorariWeb (parser XML FET │
│  │                               + abreviatures BD; memòria cau a│
│  │                               horari/context.py: get_horari())│
│  ├── horari/fet.py             ← el .fet, convertit a l'XML      │
│  ├── grups/disponibilitat.py   ← grups, professors i activitats  │
│  │                               alliberats; sense_classe (qui no│
│  │                               té classe a una hora)           │
│  ├── substitucions/necessitats.py ← filtre absències reals       │
│  └── vigilancies/context.py    ← lògica vigilàncies              │
│                                                                  │
│  MOTOR DEL PLANIFICADOR (backend/planificador/motor/)            │
│  ├── construccio.py         ← el problema i la partició en ítems │
│  ├── model.py, immutables.py ← dades immutables i editables      │
│  ├── regles.py, compatibilitat.py ← restriccions i polítiques    │
│  ├── disponibilitat.py      ← anàlisi dels professors            │
│  ├── avaluador.py           ← cost mostrat i incidències         │
│  ├── cost_cerca.py          ← cost incremental de cada cerca     │
│  ├── registre.py            ← logs d'incidències (punts)         │
│  ├── sortida.py             ← resposta de cada motor             │
│  ├── diagnostic.py          ← precheck i per què no és viable    │
│  ├── recalcul.py            ← recàlcul d'un horari editat        │
│  ├── textos_analisi.py      ← informes de l'anàlisi              │
│  ├── cataleg.py             ← motors i paràmetres públics        │
│  └── estrategies/: greedy (v2), backtracking (v2-backtrack),     │
│                    recuit (v3) i el contracte base               │
│                                                                  │
│  CAPA D'ACCÉS A DADES                                            │
│  ├── database.py          ← sessions SQLAlchemy (auth + dades)   │
│  ├── schema_migrations/   ← Alembic, base congelada i validació  │
│  ├── */repositories.py    ← consultes pròpies de cada mòdul      │
│  ├── models.py            ← models SQLAlchemy (taules principals)│
│  └── */schemas.py         ← models Pydantic de cada mòdul        │
│                                                                  │
│  EXPORTACIÓ PDF                                                  │
│  └── pdf/ (mòdul)                 ← rutes, casos d'ús, dibuix    │
│        ├── estils.py              ← estils comuns (pdf.json)     │
│        ├── icones.py, icones/     ← emojis dels avisos → PNG     │
│        ├── text.py                ← escapat únic per a ReportLab │
│        ├── router.py              ← rutes /api/pdf/*             │
│        ├── informes.py            ← rutes /api/informes/*        │
│        ├── generacio.py           ← dia, vigilàncies, interval   │
│        ├── disponibles.py         ← professors disponibles       │
│        ├── services.py            ← dades de cada informe (els   │
│        │                            recomptes, a recomptes/)     │
│        ├── repositories.py        ← preferències, consultes      │
│        ├── domain.py              ← opcions, resultat, errors i  │
│        │                            directori temporal únic      │
│        ├── validacions.py         ← conflictes i avisos          │
│        ├── engine.py              ← motor principal              │
│        ├── taula.py               ← model de la taula del dia    │
│        ├── informe_direccio.py    ← dibuix informe direcció      │
│        └── informe_professors.py  ← dibuix informe professor     │
│                                                                  │
│  INFRAESTRUCTURA                                                 │
│  ├── config/settings.py   ← Config global (institucions)         │
│  ├── config/auth.py       ← JWT, usuaris per defecte             │
│  ├── config/constants.py  ← PRIORITATS, NO_SUBSTITUIR: vistes    │
│  │                           de les dades de cada centre         │
│  ├── config/pdf.json      ← perfils visuals PDF                  │
│  ├── dependencies.py      ← Depends FastAPI: get_db (la BD de la │
│  │                           institució de l'usuari) i el Dia    │
│  │                           (calendari / planificació / avui)   │
│  ├── i18n_setup.py        ← traduccions backend (PDF)            │
│  ├── rate_limit.py        ← limitació de peticions               │
│  ├── errors_servidor.py   ← errors no previstos: es registren    │
│  │                           amb una referència; l'usuari només  │
│  │                           rep la referència                   │
│  ├── noms.py              ← NomNet i ordre alfabètic             │
│  ├── parametres.py        ← Data, DataTextual, DataResposta,     │
│  │                           HoresTriades...: paràmetres comuns  │
│  │                           de les rutes                        │
│  ├── errors_domini.py     ← errors de les regles (NoTrobat,      │
│  │                           NoPermes, NoValid, Conflicte)       │
│  ├── dates.py             ← lectura i format de dates            │
│  ├── textos.py      ← noms i franges purs                        │
│  ├── grups/abreviatures.py ← abreviatures dels grups             │
└──────────────────────────────────────────────────────────────────┘
                         │
               ┌─────────┴─────────┐
               ▼                   ▼
     SQLite: auth.db        SQLite: gestor.db
     (usuaris globals)      (una per institució)
               │                   │
               └─────────┬─────────┘
                         │
                    ./data/
                    ├── auth.db
                    └── {institucio}/
                        ├── gestor.db
                        └── *.xml  (horari FET; els PDF no es desen)
```

## Files del domini

Les lectures de substitucions i vigilàncies retornen objectes amb atributs,
sense `.get()`, `__getitem__` ni interfície de diccionari. Les dates són
`datetime.date` i les hores, text. Les instantànies de BD són immutables i no estan
vinculades a l’ORM: els canvis passen pels repositoris i es rellegeixen. Les
operacions d’escriptura conserven els models ORM i les transaccions existents.

| Objecte | Mòdul | Camps | Ús i mutabilitat |
|---|---|---|---|
| `FilaSubstitucio` | `substitucions/files.py` | `id`, `data`, `hora`, `professor_absent`, `assignatura`, `grup`, `aula`, `substitut`, `tipus_substitut`, `tipus_absencia`, `comentaris`, `updated_at` | Instantània immutable del dia o dels recomptes. |
| `PropostaSubstitucio` | `substitucions/files.py` | `professor_absent`, `hora`, `assignatura`, `grup`, `aula`, `substitut`, `tipus_substitut`, `tipus_absencia`, `comentaris`, `professor`, `separador` | Mutable: el motor hi assigna substituts abans de desar. |
| `FilaVigilancia` | `vigilancies/files.py` | `id`, `hora`, `tipus`, `grups`, `aula`, `vigilant`, `comentaris`, `nivell`, `ordre`, `updated_at`, `data` | Instantània immutable del dia o dels recomptes. |
| `SubstitucioPdf` | `pdf/files.py` | Els de `FilaSubstitucio`, més `dia_interval`. | Còpia immutable amb el dia de l’interval. |
| `VigilanciaPdf` | `pdf/files.py` | Els de `FilaVigilancia`, més `dia_interval` i `dia_buit`. | Còpia immutable; també representa un dia buit de l’interval. |

Cada camp té tipus i valor per defecte explícits. Les lectures diàries i les dels
recomptes normalitzen els textos `NULL` a `""`; els identificadors diaris són de text. Les
substitucions dels recomptes conserven l’identificador enter i els timestamps SQL
històrics. 
`SubstitucioRepository.get_by_date` retorna `list[FilaSubstitucio]` i
`VigilanciaRepository.get_by_date`, `dict[str, list[FilaVigilancia]]`. Els
recomptes també retornen les files tipades.

La conversió HTTP de substitucions és a `substitucions/schemas.py`:
`resposta_substitucio` per al llistat i `FilaDesadaResponse` amb atributs per
als conflictes 409. `resposta_vigilancia` construeix `VigilanciaDelDia`. Els
esquemes conserven els camps exposats i exclouen les metadades internes.
Vigilàncies desa un únic identificador (`FilaVigilancia.id`, ID de BD en text).
El llistat HTTP exposa `id` en text i `db_id` enter, derivats del mateix ID
a `resposta_vigilancia`. El domini el guarda com a text perquè també
determina els empats del motor.
El frontend consumeix `id` per editar, esborrar, ordenar, seleccionar i demanar disponibles; no
consumeix `db_id` ni genera IDs compostos. El planificador compara directament l’ID únic.

El PDF llegeix atributs; omplir una aula crea una còpia amb `replace`, i les
metadades d’interval es construeixen només a la capa de presentació.

El guardià `tests/test_files_sense_diccionaris.py` comprova els contractes dels
repositoris, els accessos per clau (també àlies i vigilàncies agrupades), les
interfícies i la puresa de `files.py`. Inclou proves negatives sobre
consumidors reals. Els diccionaris de petició, activitats XML, configuració i
resultats agregats són estructures diferents i conserven el seu contracte.

## Esquemes i configuració persistent

`database.py` delega la inicialització a `schema_migrations/runner.py`.
La base `0001_base` conté SQL congelat per a auth i dades, separat dels models
vius. Abans d’estampar una BD existent es compara tot l’esquema amb la base,
amb les variants conegudes dels antics ALTER i la taula històrica opcional
`exam_schedules` comprovada exactament. El stamp només afegeix metadades de
versió; no modifica files. Una BD nova crea la base, s’estampa i aplica les
revisions següents. Una BD existent amb revisions pendents es rebutja fins
que l’operador executa `python -m scripts.migra_esquemes` amb el servei aturat.
L’script rep camins explícits, valida tota la llista en només lectura i exigeix
una carpeta de còpies per aplicar; cada BD es migra en una transacció SQLite
explícita. Les inicialitzacions concurrents se serialitzen dins del procés i
amb el bloqueig de SQLite entre processos. La 0002 esborra les taules històriques
sense ús i completa l’índex de `configuracio`; la 0003 porta l’esquema al canònic
congelat.

L’esquema vigent (revisió `0009_quota_candidats`) és el de la `0006_fora_motiu_absencies`
(la `0007_fora_logo_path` no el canvia) més les dues taules de la 0008 i la de la 0009: la base congelada
(`base_schema.json`, que no es toca) amb `no_substituir` substituïda pel DDL de
`vigencia_schema.json` (l’esquema de la 0004: `vigencia_schema_statements`,
`validate_vigencia`), sense les taules `LEGACY_TABLES` (l’esquema de la 0005:
`legacy_statements`, `validate_legacy`) i amb `professors_baixa` substituïda pel DDL de
`sense_motiu_schema.json` (`schema.current_statements` i `current_signature`;
`validate_current` per a una BD vigent). La 0004 només parteix del canònic exacte
de la 0003: canvia el nom de la taula antiga (cap FK hi apunta), crea la nova amb
el DDL congelat, hi copia les files per rowid amb les dates nul·les (vàlides des
de sempre), esborra l’antiga i crea `idx_no_substituir_assignatura`. Si la taula
ja té la forma nova, no fa res. Tests: `tests/test_migracio_0004.py`.
La 0005 només parteix de l’esquema exacte de la 0004: esborra `exam_preferencies`
i `exam_pesos_optimitzacio` (cap codi no les llegia; les preferències i els pesos
són a `exam_restriccions`) i deixa buits els textos del desplegable antic desats
com a dades (vigilant «--…», substitut «---»/«PENDENT»). Des de llavors cap
lectura no els reconeix; només l’entrada de Vigilàncies desa buit un «--…».
Tests: `tests/test_migracio_0005.py`.
La 0006 només parteix de l’esquema exacte de la 0005: treu `professors_baixa.motiu`
(`ALTER TABLE … DROP COLUMN`, SQLite >= 3.35) amb el que hi hagués. Era un text lliure
opcional de les absències cobertes on es podien acabar escrivint motius de salut; cap
regla no el feia servir i, per minimització de dades, l’aplicació ja no el demana (si
l’API el rep, l’ignora com qualsevol camp desconegut). Tests: `tests/test_migracio_0006.py`.
La 0007 només parteix de l’esquema de la 0006, que no canvia: esborra la fila `logo_path`
de `configuracio` (la ruta absoluta del logo d’abans; el logo és sempre el `logo.*` de la
carpeta del centre, `configuracio.services.cami_logo`). Tests: `tests/test_migracio_0007.py`.
La 0008 crea, buides i només a les BD dels centres, `ordre_guardies_activitats` (amb `posicio`, l’ordre dins de la categoria) i
`ordre_guardies_professors` (els valors per defecte de l’Ordre de guàrdies que desa un admin; DDL a `ordre_guardies_schema.json`,
`ordre_guardies_statements`; l’esquema de la 0008, `ordre_guardies_schema_statements` i `validate_ordre_guardies`).
La 0009 només parteix de l’esquema exacte de la 0008 i crea, buida i només a les BD dels centres, `quota_candidats`
(qui podia cobrir cada data i hora quan el motor hi va triar, amb l’activitat i el pes del dia; DDL a
`quota_candidats_schema.json`, `quota_statements`, inclòs a `current_statements`). Tests de totes dues:
`tests/test_migracio_taules_noves.py`.

### «No substituir» per data: una sola porta

`no_substituir` té `vigent_des_de` i `vigent_fins_a` (incloses, nul·les = sense
límit). La regla de quines entrades valen cada dia és a `prioritats/files.py:
VigenciaNoSubstituir.a(data)`, un valor pur que no es pot recórrer ni fer servir
amb `in`: la llista sempre és d’una data. S’obté de la BD amb
`NoSubstituirRepository.vigencia(db)` (intervals: la regla per a cada fila) o
`vigents_a(db, data)` (un dia), o de memòria amb `prioritats.memoria.no_substituir_a(data)`
(el motor, que no té sessió: `substitucions.context.get_gestors` la passa a
`GestorAbsencies` i `GestorSubstitucions`). `activitat_encadenada` rep la llista
del dia. Afegir i treure (`prioritats/services.py`) creen entrades noves o
posen la data de fi a l'entrada vigent a la data (cap altra), sense solapaments. Ho vigila
`tests/test_no_substituir_amb_data.py`: cap `NO_SUBST`/`GENERA_ENCADENADES`, cap
lectura de les files o de les entrades fora de `prioritats/`, i les crides de la
porta sempre amb data.

| Ús | Data |
|---|---|
| Absències i motor (`necessitats.py`, `assignacio.py`, encadenades del motor) | la del dia (`get_gestors(data_iso=...)`) |
| Generació (`generacio.py`), pantalla i hores del professor (`consultes.py`), tria a mà (`services.py`), encadenades i els seus avisos | la del dia |
| PDF del dia (`pdf/generacio.py`) | la del dia |
| Recomptes, Estadístiques i informes (`recomptes/services.py`) | la de cada fila |
| Planificador (`planificador/config.py`) | la de l’horari del planificador: primera data planificada o avui |

No hi ha configuració global en fitxer: la de cada centre (també l’idioma) és
a la seva BD, el centre per defecte del servidor és `APP_INSTITUCIO` i el perfil PDF
versionat és un recurs estàtic de només lectura. El contenidor executa el
backend amb UID/GID `10001:10001`; els volums de dades han de tenir permisos
per a aquest usuari.

## Adreça de cada pantalla i diàleg

Sense vue-router. L'adreça és `<base><pantalla>?data=AAAA-MM-DD&obert=<diàleg>`
(p. ex. `/vigilancies?data=2026-11-12&obert=estadistiques`; servida sota un
subcamí, `/subcami/vigilancies...`). Pantalles: `substitucions` (també `/`), `grups`,
`vigilancies` i `scheduler`. Diàlegs: `configuracio`, `configuracio-examens`,
`estadistiques`, `perfil`, `ajuda` i `menu` (el del mòbil). La data d'avui no
s'escriu. Els diàlegs de dins de cada pantalla (PDF, absències...) no tenen adreça,
però sí entrada a l'historial: «Enrere» els tanca (`src/dialegsInterns.js`).

- `src/adreca.js`: funcions pures (`llegeixAdreca`, `escriuAdreca`,
  `pasHistorial`). Un valor desconegut és el de per defecte (Substitucions,
  sense data ni diàleg); la pàgina reescriu l'adreça neta sense cap error.
- `composables/useAplicacio.js`: l'estat (`estatAdreca`: pestanya, data de
  treball i diàleg obert) s'escriu a l'adreça cada cop que canvia. Canviar de
  pantalla o obrir un diàleg afegeix una entrada a l'historial; canviar de data
  o passar d'un diàleg a un altre la substitueix; tancar un diàleg que té una
  entrada pròpia (`history.state.dialeg`) torna enrere, i si s'havia obert per
  enllaç directe la substitueix (així mai no se surt de l'aplicació en tancar-lo).
- `popstate` («Enrere»/«Endavant»): s'aplica la pantalla i el diàleg de
  l'adreça; la data de treball no torna enrere (és la de tota l'aplicació) i es
  reescriu a l'adreça. Amb canvis sense desar, es torna a posar l'adreça d'on
  se sortia i es pregunta: Grups amb el seu `potSortir()`, i Configuració i
  Configuració d'exàmens amb `tanca()` (exposen `teCanvis`).
- En entrar (galeta vigent, login o recàrrega), la data s'aplica de seguida i la
  pantalla i el diàleg quan se sap el rol: configuració, configuració
  d'exàmens, estadístiques i el planificador són només per als admins
  (`isSchedulerRoute` també ho exigeix); el menú, només al mòbil. El que no es
  permet no s'obre i l'adreça queda neta. En sortir es tanquen els diàlegs.
- Diàlegs de dins de les pantalles (`src/dialegsInterns.js`): cada pantalla
  registra els seus amb `useDialegsInterns` mentre és muntada (Substitucions: la
  fitxa d'absències, el PDF i els avisos del PDF; Vigilàncies: «Nova
  vigilància», el PDF, els avisos i el PDF d'interval; Grups: els reforços; el
  planificador: els seus formularis, els intents, les incompatibilitats i
  «Publica»). L'obert és `estatAdreca.intern`: no s'escriu a l'adreça, però
  `pasHistorial` el tracta com un diàleg més i l'entrada en guarda el nom
  (`history.state.intern`). «Enrere» el tanca com la creu i «Endavant» no el
  reobre (no se'n sap el context). Cap d'aquests diàlegs no té confirmació de
  canvis sense desar. Fora: les confirmacions (`ConfirmDialog`), el conflicte
  d'edició (no es pot tancar sense triar), els desplegables i panells, i els
  diàlegs de dins d'un altre diàleg (Configuració, Estadístiques...), que
  «Enrere» tanca amb el pare.
- Canvis sense desar: `composables/useConfirmaSortida.js` (la confirmació
  «Canvis sense desar / Sí, tanca», amb un `ConfirmDialog` de grup propi a
  App.vue, i l'avís del navegador abans de tancar o recarregar la pestanya).
  Grups té el seu diàleg propi (Desa / No desis / Cancel·la). El planificador es desa sol
  (`views/scheduler/useDesamentPlanificador.js`: una sola cua, només el que ha canviat) i només pregunta si no pot desar.
- Un centre sense cap horari: a un administrador se li obre l'assistent inicial (`AssistentInicial.vue`: horari, docents i
  activitats que cobreixen); la resta veu l'avís (`AvisSenseHorari.vue`).
- Servidor: Nginx (`try_files ... /index.html`) i `vite dev`/`preview` ja
  serveixen l'`index.html` per a qualsevol camí, també sota el `base`.

## Estils del frontend

- `temaPrimeVue.js`: preset del tema Lara de PrimeVue 4 (`@primeuix/themes`): el primari és la mateixa escala
  que `--principal-*`, els grisos són `gray` i hi ha les mides dels camps i dels botons; sense mode fosc.
  `primevueCa.js`: textos en català dels components.
- `capes.css`: ordre de les capes, `reset, primevue`. El reinici (`* { margin: 0; padding: 0 }`) va a `reset` i
  el tema a `primevue`; el CSS de l'aplicació, fora de capes, hi guanya per especificitat.
- `paleta.css`: els colors (escala `--principal-50…900`, la barra de dalt, fons, textos i vores).
- `mides.css`: escales de lletra (`--lletra-*`), radis (`--radi-*`) i espais (`--espai-*`).
- `puntsDeTall.js`: `TALL_MOBIL` (720) i `TALL_COMPACTE` (520) per al JS. Les `@media` del CSS fan servir els
  mateixos números i 1024 (dins de `@media` no hi val `var()`).
- `app.css`, a la `<style>` d'`App.vue` (després dels estils dels components): barra, pestanyes, diàlegs (a
  pantalla completa al mòbil) i desplegables de tota l'aplicació.
- `taules.css` (taules de dades), `desplegables.css` (llistes d'opcions compactes) i `perill.css` (botons que
  esborren), importats a `main.js`.
- Cada vista i component: `<style scoped>` o un `.css` propi importat amb scope. Un full sense scope
  (`SchedulerView.css`) posa les regles de noms genèrics sota l'arrel de la vista (`.scheduler-view`).

## Vista de substitucions

`SubstitucionsView.vue` coordina la data de treball, la generació, la taula i
els diàlegs. Els esdeveniments de navegació i `mostrarDialegPDF` (exposat a App)
es mantenen a la vista. Les responsabilitats extretes són:

| Peça | Responsabilitat |
| --- | --- |
| `composables/useDadesSubstitucions.js` | Horari, professors, absències i recompte de vigilàncies; càrrega atòmica amb disponibles, descart de respostes antigues i ordre recordat. |
| `composables/useEdicioSubstitucions.js` | Opcions estables per fila, canvi de substitut o comentari, trasllat confirmat i conflictes de concurrència. |
| `composables/useAbsenciesSubstitucions.js` | Professor, hores, rang de dates, desat i eliminació d'absències; sincronització del formulari amb el dia. |
| `composables/usePdfSubstitucions.js` | Preferències, validacions, reassignació i descàrrega amb el mateix ordre de la pantalla. |
| `components/substitucions/GestioAbsenciesSubstitucions.vue` | Panell d'absències teletransportat, focus del botó de tancar, camps, accions i estils. |
| `components/substitucions/PdfSubstitucionsDialogs.vue` | Diàlegs d'opcions i validació del PDF; models i esdeveniments cap a la vista. |
| `components/substitucions/OrdreGuardiesDialog.vue` | L'Ordre de guàrdies: activitats, ordre i professors que surten, exportació i, per a un admin, els valors per defecte. |

`TaulaSubstitucions` i `FilaSubstitucio` continuen gestionant la taula i les
accions tàctils; no hi ha cap format nou per al mòbil. Els composables criden
`api/` i reben refs i callbacks de coordinació; no en dupliquen l'estat.

## Vigilàncies i configuració d'exàmens

`VigilanciesView.vue` coordina la data, la càrrega de configuració i de files,
la taula existent i cinc composables: `usePdfVigilancies`,
`useDisponiblesVigilancies`, `useFiltresVigilancies`, `useEdicioVigilancies` i
`useAssignacioVigilancies`. Els diàlegs PDF i els avisos de titulars són a
`components/vigilancies/PdfVigilanciesDialogs.vue` i
`AvisosTitularsVigilancies.vue`. Els disponibles es guarden en una memòria per
consulta: primer la de la fila (amb els titulars) i, si no hi és, la genèrica
de l'hora.

`ConfiguracioExamensDialog.vue` conserva l'obertura, el tancament, les
pestanyes i la càrrega inicial en el mateix ordre. `useCatalegsExamens` gestiona
els catàlegs i els renoms; `useAssignacionsExamens`, les files, els filtres i
l'edició; `useImportacioExamens`, les propostes XML, la selecció, el CSV i els
resums; `useAfinitatsExamens`, la lectura i el desat d'afinitats. Les
assignacions són una ref compartida per l'edició i la propagació dels renoms.

El diàleg té set pestanyes: Importació (al mateix diàleg) i, a `components/examens/`, les altres sis (`NivellsExamens`,
`GrupsExamens`, `AssignaturesExamens`, `AulesExamens`, `AssignacionsExamens` i
`AfinitatsExamens`), els seus diàlegs d'alta, `EdicioCatalegsExamensDialogs`
(renom i dependències compartides) i `ImportacioExamensDialogs` (propostes i
resums). Els selectors CSS existents tenen una única font a
`configuracioExamens.css`, importada amb scope per les peces que la fan servir.

## Flux típic d'una petició

```
Navegador → Caddy ─┬─ /api/* → FastAPI: router → services → repositories → SQLite
                   │                     (els PDF: pdf/ → resposta amb el fitxer)
                   └─ /*     → Nginx: fitxers estàtics del frontend (Vue)
```

Sense Caddy (`docker-compose.local.yml`), el Nginx del frontend també passa
`/api/` al backend; en desenvolupament ho fa el proxy de Vite.

## Estructura d'un mòdul del backend

El backend s'organitza per mòduls de domini. Cada mòdul és una carpeta a
`backend/` amb aquests fitxers (només els que necessita):

| Fitxer | Què hi va |
|---|---|
| `router.py` | Només HTTP: rutes, paràmetres, status, galetes i la crida al servei. Cap consulta ni regla. |
| `schemas.py` | Models Pydantic d'entrada i de sortida; cada ruta declara el seu `response_model`. |
| `services.py` | Les regles de negoci, sense res d'HTTP: reben la sessió i les dades, retornen objectes o llancen errors del domini. |
| `repositories.py` | Totes les consultes a la BD del mòdul (cap `db.query` fora d'aquí). |
| `domain.py` | Objectes del domini del mòdul, si en té (a `auth/`: `Rol` i `UsuariActual`, l'usuari immutable que reben les rutes). |
| `dependencies.py` | Els `Depends` propis del mòdul, si en té. |
| `security.py` | Només a `auth/`: contrasenyes, testimonis JWT i galeta. |

Noms: els fitxers que fan un paper estàndard, en anglès; el domini (funcions,
classes i regles), en català: `autentica`, `canvia_contrasenya`,
`comprova_no_protegit`.

**Errors.** Un servei que troba una regla incomplerta llança un error de
`errors_domini.py`, segons la mena: `NoAutenticat` (401), `NoTrobat` (404),
`NoPermes` (403), `NoValid` (400) o `Conflicte` (409). Tots són
`ErrorDeDomini`, que no es llança directament i porta el missatge per a
l'usuari, un `codi` obligatori i uns `params` opcionals.
`errors_domini.py` no sap res d'HTTP: la taula categoria → status
(`STATUS_PER_CATEGORIA`) i l'únic gestor són a `errors_servidor.py`
(`registra_gestors_errors`), que respon `{"detail": "<missatge>", "codi":
"...", "params": {...}}`. La web tradueix el missatge pel codi
(`errors.<codi>`) i, als 401, en mira el codi per dir si la sessió s'ha tancat
(`sessio_tancada`) o ha caducat (`useAplicacio.js`; sense codi, pel text).

```python
# services.py
def canvia_contrasenya(db, current_user, actual, nova) -> User:
    user = _usuari_propi(db, current_user)          # NoTrobat / NoPermes
    if not verify_password(actual, user.password_hash):
        raise NoValid("Contrasenya actual incorrecta", codi="contrasenya_actual_incorrecta")
    ...

# router.py
user = services.canvia_contrasenya(db, current_user, payload.current_password, payload.new_password)
set_auth_cookie(response, testimoni_de_sessio(user, current_user.institucio))
```

La configuració d'autenticació és `config.auth.ConfigAuth`, una dataclass
immutable carregada i validada amb `carrega_config_auth(env)`. Els consumidors
fan servir `get_config_auth()`; els tests substitueixen aquest únic objecte
amb una configuració validada. `auth.security.get_auth_token` centralitza la
lectura del nom de galeta, també per a `main.py`.

Tots els mòduls segueixen aquesta estructura. Alguns detalls: `prioritats/`
exposa la càrrega a memòria de categories, pesos i «No substituir»
(`prioritats.memoria.carrega_prioritats`, independent d'auth i HTTP); `grups/`
té dos routers: `router` (`/api/grups/*`, per a qualsevol usuari, la gestió de
cada dia) i `router_admin` (només admins: `/api/grups-amagats` i
`/api/prioritats/activitats-alliberables`), i la reconciliació de substitucions
i cobertures després de cada canvi és a `services.py`; `absencia_coberta/`
(`/api/absencies-cobertes`) és el punt únic que treu l'absent de l'horari de
cada data; a `substitucions/`, el motor d'assignació és a `assignacio.py`, el
saldo que reparteix les substitucions, a `quota.py`, les
regles del dia (`DiaEscolar`) a `domain.py`, i les consultes i la presentació
del llistat a `consultes.py`; a `pdf/` (`/api/pdf/*` i `/api/informes/*`), les
rutes primes són a `router.py` i `informes.py`, els PDF del dia, de vigilàncies
i de l'interval a `generacio.py`, el de disponibles a `disponibles.py`, les
dades de cada informe a `services.py` i els renderitzadors amb ReportLab a
`engine.py`, `informe_direccio.py` i `informe_professors.py`; `ordre_guardies/`
(`/api/ordre-guardies`) prepara l’Ordre de guàrdies del dia i l’exporta en ODT
(odfdo), DOCX (python-docx) o HTML des de `render.py`.

`DiaEscolar.dia` és el `Dia` rebut; `nom_del_dia` és el nom del dia a l'XML.
L'horari es llegeix només des del `Dia`, amb càrrega diferida i errors
propagats en mode estricte. En aplicar una absència coberta, el mateix `Dia`
conserva la vista de l'horari amb els canvis pendents de la transacció.
`dates.py` ofereix `data_completa` i `data_compacta` per mostrar una `date`
o `datetime`; el dia de la setmana s'obté amb `weekday()`.

### Recomptes en un sol lloc

Què compta cada xifra és a `FUNCIONAMENT.md` (apartats 5 i 6). El càlcul és a
`recomptes/services.py`, i el fan servir els dos informes PDF
(`pdf/services.py`), la pantalla Estadístiques (`estadistiques/services.py`) i
el «(n/total)» del desplegable de substituts (`substitucions/consultes.py`,
amb `fetes_del_curs_per_substitut`):
- `substitucions_reals`: les files que es veuen a la pantalla Substitucions,
  amb la mateixa regla que la pantalla (`substitucions/visibilitat.py:
  es_visible_a_substitucions`), de tots els tipus; amb `hores`, només les
  d'aquestes franges (el filtre per hores d'Estadístiques).
- `absencies_i_serveis` (absències i cobertura) i `substitucions_fetes`
  (totes les files amb substitut, sense filtres i amb una consulta directa:
  la feina de cada professor).
- Un apartat per funció: `cobertura`, `resum`, `per_mes`,
  `professors_absencies`, `professors_substitucions`, `balanc_per_professor`,
  `per_dia_i_hora`, `per_grup`, `impacte_per_grup`, `dades_professors`,
  `vigilancies_per_resultat`; els empats dels rànquings, per ordre alfabètic
  natural (`per_comptador`).
- `franges_de_l_horari`: les franges de les versions de l'XML vigents a
  l'interval (unió pel nom).

La visibilitat carrega els alliberats amb
`AlliberatsDelDia.get_entre_dates` (`grups/lectures.py`): marques i canvis de període en
bloc, resolució comuna a `grups/alliberaments.py` i horari reutilitzat entre
canvis de versió (`horari.context.horaris_per_dates`), amb les absències cobertes
aplicades a cada data. La memòria d'aquesta operació s'acaba amb la petició.

La pantalla demana `GET /api/estadistiques/batch`: els cinc recomptes,
les franges i la llista de professors dels informes, amb un sol context
comú. Es conserven les rutes de detall de classes, de professor i de franges, que comparteixen els
càlculs purs.
El frontend comparteix peticions encara en curs i descarta respostes
antigues; els detalls i els PDF conserven les seves peticions.

Dos tests guardians (`tests/test_recomptes_un_sol_lloc.py`): la web i els
informes donen el mateix per al mateix interval, i ni `estadistiques/` ni
`pdf/services.py` i `pdf/informes.py` no compten pel seu compte (models de
substitucions, filtres o tipus de fila).

### Transaccions de substitucions

Cada acció de l'usuari que escriu substitucions és una sola transacció. Els
mètodes de mutació de `substitucions/repositories.py` fan `flush()` per obtenir
identificadors i detectar errors, però no fan `commit()`. El límit és al servei
que orquestra l'operació: generar, desar absències, assignar a mà i reassignar
confirmen només després d'actualitzar encadenades i cobertures.

Els consumidors externs conserven el mateix contracte: els serveis de
`vigilancies/`, `absencia_coberta/` i `grups/`, i la publicació del planificador (`planificador/publicacio.py`) reconcilien les
substitucions abans del seu únic `commit()`. Una excepció desfà tant el canvi
principal com els derivats; els errors interns arriben a la pantalla amb la
referència de `errors_servidor.py`.

«Reassigna» també: la reassignació bàsica i la millora segons les prioritats són
una sola transacció. Si qualsevol de les dues parts falla, es desfan tots els canvis.

## Desplegament

```
.env.example          ← plantilla variables d'entorn
docker-compose.yml.example ← plantilla Docker Compose
Caddyfile.example     ← plantilla reverse proxy (HTTPS automàtic)
backend/Dockerfile    ← imatge backend (UID/GID 10001:10001)
frontend/Dockerfile   ← imatge frontend (Nginx)
frontend/nginx.conf   ← config Nginx del frontend
scripts/setup-server.sh      ← configuració inicial del servidor
scripts/sync-server.sh.example ← sincronització codi al servidor
```

### Executable per a un sol ordinador

`executable/` empaqueta el backend i les pantalles amb PyInstaller (`gestor.spec`; a Windows, instal·lador amb
`windows.iss`). `gestor.py` engega el servidor a 127.0.0.1 amb un sol usuari, sense contrasenya, i obre el navegador.
Les pantalles es construeixen amb `VITE_PROGRAMA_LOCAL=1` (`src/programaLocal.js`): cada pestanya té un WebSocket obert
i, quan es tanca l'última, el programa s'atura al cap de 10 segons. `prova.py` engega l'executable i el comprova; el flux
«Executable» de GitHub ho fa a Windows i a Linux.

## Regles de funcionament

Les decisions de negoci viuen en un sol lloc i les fan servir totes les parts
(generació, assignació a mà, validacions del PDF i «Reassigna»):

- **Qui té classe a una hora** — `grups/disponibilitat.sense_classe`: un professor
  queda lliure si el grup de la seva classe és, exactament, un dels marcats
  sense classe aquella hora, o si ell mateix està alliberat (directament o per
  una activitat alliberada). Una agrupació («ESO1AB», «A,B») només queda lliure
  si es marca l'agrupació. Un examen o una fila de vigilància no l'alliberen
  mai, ni per a substitucions ni per a vigilàncies: l'alliberament per examen
  es marca a mà.
- **Quan un substitut ja no pot ser-ho** — `DiaEscolar.motius_substitut`: vigila
  un examen a aquella hora, està de baixa, és absent, hi té classe o ja no és a l'horari
  vigent.
- **Qui assigna substituts automàticament** — només els botons «Genera pendents» (omple les
  files pendents i deixa tal com estan les que ja tenen substitut), «Regenera
  tot» i «Reassigna» (validació del PDF). Els canvis del dia (grups i professors
  alliberats, estats per període, absències, baixes) no n'assignen cap: treuen
  els que ja no poden ser-ho i la fila queda pendent, amb un avís.
- **Noms** — `textos.py` (noms purs) i `noms.py` (API): un nom de professor, assignatura o aula és el text
  sense espais al principi ni al final, normalitzat en entrar (lectors de l'XML
  i API amb `NomNet`), amb tests guardians. El buit és vàlid; l'ordre és el de
  l'XML, que es desa tal com es puja. Les dades ja desades es migren amb
  `migracions/noms_nets.py` (fusiona només dins de la mateixa llista).
- **Usuaris** — `usuaris/services.py`: cap operació (desactivar, esborrar,
  treure el rol, canviar de centre) pot deixar un centre sense cap admin
  actiu, i ningú no es pot desactivar ni esborrar a si mateix. Els usuaris
  inicials només es creen en una instal·lació nova (`auth/services.py:
  crea_usuaris_inicials`, que en crea també el centre); el superadmin es
  recupera amb `ADMIN_PASSWORD_RECUPERACIO`.
- **Centres** — `centres/`: des de la web es creen, es reanomenen i
  s'activen o es desactiven (els usuaris no es toquen). Cap centre no es crea
  sol: una sessió d'un centre que no existeix rep un 409 (`get_current_user`),
  llevat de «sortir» i «canviar de centre». L'esborrat definitiu, només al
  servidor i amb còpia: `scripts/esborra_centre.py`.
- **Absència coberta** (abans «baixa») — `absencia_coberta/`: l'absent té les
  classes cobertes a l'XML. Durant el període, l'horari de cada data ja no el
  té (`sense_absents_coberts`, cridat des de `horari.context.get_horari`, per on passa
  `Dia`): ni substitueix, ni és substituït, ni vigila, ni surt com a
  disponible; ho vigila `tests/test_absencia_coberta_punt_unic.py`. En desar-la,
  d'avui endavant, se li esborren les absències i se'l treu de vigilant i de
  substitut (els dies passats no es toquen), i s'avisa si alguna classe seva
  no té cap altre professor a l'XML. El planificador no la té en compte; en
  publicar, el titular amb una absència coberta no vigila i se n'avisa.

- **Quin horari (XML) es fa servir** — cada versió de l'XML té una data
  d'inici i la de fi la calcula el backend (`XMLVersionRepository.encadena`).
  Substitucions, Vigilàncies, PDF i Configuració fan servir la data del
  calendari; el planificador, la primera data planificada (amb avís si l'horari
  canvia dins de les dates); la sincronització de professors actius, avui. Les
  rutes reben el `Dia` per dependència i no criden mai `get_horari` sense data
  (ho comprova `tests/test_horari_sempre_amb_data.py`).

## Generar les substitucions d'un dia

```
substitucions/router.py  POST /api/substitucions/{data}/generar
  └── substitucions/services.genera_substitucions   (un sol commit)
        └── substitucions/generacio.genera_substitucions_dia
              ├── DiaEscolar(db, dia)  absències, alliberats i vigilants de la BD
              ├── substitucions/assignacio   GestorSubstitucions.assignar_substitucions
              ├── _esborra             tot (menys vigilant absent) o només pendents
              ├── _desa_files_motor    cobertures de vigilància, files noves
              ├── _desa_hores_sense_substitucio
              ├── assignar_vigilancies_absents_pendents   i les seves encadenades
              └── _resum               assignades i pendents
```

## Tests

`backend/tests/`: més de 2.900 tests amb pytest, sobre institucions temporals amb
l'horari d'exemple (`data/exemple/teachers.xml`). La majoria passen per l'API
(com la pantalla) i comproven el que queda desat a la BD; els del motor i del
planificador fan servir dades simulades.

```bash
cd backend
pip install -r requirements-dev.txt
pytest tests/
```


### Fluxos de navegador (Playwright)

`frontend/e2e/` conté la configuració i 3 fitxers amb 8 fluxos amb Chromium.
`fluxos.spec.js` (5): sessió, canvi de dia (següent/anterior/calendari),
assignació de substitut i vigilant, descàrrega del PDF del dia, i l'adreça
(«Enrere» amb un diàleg obert, també la fitxa d'absències i el PDF de dins de
Substitucions, recàrrega i enllaç directe amb pantalla, data i diàleg).
`planificador.spec.js` (2): el desglossament del cost total (quantitat × pes =
punts) i les incidències i els informes d'«Analitzar» traduïts.
`planificadorCarrega.spec.js` (1): si la càrrega del planificador falla, no
es desa res i es pot tornar a carregar. Cada flux s’executa a 1440 × 900 i
a 390 × 844 amb tacte (16 casos). Cada flux entra de nou, i el backend només
deixa entrar 5 cops per minut a cada usuari: per això cada dispositiu té el seu
usuari a `fluxos.spec.js`, el planificador fa servir el de la preparació (com a
molt 2 proves) i la càrrega fallida en té un de propi; un flux més per usuari
necessitaria un altre usuari de prova o reaprofitar la sessió. Les
assignacions es comproven també per l’API i després de recarregar; `pdfinfo`
valida les pàgines del PDF descarregat.

Requisits: Python 3.13, Node 24 (o 22, a partir de la 22.13) i `pdfinfo` (`poppler-utils` a Debian/Ubuntu).
Des d’un clon, sense cap `.env` ni servidor arrencat:

```bash
python3 -m venv backend/venv
backend/venv/bin/pip install -r backend/requirements.txt -r backend/requirements-dev.txt
# Debian/Ubuntu: sudo apt-get install poppler-utils
cd frontend
npm ci
npx playwright install --with-deps chromium
npm run e2e
# Només un dispositiu o un flux:
npm run e2e -- --project=mobil
npm run e2e -- --grep 'canvi de dia'
# Contra el build de producció (vite build + vite preview), com la CI:
npm run e2e:build
```

`E2E_PYTHON` permet triar un altre intèrpret amb les dependències del backend.
`PLAYWRIGHT_BROWSERS_PATH`, si s’utilitza per instal·lar Chromium en una altra
carpeta, s’ha de conservar també en executar les proves.

Playwright arrenca i atura els serveis als ports locals 8765 i 5183; si ja
estan ocupats, falla i no reutilitza cap servidor. El backend té un `DATA_DIR`
nou a la carpeta temporal del sistema (`gestor-e2e-*`), credencials públiques
de prova a `entorn.js` i cap configuració d’autenticació heretada. El frontend
també desactiva la lectura de `.env`. La preparació puja exclusivament
`data/exemple/teachers.xml` i crea prioritats, nivell, absències i vigilàncies
per l’API. No depèn d’altres fitxers de `data/`.
Les dades temporals queden al sistema temporal per poder inspeccionar una
fallada; cada execució en crea de noves. Les dates del navegador són fixes i
cada dispositiu treballa en dies diferents.

Les proves esperen la pantalla i les respostes HTTP, sense pauses fixes ni
classes CSS de PrimeVue. Els botons d’icona de la capçalera s’acoten pel rol
`banner` i l’ordre de navegació; la resta fa servir rols i noms accessibles.

Les captures i traces de fallada són a `frontend/test-results/`, i l’informe
HTML a `frontend/playwright-report/` (tots dos fora de git). Per obrir-los:

```bash
cd frontend
npx playwright show-report
npx playwright show-trace test-results/<cas>/trace.zip
```

Executeu els e2e i les suites en sèrie.

El job `e2e` de `.github/workflows/ci.yml` s’executa a cada push i pull
request, després dels jobs `backend` i `frontend`. Instal·la Python 3.13,
Node 24, `poppler-utils` i només Chromium amb les dependències del sistema;
la cache del navegador està vinculada al sistema, l’arquitectura i el
`package-lock.json`. Playwright arrenca tots dos serveis; a la CI el frontend
és el build de producció (`npm run e2e:build`: `vite build` a
`frontend/dist-e2e/`, fora de git, i `vite preview` al mateix port 5183 amb el
mateix proxy), no el servidor de desenvolupament. Si falla, es desa
`playwright-fallada` amb `test-results/` i `playwright-report/` durant set
dies. El resum de GitHub Actions registra tant el temps de les proves
(serveis inclosos) com el del job complet, amb la preparació.

El job `auditoria` passa `pip-audit` sobre `backend/requirements*.txt` i
`npm audit --omit=dev --audit-level=high` al frontend. Les vulnerabilitats ja
conegudes i justificades, si n'hi ha, són a `backend/pip-audit-excepcions.txt`
(un identificador per línia, amb el motiu): surten al resum i com a avís, però
no fan fallar el job; qualsevol altra, sí.


Conflictes de vigilàncies: `vigilancies/analisi.py` conté l’anàlisi pura
`analitza_vigilancies(DiaEscolar)` i la selecció per files. Es publica amb
`ProblemaVigilancia` a `GET /api/vigilancies/{data}/analisi` i a la revisió
PDF (`problemes_vigilancies`). `pdf/generacio.py` injecta els missatges als
renderitzadors, també per dia als intervals, excloent la gravetat `informacio`;
`pdf/engine.py` només imprimeix. Els composables PDF separen els informatius
dels avisos i `InformatiusPdf.vue` els presenta plegats als dos diàlegs.
La pantalla carrega l’anàlisi amb les files i descarta respostes antigues.
