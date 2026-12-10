<template>
  <div class="gestio-dades">
    <!-- ANONIMITZAR PROFESSOR -->
    <div class="anon-section">
      <h3><i class="pi pi-user-edit" style="color: var(--principal-500);" /> {{ $t('config.dataManagement.anonTitle') }}</h3>
      <p class="descripcio">{{ $t('config.dataManagement.anonDescription') }}</p>

      <div v-if="professorsInactius.length" class="anon-form">
        <div class="field">
          <label :for="prefixEtiquetes + '-camp-1'">{{ $t('config.dataManagement.anonSelect') }}</label>
          <Select :pt="{ pcFilter: { root: { 'aria-label': $t('common.filterOptions') } } }" :aria-label="$t('config.dataManagement.anonSelect')" :labelId="prefixEtiquetes + '-camp-1'"
            v-model="profSeleccionat"
            :options="professorsInactius"
            optionLabel="nom"
            optionValue="nom"
            filter
            @change="suggerirNom"
          />
        </div>
        <div class="field">
          <label :for="prefixEtiquetes + '-camp-2'">{{ $t('config.dataManagement.anonNewName') }}</label>
          <InputText :id="prefixEtiquetes + '-camp-2'" v-model="nomNou" />
        </div>
        <Button
          :label="$t('config.dataManagement.anonButton')"
          icon="pi pi-user-edit"
          @click="confirmarAnon"
          :loading="carregantAnon"
          :disabled="!profSeleccionat || !nomNou.trim()"
        />
      </div>
      <p v-else class="res-buit">{{ $t('config.dataManagement.anonNoInactive') }}</p>
      <small class="anon-hint">{{ $t('config.dataManagement.anonHint') }}</small>
    </div>

    <Divider />

    <h3><i class="pi pi-trash" style="color: var(--perill-500);" /> {{ $t('config.dataManagement.title') }}</h3>
    <p class="descripcio">{{ $t('config.dataManagement.description') }}</p>

    <div class="interval-selector">
      <div v-if="cursos.length" class="field">
        <label :for="prefixEtiquetes + '-camp-3'">{{ $t('config.dataManagement.course') }}</label>
        <Select :aria-label="$t('config.dataManagement.course')" :labelId="prefixEtiquetes + '-camp-3'"
          v-model="cursSeleccionat"
          :options="cursos"
          optionLabel="nom"
          :placeholder="$t('config.dataManagement.coursePlaceholder')"
          @change="omplirDatesCurs"
        />
      </div>
      <div class="field">
        <label :for="prefixEtiquetes + '-camp-4'">{{ $t('config.dataManagement.startDate') }}</label>
        <DatePicker :inputId="prefixEtiquetes + '-camp-4'" v-model="dataInici" dateFormat="dd/mm/yy" :showIcon="true" :manualInput="false" />
      </div>
      <div class="field">
        <label :for="prefixEtiquetes + '-camp-5'">{{ $t('config.dataManagement.endDate') }}</label>
        <DatePicker :inputId="prefixEtiquetes + '-camp-5'" v-model="dataFinal" dateFormat="dd/mm/yy" :showIcon="true" :manualInput="false" />
      </div>
      <Button
        :label="$t('config.dataManagement.analyze')"
        icon="pi pi-search"
        @click="analitzar"
        :loading="carregant"
        :disabled="!dataInici || !dataFinal"
      />
    </div>

    <!-- MANIFEST -->
    <div v-if="manifest" class="manifest">
      <h4>{{ $t('config.dataManagement.manifestTitle', { start: manifest.interval.inici, end: manifest.interval.final }) }}</h4>

      <ul class="bd-list">
        <li>{{ $t('config.dataManagement.substitutions') }}: <strong>{{ manifest.bd.substitucions }}</strong></li>
        <li>{{ $t('config.dataManagement.vigilances') }}: <strong>{{ manifest.bd.vigilancies }}</strong></li>
        <li>{{ $t('config.dataManagement.freedGroups') }}: <strong>{{ manifest.bd.grups_alliberats }}</strong></li>
        <li>{{ $t('config.dataManagement.absences') }}: <strong>{{ manifest.bd.baixes }}</strong></li>
        <li v-if="manifest.planificador.dates_seleccionades">
          {{ $t('config.dataManagement.plannerDates') }}: <strong>{{ manifest.planificador.dates_seleccionades }}</strong>
        </li>
        <li v-if="manifest.planificador.ultim_horari">
          {{ $t('config.dataManagement.plannerLast', {
            start: manifest.planificador.ultim_horari.dates[0],
            end: manifest.planificador.ultim_horari.dates[manifest.planificador.ultim_horari.dates.length - 1],
          }) }}
        </li>
      </ul>

      <div v-if="manifest.xml_versions.length" class="xml-list">
        <p>{{ $t('config.dataManagement.xmlAffected') }}</p>
        <ul>
          <li v-for="v in manifest.xml_versions" :key="v.id">
            {{ v.data_inici }} → {{ v.data_fi || $t('config.dataManagement.xmlOpen') }}
            <Tag v-if="v.bloquejat" severity="warn" :value="$t('config.dataManagement.xmlKept')" />
            <Tag v-else severity="danger" :value="$t('config.dataManagement.xmlWillDelete')" />
          </li>
        </ul>
      </div>

      <Message
        v-for="(av, i) in avisos"
        :key="i"
        severity="warn"
      >{{ av }}</Message>

      <div class="accions-purga">
        <Button
          :label="$t('config.dataManagement.purgeButton')"
          icon="pi pi-trash"
          severity="danger"
          @click="confirmarPurga"
          :loading="carregant"
          :disabled="!hiHaResPerEsborrar"
        />
        <span v-if="!hiHaResPerEsborrar" class="res-buit">{{ $t('config.dataManagement.nothingToDelete') }}</span>
      </div>
    </div>

    <!-- RESULTAT -->
    <div v-if="resultat" class="resultat">
      <Message severity="success">
        {{ $t('config.dataManagement.resultSuccess', {
          start: resultat.interval.inici,
          end: resultat.interval.final,
          bd: resultat.total_bd,
          xml: resultat.xml_esborrats.length,
        }) }}
      </Message>
      <Message v-if="resultat.planificador.dates_tretes || resultat.planificador.ultim_horari_esborrat"
               severity="success">
        {{ $t('config.dataManagement.resultPlanner', { n: resultat.planificador.dates_tretes }, resultat.planificador.dates_tretes) }}
        <template v-if="resultat.planificador.ultim_horari_esborrat">
          {{ $t('config.dataManagement.resultPlannerLast') }}
        </template>
      </Message>
      <Message v-if="resultat.errors.length" severity="error">
        {{ $t('config.dataManagement.resultErrors', { errors: resultat.errors.join('; ') }) }}
      </Message>
    </div>
  </div>
