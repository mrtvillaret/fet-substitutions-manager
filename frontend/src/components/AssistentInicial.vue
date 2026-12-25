<!-- El primer cop d'un centre: horari, docents i activitats que cobreixen, amb les mateixes
     crides que la Configuració (on es pot canviar tot després) -->
<template>
  <Dialog
    :visible="true"
    :modal="true"
    :style="{ width: '760px' }"
    :breakpoints="{ '720px': '100vw' }"
    :header="$t('assistent.title')"
    @update:visible="surt"
  >
    <p v-if="pas <= 3" class="assistent__pas">{{ $t('assistent.step', { n: pas }) }}</p>

    <template v-if="pas === 1">
      <div class="field">
        <label for="assistent-idioma">{{ $t('config.system.language') }}</label>
        <Select labelId="assistent-idioma" :aria-label="$t('config.system.language')" :modelValue="locale" :options="idiomes"
          optionLabel="name" optionValue="code" class="w-full" @update:modelValue="canviaIdioma" />
      </div>
      <div v-if="esSuperAdmin" class="field">
        <label for="assistent-centre">{{ $t('assistent.school') }}</label>
        <InputText id="assistent-centre" v-model="nomCentre" class="w-full" @change="desaConfiguracio({ institucio_display_name: nomCentre })" />
        <small class="field-hint">{{ $t('assistent.schoolHint') }}</small>
      </div>
      <h3>{{ $t('common.noTimetable.title') }}</h3>
      <PujadaXml primer :es-demo="esDemo" :recarrega-versions="async () => {}" @xml-importat="horariPujat" />
    </template>

    <template v-else-if="pas === 2">
      <h3>{{ $t('config.system.docents.titol') }}</h3>
      <p>{{ $t('config.system.docents.ajuda') }} {{ $t('config.system.docents.hint') }}</p>
      <TriaDocents v-model="docents" />
    </template>

    <template v-else-if="pas === 3">
      <h3>{{ $t('assistent.activities') }}</h3>
      <p>{{ $t(activitats.length ? 'assistent.activitiesHelp' : 'assistent.none') }}</p>
      <table v-if="activitats.length" class="assistent__activitats">
        <thead>
          <tr>
            <th scope="col">{{ $t('assistent.activity') }}</th>
            <th scope="col">{{ $t('assistent.covers') }}</th>
            <th scope="col">{{ $t('assistent.needsCover') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="a in activitats" :key="a.nom">
            <th scope="row">{{ a.nom }}</th>
            <td>
              <Select v-model="a.opcio" :options="opcions" optionLabel="text" optionValue="n" class="w-full"
                :aria-label="`${a.nom}: ${$t('assistent.covers')}`" />
            </td>
            <td><Checkbox v-model="a.calCobrir" :binary="true" :aria-label="`${a.nom}: ${$t('assistent.needsCover')}`" /></td>
          </tr>
        </tbody>
      </table>
    </template>

    <div v-else class="assistent__final">
      <h3><i class="pi pi-check-circle icona-text" aria-hidden="true"></i>{{ $t('assistent.done') }}</h3>
      <p>{{ $t('assistent.doneTeachers', { n: triats }, triats) }}
        <template v-if="activitatsDesades">{{ cobreixen.length ? $t('assistent.doneActivities', { llista: cobreixen.join(', ') }) : $t('assistent.doneNoActivities') }}</template>
      </p>
      <p>{{ $t('assistent.doneStart') }}</p>
      <p>{{ $t('assistent.doneChange') }}</p>
    </div>

    <template #footer>
      <Message v-if="error" severity="error" class="assistent__error">{{ error }}</Message>
      <Button v-if="pas === 3" :label="$t('assistent.back')" text severity="secondary" @click="error = ''; pas = 2" />
      <Button v-if="pas === 2 || pas === 3" :label="$t('assistent.next')" :loading="desant" @click="pas === 2 ? desaDocents() : desaActivitats()" />
      <Button v-if="pas === 4" :label="$t('assistent.finish')" @click="emit('tanca')" />
    </template>
  </Dialog>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import * as apiConfiguracio from '../api/configuracio'
import * as apiPrioritats from '../api/prioritats'
import { avisaError, avisaFallada, detallDError } from '../api/errors.js'
import { professorsTots } from '../api/horari'
import { ambDataTreball } from '../dataTreball'
import { setLocale } from '../i18n'
import PujadaXml from './config/PujadaXml.vue'
import TriaDocents from './config/TriaDocents.vue'
import { filesDeDocents, foraDespresDeTriar } from './config/docentsDelGestor.js'
import { categoriesDeLesOpcions, filesDActivitats } from './assistentInicial.js'

defineProps({
  // El nom del centre només el pot canviar el superadmin
  esSuperAdmin: { type: Boolean, default: false },
  esDemo: { type: Boolean, default: false }
})
const emit = defineEmits(['xml-importat', 'tanca'])

// El que es digui aquí val per a tots els dies, també els d'abans d'avui
const DES_DE_SEMPRE = '2000-01-01'

const { t, locale } = useI18n()
const toast = useToast()
const pas = ref(1)
const desant = ref(false)
const error = ref('')
const idiomes = ref([])
const nomCentre = ref('')
const docents = ref([])
const activitats = ref([])
const activitatsDesades = ref(false)
let fora = []

const opcions = computed(() => [0, 1, 2, 3].map((n) => ({ n, text: t(`assistent.option${n}`) })))
const triats = computed(() => docents.value.filter(({ surt }) => surt).length)
const cobreixen = computed(() => categoriesDeLesOpcions(activitats.value).slice(1).flat())

// Cada pas desa el seu; si falla, l'error es queda a la vista i no s'avança
const intenta = async (accio) => {
  desant.value = true
  error.value = ''
  try {
    await accio()
  } catch (e) {
    console.error("Error a l'assistent inicial:", e)
    avisaError(e, () => { error.value = detallDError(e) || t('config.errors.saveConfig') })
  } finally {
    desant.value = false
  }
}

const desaConfiguracio = (canvis) => intenta(() => apiConfiguracio.desa(canvis))
const canviaIdioma = async (idioma) => {
  await desaConfiguracio({ idioma })
  if (!error.value) setLocale(idioma)
}

const horariPujat = () => intenta(async () => {
  emit('xml-importat')
  const [tots, configuracio] = await Promise.all([professorsTots(ambDataTreball()), apiConfiguracio.llegeix()])
  fora = configuracio.docents_fora
  docents.value = filesDeDocents(tots.professors_ordenats, fora)
  pas.value = 2
})

const desaDocents = () => intenta(async () => {
  if (!triats.value) {
    error.value = t('assistent.noTeacher')
    return
  }
  fora = foraDespresDeTriar(fora, docents.value)
  await apiConfiguracio.desaDocentsFora(fora)
  // Un centre que ja tenia prioritats (n'havia esborrat l'horari): no es toquen
  if (!activitatsDesades.value && (await apiPrioritats.categories()).categories.length) {
    pas.value = 4
    return
  }
  const { disponibles } = await apiPrioritats.activitatsAlliberables(ambDataTreball())
  const abans = new Map(activitats.value.map((a) => [a.nom, a]))
  activitats.value = filesDActivitats(disponibles).map((a) => abans.get(a.nom) || a)
  pas.value = 3
})

const desaActivitats = () => intenta(async () => {
  const categories = categoriesDeLesOpcions(activitats.value)
  const jaHiSon = (await apiPrioritats.noSubstituir()).assignatures
  for (const { nom, calCobrir } of activitats.value) {
    if (!calCobrir && !jaHiSon.includes(nom)) await apiPrioritats.afegeixNoSubstituir(nom, DES_DE_SEMPRE)
    if (calCobrir && jaHiSon.includes(nom)) await apiPrioritats.esborraNoSubstituir(nom)
  }
  await apiPrioritats.desaTot({
    ordre_categories: categories,
    pesos: Object.fromEntries(categories.flat().map((nom) => [nom, 1])),
    categories_actives: categories.map(() => true)
  })
  activitatsDesades.value = true
  pas.value = 4
})

// Es pot deixar a mitges: amb l'horari pujat, la resta és a la Configuració
const surt = () => {
  if (pas.value === 2 || pas.value === 3) {
    toast.add({ severity: 'info', summary: t('assistent.later'), detail: t('assistent.laterText'), life: 10000 })
  }
  emit('tanca')
}

onMounted(async () => {
  try {
    const [llista, configuracio] = await Promise.all([apiConfiguracio.idiomes(), apiConfiguracio.llegeix()])
    idiomes.value = llista.idiomes
    // Sense nom desat, el backend hi posa el codi del centre
    if (configuracio.institucio_display_name !== configuracio.institucio) nomCentre.value = configuracio.institucio_display_name
  } catch (e) {
    avisaFallada(toast, t, e, t('config.errors.loadConfig'))
  }
})
</script>

<style scoped src="./config/configComu.css"></style>

<style scoped>
h3 { margin: 0 0 var(--espai-2); }
p { margin: 0 0 var(--espai-3); }
.assistent__pas { margin: 0 0 var(--espai-3); color: var(--text-color-secondary); }
.assistent__activitats { width: 100%; border-collapse: collapse; }
.assistent__activitats :is(th, td) { padding: var(--espai-2); border-bottom: 1px solid var(--principal-100); text-align: left; }
.assistent__activitats tbody th { font-weight: 500; overflow-wrap: anywhere; }
.assistent__activitats thead th { vertical-align: bottom; }
.assistent__activitats :is(th, td):nth-child(2) { width: 13rem; }
.assistent__activitats :is(th, td):nth-child(3) { width: 9rem; }
.assistent__final h3 .icona-text { color: var(--principal-600); }
.assistent__error { flex: 1 1 100%; }

@media (max-width: 720px) {
  .assistent__activitats { table-layout: fixed; font-size: var(--lletra-sm); }
  .assistent__activitats :is(th, td):nth-child(2) { width: 9rem; }
  .assistent__activitats :is(th, td):nth-child(3) { width: 6rem; }
}
</style>
