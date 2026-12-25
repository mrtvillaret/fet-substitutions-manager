import { missatgeDError } from '../../api/errors.js'
import { computed, ref, watch } from 'vue'
import * as apiPlanificador from '../../api/planificador'
import { ambElQueNoConeix } from './restriccionsDesades.js'

const ESPERA = 400
// L'error el diu l'avís de la pantalla, no una notificació per cada intent
const SILENCIOS = { _silent: true }

// El planificador es desa sol. Un canvi sense desar és una part (configuració, restriccions, pesos o
// costos) diferent de la que es va carregar o es va desar bé; només s'envia el que ha canviat.
export function useDesamentPlanificador({
  t,
  configReady,
  carregaFallida,
  cosDeConfiguracio,
  datesTriades,
  restriccionsDeLaPantalla,
  restriccionsCarregades,
  pesos,
  costosProfessors,
  aplicarRestriccions,
}) {
  // La configuració normalitza dates i hores en desar-la: en compte de comparar-la, es compten els canvis
  const canvisConfig = ref(0)
  const canviaConfig = () => { if (configReady.value) canvisConfig.value++ }

  const actual = computed(() => (configReady.value ? {
    config: canvisConfig.value,
    restriccions: JSON.stringify(restriccionsDeLaPantalla()),
    pesos: JSON.stringify(pesos.value),
    costos: JSON.stringify(costosProfessors.value)
  } : {}))
  const desat = ref({})
  const pendents = computed(() => Object.keys(actual.value).filter((part) => actual.value[part] !== desat.value[part]))
  const teCanvis = computed(() => pendents.value.length > 0)
  watch(configReady, () => { desat.value = actual.value }, { flush: 'sync' })

  const PASSOS = [
    {
      parts: ['config'],
      envia: async () => {
        await apiPlanificador.desaConfiguracio(cosDeConfiguracio(), SILENCIOS)
        await apiPlanificador.desaDates({ selected_dates: datesTriades() }, SILENCIOS)
      }
    },
    {
      parts: ['restriccions', 'pesos'],
      envia: async () => {
        const restriccions = ambElQueNoConeix(restriccionsCarregades.value, {
          ...restriccionsDeLaPantalla(),
          pesos_optimitzacio: pesos.value
        })
        await apiPlanificador.desaRestriccions({ restriccions }, SILENCIOS)
        restriccionsCarregades.value = restriccions
      }
    },
    { parts: ['costos'], envia: () => apiPlanificador.desaCostosProfessors(costosProfessors.value, SILENCIOS) },
  ]

  const errorDesament = ref('')
  const avisDesament = computed(() => (teCanvis.value ? errorDesament.value : ''))
  let temporitzador = null

  const enviaPendents = async (tot) => {
    clearTimeout(temporitzador)
    try {
      // Fins que no quedi res: també el que es canvia mentre es desa
      for (let primera = tot; configReady.value && (primera || teCanvis.value); primera = false) {
        for (const { parts, envia } of PASSOS) {
          if (!primera && !parts.some((part) => pendents.value.includes(part))) continue
          const enviat = actual.value
          await envia()
          for (const part of parts) desat.value = { ...desat.value, [part]: enviat[part] }
        }
      }
      errorDesament.value = ''
      return configReady.value
    } catch (error) {
      errorDesament.value = `${t('config.errors.saveConfig')}. ${await missatgeDError(error, t)}`
      return false
    }
  }

  // Una sola cua: un desament antic no pot arribar després d'un de nou. Torna true si tot és desat.
  // `tot`: ho envia tot, hagi canviat o no (en generar, la BD ha de ser el que es veu a la pantalla).
  let cua = Promise.resolve()
  const desaPendents = ({ tot = false } = {}) => {
    cua = cua.then(() => enviaPendents(tot))
    return cua
  }

  watch(actual, () => {
    if (!teCanvis.value) return
    clearTimeout(temporitzador)
    temporitzador = setTimeout(desaPendents, ESPERA)
  })

  // El backend ha canviat les restriccions: el que en mostra ara la pantalla ja és el desat
  const aplicaDesades = (restriccions) => {
    aplicarRestriccions(restriccions)
    desat.value = { ...desat.value, restriccions: actual.value.restriccions }
  }

  // Fixar o desfixar exàmens. Primer es desa el que hi ha pendent: en rellegir les restriccions es perdria
  const fixaExamens = async (canvis) => {
    if (!(await desaPendents())) return
    await apiPlanificador.pins(canvis)
    try {
      const { data } = await apiPlanificador.restriccions()
      aplicaDesades(data.restriccions)
    } catch (error) {
      // Sense els fixats nous a la pantalla, el desament següent els esborraria: cal tornar a carregar
      configReady.value = false
      carregaFallida.value = true
      throw error
    }
  }

  // Torna les assignatures que s'han tret, o null si abans no s'ha pogut desar el que hi havia pendent
  const treuInexistents = async () => {
    if (!(await desaPendents())) return null
    const { data } = await apiPlanificador.treuInexistents()
    aplicaDesades(data.restriccions)
    return data.trets
  }

  return { teCanvis, avisDesament, canviaConfig, desaPendents, fixaExamens, treuInexistents }
}
