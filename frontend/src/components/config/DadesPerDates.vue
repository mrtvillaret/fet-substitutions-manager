<template>
  <section>
    <h3><i class="pi pi-calendar-times" aria-hidden="true" /> {{ $t('config.dataManagement.title') }}</h3>
    <p class="descripcio">{{ $t('config.dataManagement.description') }}</p>

    <div class="interval-selector">
      <div v-if="cursos.length" class="field">
        <label :for="prefix + '-curs'">{{ $t('config.dataManagement.course') }}</label>
        <Select :aria-label="$t('config.dataManagement.course')" :labelId="prefix + '-curs'"
          v-model="cursSeleccionat"
          :options="cursos"
          optionLabel="nom"
          :placeholder="$t('config.dataManagement.coursePlaceholder')"
          @change="omplirDatesCurs"
        />
      </div>
      <div class="field">
        <label :for="prefix + '-inici'">{{ $t('config.dataManagement.startDate') }}</label>
        <DatePicker :inputId="prefix + '-inici'" v-model="dataInici" dateFormat="dd/mm/yy" :showIcon="true" :manualInput="false" />
      </div>
      <div class="field">
        <label :for="prefix + '-final'">{{ $t('config.dataManagement.endDate') }}</label>
        <DatePicker :inputId="prefix + '-final'" v-model="dataFinal" dateFormat="dd/mm/yy" :showIcon="true" :manualInput="false" />
      </div>
      <Button
        :label="$t('config.dataManagement.analyze')"
        icon="pi pi-search"
        @click="analitzar"
        :loading="carregant"
        :disabled="!dataInici || !dataFinal"
      />
    </div>

    <div v-if="manifest" class="manifest">
      <h4>{{ $t('config.dataManagement.manifestTitle', interval) }}</h4>
      <p v-if="!opcions.length && !manifest.xml_versions.length" class="res-buit">{{ $t('config.dataManagement.nothingToDelete') }}</p>

      <ul class="llista-caselles">
        <li v-for="opcio in opcions" :key="opcio.clau" class="casella">
          <Checkbox v-model="que" :value="opcio.clau" :inputId="`${prefix}-${opcio.clau}`" />
          <label :for="`${prefix}-${opcio.clau}`">{{ opcio.text }}</label>
          <small v-if="opcio.avis" class="detall">{{ opcio.avis }}</small>
        </li>
      </ul>

      <template v-if="manifest.xml_versions.length">
        <h4>{{ $t('config.dataManagement.xmlAffected') }}</h4>
        <ul class="llista-caselles">
          <li v-for="v in manifest.xml_versions" :key="v.id" class="casella">
            <Checkbox v-if="!v.bloquejat" v-model="versions" :value="v.id" :inputId="`${prefix}-v${v.id}`" />
            <i v-else class="pi pi-lock detall" aria-hidden="true" />
            <label :for="`${prefix}-v${v.id}`">
              {{ dataAmbAny(v.data_inici) }} → {{ v.data_fi ? dataAmbAny(v.data_fi) : $t('config.dataManagement.xmlOpen') }}
            </label>
            <small v-if="v.bloquejat" class="detall">{{ $t(v.activa ? 'config.dataManagement.warnXmlActive' : 'config.dataManagement.warnXmlExtends') }}</small>
          </li>
        </ul>
      </template>

      <div v-if="tot" class="accions">
        <Button :label="$t('common.all')" text size="small" @click="triaTot" />
        <Button
          :label="$t('config.dataManagement.deleteSelected', { n: triades })"
          icon="pi pi-trash"
          severity="danger"
          @click="confirmarPurga"
          :loading="carregant"
          :disabled="!triades"
        />
      </div>
    </div>

    <div v-if="resultat" class="resultat">
      <Message severity="success">
        {{ $t('config.dataManagement.resultSuccess', { bd: resultat.total_bd, xml: resultat.xml_esborrats.length }) }}
        <template v-if="resultat.planificador.dates_tretes || resultat.planificador.ultim_horari_esborrat">
          {{ $t('config.dataManagement.resultPlanner') }}
        </template>
        <template v-if="resultat.docents_esborrats.length">
          {{ $t('config.dataManagement.resultTeachers', { names: resultat.docents_esborrats.join('; ') }) }}
        </template>
      </Message>
      <Message v-if="resultat.errors.length" severity="error">
        {{ $t('config.dataManagement.resultErrors', { errors: resultat.errors.join('; ') }) }}
      </Message>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, ref, useId } from 'vue'
import { useI18n } from 'vue-i18n'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import DatePicker from 'primevue/datepicker'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'
import { dataDeIso } from '../../adreca'
import { llista as llistaCursos } from '../../api/cursos'
import * as apiDades from '../../api/dades'
import { avisaFallada, detallDError } from '../../api/errors.js'
import { useConfirmaEsborrar } from '../../composables/useConfirmaEsborrar'
import { dataAmbAny, dataIso } from '../../dates'

const emit = defineEmits(['canvi'])
const { t } = useI18n()
const toast = useToast()
const confirmaEsborrar = useConfirmaEsborrar()
const prefix = useId()

