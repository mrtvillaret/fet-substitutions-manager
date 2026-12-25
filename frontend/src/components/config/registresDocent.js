// Què hi ha desat d'un docent, en paraules: «3 absències, 1 vigilància (02/03/2026 – 10/04/2026)».
// L'ordre i les claus són els del backend (dades/repositories.ON_SURT_EL_NOM).
import { dataAmbAny } from '../../dates.js'

export const textDeRegistres = ({ registres, inici, final }, t) => {
  const parts = Object.entries(registres).map(([clau, n]) => t(`config.dataManagement.records.${clau}`, { n }, n))
  if (!parts.length) return t('config.dataManagement.noRecords')
  const dates = inici && [...new Set([inici, final])].map(dataAmbAny).join(' – ')
  return parts.join(', ') + (dates ? ` (${dates})` : '')
}

// El primer «Ex-docent N» lliure, i els següents: un per a cada nom
export const nomsAnonims = (noms, existents) => {
  const usats = existents.map(nom => Number(/^Ex-docent (\d+)$/i.exec(nom)?.[1] ?? 0))
  const primer = Math.max(0, ...usats) + 1
  return noms.map((nom, i) => ({ nom, nou: `Ex-docent ${primer + i}` }))
}
