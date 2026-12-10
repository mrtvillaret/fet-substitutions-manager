import { NOMS_DIES_BACKEND, localizeBackendDayName } from '../../dates.js'

// Es fa servir també fora del planificador: és a src/dates.js
export { localizeBackendDayName }

export const getExamsUnics = (examens) => {
  const vistos = new Set()
  return (examens || []).filter((exam) => {
    const clau = `${exam.assignatura}_${exam.titular}`
    if (vistos.has(clau)) return false
    vistos.add(clau)
    return true
  })
}

// L'ordre dels nivells a tot el planificador és el de la Configuració d'exàmens (`ordre`,
// la llista config.nivells). Un nivell que no hi és, al final.
export const comparaSegonsOrdre = (ordre = []) => {
  const posicio = (nivell) => {
    const i = ordre.indexOf(nivell)
    return i === -1 ? ordre.length : i
  }
  return (a, b) => posicio(a) - posicio(b)
}

// Un dia del límit per professor: un nom de dia («Dilluns», tots els dilluns) o una data
// («2027-03-01» → «Dilluns 01/03»), amb el nom traduït.
export const etiquetaDiaRestringit = (dia, t) => {
  const m = String(dia || '').match(/^(\d{4})-(\d{2})-(\d{2})$/)
  if (!m) return localizeBackendDayName(dia, t)
  const nom = NOMS_DIES_BACKEND[new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3])).getDay()]
  return localizeBackendDayName(`${nom} ${m[3]}/${m[2]}`, t)
}
