// El text i el color de les opcions dels desplegables de vigilants
// (vigilancies/services.py, _disponibles_de) i de substituts
// (substitucions/consultes.py, disponibles). El backend en dona les dades i
// l'ordre; el text es munta aquí, en l'idioma de la pantalla.

const EMOJI_VIGILANT = {
  'DE BAIXA': '🏥', ABSENT: '⚠️', ALLIBERAT: '✅', DISPONIBLE: '🟢', CLASSE: '🔴', LLIURE: '⚪'
}
const COLOR_VIGILANT = {
  'DE BAIXA': 'var(--vigilant-baixa)',
  ABSENT: 'var(--vigilant-absent)',
  ALLIBERAT: 'var(--vigilant-alliberat)',
  DISPONIBLE: 'var(--vigilant-disponible)',
  CLASSE: 'var(--vigilant-classe)',
  LLIURE: 'var(--vigilant-lliure)'
}
// Qui fa classe o no hi és no canvia de color per ser titular o estar ocupat
const NO_DISPONIBLE = new Set(['CLASSE', 'ABSENT', 'DE BAIXA'])


export const COLOR_OPCIO_BUIDA = 'var(--opcio-buida)'

// El tipus d'absència traduït (ABSENCIA → «Absència»); un codi sense traducció, tal qual
const tipusAbsencia = (codi, t) => t(`stats.detail.types.${codi}`, codi)

// Què fa el professor a l'hora, entre parèntesis a l'opció
const infoVigilant = (opcio, t) => {
  const { estat, assignatura, grup } = opcio
  let info
  if (estat === 'DE BAIXA' || estat === 'ABSENT') {
    info = estat === 'DE BAIXA'
      ? t('common.availability.onLeave')
      : t('common.availability.absent', { tipus: tipusAbsencia(opcio.tipus_absencia, t) })
    if (assignatura) {
      info += ` - ${t('common.availability.had', { assignatura })}`
      if (grup) info += ` - ${grup}`
    }
  } else if (estat === 'ALLIBERAT') {
    info = t('common.availability.released', { assignatura, grup })
  } else if (estat === 'DISPONIBLE') {
    info = assignatura
  } else if (estat === 'CLASSE') {
    info = `${assignatura} - ${grup}`
  } else {
    info = assignatura || t('common.availability.free')
  }
  if (opcio.ja_assignat) info += ` ${t('common.availability.alreadyAssigned')}`
  if (opcio.substituint) info += ` ${t('common.availability.substituting')}`
  return info
}

// «👨‍🏫 ✅ Nom (TITULAR tipus) (info)»; `tipus`, el de la vigilància de la fila
export const etiquetaVigilant = (opcio, tipus, t) => {
  const titular = opcio.es_titular
    ? { icona: '👨‍🏫 ', text: ` (${t('common.availability.owner', { tipus })})` }
    : { icona: '', text: '' }
  return `${titular.icona}${EMOJI_VIGILANT[opcio.estat]} ${opcio.value}${titular.text} (${infoVigilant(opcio, t)})`
}

export const colorVigilant = (opcio) => {
  if (!NO_DISPONIBLE.has(opcio.estat)) {
    if (opcio.es_titular) return 'var(--vigilant-titular)'
    if (opcio.ja_assignat) return 'var(--vigilant-ja-assignat)'
    if (opcio.substituint) return 'var(--vigilant-substituint)'
  }
  return COLOR_VIGILANT[opcio.estat]
}

// «🛡️ Nom (detall) (fetes a la franja/total) [alliberat] 🏥 [DE BAIXA] [VIGILÀNCIA]»
export const etiquetaSubstitut = (disp, t) => {
  let text = `${disp.emoji} ${disp.professor} (${disp.detall}) (${disp.fetes_franja}/${disp.fetes_total})`
  if (disp.tipus.toLowerCase() === 'alliberat') text += ` ${t('common.availability.releasedMark')}`
  if (disp.de_baixa) text += ` 🏥 ${t('common.availability.onLeaveMark')}`
  if (disp.ocupat_vigilancia) text += ` ${t('common.availability.supervisingMark')}`
  return text
}

// El primer que el fa no disponible (absent, de baixa, vigila, ja substitueix) o, si no, alliberat o disponible
export const colorSubstitut = (disp) => {
  if (disp.absent) return 'var(--substitut-absent)'
  if (disp.de_baixa) return 'var(--substitut-baixa)'
  if (disp.ocupat_vigilancia) return 'var(--substitut-vigilancia)'
  if (disp.ja_assignat) return 'var(--substitut-ja-assignat)'
  return disp.tipus.toLowerCase() === 'alliberat' ? 'var(--substitut-alliberat)' : 'var(--substitut-disponible)'
}
