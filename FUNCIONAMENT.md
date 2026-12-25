# Com funciona l'aplicació i com es compta cada cosa

Esquema del domini: d'on surt cada dada, quines files de substitució hi ha i què
compta cada pantalla, PDF i informe. Les regles detallades són a
`ARQUITECTURA.md` («Regles de funcionament»); aquí només el mapa. Si una regla canvia, canvia aquí també.

## 1. Les entrades

| Dada | Qui la posa | On és |
|---|---|---|
| Horari (XML de FET, o el `.fet` amb totes les activitats fixades, que es converteix en pujar-lo; per versions amb data d'inici; cada dia de l'XML es reconeix pel nom sencer, en gairebé qualsevol idioma, i un dia de la setmana que l'XML no té és un dia sense classes; per posició, només si no se'n reconeix cap nom) | admin | `xml_versions`, `Dia` en tria la vigent de cada data |
| Docents del gestor: es desen els que no hi surten, els mateixos per a tots els horaris; en pujar-ne un, es pregunta pels noms nous. No se'n pot treure cap amb absències, substitucions o vigilàncies d'avui endavant | admin | `configuracio` (`docents_fora`) |
| Absències del dia (professor, hores, absència o servei) | user | files de `substitucions` |
| Absència coberta (abans «baixa»): professor i període amb el substitut ja a l'XML, sense cap motiu | admin | `professors_baixa` |
| Grups, professors i activitats alliberats d'un dia o d'un període | user | `grups_alliberats`, `alliberaments_periode` |
| Activitats alliberables (quines es poden alliberar) | admin | `configuracio` |
| «No substituir»: activitats que no cal cobrir (buit = hora sense activitat; es posa sola amb el primer horari del centre, i es pot treure), cadascuna amb el seu període de vigència | admin | `no_substituir` |
| Prioritats: activitats de qui pot anar a substituir, per categoria i pes | admin | `categories_prioritat` (ordre i activa) i `assignatures_prioritat` (activitat, categoria i pes) |
| Vigilàncies d'examen del dia (a mà o publicades pel planificador) | user | `vigilancies` |

## 2. El dia: qui hi és i qui té classe

```
XML vigent aquella data ──► Dia / DiaEscolar
                              │
   absència coberta ─────────►├─ l'absent desapareix de l'horari (no és res: ni
                              │  substituït, ni substitut, ni vigilant, ni disponible)
   grups / professors ───────►├─ sense_classe(): el professor queda lliure
   alliberats                 │  (només controls manuals; un examen mai no allibera)
   No substituir ────────────►└─ aquelles activitats no generen res a cobrir
   (el vigent aquella data)
```

Les classes dels grups amagats (Configuració > Grups i Abreviatures) també queden fora:
no generen cap fila a cobrir.

### «No substituir» té vigència per dates