</template>

<script setup>
import { avisaError, detallDError } from '../../api/errors.js'
import { useId } from 'vue'
import { ref, computed, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import * as apiDades from '../../api/dades'
import { llista as llistaCursos } from '../../api/cursos'
import { dataIso } from '../../dates'
import DatePicker from 'primevue/datepicker'
import Button from 'primevue/button'
import Tag from 'primevue/tag'
import Message from 'primevue/message'
import Select from 'primevue/select'
import InputText from 'primevue/inputtext'
import Divider from 'primevue/divider'
import { useToast } from 'primevue/usetoast'
import { useConfirm } from 'primevue/useconfirm'
import { useConfirmaEsborrar } from '../../composables/useConfirmaEsborrar'

const prefixEtiquetes = useId()

const { t } = useI18n()
const toast = useToast()
const confirm = useConfirm()
const confirmaEsborrar = useConfirmaEsborrar()

// --- Anonimitzar professor ---
const professors = ref([])
const profSeleccionat = ref(null)
const nomNou = ref('')
const carregantAnon = ref(false)

const professorsInactius = computed(() => professors.value.filter(p => !p.actiu))

async function carregarProfessors() {
  try {
    const data = await apiDades.professors()
    professors.value = data.professors || []
  } catch (e) {
    avisaError(e, () => toast.add({ severity: 'error', summary: t('config.dataManagement.errorSummary'), detail: detallDError(e) || String(e), life: 5000 }))
  }
}

function suggerirNom() {
  const n = professors.value.filter(p => /^Ex-docent/i.test(p.nom)).length + 1
  nomNou.value = `Ex-docent ${n}`
}

function confirmarAnon() {
  confirm.require({
    header: t('config.dataManagement.anonConfirmHeader'),
    message: t('config.dataManagement.anonConfirmMessage', { old: profSeleccionat.value, new: nomNou.value.trim() }),
    icon: 'pi pi-exclamation-triangle',
    // Anonimitzar no esborra: el botó, taronja
    // eslint-disable-next-line no-restricted-syntax
    acceptClass: 'p-button-warn',
    acceptLabel: t('config.dataManagement.anonAccept'),
    rejectLabel: t('config.dataManagement.reject'),
    accept: anonimitzar,
  })
}

async function anonimitzar() {
  carregantAnon.value = true
  try {
    const data = await apiDades.reanomenaProfessor({
      nom_actual: profSeleccionat.value,
      nom_nou: nomNou.value.trim(),
    })
    toast.add({ severity: 'success', summary: t('config.dataManagement.anonSuccessSummary'), detail: t('config.dataManagement.anonSuccessDetail', { n: data.total }, data.total), life: 6000 })
    profSeleccionat.value = null
    nomNou.value = ''
    await carregarProfessors()
  } catch (e) {
    avisaError(e, () => toast.add({ severity: 'error', summary: t('config.dataManagement.errorSummary'), detail: detallDError(e) || String(e), life: 6000 }))
  } finally {
    carregantAnon.value = false
  }
}

onMounted(carregarProfessors)

// --- Purga ---
// Un curs omple l'interval amb les seves dates (el darrer curs no té data final).
const cursos = ref([])
const cursSeleccionat = ref(null)

async function carregarCursos() {
  try {
    const data = await llistaCursos()
    cursos.value = data || []
  } catch {
    cursos.value = []
  }
}

function fromIso(iso) {
  if (!iso) return null
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(y, m - 1, d)
}

function omplirDatesCurs() {
  const c = cursSeleccionat.value
  if (!c) return
  dataInici.value = fromIso(c.data_inici)
  dataFinal.value = fromIso(c.data_fi)
}

onMounted(carregarCursos)

const dataInici = ref(null)
const dataFinal = ref(null)
const manifest = ref(null)
const resultat = ref(null)
const carregant = ref(false)

const toIso = dataIso

const hiHaResPerEsborrar = computed(() => {
  const m = manifest.value
  if (!m) return false
  return m.total_bd > 0
    || m.xml_versions.some(v => !v.bloquejat)
    || m.planificador.dates_seleccionades > 0
    || m.planificador.ultim_horari !== null
})

// Avisos generats al frontend a partir de les dades del manifest (i18n).
const avisos = computed(() => {
  const m = manifest.value
  if (!m) return []
  const out = []
  for (const v of m.xml_versions) {
    if (v.activa) {
      out.push(t('config.dataManagement.warnXmlActive', { start: v.data_inici }))
    } else if (v.s_esten_fora) {
      out.push(t('config.dataManagement.warnXmlExtends', { start: v.data_inici, end: v.data_fi }))
    }
  }
  for (const b of m.baixes) {
    if (b.s_esten_fora) {
      out.push(t('config.dataManagement.warnAbsenceExtends', { prof: b.professor, start: b.data_inici, end: b.data_final }))
    }
  }
  const ultim = m.planificador.ultim_horari
  if (ultim?.s_esten_fora) {
    out.push(t('config.dataManagement.warnPlannerExtends', { start: ultim.dates[0], end: ultim.dates[ultim.dates.length - 1] }))
  }
  return out
})

async function analitzar() {
  resultat.value = null
  manifest.value = null
  carregant.value = true
  try {
    const data = await apiDades.analitzaPurga({
      data_inici: toIso(dataInici.value),
      data_final: toIso(dataFinal.value),
    })
    manifest.value = data
  } catch (e) {
    avisaError(e, () => toast.add({ severity: 'error', summary: t('config.dataManagement.errorSummary'), detail: detallDError(e) || String(e), life: 5000 }))
  } finally {
    carregant.value = false
  }
}

function confirmarPurga() {
  const m = manifest.value
  const nXml = m.xml_versions.filter(v => !v.bloquejat).length
  confirmaEsborrar({
    header: t('config.dataManagement.confirmHeader'),
    message: t('config.dataManagement.confirmMessage', {
      bd: m.total_bd, xml: nXml,
      start: m.interval.inici, end: m.interval.final,
    }),
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: t('config.dataManagement.accept'),
    rejectLabel: t('config.dataManagement.reject'),
    accept: purgar,
  })
}

async function purgar() {
  carregant.value = true
  try {
    const data = await apiDades.executaPurga({
      data_inici: manifest.value.interval.inici,
      data_final: manifest.value.interval.final,
      confirmar: true,
    })
    resultat.value = data
    manifest.value = null
    toast.add({ severity: 'success', summary: t('config.dataManagement.successSummary'), detail: t('config.dataManagement.successDetail', { n: data.total_bd }, data.total_bd), life: 6000 })
  } catch (e) {
    avisaError(e, () => toast.add({ severity: 'error', summary: t('config.dataManagement.errorSummary'), detail: detallDError(e) || String(e), life: 6000 }))
  } finally {
    carregant.value = false
  }
}
</script>

<style scoped>
.gestio-dades {
  padding: var(--espai-2) var(--espai-1);
}
.gestio-dades :deep(.p-divider.p-divider-horizontal) {
  margin: 2.75rem 0;
}
.anon-hint {
  display: block;
  margin-top: var(--espai-2);
  color: var(--text-color-secondary);
}
.anon-form {
  display: flex;
  gap: var(--espai-4);
  align-items: flex-end;
  flex-wrap: wrap;
}
.anon-form .field {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}
.descripcio {
  color: var(--text-color-secondary);
  margin-bottom: var(--espai-5);
}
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
.bd-list {
  list-style: none;
  padding: 0;
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem var(--espai-6);
}
.xml-list ul {
  padding-left: 1.1rem;
}
.xml-list li {
  margin-bottom: 0.35rem;
}
.accions-purga {
  margin-top: var(--espai-4);
  display: flex;
  align-items: center;
  gap: var(--espai-3);
}
.res-buit {
  color: var(--text-color-secondary);
  font-style: italic;
}
.resultat {
  margin-top: var(--espai-5);
}
</style>
