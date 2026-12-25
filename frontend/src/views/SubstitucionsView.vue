<template>
  <div class="substitucions-view">
    <div class="view-header">
      <h2><i class="pi pi-clipboard icona-text icona-titol" aria-hidden="true"></i>{{ $t('substitutions.title') }}</h2>
      <div class="subtitle-row">
        <p class="subtitle">{{ dataFormatada }}</p>
        <div class="day-stats">
          <Badge :value="substitucions.length" severity="info" class="day-badge" />
          <span class="day-stat-label">{{ $t('substitutions.stats.substitutionsLabel') }}</span>
          <button type="button" class="day-stat-link" @click="anarAVigilancies">
            <Badge :value="vigilanciesCount" severity="success" class="day-badge" />
            <span class="day-stat-label">{{ $t('substitutions.stats.vigilanciesLabel') }}</span>
          </button>
        </div>
      </div>
    </div>

    <div v-if="!senseXml" class="toolbar">
      <div class="actions">
        <Button
          :label="$t('substitutions.actions.generatePending')"
          icon="pi pi-bolt"
          @click="generarPendents"
          :loading="loading"
          class="p-button-success"
          v-tooltip.bottom="$t('substitutions.actions.generatePendingHint')"
        />
        <Button
          :label="$t('substitutions.actions.regenerateAll')"
          icon="pi pi-refresh"
          @click="regenerarTot"
          :loading="loading"
          class="p-button-warn"
          v-tooltip.bottom="$t('substitutions.actions.regenerateAllHint')"
        />
        <Button
          :label="$t('common.new')"
          icon="pi pi-plus"
          @click="obrirDialogNou"
          class="p-button-primary"
        />
        <Button
          :label="$t('substitutions.actions.savePdf')"
          icon="pi pi-file-pdf"
          @click="mostrarDialegPDF"
          class="p-button-success"
          outlined
          v-tooltip.bottom="$t('substitutions.actions.savePdfHint')"
        />
        <Button
          :label="$t('substitutions.actions.guardOrder')"
          icon="pi pi-table"
          @click="mostrarOrdreGuardies = true"
          outlined
          v-tooltip.bottom="$t('substitutions.actions.guardOrderHint')"
        />
      </div>

      <div class="stats" v-if="substitucions.length > 0">
        <div class="stat-card">
          <span class="stat-value">{{ substitucions.length }}</span>
          <span class="stat-label">{{ $t('common.total') }}</span>
        </div>
        <div class="stat-card assignades">
          <span class="stat-value">{{ substitucionsAssignades }}</span>
          <span class="stat-label">{{ $t('substitutions.stats.assigned') }}</span>
        </div>
        <div class="stat-card pendents">
          <span class="stat-value">{{ substitucionsPendents }}</span>
          <span class="stat-label">{{ $t('substitutions.stats.pending') }}</span>
        </div>
      </div>
    </div>

    <div class="content-card">
      <AvisSenseHorari v-if="senseXml" />
      <AvisErrorCarrega v-else-if="errorCarregaSubstitucions" :missatge="$t('substitutions.errors.loadAvailable')" @reintenta="carregarSubstitucions()" />
      <Message v-for="avis in avisosEncadenades" :key="avis" severity="warn">{{ avis }}</Message>
      <TaulaSubstitucions
        v-if="!senseXml"
        :files="substitucions"
        :data="dataISO"
        :disponibles-de="disponiblesDe"
        :ordre="ordreFiles"
        :carregant="loading"
        @canvi="canviaCamp"
        @edita="editarAbsenciesProfessor"
        @esborra="esborraAbsenciesDeFila"
        @canvia-ordre="canviaOrdre"
      />
    </div>

    <GestioAbsenciesSubstitucions
      :absencies="absencies"
      :dataISOCurta="dataISOCurta"
      :dataISO="dataISO"
      :horesDisponibles="horesDisponibles"
      :loading="loading"
    />

    <!-- Diàleg de confirmació per eliminar -->
    <ConfirmDialog></ConfirmDialog>
    <ConflicteDialog
      v-model:visible="mostrarDialogConflicte"
      @reload="gestionarConflicte"
      @overwrite="executarOverwrite"
    />

    <PdfSubstitucionsDialogs :pdf="pdf" />
    <OrdreGuardiesDialog v-model:visible="mostrarOrdreGuardies" :data="dataISO" :es-admin="esAdmin" :es-super-admin="esSuperAdmin" />
  </div>
</template>