Cada entrada de «No substituir» val d'una data a una altra (`vigent_des_de` i
`vigent_fins_a`, totes dues incloses; buida = sense límit). Cada dia fa servir
la llista vigent **aquell dia**, també als dies passats:
- **Afegir** una activitat crea una entrada nova que val des de la data triada a
  Prioritats (per defecte, avui). **Treure-la** no l'esborra: a l'entrada que
  val la data triada hi posa la data de fi (el dia abans). Les altres entrades de
  l'activitat (p. ex. un període programat per més endavant) no es toquen.
  Tornar-la a afegir en crea una altra. Les entrades d'una mateixa activitat no
  se solapen (409, amb la data d'inici del període que ja hi ha). Treure una
  entrada des del dia que comença l'anul·la (no ha valgut cap dia): és el que fa
  la creu de les etiquetes «(des del ...)».
- «Avui» és sempre el d'Europe/Madrid (`backend/rellotge.py`), encara que el
  servidor vagi en UTC.
- Per tant, un canvi d'avui **no toca els dies d'abans**: ni les files que es veuen
  a Substitucions aquells dies, ni les absències, els serveis, les hores a cobrir
  i les cobertes dels recomptes i informes. Triar a propòsit una data passada sí
  que canvia aquell interval; la pantalla ho avisa.
- Les entrades d'abans d'aquesta regla (migració 0004) valen des de sempre: les
  xifres no han canviat en migrar.
- Quina llista fa servir cadascú: la generació, la pantalla, el PDF i les
  encadenades d'un dia, la d'aquell dia; els recomptes i els informes d'un
  interval, la de la data de cada fila; el planificador d'exàmens, la de la data
  del seu horari (la primera data planificada o, sense dates, avui).
- A Prioritats es veuen les vigents avui i, al costat, la data de les que
  acaben més endavant («fins al ...») i les que encara no han començat («des del
  ...»).

## 3. Els tipus de fila de substitució (`tipus_absencia`)

Una fila = una hora d'un professor que algú ha de cobrir.

| Tipus | Què és | Qui la crea | Compta com a absència? |
|---|---|---|---|
| `ABSENCIA` | La classe d'un professor absent | En marcar l'absència | Sí (absència) |
| `SERVEI` | La classe d'un professor fora per servei (sortida, formació…) | En marcar-la com a servei | Sí (servei) |
| `VIGILANCIA_ABSENT` | La vigilància d'examen d'un vigilant absent | Automàtica, en marcar l'absència o en canviar les vigilàncies o els alliberats | No: la mateixa hora ja compta per la seva fila de classe |
| `VIGILANCIA` | La classe d'un vigilant present que a aquella hora vigila un examen | Generació, i en canviar les vigilàncies, les absències o els alliberats | No (el professor no falta) |
| `ENCADENADA` | L'activitat que deixa el substitut (és a prioritats i no a «No substituir») | Generació i tria a mà; un sol nivell | No (el professor no falta) |

Regles que hi intervenen:
- Si el vigilant és absent, la seva classe és `ABSENCIA` i l'examen, `VIGILANCIA_ABSENT`;
  `VIGILANCIA` només existeix si el vigilant és present. En marcar o treure l'absència,
  la mateixa fila canvia de tipus i conserva el substitut.
- L'hora d'absència compta **un sol cop** encara que hi hagi classe i vigilància.
- La vigilància **no compta mai com a absència** del vigilant: si falta, només li compta
  la classe que tenia a aquella hora (si l'havia de fer i s'havia de cobrir). Exemple:
  A vigila un examen a l'hora en què tenia classe.

| Cas | Files a Substitucions | Absència d'A | Substitució feta | Vigilància feta |
|---|---|---|---|---|
| A hi és; B li cobreix la classe | `VIGILANCIA` (la classe d'A, amb B) | 0 | B | A |
| A falta; B li cobreix la classe i C, l'examen | `ABSENCIA` (la classe, amb B) i `VIGILANCIA_ABSENT` (l'examen, amb C) | 1 (la classe) | B i C | ningú (l'examen surt cobert pel substitut) |
| A falta; B li cobreix la classe i a Vigilàncies es posa D de vigilant | `ABSENCIA` (la classe, amb B) | 1 (la classe) | B | D |
| A falta i a aquella hora només tenia la vigilància (sense classe, alliberada o de «No substituir») | `VIGILANCIA_ABSENT` (amb C), o cap fila si es posa D a Vigilàncies | 0 | C, o ningú | ningú, o D |

  Les xifres d'A no depenen del camí triat (substitut a la vigilància o un altre vigilant):
  la vigilància la fa un altre igualment. Si D tenia classe a aquella hora, se'n crea la seva
  `VIGILANCIA` i qui la cobreix en suma una de feta.

Les encadenades són **d’un sol nivell**. Si qui cobreix una `ENCADENADA`
deixa una altra activitat de prioritats que no és a «No substituir», es mostra
l’avís «L'encadenada de les 10:00 la cobreix Prof X, que deixa sense cobrir
<activitat>» a Substitucions i a la revisió prèvia del seu PDF (ca/es/en/it).
No es crea cap altra encadenada ni es canvien els recomptes o el PDF imprès.
La regla és `substitucions/encadenades.py:avisos_encadenades`; la pantalla
consumeix `avisos_encadenades` de la mateixa revisió que usa el diàleg PDF.
L’avís es recalcula en carregar el dia o després de canviar el substitut.

## 4. El flux d'un dia

```
marcar absències ──► files ABSENCIA/SERVEI (+ VIGILANCIA_ABSENT)
                         │
«Genera pendents» / «Regenera tot» ──► motor (assignacio.py) tria substituts
                         │               per prioritats; crea VIGILANCIA i ENCADENADA
canvis del dia (alliberats, absències, absència coberta, vigilàncies)
                         └─► NO assignen: treuen els substituts que ja no valen
                             (motius_substitut) i la fila queda pendent amb avís;
                             refan les VIGILANCIA i VIGILANCIA_ABSENT d'aquella hora,
                             que també poden quedar pendents
```

### Com es tria el substitut

A cada franja, entre el professorat disponible de la categoria que toca, la fa qui ha
fet menys substitucions de les que li corresponien segons el pes de la guàrdia i les
vegades que realment hi podia optar. Durant una baixa no se t'acumulen torns per
recuperar.

1. **Categoria.** Guanya la categoria activa de Prioritats de més prioritat que
   té algun candidat lliure a aquella hora (no absent, no vigilant, no ocupat).
2. **Saldo per franja.** Cada data i hora amb alguna substitució coberta guarda qui hi
   podia optar (els disponibles de l'horari, fora absents i vigilants). Les k
   substitucions d'aquella hora es reparteixen entre els candidats de cada categoria
   segons el pes de l'activitat (sense pes, o amb pes zero o negatiu, 1; cap part
   passa d'1): és la **part** de cadascun. A cada franja (dia de la setmana i hora) i
   categoria, saldo = parts − fetes, del curs del dia (fora de tot curs definit, els
   dos últims anys); a cada curs nou torna a començar. Surt el de saldo més alt després
   de sumar-hi la part d'avui.
3. **Empats**: qui fa més temps que no ha cobert la franja, el saldo de totes les
   franges i, al final, l'atzar amb probabilitat proporcional al pes.

Amb pesos 3-3-1 i tots lliures, cada 7 substitucions d'una franja surten exactament 3,
3 i 1, i cap saldo no passa d'1. Les substitucions d'una mateixa hora es trien alhora
(les k de saldo més alt); si la categoria no en té prou, la resta passa a la següent.
Compten igual les del motor i les fetes a mà, també dels dies futurs ja generats,
excepte les del dia que es genera; qui la fa a mà sense haver estat candidat no toca
cap saldo. Regenerar un dia dona el mateix resultat, llevat dels empats.

Els dies d'abans d'adoptar aquesta regla tenen els candidats reconstruïts amb l'horari
de cada dia (`scripts.quota_inicial`); el saldo que en surt es talla a ±1, perquè el
canvi no faci que algú en rebi moltes de seguides. Al superadmin, l'Ordre de guàrdies li pot mostrar, a
cada nom, les fetes i la part de tot el curs (sense tallar), per activitat, i els que ja no hi
són.

## 5. Què compta cada sortida

**Quines files es veuen a la pantalla Substitucions** ho decideix una sola regla
(`substitucions/visibilitat.py`), que fan servir la pantalla i els recomptes:
- Les `VIGILANCIA_ABSENT` es veuen sempre (vegeu més avall per què).
- Les altres no es veuen si l'activitat és a «No substituir», tingui grup o no.
- Tampoc no es veuen si el professor està alliberat aquella hora (`sense_classe`: el
  grup sense classe o ell alliberat, també a les files sense grup).

Les files sense assignatura (hores sense activitat) no tenen cap condició especial: el
nom buit és un nom més de «No substituir» (regla dels noms, `nom_net`), i per això queden
amagades. Si un centre no té el buit a «No substituir», es veuen i compten: és la seva
configuració.

Les VIGILANCIA_ABSENT es veuen sempre a la pantalla Substitucions: no són una hora de
l'horari del professor, sinó un tipus de fila que crea el programa quan falta un vigilant
d'examen («VIGILÀNCIA» a la columna Assignatura n'és només l'etiqueta). «No substituir»
decideix quines hores de l'horari cal cobrir, i per això no s'hi aplica.

Les **absències i la cobertura** compten el que es veu a la pantalla Substitucions. Les
**substitucions fetes** compten totes les files amb substitut, sense cap filtre: si té
substitut, algú hi ha anat.

| | ABSENCIA | SERVEI | VIGILANCIA_ABSENT | VIGILANCIA | ENCADENADA |
|---|---|---|---|---|---|
| Pantalla Substitucions i PDF del dia | si es veu | si es veu | sempre | si es veu | si es veu (sota la seva) |
| **Absències i serveis**: informe de direcció, informe per professor; Estadístiques (per professor, top d'absents, classes, detall) | absència | servei | — | — | — |
| **Cobertura** (a cobrir, cobertes, %): portada, per mes, dia × hora i grups; Estadístiques (resum, temporals, classes) | sí | sí | — | — | — |
| **Substitucions fetes** (amb substitut, sense filtres): PDF de direcció (rànquing, professor × mes), PDF per professor; Estadístiques (top de substituts, taula per professor i balanç, detall, franges); «(n/total)» del desplegable de substituts | sí | sí | sí | sí | sí |
| **Vigilàncies cobertes** (Estadístiques, apartat propi, per resultat) | — | — | la vigilància és coberta si té un substitut compatible (grup i aula) que no falta | — | — |
| **Vigilàncies fetes per professor** (Estadístiques) | — | — | — (el substitut ho té a les substitucions fetes) | — | — |

Les **substitucions fetes no són la cobertura**. La cobertura diu quantes absències i
serveis tenen substitut. Les fetes compten totes les files amb substitut, perquè mesuren
la feina de cada professor. Per això la suma de fetes pot ser més gran que les cobertes:
qui cobreix l'encadenada que deixa un substitut també en fa una. Les etiquetes de les
taules ho han de deixar clar.

Les vigilàncies d'examen es compten **per resultat**: una vigilància és coberta si hi va
el vigilant (assignat i no falta) o si té una fila de vigilant absent compatible (grup
i aula) amb un substitut que no falta a aquella hora, perquè l'examen ha quedat
vigilat; si no, és descoberta. Les **vigilàncies fetes per
professor** són només les de la pantalla Vigilàncies: el vigilant assignat que no falta.
Cada feina es compta en un sol lloc, segons la pantalla on surt: qui cobreix una
vigilància de vigilant absent des de Substitucions ho té a les substitucions fetes, no
a les vigilàncies fetes. L'informe no mostra les vigilàncies.

Al PDF de direcció, la columna «Total incid.» de l'evolució mensual (absències + serveis), la cobertura de cada mes,
la fila TOTAL i la portada fan la mateixa fórmula (cobertes / absències + serveis).

Cap franja té un tracte especial: una hora de pati compta com qualsevol altra. A
Estadístiques, un filtre per hores refà tots els recomptes amb les franges triades. Les
franges surten de l'horari, no del codi: la unió, pel nom, de les franges de les versions
de l'horari vigents a l'interval. Els informes PDF que es generen des d'Estadístiques
fan servir el mateix filtre, i la capçalera diu quines hores s'han triat. La targeta
«Absències cobertes» del PDF de direcció no hi entra: compta períodes, no hores.

Ordre: els rànquings van per comptador i els empats, per ordre alfabètic natural
(`noms.ordre_alfabetic`), a la web i al PDF; els selectors de professor, alfabètics.

**L'Ordre de guàrdies** (pantalla Substitucions) és la taula de la setmana de la data triada:
a cada franja, els professors que tenen a l'horari una activitat de Prioritats sense grup.
Les activitats van en l'ordre de Prioritats (categoria) i, dins de cada categoria, en l'ordre
de les fletxes (qualsevol usuari el pot canviar per exportar; un admin el desa com a valor per
defecte); les que no tenen posició, per pes de més a menys i, amb el mateix pes, pel nom. Els professors de cada activitat, per ordre alfabètic. Les
activitats sense cap hora a la setmana no hi surten (el diàleg diu quantes n'hi ha). Fa servir
l'horari de la data, només amb els «Docents del gestor» i sense les absències cobertes. Les
activitats i els professors que hi surten, i l'abreviatura de cada activitat, es trien al
diàleg; els valors per defecte els desa un admin. S'exporta en ODT, DOCX (horitzontal o
vertical, a tria en exportar) o HTML. A tria, al costat de cada nom, les substitucions fetes a
aquella franja amb aquella activitat i en tot el curs («(2/17)»). Si l'horari canvia i on tenia A
ara té G, les fetes amb A no passen a G (el desplegable de substituts sí que les suma totes a la
franja). Al superadmin, «ja no hi són» les mostra al final de la franja, amb l'activitat d'abans,
encara que l'horari ja no tingui aquella activitat ni aquella hora; amb totes les activitats i
professors triats, les línies sumen totes les fetes del curs. Els que hi podien optar i no n'han
fet cap hi surten només amb «el que tocava». «–»: triat a mà, sense cap activitat de guàrdia.
No compta en cap recompte.

## 6. Criteris dels recomptes

Un vigilant que falta es pot resoldre de dues maneres: reassignant la vigilància
(pantalla Vigilàncies, sense cap substitució) o posant substitut a la fila
`VIGILANCIA_ABSENT`. Perquè les xifres no depenguin del camí, n'hi ha dues de diferents:
- **Absències i cobertura**: el que es veu a la pantalla Substitucions (la regla de
  l'apartat 5), i d'això només les hores marcades com a absència o servei
  (`ABSENCIA` i `SERVEI`). Cobertura = d'aquestes absències i serveis, quantes tenen
  substitut. Cap altre tipus no hi compta, ni a dalt ni a baix: la vigilància de
  vigilant absent no és una absència més (la mateixa hora ja compta per la seva fila de
  classe), i a les encadenades i les vigilàncies no falta ningú.
- **Absències**: compten les hores que s'han hagut de cobrir, no l'assistència del
  professor. Si falta a una activitat de «No substituir» (p. ex. una guàrdia que no es
  cobreix), aquella hora no compta; si l'activitat s'ha de cobrir, compta com una classe.
- **Substitucions fetes**: la feina de cada professor. Les files amb substitut, de
  qualsevol tipus (també `ENCADENADA`, `VIGILANCIA` i `VIGILANCIA_ABSENT`), sense els
  filtres de «No substituir» ni d'alliberats: si té substitut, algú hi ha anat. Qui
  cobreix una absència en fa una, i qui cobreix l'encadenada que deixa també. El
  «(n/total)» del desplegable de substituts compta les mateixes, les del curs: n, a
  aquell dia de la setmana i hora; total, al curs (fora de tot curs definit, tot l'històric).
- Una vigilància d'un absent resolta canviant el vigilant a Vigilàncies no surt a
  Substitucions i, per tant, no compta com a substitució feta (sí a l'apartat de
  vigilàncies: hi va el vigilant nou). És coherent: les fetes compten les files de
  Substitucions. Les xifres de l'absent són les mateixes pels dos camins (taula de l'apartat 3).
- **Balanç** per professor = substitucions fetes − absències (els serveis no resten,
  són feina per al centre). Sense categories normal/pati/altres ni ràtio.
- **Vigilàncies**: apartat propi, comptat per resultat (apartat 5). Coberta = hi va el
  vigilant, o una fila de vigilant absent compatible té un substitut que no falta; si no,
  descoberta.
- **Cada feina, en un sol lloc**, segons la pantalla on surt: les vigilàncies fetes per
  professor són les de la pantalla Vigilàncies (el vigilant assignat que no falta); qui
  cobreix una vigilància de vigilant absent des de Substitucions ho té a les
  substitucions fetes, no a les vigilàncies fetes.
- Els filtres («No substituir» i alliberats) són els de la pantalla Substitucions, i
  només valen per a les absències i la cobertura; les substitucions fetes no en tenen.
  «No substituir» és el vigent a la data de cada fila (apartat 2), de manera que
  afegir o treure una activitat avui no canvia les xifres dels dies passats.
- A Prioritats, en afegir a «No substituir» una activitat que a l'horari vigent té grup,
  la pantalla avisa (sense impedir desar-la) que aquell grup quedarà sense professor quan
  qui la fa falti, perquè l'hora no sortirà a Substitucions.
- Els recomptes de la web i dels informes surten d'un sol lloc compartit i donen el
  mateix per al mateix interval.

## 7. On s'apliquen

Els criteris dels apartats 5 i 6 s'apliquen a la pantalla Estadístiques i als dos
informes PDF, amb els recomptes al mòdul comú `recomptes/` (vegeu `ARQUITECTURA.md`).
El filtre per hores també s'aplica als informes PDF. La regla de quines files es veuen
a Substitucions (apartat 5) la calcula el backend, i la fan servir la pantalla i els
recomptes.

## Esborrar dades i noms

A Configuració → Gestió de dades (`dades/`, només admin). Res surt marcat; només s'esborra el que es tria i no es pot desfer.

| Què es fa | Què passa amb les dades | Què passa amb les estadístiques |
|---|---|---|
| **Reanomenar** un docent | Tots els registres es conserven, amb el nom nou | No canvien |
| **Esborrar** un docent | Se'n van les seves absències i preferències. On era substitut, vigilant o titular, la fila es queda sense nom | Canvien |
| Esborrar **per dates** | Se'n van les coses i els horaris marcats de l'interval; mai l'horari vigent avui ni un que cobreixi dies de fora | Les d'aquells dies desapareixen |
| Esborrar una **versió de l'XML** | Els docents sense cap registre que no són a cap altre XML se'n van sols. Si algun en té, es pregunta si també s'esborra | Només canvien si es diu que sí |

- Només es poden reanomenar o esborrar els docents que no són a l'horari d'avui ni a cap de futur: els altres hi tornarien a sortir.
- Si el docent és a l'últim horari desat del planificador, aquell horari s'esborra sencer.
- Els XML antics i les observacions escrites a mà conserven els noms.

## Alliberament per a vigilàncies

Només alliberen els controls manuals: grup sense classe, professor alliberat
o activitat alliberable de Prioritats, segons el seu estat (incloses les
alliberades fins que tinguin alumnes). Mai no es dedueix d’un examen ni
d’una fila de vigilància. La regla és la mateixa al selector, a l’assignació
automàtica i a la revisió del PDF.

## Conflictes de vigilàncies

`vigilancies/analisi.py:analitza_vigilancies` analitza el dia complet sense
escriure-hi res. Retorna problemes amb tipus estable, gravetat (`important`,
`avis`, `informacio`), hora, identificadors de files, professor, grup, aula,
cobertura efectiva i missatge traduït. Pantalla, revisió prèvia i els dos
PDF que inclouen vigilàncies fan servir aquests mateixos problemes. En filtrar
nivells es conserven els conflictes amb files d’altres nivells si afecten la
tria. Els avisos de l’interval es calculen per dia amb la mateixa funció.
L’alliberament d’un vigilant no genera cap problema informatiu. Als dos
diàlegs previs del PDF, els informatius es mostren plegats dins de
«Mostra'n N d'informatius»,
amb el recompte complet i sense límit. S'hi pot continuar sense confirmar.
Els dos PDF diaris amb vigilàncies i el d'interval només imprimeixen els
problemes importants i els avisos; mai els informatius. L'interval es
continua descarregant directament, sense diàleg de revisió prèvia.

Una fila de cobertura buida no cobreix la classe. El substitut de classe ha
de ser present, sense classe pendent i sense una altra feina simultània.
Si el vigilant és absent, s’identifica qui el cobreix i també se’n revisa la
disponibilitat. Si falta l’horari, s’avisa que la revisió és incompleta i
les absències es continuen comprovant per hora. Desar continua permès.

Als PDF diaris, imprimir amb problemes importants requereix marcar la
confirmació explícita del diàleg. La confirmació es reinicia en cada revisió
i cancel·lació; els avisos i la informació no l’exigeixen. L’interval
continua descarregant directament amb els importants i avisos impresos.
