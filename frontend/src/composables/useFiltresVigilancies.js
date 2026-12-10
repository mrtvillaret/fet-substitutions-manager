import { ref, computed } from 'vue'
import { TOTS, passa } from '../filtres.js'
import { ordenaAlfabeticament } from '../ordreAlfabetic.js'

// Els filtres de la taula de Vigilàncies (nivell, hora, estat i aula) i els recomptes.
export function useFiltresVigilancies({ vigilancies, aules, t }) {
  const allLabel = computed(() => t('common.all'))

  // L'estat: totes, assignades o pendents (valors propis; l'etiqueta, a l'idioma de la pantalla)
  const ESTATS = { assignades: 'vigilancies.stats.assigned', pendents: 'vigilancies.stats.pending' }
  const statusOptions = computed(() => [
    { label: allLabel.value, value: TOTS },
    ...Object.entries(ESTATS).map(([value, clau]) => ({ label: t(clau), value }))
  ])

  const filtreNivell = ref(TOTS)

  const filtreHora = ref(TOTS)

  const filtreEstat = ref(TOTS)

  const filtreAula = ref(TOTS)

  const etiquetaFiltre = (clau, valor) =>
    !valor || valor === TOTS
      ? t(`vigilancies.filters.${clau}All`)
      : t(`vigilancies.filters.${clau}Value`, { valor: clau === 'status' ? t(ESTATS[valor]) : valor })

  const filtresActius = computed(() =>
    [filtreNivell.value, filtreHora.value, filtreEstat.value, filtreAula.value].some(f => f && f !== TOTS)
  )

  const vigilanciesAssignades = computed(() =>
    vigilanciesFiltrades.value.filter(v => v.vigilant && v.vigilant.trim()).length
  )

  const vigilanciesPendents = computed(() =>
    vigilanciesFiltrades.value.filter(v => !v.vigilant || !v.vigilant.trim()).length
  )

  const vigilanciesFiltrades = computed(() => {
    let result = vigilancies.value

    result = result.filter(v => passa(filtreNivell.value, v.nivell) && passa(filtreHora.value, v.hora) && passa(filtreAula.value, v.aula))
    if (filtreEstat.value === 'assignades') {
      result = result.filter(v => v.vigilant && v.vigilant.trim())
    } else if (filtreEstat.value === 'pendents') {
      result = result.filter(v => !v.vigilant || !v.vigilant.trim())
    }
    return result
  })

  const aulesDelFiltre = computed(() =>
    ordenaAlfabeticament(new Set([...aules.value, ...vigilancies.value.map(v => v.aula)].filter(Boolean)))
  )

  return { allLabel, statusOptions, filtreNivell, filtreHora, filtreEstat, filtreAula, etiquetaFiltre, filtresActius, vigilanciesAssignades, vigilanciesPendents, vigilanciesFiltrades, aulesDelFiltre }
}