<script setup>
import { avisaFallada } from '../api/errors.js'
import AvisErrorCarrega from '../components/AvisErrorCarrega.vue'
import { useAvisTancarPestanya } from '../composables/useConfirmaSortida'
import AvisSenseHorari from '../components/AvisSenseHorari.vue'
import { onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useEdicioSubstitucions } from '../composables/useEdicioSubstitucions.js'
import { usePdfSubstitucions } from '../composables/usePdfSubstitucions.js'
import { dataTreball } from '../dataTreball'
import * as apiSubstitucions from '../api/substitucions'
import { useDadesSubstitucions } from '../composables/useDadesSubstitucions.js'

// Components PrimeVue
import PdfSubstitucionsDialogs from '../components/substitucions/PdfSubstitucionsDialogs.vue'
import OrdreGuardiesDialog from '../components/substitucions/OrdreGuardiesDialog.vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import GestioAbsenciesSubstitucions from '../components/substitucions/GestioAbsenciesSubstitucions.vue'
import Badge from 'primevue/badge'
import ConfirmDialog from 'primevue/confirmdialog'
import { useToast } from 'primevue/usetoast'
import { useAbsenciesSubstitucions } from '../composables/useAbsenciesSubstitucions.js'
import { useConfirm } from 'primevue/useconfirm'
import { useConfirmaEsborrar } from '../composables/useConfirmaEsborrar'
import ConflicteDialog from '../components/ConflicteDialog.vue'
import { useConflicte } from '../composables/useConflicte.js'
import { useRecarregaEnTornar } from '../composables/useRecarregaEnTornar.js'
import TaulaSubstitucions from '../components/substitucions/TaulaSubstitucions.vue'
import { useDialegsInterns } from '../dialegsInterns'

const toast = useToast()
const confirm = useConfirm()
const confirmaEsborrar = useConfirmaEsborrar()
const { t, locale } = useI18n()
const emit = defineEmits(['anar-vigilancies'])
defineProps({ esAdmin: { type: Boolean, default: false }, esSuperAdmin: { type: Boolean, default: false } })
const mostrarOrdreGuardies = ref(false)

const {
  avisosEncadenades,
  substitucions,
  totesAbsencies,
  vigilanciesCount,
  professors,
  absenciesCobertes,
  horesDisponibles,
  loading,
  errorCarregaSubstitucions,
  senseXml,
  dataISO,
  dataFormatada,
  dataISOCurta,
  substitucionsAssignades,
  substitucionsPendents,
  ordreFiles,
  canviaOrdre,
  carregarSubstitucions,
  carregarTotesAbsencies,
  carregarProfessors,
  carregarHores
} = useDadesSubstitucions({ dataTreball, locale })

const anarAVigilancies = () => {
  emit('anar-vigilancies')
}

const { mostrarDialogConflicte, obreSiConflicte, gestionarConflicte, executarOverwrite } = useConflicte(carregarSubstitucions)
// En tornar a la pestanya després d'una estona, les dades del dia, en silenci
useRecarregaEnTornar({ recarrega: () => carregarSubstitucions({ silenci: true }), ocupada: () => loading.value })

const mostrarAvisos = (avisos) => {
  if (!Array.isArray(avisos) || avisos.length === 0) return
  toast.add({
    severity: 'warn',
    summary: t('substitutions.messages.operationWarnings'),
    // Cada avís porta un codi i els seus paràmetres (backend: substitucions/schemas.AvisSubstitucions)
    detail: avisos.map(avis => t(`substitutions.avisos.${avis.codi}`, avis.params || {})).join('\n')
  })
}

// «Generades substitucions per Dilluns: 3 assignades, 1 sense cobertura», amb els números del backend
const textGeneracio = ({ regenerar_tot, nom_del_dia, assignades, pendents }) =>
  t(regenerar_tot ? 'substitutions.messages.regeneratedFor' : 'substitutions.messages.generatedFor', {
    dia: nom_del_dia,
    assignades: t('substitutions.messages.assignedCount', { count: assignades }, assignades),
    pendents: t('substitutions.messages.uncoveredCount', { count: pendents }, pendents)
  })

const mostrarResultatGeneracio = (data, summary = null) => {
  const { pendents, pendents_detall } = data
  const summaryText = summary ?? t('common.generated')
  toast.add({
    severity: pendents > 0 ? 'warn' : 'success',
    summary: summaryText,
    detail: textGeneracio(data),
    life: pendents > 0 ? 8000 : 3000
  })
  if (pendents > 0 && pendents_detall?.length) {
    const lines = pendents_detall.map(p => `${p.hora} — ${p.professor} (${p.assignatura}${p.grup ? ` ${p.grup}` : ''})`).join('\n')
    toast.add({
      severity: 'warn',
      summary: t('substitutions.senseCobertura'),
      detail: lines,
      life: 12000
    })
  }
  mostrarAvisos(data.avisos)
}

