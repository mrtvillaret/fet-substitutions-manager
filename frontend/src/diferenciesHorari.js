// Els textos de les diferències d'un horari nou amb el que substitueix
// (backend: horari/diferencies.py; arriben a la resposta de la pujada).

// En l'ordre del backend (diferencies.CANVIS)
const CANVIS = [
  'professor_afegit', 'professor_retirat', 'dia_afegit', 'dia_tret', 'hora_afegida', 'hora_treta',
  'activitat_nova', 'activitat_treta', 'activitat_canviada'
]

// «12 canvis: 2 professors nous, 10 activitats canviades»
export const resumDiferencies = (recomptes, t) => {
  const parts = CANVIS
    .filter(canvi => recomptes[canvi] > 0)
    .map(canvi => t(`config.system.diferencies.recomptes.${canvi}`, { count: recomptes[canvi] }, recomptes[canvi]))
  return t('config.system.diferencies.resum', { total: t('config.system.diferencies.total', { count: recomptes.total }, recomptes.total), detall: parts.join(', ') })
}

const textActivitat = (activitat) => activitat ? [activitat.assignatura, activitat.grup, activitat.aula].filter(Boolean).join(' · ') : ''

// «Dilluns 09:00 · Prof 1: Activitat canviada (E.F. · 3-ESO-A → Mates · 3-ESO-A)»
export const textDiferencia = (diferencia, t) => {
  const on = [[diferencia.dia, diferencia.hora].filter(Boolean).join(' '), diferencia.professor].filter(Boolean).join(' · ')
  const abans = textActivitat(diferencia.abans)
  const despres = textActivitat(diferencia.despres)
  const canvi = abans || despres ? ` (${[abans, despres].filter(Boolean).join(' → ')})` : ''
  return `${on}: ${t(`config.system.diferencies.canvis.${diferencia.canvi}`)}${canvi}`
}

// El nom del fitxer, el mateix que dona el backend
export const nomCsvDiferencies = (dataInici) => `horari-diferencies-${dataInici}.csv`