const falla = (e) => avisaFallada(toast, t, e, detallDError(e) || t('app.errors.unexpected'))

// Un curs omple l'interval amb les seves dates (el darrer curs no té data final)
const cursos = ref([])
const cursSeleccionat = ref(null)
const dataInici = ref(null)
const dataFinal = ref(null)

onMounted(async () => {
  try {
    cursos.value = (await llistaCursos()) || []
  } catch {
    cursos.value = []
  }
})

const fromIso = (iso) => (iso ? dataDeIso(iso) : null)

function omplirDatesCurs() {
  const c = cursSeleccionat.value
  if (!c) return
  dataInici.value = fromIso(c.data_inici)
  dataFinal.value = fromIso(c.data_fi)
}

const manifest = ref(null)
const resultat = ref(null)
const carregant = ref(false)
// El que s'ha triat: res fins que algú ho marca
const que = ref([])
const versions = ref([])

const interval = computed(() => ({
  start: dataAmbAny(manifest.value?.interval.inici),
  end: dataAmbAny(manifest.value?.interval.final)
}))
const triades = computed(() => que.value.length + versions.value.length)
const versionsLliures = computed(() => manifest.value.xml_versions.filter(v => !v.bloquejat))
const tot = computed(() => opcions.value.length + versionsLliures.value.length)

// Una casella per cada cosa de l'interval que en tingui alguna
const opcions = computed(() => {
  const { bd, baixes, planificador } = manifest.value
  const { dates_seleccionades: dates, ultim_horari: ultim } = planificador
  const text = (clau, n) => `${t(`config.dataManagement.${clau}`)}: ${n}`
  const foraDeLInterval = baixes.filter(b => b.s_esten_fora)
  const del = ultim && { start: dataAmbAny(ultim.dates[0]), end: dataAmbAny(ultim.dates.at(-1)) }
  return [
    { clau: 'substitucions', n: bd.substitucions, text: text('substitutions', bd.substitucions) },
    { clau: 'vigilancies', n: bd.vigilancies, text: text('vigilances', bd.vigilancies) },
    { clau: 'grups_alliberats', n: bd.grups_alliberats, text: text('freedGroups', bd.grups_alliberats) },
    {
      clau: 'baixes', n: bd.baixes, text: text('absences', bd.baixes),
      avis: foraDeLInterval.map(b => t('config.dataManagement.warnAbsenceExtends', {
        prof: b.professor, start: dataAmbAny(b.data_inici), end: dataAmbAny(b.data_final)
      })).join(' ')
    },
    {
      clau: 'planificador', n: dates + (ultim ? 1 : 0),
      text: [dates && text('plannerDates', dates), ultim && t('config.dataManagement.plannerLast', del)].filter(Boolean).join('; '),
      avis: ultim?.s_esten_fora ? t('config.dataManagement.warnPlannerExtends') : ''
    }
  ].filter(({ n }) => n)
})

function triaTot() {
  que.value = opcions.value.map(({ clau }) => clau)
  versions.value = versionsLliures.value.map(({ id }) => id)
}

async function analitzar() {
  resultat.value = null
  manifest.value = null
  que.value = []
  versions.value = []
  carregant.value = true
  try {
    manifest.value = await apiDades.analitzaPurga({
      data_inici: dataIso(dataInici.value),
      data_final: dataIso(dataFinal.value)
    })
  } catch (e) {
    falla(e)
  } finally {
    carregant.value = false
  }
}

const confirmarPurga = () => confirmaEsborrar({
  header: t('config.dataManagement.deleteHeader'),
  message: t('config.dataManagement.confirmMessage', {
    ...interval.value,
    what: [
      ...opcions.value.filter(({ clau }) => que.value.includes(clau)).map(({ text }) => text),
      ...(versions.value.length ? [t('config.dataManagement.nVersions', { n: versions.value.length }, versions.value.length)] : [])
    ].join('; ')
  }),
  acceptLabel: t('config.dataManagement.deleteAccept'),
  rejectLabel: t('common.cancel'),
  accept: purgar
})

async function purgar() {
  carregant.value = true
  try {
    resultat.value = await apiDades.executaPurga({
      data_inici: manifest.value.interval.inici,
      data_final: manifest.value.interval.final,
      que: que.value,
      versions: versions.value,
      confirmar: true
    })
    manifest.value = null
    emit('canvi')
  } catch (e) {
    falla(e)
  } finally {
    carregant.value = false
  }
}
</script>

<style scoped src="./dadesComu.css"></style>

<style scoped>
.interval-selector {
  display: flex;
  gap: var(--espai-4);
  align-items: flex-end;
  flex-wrap: wrap;
  margin-bottom: var(--espai-6);
}
.interval-selector .field {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}
.manifest {
  border: 1px solid var(--vora-clara);
  border-radius: var(--radi-targeta);
  padding: var(--espai-4) var(--espai-5);
  background: var(--fons-suau);
}
.manifest h4 {
  margin-top: 0;
}
.resultat {
  margin-top: var(--espai-5);
}
</style>