const generarPendents = async () => {
  loading.value = true
  try {
    const data = dataISO.value
    const resposta = await apiSubstitucions.genera(data, false)
    await carregarSubstitucions()
    mostrarResultatGeneracio(resposta)
  } catch (error) {
    console.error('Error generant substitucions:', error)
    avisaFallada(toast, t, error, t('substitutions.errors.generatePending'))
  } finally {
    loading.value = false
  }
}

const regenerarTot = async () => {
  // Confirmació abans de regenerar tot
  confirm.require({
    message: t('substitutions.confirm.regenerateAllMessage'),
    header: t('substitutions.confirm.regenerateAllTitle'),
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: t('substitutions.confirm.regenerateAllAccept'),
    rejectLabel: t('common.cancel'),
    accept: async () => {
      loading.value = true
      try {
        const data = dataISO.value
        const resposta = await apiSubstitucions.genera(data, true)

        await carregarSubstitucions()
        mostrarResultatGeneracio(resposta, t('common.regenerated'))
      } catch (error) {
        console.error('Error regenerant substitucions:', error)
        avisaFallada(toast, t, error, t('substitutions.errors.regenerateAll'))
      } finally {
        loading.value = false
      }
    }
  })
}

const { disponiblesDe, canviaCamp } = useEdicioSubstitucions({
  dataISO, totesAbsencies, substitucions, toast, t, confirm,
  obreSiConflicte, carregarSubstitucions
})

// Esborrar des de la fila: totes les absències d'aquell professor aquell dia
// (una sola hora es treu a «Gestionar absències»)
const esborraAbsenciesDeFila = (fila) => confirmarEliminarAbsenciesProf(fila.professor_absent)

// El diàleg de «Gestionar absències» rep l'estat sencer; la vista només l'obre,
// el tanca i edita o esborra des de les files
const absencies = useAbsenciesSubstitucions({ dataISO, professors, absenciesCobertes, totesAbsencies, horesDisponibles, loading, toast, t, confirmaEsborrar, obreSiConflicte, carregarSubstitucions, carregarTotesAbsencies })
// El full d'absències és només un full: en tancar la pestanya no es perden les hores marcades sense dir-ho
useAvisTancarPestanya(() => absencies.teHoresSenseDesar.value)
const {
  mostrarDialogGestio,
  obrirDialogNou,
  confirmarEliminarAbsenciesProf,
  editarAbsenciesProfessor,
  tancarDialogGestio
} = absencies

// Els diàlegs del PDF reben l'estat sencer; la vista només els obre
const pdf = usePdfSubstitucions({ dataISO, ordreFiles, horesDisponibles, toast, t, mostrarAvisos, carregarSubstitucions })
const { mostrarDialogPDF, mostrarDialogValidacions, mostrarDialegPDF } = pdf

defineExpose({ mostrarDialegPDF })

// «Enrere» tanca aquests diàlegs com la creu (dialegsInterns.js)
useDialegsInterns({
  'substitucions-absencies': { obert: () => mostrarDialogGestio.value, tanca: tancarDialogGestio },
  'substitucions-pdf': mostrarDialogPDF,
  'substitucions-pdf-avisos': mostrarDialogValidacions,
})

// Watch per canvis de data
watch(dataTreball, async () => {
  await carregarSubstitucions()
  // L'horari (professors i hores) i qui està de baixa depenen del dia
  await carregarHores()
  await carregarProfessors()
})

// Lifecycle

onMounted(async () => {
  await carregarHores()
  await carregarProfessors()
  await carregarSubstitucions()
})
</script>

<style scoped src="./vista.css"></style>
<style scoped src="./capcaleraVista.css"></style>

<style scoped src="../components/substitucions/desplegablesSubstitucions.css"></style>

<style scoped>
.substitucions-view {
  width: 100%;
}

/* La taula fa de targeta ella mateixa (taules.css, .taula-dades), com a Vigilàncies */
.content-card {
  margin-top: var(--espai-2);
}

.stats {
  display: flex;
  gap: var(--espai-4);
}

:deep(.substitucions-view .p-dialog-content) {
  padding: var(--espai-4) var(--espai-5);
}

:deep(.substitucions-view .p-dialog-footer) {
  padding: var(--espai-3) var(--espai-5) var(--espai-4);
}

/* La barra d'eines i el mòbil, a capcaleraVista.css */
@media (max-width: 720px) {
  .stats {
    width: 100%;
    flex-wrap: wrap;
    justify-content: space-between;
  }
}
</style>
