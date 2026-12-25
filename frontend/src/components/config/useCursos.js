import { ref, computed } from 'vue'
import * as apiCursos from '../../api/cursos.js'
import { dataIso } from '../../dates'

// Estat compartit a nivell de mòdul: el tab Cursos (llista + CRUD) i el tab
// Sistema (avisos XML + suggeriment de curs futur) llegeixen la mateixa llista,
// de manera que crear/esborrar un curs actualitza els avisos en viu.
const cursos = ref([])
const carregantCursos = ref(false)

// Cursos vigents/futurs que arrencarien amb l'horari d'un curs anterior
const avisosXml = ref([])

const parseIsoDate = (value) => {
  if (!value) return null
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? null : date
}

const formatIsoDate = dataIso

const carregarCursos = async () => {
  carregantCursos.value = true
  try {
    const data = await apiCursos.llista()
    cursos.value = data
  } finally {
    carregantCursos.value = false
  }
}

const carregarAvisosXml = async () => {
  try {
    const data = await apiCursos.validacioXml()
    avisosXml.value = data
  } catch {
    avisosXml.value = []
  }
}

// Si hi ha un curs que comença en el futur, oferir la seva data d'inici com a drecera:
// és el cas típic de "preparar l'horari del curs vinent".
// L'API dona els cursos del més recent al més antic: el primer futur és l'últim de la llista
const cursFuturSuggerit = computed(() => {
  const avui = formatIsoDate(new Date())
  return cursos.value.filter(c => c.data_inici > avui).at(-1) || null
})

export function useCursos() {
  return {
    cursos,
    carregantCursos,
    avisosXml,
    parseIsoDate,
    formatIsoDate,
    carregarCursos,
    carregarAvisosXml,
    cursFuturSuggerit,
  }
}
