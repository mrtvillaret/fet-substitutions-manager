<template>
  <div class="scheduler-view">
    <header class="view-header">
      <div class="header-left">
        <Button id="btn-home" icon="pi pi-home" :aria-label="t('app.tabs.substitucions')" class="p-button-rounded p-button-text p-button-lg" @click="tornarGestor" />
        <div>
          <h1><i class="pi pi-send icona-text" aria-hidden="true"></i>{{ t('scheduler.view.title') }}</h1>
        </div>
      </div>
      <div class="header-actions">
        <Button v-if="result" :label="t('scheduler.view.actions.printPdf')" icon="pi pi-print" class="p-button-text" @click="imprimirHorari" />
        <Button v-if="result" id="btn-pub-vigs" :label="t('scheduler.publish.publishButton')" icon="pi pi-upload" class="p-button-success" @click="publicarVigilancies" />
        <Button v-if="intentsLog.length" :label="t('scheduler.view.actions.attempts')" icon="pi pi-chart-line" class="p-button-text" @click="mostrarDialogIntents = true" />
      </div>
    </header>

    <div ref="stepperContainerRef" class="stepper-container content-card">
      <Steps :model="passos" :activeStep="pasActiu" @update:activeStep="pasActiu = $event" :readonly="false" />
    </div>

    <Message v-if="carregaFallida" severity="error" class="carrega-fallida">
      {{ t('scheduler.view.loadFailed') }}
      <Button :label="t('scheduler.view.actions.reload')" icon="pi pi-refresh" size="small" outlined :loading="loading" @click="carrega" />
    </Message>

    <div class="step-content" v-if="config">
      <!-- Dates d'un curs anterior -->
      <Message v-if="(pasActiu === 0 || pasActiu === 4) && cursAnterior" severity="warn">
        {{ t('scheduler.view.previousCourse', { cursos: cursAnterior.cursos.join(', '), actual: cursAnterior.curs_actual }) }}
      </Message>

      <!-- Quin horari (XML) es fa servir: el de la primera data planificada -->
      <Message v-if="(pasActiu === 0 || pasActiu === 4) && horariPlanificacio?.versio_des_de && !horariPlanificacio.sense_dates"
               severity="info">
        {{ t('scheduler.view.scheduleUsed', { data: dataAmbAny(horariPlanificacio.data_referencia), desDe: dataAmbAny(horariPlanificacio.versio_des_de) }) }}
      </Message>
      <Message v-if="(pasActiu === 0 || pasActiu === 4) && horariPlanificacio?.canvi_horari" severity="warn">
        {{ t('scheduler.view.scheduleChanges', { canvi: dataAmbAny(horariPlanificacio.canvi_horari), data: dataAmbAny(horariPlanificacio.data_referencia) }) }}
      </Message>

      <!-- Horari recuperat (l'últim generat o editat) -->
      <Message v-if="pasActiu === 4 && result && result === resultatRecuperat" severity="info">
        {{ t('scheduler.view.lastResult', { data: ultimResultatDesat }) }}
      </Message>

      <!-- PAS 0: CONFIGURACIÓ D'EXÀMENS PER NIVELL -->
      <SchedulerStepConfig
        v-if="pasActiu === 0"
        :config="config"
        :nivells-actius="genConfig.nivells_actius"
        :dates-per-nivell-model="datesPerNivellModel"
        :llista-hores-disponibles="llistaHoresDisponibles"
        :on-dates-change="onDatesChange"
        :get-dates-per-nivell-ordenades="getDatesPerNivellOrdenades"
        :format-data-curta="formatDataCurta"
        :format-data-sencera="formatDataSencera"
        :is-alliberat="isAlliberat"
        :toggle-alliberat="toggleAlliberat"
        :is-inici-examen="isIniciExamen"
        :toggle-inici-examen="toggleIniciExamen"
        :inici-no-hi-cap="iniciNoHiCap"
        :mostrar-menu-columna="mostrarMenuColumna"
        :mostrar-menu-fila="mostrarMenuFila"
        @update:nivellsActius="(value) => { genConfig.nivells_actius = value; onNivellsChange() }"
      />

      <!-- Menús contextuals per accions ràpides -->
      <Menu ref="menuFila" :model="menuFilaItems" :popup="true" />
      <Menu ref="menuColumna" :model="menuColumnaItems" :popup="true" />
      <ConfirmDialog />

      <!-- Restriccions amb assignatures que ja no existeixen (curs anterior) -->
      <Message v-if="(pasActiu === 1 || pasActiu === 2) && assignaturesInexistents.length" severity="warn">
        <div>{{ t('scheduler.view.staleSubjects.text') }} <strong>{{ assignaturesInexistents.join(', ') }}</strong></div>
        <Button :label="t('scheduler.view.staleSubjects.remove')" icon="pi pi-trash" size="small" severity="warn"  @click="treureAssignaturesInexistents" />
      </Message>

      <!-- PAS 1: AGRUPACIONS -->
      <SchedulerStepGroups
        v-if="pasActiu === 1"
        :filtre-nivell-agrupacio="filtreNivellAgrupacio"
        :nivells-filtre-options="nivellsFiltreOptions"
        :sessions-soltes="sessionsSoltes"
        :agrupacions-filtrades="agrupacionsFiltrades"
        :obrir-dialog-agrupacio="obrirDialogAgrupacio"
        :eliminar-agrupacio="eliminarAgrupacio"
        @update:filtreNivellAgrupacio="filtreNivellAgrupacio = $event"
      />

      <!-- PAS 2: RESTRICCIONS -->
      <SchedulerStepRestrictions
        v-if="pasActiu === 2"
        :durada-titular="config?.durada_titular ?? 1"
        :durada-examen="duradaExamen"
        :durades-grups="duradesGrups"
        :obrir-dialog-durada="obrirDialogDurada"
        :obrir-editar-durada-grup="obrirEditarDuradaGrup"
        :eliminar-durada-grup="eliminarDuradaGrup"
        :restriccions-professors="restriccionsProfessors"
        :restriccions-dies-hores="restriccionsDiesHores"
        :restriccions-preferencies="restriccionsPreferencies"
        :restriccions-incompatibilitats="restriccionsIncompatibilitats"
        :llista-professors="llistaProfessors"
        :professors-horari-estricte="professorsHorariEstricte"
        :pesos="pesos"
        :pesos-info="pesosInfo"
        :costos-professors="costosProfessors"
        :costos-info="costosInfo"
        :costos-professors-individuals="costosProfessorsIndividuals"
        :to-dom-id="toDomId"
        :obrir-dialog-professor="obrirDialogProfessor"
        :eliminar-restriccio="eliminarRestriccio"
        :obrir-dialog-dia-hora="obrirDialogDiaHora"
        :obrir-dialog-preferencia-dia="obrirDialogPreferenciaDia"
        :eliminar-preferencia="eliminarPreferencia"
        :obrir-dialog-incompatibilitat="obrirDialogIncompatibilitat"
        :obrir-dialog-cost-professor="obrirDialogCostProfessor"
        :eliminar-cost-professor="eliminarCostProfessor"
        @update:professorsHorariEstricte="professorsHorariEstricte = $event"
        @update:peso="({ key, value }) => { pesos[key] = value }"
        @update:costGlobal="({ key, value }) => { costosProfessors.globals[key] = value }"
        @update:duradaTitular="(v) => { if (config) config.durada_titular = v }"
        @update:duradaExamen="(v) => { duradaExamen = v }"
      />

      <!-- PAS 3: ANÀLISI -->
      <SchedulerStepAnalysis
        v-if="pasActiu === 3"
        :analisi-loading="analisiLoading"
        :analisi-result="analisiResult"
        :analysis-active-index="analysisActiveIndex"
        :analysis-tab-info="analysisTabInfo"
        :per-slots-parsed="perSlotsParsed"
        :per-sessio-parsed="perSessioParsed"
        :professors-slot-parsed="professorsSlotParsed"
        :analysis-fila-class="analysisFilaClass"
        @analitzar="analitzarDisponibilitat"
        @imprimir="imprimirAnalisi"
        @update:analysis-active-index="analysisActiveIndex = $event"
      />

      <!-- PAS 4: RESULTATS -->
      <SchedulerStepResults
        v-if="pasActiu === 4"
        :generating="generating"
        :result="result"
        :mode-edicio="modeEdicio"
        :mostrar-parametres-avancats="mostrarParametresAvancats"
        :gen-config="genConfig"
        :motors="motors"
        :main-params="mainParams"
        :advanced-params="advancedParams"
        :recompte-tooltip="recompteTooltip"
        :recompte-totals-text="recompteTotalsText"
        :incidencies-count="incidenciesCount"
        :incidencies-agrupades="incidenciesAgrupades"
        :logs-incidencies="logsIncidencies"
        :hores-examen-config="horesExamenConfig"
        :horaris-per-setmana="horarisPerSetmana"
        :data-referencia-scheduler="dataReferenciaScheduler"
        :selected-dates="selectedDates"
        :format-local-date="formatLocalDate"
        :get-slot-per-hora="getSlotPerHora"
        :get-sessions-per-nivell="getSessionsPerNivell"
        :get-nivell-class="getNivellClass"
        :get-exams-unics="getExamsUnics"
        :get-avisos-icons-examen="getAvisosIconsExamen"
        :get-avisos-title-examen="getAvisosTitleExamen"
        :format-incident-full="formatIncidentFull"
        :format-incident-short="formatIncidentShort"
        :on-horari-actualitzat="onHorariActualitzat"
        :on-cost-changed="onCostChanged"
        :pinned-noms="pinnedNoms"
        :on-pin-changed="onPinChanged"
        :on-clear-pins="clearAllPins"
        :config-ready="configReady"
        @generar="generarHorari"
        @update:modeEdicio="modeEdicio = $event"
        @update:mostrarParametresAvancats="mostrarParametresAvancats = $event"
        @update:genConfigField="({ key, value }) => { genConfig[key] = value }"
      />
    </div>

    <SchedulerDialogs
      :mostrar-dialog-durada="mostrarDialogDurada"
      :editant-durada-id="editantDuradaId"
      :formulari-durada="formulariDurada"
      :desar-dialog-durada="desarDialogDurada"
      :mostrar-dialog-professor="mostrarDialogProfessor"
      :professor-editant-id="professorEditantId"
      :formulari-professor="formulariProfessor"
      :mostrar-dialog-dia-hora="mostrarDialogDiaHora"
      :dia-hora-editant-id="diaHoraEditantId"
      :formulari-dia-hora="formulariDiaHora"
      :mostrar-dialog-preferencia-dia="mostrarDialogPreferenciaDia"
      :preferencia-editant-id="preferenciaEditantId"
      :formulari-preferencia="formulariPreferencia"
      :mostrar-dialog-incompatibilitat="mostrarDialogIncompatibilitat"
      :incompat-editant-id="incompatEditantId"
      :formulari-incompat="formulariIncompat"
      :mostrar-dialog-agrupacio="mostrarDialogAgrupacio"
      :agrupacio-editant-id="agrupacioEditantId"
      :formulari-agrupacio="formulariAgrupacio"
      :mostrar-dialog-cost-professor="mostrarDialogCostProfessor"
      :cost-professor-editant-id="costProfessorEditantId"
      :formulari-cost-professor="formulariCostProfessor"
      :mostrar-dialog-intents="mostrarDialogIntents"
      :mostrar-dialog-incompat="mostrarDialogIncompat"
      :llista-professors="llistaProfessors"
      :llista-sessions="llistaSessions"
      :dies-setmana="diesSetmana"
      :dates-planificades="selectedDates.map(dataIso)"
      :llista-hores-disponibles="llistaHoresDisponibles"
      :tipus-preferencia-dia="tipusPreferenciaDia"
      :sessions-filtrades="sessionsFiltrades"
      :intents-log="intentsLog"
      :best-intent="bestIntent"
      :incompatibilitats="incompatibilitats.map(m => tradueixMissatge(m, t))"
      :incompat-error-msg="tradueixMissatge(incompatErrorMsg, t)"
      :explicacio-no-disponible="explicacioNoDisponible"
      :avisos-incompat="avisosDeGrupsSenseNivell(result?.horari?.metadata?.logs, t)"
      :desar-dialog-professor="desarDialogProfessor"
      :desar-dialog-dia-hora="desarDialogDiaHora"
      :desar-dialog-preferencia-dia="desarDialogPreferenciaDia"
      :desar-dialog-incompatibilitat="desarDialogIncompatibilitat"
      :desar-dialog-agrupacio="desarDialogAgrupacio"
      :desar-dialog-cost-professor="desarDialogCostProfessor"
      @update:formulariDurada="formulariDurada = $event"
      @update:formulariProfessor="formulariProfessor = $event"
      @update:formulariDiaHora="formulariDiaHora = $event"
      @update:formulariPreferencia="formulariPreferencia = $event"
      @update:formulariIncompat="formulariIncompat = $event"
      @update:formulariAgrupacio="formulariAgrupacio = $event"
      @update:formulariCostProfessor="formulariCostProfessor = $event"
      @update:mostrarDialogDurada="mostrarDialogDurada = $event"
      @update:mostrarDialogProfessor="mostrarDialogProfessor = $event"
      @update:mostrarDialogDiaHora="mostrarDialogDiaHora = $event"
      @update:mostrarDialogPreferenciaDia="mostrarDialogPreferenciaDia = $event"
      @update:mostrarDialogIncompatibilitat="mostrarDialogIncompatibilitat = $event"
      @update:mostrarDialogAgrupacio="mostrarDialogAgrupacio = $event"
      @update:mostrarDialogCostProfessor="mostrarDialogCostProfessor = $event"
      @update:mostrarDialogIntents="mostrarDialogIntents = $event"
      @update:mostrarDialogIncompat="mostrarDialogIncompat = $event"
    />

    <PublicarVigilanciesDialog
      v-model:visible="mostrarPublicarDialog"
      :horari="result?.horari"
      :setmanes="publicarSetmanes"
      @publicat="onPublicat"
    />

    <footer class="footer-nav">
      <Button :label="t('scheduler.view.actions.previous')" icon="pi pi-chevron-left" text @click="pasAnterior" :disabled="pasActiu === 0 || loading" />
      <div class="spacer"></div>
      <Button id="btn-save" :label="t('scheduler.view.actions.saveChanges')" icon="pi pi-save" outlined :loading="savingRestr" :disabled="!configReady" @click="() => desarTotAlBackend()" />
      <Button :label="t('scheduler.view.actions.next')" icon="pi pi-chevron-right" iconPos="right" @click="pasSeguent" :disabled="pasActiu === 4 || loading" />
    </footer>
  </div>
</template>

<script setup>
import { avisaError } from '../api/errors.js'
import { avisosDeGrupsSenseNivell, tradueixMissatge } from './scheduler/missatges.js'
import { ref, onMounted, onBeforeUnmount, computed, watch, nextTick, provide } from 'vue'
import * as apiPlanificador from '../api/planificador'
import { ruta } from '../basePath'
import { dataAmbAny, dataIso } from '../dates'
import { useToast } from 'primevue/usetoast'
import { useI18n } from 'vue-i18n'

import Steps from 'primevue/steps'
import Button from 'primevue/button'
import Menu from 'primevue/menu'
import Message from 'primevue/message'
import ConfirmDialog from 'primevue/confirmdialog'
import PublicarVigilanciesDialog from '../components/PublicarVigilanciesDialog.vue'
import SchedulerDialogs from './scheduler/steps/SchedulerDialogs.vue'
import SchedulerStepAnalysis from './scheduler/steps/SchedulerStepAnalysis.vue'
import SchedulerStepConfig from './scheduler/steps/SchedulerStepConfig.vue'
import { iniciSenseCabuda } from './scheduler/duradaExamen.js'
import SchedulerStepGroups from './scheduler/steps/SchedulerStepGroups.vue'
import SchedulerStepRestrictions from './scheduler/steps/SchedulerStepRestrictions.vue'
import SchedulerStepResults from './scheduler/steps/SchedulerStepResults.vue'
import { getExamsUnics } from './scheduler/textUtils'
import { formatDateLocal, toDomId, isSameDay, parseIsoLocal as _parseIsoLocal, formatLocalDate, getWeekNumber } from './scheduler/dateUtils'
import { buildId, extreuNivell as _extreuNivell } from './scheduler/idUtils'
import { formatIncidentFull as formatIncidentFullRaw, formatIncidentShort as formatIncidentShortRaw } from './scheduler/incidentFormatters'
import { useAlliberamentsPerNivell } from './scheduler/useAlliberamentsPerNivell'
import { useSchedulerApi } from './scheduler/useSchedulerApi'
import { parametresDelMotor } from './scheduler/motors'
import { useSchedulerRestrictions } from './scheduler/useSchedulerRestrictions'
import { useSchedulerResults } from './scheduler/useSchedulerResults'
import { useSchedulerIncidencies } from './scheduler/useSchedulerIncidencies'
import { useSchedulerSlotsConfig } from './scheduler/useSchedulerSlotsConfig'
import { useDialegsInterns } from '../dialegsInterns'

const toast = useToast()
const { t, locale, te } = useI18n()

// ESTAT
const pasActiu = ref(0)
const stepperContainerRef = ref(null)
const loading = ref(true), generating = ref(false), savingRestr = ref(false)
const config = ref(null), selectedDates = ref([]), result = ref(null)
// L'ordre dels nivells (el de la Configuració d'exàmens), per a l'editor manual
provide('ordreNivells', computed(() => config.value?.nivells || []))
const modeEdicio = ref(false)
// Durades del titular i de l'examen
const duradesGrups = ref([])  // [{ id, nom, assignatures, durada, durada_examen }]
const duradaExamen = ref(1)
const editantDuradaId = ref(null)
const mostrarDialogDurada = ref(false)
const formulariDurada = ref({ nom: '', sessions: [], durada: 2, durada_examen: 1 })
const analisiLoading = ref(false), analisiResult = ref(null)
const analysisActiveIndex = ref(0)
const analysisTabInfo = computed(() => {
  const info = [
    {
      title: t('scheduler.view.analysis.tabs.perSlot.title'),
      desc: t('scheduler.view.analysis.tabs.perSlot.desc')
    },
    {
      title: t('scheduler.view.analysis.tabs.perGroup.title'),
      desc: t('scheduler.view.analysis.tabs.perGroup.desc')
    },
    {
      title: t('scheduler.view.analysis.tabs.teachersPerSlot.title'),
      desc: t('scheduler.view.analysis.tabs.teachersPerSlot.desc')
    }
  ]
  return info[analysisActiveIndex.value] || info[0]
})

const analysisFilaClass = (fila, idx, files) => {
  const currDia = String(fila?.dia || '')
  const prevDia = idx > 0 ? String(files[idx - 1]?.dia || '') : ''
  const blockSize = Math.max(1, Number(config.value?.durada_titular || 1))
  let dayIdx = 0
  for (let i = 0; i <= idx; i += 1) {
    if (String(files[i]?.dia || '') === currDia) {
      dayIdx += 1
    }
  }
  const groupIdx = Math.floor((dayIdx - 1) / blockSize)
  const prevDayIdx = dayIdx - 1
  const prevGroupIdx = Math.floor((prevDayIdx - 1) / blockSize)
  const isDayStart = idx === 0 || prevDia !== currDia
  const isBlockStart = isDayStart || prevGroupIdx !== groupIdx
  const variant = groupIdx % 2 === 0 ? 'even' : 'odd'
  return [
    `analysis-row-${variant}`,
    isDayStart ? 'analysis-row-day-start' : '',
    isBlockStart ? 'analysis-row-block-start' : ''
  ]
}
const mostrarDialogIntents = ref(false)
const mostrarDialogIncompat = ref(false)
const incompatibilitats = ref([])
const incompatErrorMsg = ref('')
const explicacioNoDisponible = ref(null) // referència de l'error si no s'ha pogut preparar l'explicació
const intentsLog = ref([])
const llistaAssignatures = ref([]), llistaProfessors = ref([]), llistaGrups = ref([]), llistaSessions = ref([]), llistaHoresDisponibles = ref([]), genConfigHoresArray = ref([])
// Una marca d'inici on no hi cap cap examen del nivell (avís a la graella)
const iniciNoHiCap = (nivell, hora) => iniciSenseCabuda({
  nivell,
  hora,
  hores: llistaHoresDisponibles.value,
  examens: llistaSessions.value,
  grups: duradesGrups.value,
  generalExamen: duradaExamen.value || config.value?.durada_examen,
  generalTitular: config.value?.durada_titular,
})

const recompteNivells = computed(() => result.value?.horari?.metadata?.recompte_nivells || {})
const recompteTotals = computed(() => {
  let esperats = 0
  let collocats = 0
  for (const info of Object.values(recompteNivells.value || {})) {
    esperats += Number(info?.esperats || 0)
    collocats += Number(info?.collocats || 0)
  }
  return { esperats, collocats }
})
const recompteTotalsText = computed(() => (
  recompteTotals.value.esperats > 0
    ? `${recompteTotals.value.collocats}/${recompteTotals.value.esperats}`
    : '—'
))
const recompteTooltip = computed(() => {
  const entries = Object.entries(recompteNivells.value || {})
  if (!entries.length) return ''
  return entries
    .map(([nivell, info]) => `${nivell}: ${info?.collocats || 0}/${info?.esperats || 0}`)
    .join('\n')
})

const passos = computed(() => ([
  { label: t('scheduler.view.steps.dates'), command: () => { pasActiu.value = 0 } },
  { label: t('scheduler.view.steps.groups'), command: () => { pasActiu.value = 1 } },
  { label: t('scheduler.view.steps.restrictions'), command: () => { pasActiu.value = 2 } },
  { label: t('scheduler.view.steps.analysis'), command: () => { pasActiu.value = 3 } },
  { label: t('scheduler.view.steps.generation'), command: () => { pasActiu.value = 4 } }
]))
// Motors i paràmetres carregats des de l'API (GET /api/scheduler/motors)
const motorsMetadata = ref([])
// Si la clau no existeix, el text que ve del backend (t() avisaria a la consola)
const i18nWithFallback = (key, fallback, params = undefined) => (te(key) ? t(key, params) : fallback)

const localizeMotorLabel = (motorId, fallback) => i18nWithFallback(`scheduler.motors.${motorId}`, fallback || motorId)

const localizeMotorParam = (paramKey, cfg = {}) => {
  const baseKey = `scheduler.motors.params.${paramKey}`
  const options = Array.isArray(cfg.options)
    ? cfg.options.map((opt) => ({
      ...opt,
      label: i18nWithFallback(`${baseKey}.options.${opt?.value}`, opt?.label || String(opt?.value || ''))
    }))
    : cfg.options

  return {
    ...cfg,
    label: i18nWithFallback(`${baseKey}.label`, cfg.label || paramKey),
    help: i18nWithFallback(`${baseKey}.help`, cfg.help || ''),
    options
  }
}

const motors = computed(() => motorsMetadata.value.map((m) => ({ label: localizeMotorLabel(m.id, m.label), value: m.id })))
const genConfig = ref({
  motor: 'v3',
  nivells_actius: [],
})

const currentMotorMeta = computed(() => motorsMetadata.value.find(m => m.id === genConfig.value.motor))
const mainParams = computed(() => {
  const meta = currentMotorMeta.value
  if (!meta?.param_labels) return []
  return Object.entries(meta.param_labels)
    .filter(([, cfg]) => cfg.main)
    .map(([key, cfg]) => ({ key, ...localizeMotorParam(key, cfg) }))
})
const advancedParams = computed(() => {
  const meta = currentMotorMeta.value
  if (!meta?.param_labels) return []
  return Object.entries(meta.param_labels)
    .filter(([, cfg]) => !cfg.main)
    .map(([key, cfg]) => ({ key, ...localizeMotorParam(key, cfg) }))
})

// Aplica defaults del motor seleccionat al genConfig
const aplicarDefaultsMotor = (motorId) => {
  const meta = motorsMetadata.value.find(m => m.id === motorId)
  Object.assign(genConfig.value, parametresDelMotor(meta))
}

// Quan canvia el motor, actualitza els params amb els defaults nous
watch(() => genConfig.value.motor, (nouMotor) => {
  aplicarDefaultsMotor(nouMotor)
})

watch(() => config.value?.durada_titular, (val, prev) => {
  if (!configReady.value || val === prev) return
  scheduleConfigSave()
})

watch(duradaExamen, (val, prev) => {
  if (!configReady.value || val === prev) return
  scheduleConfigSave()
})

const mostrarParametresAvancats = ref(false)
const configReady = ref(false)
// La càrrega inicial ha fallat: no es pot desar ni generar fins que es torni a carregar
const carregaFallida = ref(false)
let configSaveTimer = null
let configSaveIdleId = null
const pesos = ref({
  restriccio_dura: 1000,
  restriccio_dura_violada: 10000,
  // Positius: amb 0 la preferència no fa res. La «mateixa data i hora» té com a base restriccio_dura.
  preferencia_mateix_dia: 500,
  preferencia_dies_diferents: 500
})
const pesosInfo = computed(() => ({
  restriccio_dura: {
    label: t('scheduler.view.weights.restriccioDura.label'),
    desc: t('scheduler.view.weights.restriccioDura.desc')
  },
  restriccio_dura_violada: {
    label: t('scheduler.view.weights.restriccioDuraViolada.label'),
    desc: t('scheduler.view.weights.restriccioDuraViolada.desc')
  },
  preferencia_mateix_dia: {
    label: t('scheduler.view.weights.preferenciaMateixDia.label'),
    desc: t('scheduler.view.weights.preferenciaMateixDia.desc')
  },
  preferencia_dies_diferents: {
    label: t('scheduler.view.weights.preferenciaDiesDiferents.label'),
    desc: t('scheduler.view.weights.preferenciaDiesDiferents.desc')
  }
}))

// Defaults sincronitzats amb backend (planificador/compartit/constants.py)
const costosProfessors = ref({
  globals: { substitucio: 80, abans_jornada: 30, despres_jornada: 30, no_treballa_dia: 60 },
  individuals: {}
})
const costosInfo = computed(() => ({
  substitucio: {
    label: t('scheduler.dialogs.cost.fields.substitution'),
    desc: t('scheduler.view.costs.substitucioDesc')
  },
  abans_jornada: {
    label: t('scheduler.dialogs.cost.fields.beforeShift'),
    desc: t('scheduler.view.costs.abansJornadaDesc')
  },
  despres_jornada: {
    label: t('scheduler.dialogs.cost.fields.afterShift'),
    desc: t('scheduler.view.costs.despresJornadaDesc')
  },
  no_treballa_dia: {
    label: t('scheduler.dialogs.cost.fields.noWorkDay'),
    desc: t('scheduler.view.costs.noTreballaDiaDesc')
  }
}))
const costosProfessorsIndividuals = computed(() => {
  const globals = costosProfessors.value.globals || {}
  return Object.entries(costosProfessors.value.individuals || {}).map(([professor, data]) => ({
    professor,
    substitucio: data.substitucio ?? globals.substitucio ?? 0,
    abans_jornada: data.abans_jornada ?? globals.abans_jornada ?? 0,
    despres_jornada: data.despres_jornada ?? globals.despres_jornada ?? 0,
    no_treballa_dia: data.no_treballa_dia ?? globals.no_treballa_dia ?? 0,
  }))
})

const restriccionsProfessors = ref([])
const restriccionsDiesHores = ref([])
const restriccionsPreferencies = ref([])
const restriccionsIncompatibilitats = ref([])
const restriccionsMateixSlot = ref([])
const professorsHorariEstricte = ref([])
const preferencies = ref([])

// Pins = sessions que tenen restricció dia_fix + hora_fix (derivat de restriccionsDiesHores)
const pinnedNoms = computed(() => {
  const noms = new Set()
  for (const r of restriccionsDiesHores.value) {
    if (r.tipus === 'fixar' && r.dia && r.hora) {
      (r.assignatures || []).forEach((a) => noms.add(a))
    }
  }
  return noms
})

// Assignatures de les restriccions que ja no són a la configuració d'exàmens
// (p.ex. d'un curs anterior): no s'apliquen a cap examen
const assignaturesInexistents = ref([])
const carregarAssignaturesInexistents = async () => {
  try {
    const { data } = await apiPlanificador.restriccions()
    assignaturesInexistents.value = data.assignatures_inexistents || []
  } catch {
    assignaturesInexistents.value = []
  }
}
const treureAssignaturesInexistents = async () => {
  try {
    const { data } = await apiPlanificador.treuInexistents()
    aplicarRestriccions(data.restriccions)
    assignaturesInexistents.value = []
    toast.add({ severity: 'success', summary: t('scheduler.view.staleSubjects.removed', { count: data.trets.length }, data.trets.length), life: 4000 })
  } catch (errorCapturat) {
    avisaError(errorCapturat, () => toast.add({ severity: 'error', summary: t('common.error') }))
  }
}

// L'últim horari generat o editat: el backend el recorda, i en tornar a la
// pantalla (o des d'un altre ordinador) es recupera si no n'hi ha cap a la vista
const resultatRecuperat = ref(null)
const ultimResultatDesat = ref(null)
const recuperarUltimResultat = async () => {
  if (result.value) return
  try {
    const { data } = await apiPlanificador.ultimResultat()
    if (data?.resultat?.horari?.dies?.length && !result.value) {
      result.value = data.resultat
      resultatRecuperat.value = data.resultat
      ultimResultatDesat.value = new Date(data.desat).toLocaleString(locale.value)
      // Un horari desat abans de les incidències amb dades: es recalcula per tenir-les
      if (data.resultat.horari.metadata?.format_incidencies !== 2) await recalcularCostVisualitzacio({ desa: false })
    }
  } catch {
    // Sense horari recuperat, la pantalla funciona igual
  }
}

// La càrrega de la pantalla (també «Torna a carregar» si ha fallat)
const carrega = () => carregarDades().then(recuperarUltimResultat)

// Dates d'un curs anterior: la configuració d'exàmens és la del curs actual
// (el backend tampoc deixa publicar-hi)
const cursAnterior = ref(null)
// Quin horari (XML) fa servir el planificador: el de la primera data planificada
const horariPlanificacio = ref(null)
let temporitzadorCurs = null
// Respostes fora d'ordre: només s'aplica la de les últimes dates triades
let versioDates = 0
watch(selectedDates, (dates) => {
  clearTimeout(temporitzadorCurs)
  temporitzadorCurs = setTimeout(async () => {
    const versio = ++versioDates
    const vigent = () => versio === versioDates
    const llista = (dates || []).map(formatLocalDate)
    try {
      const anterior = horariPlanificacio.value?.data_referencia
      const { data: horari } = await apiPlanificador.horari({ params: { dates: llista.join(',') || undefined } })
      if (!vigent()) return
      horariPlanificacio.value = horari
      // Amb un altre horari, els professors, grups i hores són uns altres
      if (anterior && horari.data_referencia !== anterior) await carregarDadesHorari(horari.data_referencia, vigent)
    } catch {
      // Sense aquesta informació no es mostra l'avís; la resta funciona igual
    }
    if (!vigent()) return
    if (!llista.length) {
      cursAnterior.value = null
      return
    }
    try {
      const { data } = await apiPlanificador.cursDates({ params: { dates: llista.join(',') } })
      if (vigent()) cursAnterior.value = data.curs_anterior
    } catch {
      if (vigent()) cursAnterior.value = null
    }
  }, 300)
}, { deep: true })

const onPinChanged = async () => {
  try {
    const { data } = await apiPlanificador.restriccions()
    aplicarRestriccions(data.restriccions)
  } catch (err) {
    console.error('Error recarregant restriccions:', err)
  }
}

const clearAllPins = async () => {
  const unpins = Array.from(pinnedNoms.value)
  if (!unpins.length) return
  try {
    await apiPlanificador.pins({ pins: [], unpins })
    await onPinChanged()
  } catch (err) {
    console.error('Error desfixant tot:', err)
  }
}

// Dies de la setmana (font única)
const diesSetmana = ['Dilluns', 'Dimarts', 'Dimecres', 'Dijous', 'Divendres']
const dayLabels = computed(() => ({
  Dilluns: t('scheduler.days.monday'),
  Dimarts: t('scheduler.days.tuesday'),
  Dimecres: t('scheduler.days.wednesday'),
  Dijous: t('scheduler.days.thursday'),
  Divendres: t('scheduler.days.friday'),
  Dissabte: t('scheduler.days.saturday'),
  Diumenge: t('scheduler.days.sunday'),
}))
const getDayLabel = (dayName) => dayLabels.value[dayName] || dayName
const slotsValidsPerNivell = ref({})
const horesPerNivell = ref({}) // Format: { "1-BATX": ["09:00", "11:30"], ... }

const {
  alliberamentsPerNivell,
  datesPerNivellModel,
  sincronitzarDatesGlobals,
  onDatesChange,
  getDatesPerNivellOrdenades,
  formatDataCurta,
  formatDataSencera,
  isAlliberat,
  isIniciExamen,
  toggleAlliberat,
  toggleIniciExamen,
  menuFila,
  menuColumna,
  menuFilaItems,
  menuColumnaItems,
  mostrarMenuFila,
  mostrarMenuColumna,
} = useAlliberamentsPerNivell({
  t,
  locale,
  genConfig,
  config,
  selectedDates,
  configReady,
  scheduleConfigSave,
  llistaHoresDisponibles,
  formatDateLocal,
  parseIsoLocal: _parseIsoLocal,
  isSameDay,
})

// Model per al MultiSelect d'hores per nivell (mostra buit si usa globals)
const horesPerNivellModel = computed(() => {
  const result = {}
  for (const nivell of (genConfig.value?.nivells_actius || [])) {
    result[nivell] = horesPerNivell.value[nivell] || []
  }
  return result
})

// Hores úniques per la graella global (ordenades segons l'ordre del XML)
const horesGraella = computed(() => {
  const seleccionades = new Set(genConfigHoresArray.value || [])
  return llistaHoresDisponibles.value.filter(h => seleccionades.has(h))
})
const {
  serialitzarSlotsValidsPerNivell,
} = useSchedulerSlotsConfig({
  horesPerNivell,
  horesPerNivellModel,
  slotsValidsPerNivell,
  horesGraella,
  llistaHoresDisponibles,
  diesSetmana,
})

const imprimirAnalisi = () => {
  window.print()
}

const imprimirHorari = async () => {
  const prevMode = modeEdicio.value
  if (prevMode) modeEdicio.value = false
  await nextTick()
  window.print()
  if (prevMode) {
    setTimeout(() => { modeEdicio.value = true }, 0)
  }
}

// Els informes d'Analitzar arriben com a dades
const llista = (valor) => (Array.isArray(valor) ? valor : [])
const perSessioParsed = computed(() => llista(analisiResult.value?.per_sessio))
const perSlotsParsed = computed(() => llista(analisiResult.value?.per_slots))
const professorsSlotParsed = computed(() => llista(analisiResult.value?.professors_slot))

// Les restriccions tal com es van carregar: en desar, es conserva el que la pantalla no edita
const restriccionsCarregades = ref({})
const aplicarRestriccions = (r) => {
  restriccionsCarregades.value = r || {}
  const dures = r.restriccions_dures || {}

  const profMap = dures.professors_limit_dies_especifics || {}
  restriccionsProfessors.value = Object.entries(profMap)
    .filter(([professor]) => !String(professor).startsWith('_pes_'))
    .map(([professor, data]) => ({
      id: buildId(),
      professor,
      assignatures: data?.assignatures || [],
      dies: data?.dies_restringits || [],
      max_examens: data?.max_examens ?? 0,
      pes: data?.pes_penalitzacio ?? 0
    }))

  professorsHorariEstricte.value = Array.isArray(dures.professors_horari_estricte) ? [...dures.professors_horari_estricte] : []

  const diesFix = dures.assignatures_dia_fix || {}
  const horesFix = dures.assignatures_hora_fix || {}
  const claus = new Set(
    [...Object.keys(diesFix), ...Object.keys(horesFix)].filter((clau) => !String(clau).startsWith('_pes_'))
  )
  const entresFixar = Array.from(claus).map((clau) => ({
    id: buildId(),
    tipus: 'fixar',
    assignatures: [clau],
    dia: diesFix[clau] || '',
    hora: horesFix[clau] || '',
    teDia: !!diesFix[clau],
    teHora: !!horesFix[clau]
  }))
  const entresProhibir = (dures.assignatures_slot_prohibit || []).map((p) => ({
    id: buildId(),
    tipus: 'prohibir',
    assignatures: p.assignatures || [],
    dia: p.dia || '',
    hora: p.hora || '',
    teDia: !!p.dia,
    teHora: !!p.hora
  }))
  restriccionsDiesHores.value = [...entresFixar, ...entresProhibir]

  const incompat = dures.no_mateix_slot || {}
  restriccionsIncompatibilitats.value = Object.entries(incompat)
    .filter(([nom]) => !String(nom).startsWith('_pes_'))
    .map(([nom, assignatures]) => {
      const pesRaw = incompat[`_pes_${nom}`]
      const pes = Array.isArray(pesRaw) ? (pesRaw[0] ?? 100) : (pesRaw ?? 100)
      return ({
        id: buildId(),
        nom,
        assignatures: Array.isArray(assignatures) ? assignatures : [assignatures].filter(Boolean),
        pes
      })
    })

  const mateixSlot = Array.isArray(dures.mateix_slot) ? dures.mateix_slot : []
  restriccionsMateixSlot.value = mateixSlot.map((item, idx) => {
    if (item && typeof item === 'object' && !Array.isArray(item)) {
      return {
        id: buildId(),
        nom: item.nom || t('scheduler.view.defaults.groupName', { index: idx + 1 }),
        assignatures: Array.isArray(item.assignatures) ? item.assignatures : []
      }
    }
    return {
      id: buildId(),
      nom: t('scheduler.view.defaults.groupName', { index: idx + 1 }),
      assignatures: Array.isArray(item) ? item : [item].filter(Boolean)
    }
  })

  const prefs = []
  const prefMateix = r.preferencies?.mateix_dia || []
  const prefDif = r.preferencies?.dies_diferents || []
  const prefSlot = r.preferencies?.mateix_slot || []
  prefMateix.forEach(item => prefs.push({ id: buildId(), tipus: 'mateix_dia', assignatures: item.assignatures || [], pes: item.pes ?? 50 }))
  prefDif.forEach(item => prefs.push({ id: buildId(), tipus: 'dies_diferents', assignatures: item.assignatures || [], pes: item.pes ?? 75 }))
  prefSlot.forEach(item => prefs.push({ id: buildId(), tipus: 'mateix_slot', assignatures: item.assignatures || [], pes: item.pes ?? 100 }))

  const noMateixDia = dures.no_mateix_dia || []
  noMateixDia.forEach(item => {
    const assignatures = Array.isArray(item) ? item : [item].filter(Boolean)
    prefs.push({ id: buildId(), tipus: 'no_mateix_dia', assignatures, pes: 100 })  // 100% = obligatori
  })

  restriccionsPreferencies.value = prefs
  preferencies.value = prefs.map((item, idx) => ({ ...item, __id: `${item.tipus}-${idx}` }))

  const slotsValidsData = dures.slots_valids_per_nivell || {}
  const perNivell = {}
  Object.entries(slotsValidsData).forEach(([nivell, perDia]) => {
    const set = new Set()
    Object.entries(perDia || {}).forEach(([dia, hores]) => {
      (hores || []).forEach((hora) => set.add(`${dia}-${hora}`))
    })
    perNivell[nivell] = set
  })
  slotsValidsPerNivell.value = perNivell
}

// Serialitzar alliberaments per enviar al backend (dates a string YYYY-MM-DD local)
const serializeAlliberaments = () => {
  const result = {}
  for (const [nivell, data] of Object.entries(alliberamentsPerNivell.value || {})) {
    result[nivell] = {
      durada: data.durada || 1,
      dates: (data.dates || []).map(d => formatDateLocal(d)).filter(d => d !== null),
      config: data.config || {}
    }
  }
  return result
}

const obrirDialogDurada = () => {
  editantDuradaId.value = null
  formulariDurada.value = { nom: '', sessions: [], durada: config.value?.durada_titular || 1, durada_examen: duradaExamen.value }
  mostrarDialogDurada.value = true
}

const obrirEditarDuradaGrup = (grup) => {
  editantDuradaId.value = grup.id
  formulariDurada.value = { nom: grup.nom || '', sessions: [...(grup.assignatures || [])], durada: grup.durada || 1, durada_examen: grup.durada_examen ?? duradaExamen.value }
  mostrarDialogDurada.value = true
}

const desarDialogDurada = () => {
  const { nom, sessions, durada, durada_examen } = formulariDurada.value
  if (editantDuradaId.value !== null) {
    const idx = duradesGrups.value.findIndex(g => g.id === editantDuradaId.value)
    if (idx !== -1) {
      duradesGrups.value[idx] = { ...duradesGrups.value[idx], nom, assignatures: sessions, durada, durada_examen }
    }
  } else {
    duradesGrups.value.push({ id: Date.now(), nom, assignatures: sessions, durada, durada_examen })
  }
  mostrarDialogDurada.value = false
  scheduleConfigSave()
}

const eliminarDuradaGrup = (id) => {
  duradesGrups.value = duradesGrups.value.filter(g => g.id !== id)
  scheduleConfigSave()
}

// Un sol flux de desament de la configuració i les dates: l'automàtic i
// l'explícit van a la mateixa cua, perquè un desament antic no arribi
// després d'un de nou. Si falla, l'error es propaga a qui l'ha demanat.
let cuaDesamentConfig = Promise.resolve()
const desarMotorConfig = (opts = {}) => {
  if (!config.value) return Promise.resolve()
  const { silent = false } = opts || {}
  const desa = async () => {
    sincronitzarDatesGlobals()
    // Desar hores tal qual (format XML) + hores per nivell + alliberaments + durades per grups
    await apiPlanificador.desaConfiguracio({
      durada_titular: config.value.durada_titular,
      durada_examen: duradaExamen.value,
      durades_grups: duradesGrups.value.map(({ id, ...rest }) => rest),
      nivells_actius: genConfig.value.nivells_actius,
      alliberaments_per_nivell: serializeAlliberaments()
    })
    await desarDates()
    if (!silent) {
      toast.add({ severity: 'success', summary: t('scheduler.view.messages.configSaved') })
    }
  }
  const desament = cuaDesamentConfig.then(desa, desa)
  cuaDesamentConfig = desament.catch(() => {})
  return desament
}

function scheduleConfigSave() {
  if (!configReady.value) return
  if (configSaveTimer) clearTimeout(configSaveTimer)
  if (configSaveIdleId && typeof window !== 'undefined' && typeof window.cancelIdleCallback === 'function') {
    window.cancelIdleCallback(configSaveIdleId)
    configSaveIdleId = null
  }
  configSaveTimer = setTimeout(() => {
    configSaveTimer = null
    const runSave = () => {
      configSaveIdleId = null
      // El desament automàtic no molesta amb avisos; l'explícit sí que avisa
      desarMotorConfig({ silent: true }).catch((e) => console.error(e))
    }
    if (typeof window !== 'undefined' && typeof window.requestIdleCallback === 'function') {
      configSaveIdleId = window.requestIdleCallback(runSave, { timeout: 800 })
      return
    }
    runSave()
  }, 400)
}

const flushPendingConfigSave = async () => {
  if (!configReady.value) return
  if (configSaveTimer) {
    clearTimeout(configSaveTimer)
    configSaveTimer = null
  }
  if (configSaveIdleId && typeof window !== 'undefined' && typeof window.cancelIdleCallback === 'function') {
    window.cancelIdleCallback(configSaveIdleId)
    configSaveIdleId = null
  }
  await desarMotorConfig({ silent: true })
}

const desarDates = async () => {
  const dates = selectedDates.value.map(formatLocalDate)
  await apiPlanificador.desaDates({ selected_dates: dates })
}

// Ref indirecta per desarTotAlBackend (es resol després de useSchedulerRestrictions)
const _desarTotAlBackendRef = ref(null)

const {
  carregarDades,
  carregarDadesHorari,
  onNivellsChange,
  generarHorari,
  analitzarDisponibilitat,
  recalcularCostVisualitzacio,
} = useSchedulerApi({
  t,
  toast,
  loading,
  generating,
  analisiLoading,
  analisiResult,
  result,
  config,
  configReady,
  carregaFallida,
  motorsMetadata,
  genConfig,
  genConfigHoresArray,
  selectedDates,
  llistaHoresDisponibles,
  llistaAssignatures,
  llistaProfessors,
  llistaGrups,
  llistaSessions,
  horesPerNivell,
  alliberamentsPerNivell,
  duradesGrups,
  duradaExamen,
  costosProfessors,
  pesos,
  intentsLog,
  incompatibilitats,
  incompatErrorMsg,
  explicacioNoDisponible,
  mostrarDialogIncompat,
  mostrarDialogIntents,
  pasActiu,
  getDataReferenciaScheduler: () => dataReferenciaScheduler.value,
  aplicarDefaultsMotor,
  sincronitzarDatesGlobals,
  aplicarRestriccions,
  serializeAlliberaments,
  desarMotorConfig,
  flushPendingConfigSave,
  desarTotAlBackend: (...args) => _desarTotAlBackendRef.value?.(...args),
  formatLocalDate,
  horariPlanificacio,
})

const {
  mostrarDialogProfessor,
  professorEditantId,
  formulariProfessor,
  mostrarDialogDiaHora,
  diaHoraEditantId,
  formulariDiaHora,
  mostrarDialogPreferenciaDia,
  preferenciaEditantId,
  formulariPreferencia,
  tipusPreferenciaDia,
  mostrarDialogIncompatibilitat,
  incompatEditantId,
  formulariIncompat,
  mostrarDialogAgrupacio,
  agrupacioEditantId,
  formulariAgrupacio,
  mostrarDialogCostProfessor,
  costProfessorEditantId,
  formulariCostProfessor,
  filtreNivellAgrupacio,
  nivellsFiltreOptions,
  sessionsFiltrades,
  agrupacionsFiltrades,
  sessionsSoltes,
  obrirDialogProfessor,
  desarDialogProfessor,
  obrirDialogDiaHora,
  desarDialogDiaHora,
  obrirDialogPreferenciaDia,
  desarDialogPreferenciaDia,
  obrirDialogIncompatibilitat,
  desarDialogIncompatibilitat,
  obrirDialogAgrupacio,
  desarDialogAgrupacio,
  eliminarAgrupacio,
  obrirDialogCostProfessor,
  desarDialogCostProfessor,
  eliminarCostProfessor,
  desarTotAlBackend,
} = useSchedulerRestrictions({
  t,
  toast,
  config,
  genConfig,
  llistaSessions,
  llistaProfessors,
  restriccionsProfessors,
  restriccionsDiesHores,
  restriccionsPreferencies,
  restriccionsIncompatibilitats,
  restriccionsMateixSlot,
  professorsHorariEstricte,
  costosProfessors,
  pesos,
  restriccionsCarregades,
  savingRestr,
  configReady,
  flushPendingConfigSave,
  serialitzarSlotsValidsPerNivell,
  buildId,
  extreuNivell: _extreuNivell,
})
_desarTotAlBackendRef.value = desarTotAlBackend

const formatIncidentFull = (group, incident) => formatIncidentFullRaw(group, incident, t)
const formatIncidentShort = (group, incident) => formatIncidentShortRaw(group, incident, t)

const tornarGestor = () => { window.history.pushState({}, '', ruta()); window.dispatchEvent(new PopStateEvent('popstate')) }
const mostrarPublicarDialog = ref(false)
const publicarSetmanes = ref([])

const publicarVigilancies = () => {
  if (!result.value?.horari || !selectedDates.value?.length) return
  // Construir setmanes des de horarisPerSetmana: [{Dilluns: "2026-02-02", ...}, ...]
  const datesSorted = [...selectedDates.value].sort((a, b) => a - b)
  const setmanesMap = []
  let setmanaActual = null
  datesSorted.forEach(data => {
    const numSetmana = getWeekNumber(data)
    if (!setmanaActual || setmanaActual._num !== numSetmana) {
      setmanaActual = { _num: numSetmana }
      setmanesMap.push(setmanaActual)
    }
    const diaNom = data.toLocaleDateString('ca-ES', { weekday: 'long' })
    const diaNomCap = diaNom.charAt(0).toUpperCase() + diaNom.slice(1)
    setmanaActual[diaNomCap] = formatLocalDate(data)
  })
  // Netejar _num intern
  publicarSetmanes.value = setmanesMap.map(s => {
    const { _num, ...rest } = s
    return rest
  })
  mostrarPublicarDialog.value = true
}

const onPublicat = (data) => {
  toast.add({
    severity: 'success',
    summary: t('scheduler.view.messages.vigilanciesPublished', { count: data.vigilancies_creades }, data.vigilancies_creades),
    life: 5000,
  })
}
const eliminarRestriccio = (tipus, id) => {
  if (tipus === 'professors') restriccionsProfessors.value = restriccionsProfessors.value.filter(r => r.id !== id)
  else if (tipus === 'diesHores') restriccionsDiesHores.value = restriccionsDiesHores.value.filter(r => r.id !== id)
  else if (tipus === 'incompatibilitats') restriccionsIncompatibilitats.value = restriccionsIncompatibilitats.value.filter(r => r.id !== id)
  else if (tipus === 'mateixSlot') restriccionsMateixSlot.value = restriccionsMateixSlot.value.filter(r => r.id !== id)
}

const eliminarPreferencia = (id) => {
  restriccionsPreferencies.value = restriccionsPreferencies.value.filter(r => r.id !== id)
}
const pasSeguent = () => pasActiu.value++
const pasAnterior = () => pasActiu.value--

const centerActiveStep = (behavior = 'smooth') => {
  const container = stepperContainerRef.value
  if (!container) return
  const activeItem = container.querySelector('.p-steps-item.p-steps-item-active')
  if (!activeItem) return
  const maxScroll = container.scrollWidth - container.clientWidth
  if (maxScroll <= 0) return

  const containerRect = container.getBoundingClientRect()
  const itemRect = activeItem.getBoundingClientRect()
  const current = container.scrollLeft
  const itemCenter = current + (itemRect.left - containerRect.left) + (itemRect.width / 2)
  const target = Math.max(0, Math.min(maxScroll, itemCenter - (container.clientWidth / 2)))
  container.scrollTo({ left: target, behavior })
}

watch(pasActiu, async () => {
  await nextTick()
  requestAnimationFrame(() => centerActiveStep('smooth'))
})

const onStepperResize = () => {
  centerActiveStep('auto')
}
const dataReferenciaScheduler = computed(() => {
  if (!selectedDates.value?.length) return null
  const datesSorted = [...selectedDates.value].sort((a, b) => a - b)
  const d = datesSorted[0]
  // En hora local: toISOString() (UTC) donava el dia anterior
  return d instanceof Date ? dataIso(d) : null
})

const {
  incidenciesAgrupades,
  logsEnllacos,
  logsIncidencies,
  incidenciesCount,
  bestIntent,
  horesExamenConfig,
  getSlotPerHora,
  horarisPerSetmana,
  getSessionsPerNivell,
  onHorariActualitzat,
  onCostChanged,
} = useSchedulerResults({
  t,
  locale,
  toast,
  result,
  selectedDates,
  llistaHoresDisponibles,
  alliberamentsPerNivell,
  duradesGrups,
  duradaExamen,
  config,
  intentsLog,
  diesSetmana,
  getWeekNumber,
  getDayLabel,
})
const {
  getAvisosIconsExamen,
  getAvisosTitleExamen,
  getNivellClass,
} = useSchedulerIncidencies({
  t,
  logsIncidencies,
  logsEnllacos,
  result,
})

// «Enrere» tanca aquests diàlegs com la creu (dialegsInterns.js)
useDialegsInterns({
  'planificador-durada': mostrarDialogDurada,
  'planificador-professor': mostrarDialogProfessor,
  'planificador-dia-hora': mostrarDialogDiaHora,
  'planificador-preferencia-dia': mostrarDialogPreferenciaDia,
  'planificador-incompatibilitat': mostrarDialogIncompatibilitat,
  'planificador-agrupacio': mostrarDialogAgrupacio,
  'planificador-cost-professor': mostrarDialogCostProfessor,
  'planificador-intents': mostrarDialogIntents,
  'planificador-incompatibilitats': mostrarDialogIncompat,
  'planificador-publica': mostrarPublicarDialog,
})

onMounted(() => {
  carrega()
  carregarAssignaturesInexistents()
  nextTick(() => requestAnimationFrame(() => centerActiveStep('auto')))
  window.addEventListener('resize', onStepperResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', onStepperResize)
})
</script>

<style src="./scheduler/SchedulerView.css"></style>
