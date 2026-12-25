// Lògica de la llista «Docents del gestor» (DocentsDelGestor.vue)

export const senseAccents = (text) => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()

// Els espais inicials del nom (a FET distingeixen secundària de primària) es
// mostren com a sagnat visible: nbsp, perquè l'HTML no els col·lapsi.
export const indentaEspaisInicials = ({ nom, nom_cru }) =>
  '\u00A0'.repeat(nom_cru.length - nom_cru.trimStart().length) + nom

// Els que queden fora després de triar: els desmarcats i els que ja hi eren i no
// surten a la llista (d'un altre horari), que no s'han de tornar a posar sols
export const foraDespresDeTriar = (fora, files) => {
  const mostrats = new Set(files.map(({ nom }) => nom))
  return [...fora.filter((nom) => !mostrats.has(nom)), ...files.filter(({ surt }) => !surt).map(({ nom }) => nom)]
}

// Els de l'horari de la data i, al final, els que només són a un de futur (amb `des_de`)
export const docentsDeLaResposta = ({ professors_ordenats = [], professors_futurs = [] }) => [...professors_ordenats, ...professors_futurs]

// Una fila per docent, en l'ordre de l'horari, amb si surt al gestor
export const filesDeDocents = (docents, fora) => docents.map((docent) => ({
  nom: docent.nom,
  etiqueta: indentaEspaisInicials(docent),
  surt: !fora.includes(docent.nom),
  desDe: docent.des_de
}))
