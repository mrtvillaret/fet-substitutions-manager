<template>
  <div class="vigilancies-view">
    <div class="view-header">
      <h2><i class="pi pi-eye icona-text icona-titol" aria-hidden="true"></i>{{ $t('vigilancies.title') }}</h2>
      <div class="subtitle-row">
        <p class="subtitle">{{ dataFormatada }}</p>
        <div class="day-stats">
          <Badge :value="vigilanciesFiltrades.length" severity="success" class="day-badge" />
          <span class="day-stat-label">{{ $t('substitutions.stats.vigilanciesLabel') }}</span>
          <button type="button" class="day-stat-link" @click="anarASubstitucions">
            <Badge :value="substitucionsCount" severity="info" class="day-badge" />
            <span class="day-stat-label">{{ $t('substitutions.stats.substitutionsLabel') }}</span>
          </button>
        </div>
      </div>
    </div>

    <!-- Toolbar -->
    <div class="toolbar">
      <div class="main-actions">
        <Button
          :label="$t('vigilancies.actions.new')"
          icon="pi pi-plus"
          @click="afegirNovaVigilancia"
          class="p-button-primary"
          v-tooltip.bottom="$t('vigilancies.actions.newHint')"
        />
        <Button
          :label="$t('vigilancies.actions.assignOwners')"
          icon="pi pi-user-plus"
          @click="assignarTitulars"
          class="p-button-info"
          :loading="assignantTitulars"
          v-tooltip.bottom="$t('vigilancies.actions.assignOwnersHint')"
        />
        <Button
          :label="$t('vigilancies.actions.assignPending')"
          icon="pi pi-check-circle"
          @click="assignarPendents"
          class="p-button-warn"
          :loading="assignantPendents"
          v-tooltip.bottom="$t('vigilancies.actions.assignPendingHint')"
        />
        <Button
          v-if="seleccionades.length > 0"
          :label="$t('vigilancies.actions.deleteSelected', { count: seleccionades.length })"
          icon="pi pi-trash"
          @click="confirmarEliminarSeleccionades"
          class="p-button-danger"
          v-tooltip.bottom="$t('vigilancies.actions.deleteSelectedHint')"
        />
        <Button
          :label="$t('vigilancies.actions.clear')"
          icon="pi pi-trash"
          @click="confirmarNetejar"
          class="p-button-danger"
          outlined
          v-tooltip.bottom="$t('vigilancies.actions.clearHint')"
        />
        <Button
          :label="$t('vigilancies.actions.sort')"
          icon="pi pi-sort-amount-down"
          @click="ordenarPerHora"
          class="p-button-secondary"
          outlined
          :loading="ordenant"
          v-tooltip.bottom="$t('vigilancies.actions.sortHint')"
        />
      </div>

      <div class="toolbar-row">
        <div class="export-actions">
          <Button
            :label="$t('vigilancies.actions.exportPdf')"
            icon="pi pi-file-pdf"
            @click="mostrarDialegPDF"
            class="p-button-success"
            outlined
            v-tooltip.bottom="$t('vigilancies.actions.exportPdfHint')"
          />
          <Button
            :label="$t('vigilancies.actions.exportInterval')"
            icon="pi pi-calendar"
            @click="mostrarDialegInterval"
            class="p-button-help"
            outlined
            v-tooltip.bottom="$t('vigilancies.actions.exportIntervalHint')"
          />
        </div>

        <!-- Filtres -->
        <div class="filters">
          <Select
            v-model="filtreNivell"
            :options="opcionsFiltre(allLabel, nivells)"
            optionLabel="label"
            optionValue="value"
            :placeholder="$t('vigilancies.filters.level')"
            :aria-label="$t('vigilancies.filters.level')"
            class="p-inputtext-sm filtre-nivell"
          >
            <template #value="{ value }">{{ etiquetaFiltre('level', value) }}</template>
          </Select>
          <Select
            v-model="filtreHora"
            :options="opcionsFiltre(allLabel, hores)"
            optionLabel="label"
            optionValue="value"
            :placeholder="$t('vigilancies.filters.hour')"
            :aria-label="$t('vigilancies.filters.hour')"
            class="p-inputtext-sm filtre-curt"
          >
            <template #value="{ value }">{{ etiquetaFiltre('hour', value) }}</template>
          </Select>
          <Select
            v-model="filtreEstat"
            :options="statusOptions"
            optionLabel="label"
            optionValue="value"
            :placeholder="$t('vigilancies.filters.status')"
            :aria-label="$t('vigilancies.filters.status')"
            class="p-inputtext-sm filtre-curt"
          >
            <template #value="{ value }">{{ etiquetaFiltre('status', value) }}</template>
          </Select>
          <FiltreAula v-model="filtreAula" :aules="aulesDelFiltre" :etiqueta-totes="allLabel" amb-nom />
        </div>
      </div>

      <div class="stats" v-if="vigilanciesFiltrades.length > 0">
        <div class="stat-card">
          <span class="stat-value">{{ vigilanciesFiltrades.length }}</span>
          <span class="stat-label">{{ $t('common.total') }}</span>
        </div>
        <div class="stat-card assignades">
          <span class="stat-value">{{ vigilanciesAssignades }}</span>
          <span class="stat-label">{{ $t('vigilancies.stats.assigned') }}</span>
        </div>
        <div class="stat-card pendents">
          <span class="stat-value">{{ vigilanciesPendents }}</span>
          <span class="stat-label">{{ $t('vigilancies.stats.pending') }}</span>
        </div>
      </div>
    </div>

    <!-- Sense nivells configurats (abans, una llista fixa): es creen a la configuració d'exàmens -->
    <Message v-if="configCarregada && !nivells.length" severity="info" class="sense-nivells">
      <span>{{ $t('vigilancies.noLevels') }}</span>
      <Button
        :label="$t('vigilancies.withoutOwner.openConfig')"
        icon="pi pi-cog"
        size="small"
        text
        @click="obreConfiguracioExamens"
      />
    </Message>

    <AvisosTitularsVigilancies
      v-model:titularsHoraLliure="titularsHoraLliure"
      v-model:vigilanciesSenseTitular="vigilanciesSenseTitular"
      :loading="loading"
      :error="error"
      :posant-titular="posantTitular"
      :posa-titular-hora-lliure="posaTitularHoraLliure"
      :obre-configuracio-examens="obreConfiguracioExamens"
    />

    <!-- Carregant: només la primera vegada; amb files ja carregades, la taula es
         queda i mostra la càrrega a sobre (tornar-la a crear costava 1,5 s) -->
    <div v-if="loading && !vigilancies.length" class="loading">
      <i class="pi pi-spin pi-spinner" style="font-size: var(--lletra-pagina);"></i>
      <p>{{ $t('vigilancies.loading') }}</p>
    </div>

    <div v-else-if="senseXml" class="error-message">
      <AvisSenseHorari />
    </div>

    <div v-else-if="error" class="error-message">
      <AvisErrorCarrega :missatge="error" @reintenta="carregarVigilancies()" />
    </div>

    <!-- Taula de vigilàncies: agrupada per hores, en l'ordre desat -->
    <template v-else>
    <div class="problemes-vigilancies" aria-live="polite">
      <Message v-for="(problema, index) in problemesVisibles" :key="index"
        :severity="{ important: 'error', avis: 'warn', informacio: 'info' }[problema.gravetat]">
        {{ problema.missatge }}
      </Message>
    </div>

      <Message v-if="filtresActius && vigilancies.length" severity="info" class="avis-ordre-filtres">
        {{ $t('vigilancies.table.orderDisabledByFilter') }}
      </Message>
      <TaulaVigilancies
        v-model:seleccionades="seleccionades"
        :files="vigilanciesFiltrades"
        :data="dataISO"
        :opcions="opcionsFiles"
        :disponibles-de="disponiblesDe"
        :etiqueta-vigilant-de="etiquetaVigilantDe"
        :ressaltades="ressaltades"
        :titulars-lliures="idsTitularsHoraLliure"
        :ordre-editable="!filtresActius"
        :carregant="loading"
        @canvi="canviaCamp"
        @afegeix="afegirVigilanciaDesprés"
        @esborra="confirmarEliminar"
        @mou="mouFiles"
      />
    </template>

    <FormulariVigilancia
      v-model:visible="mostrarFormulariNova"
      :data="dataISO"
      :opcions="opcionsFiles"
      :proposta="propostaNova"
      :carrega-disponibles="disponiblesDelFormulari"
      :desant="creantVigilancia"
      @desa="creaVigilancia"
    />

    <PdfVigilanciesDialogs :pdf="pdf" />

    <!-- Diàleg de confirmació -->
    <ConfirmDialog></ConfirmDialog>
    <ConflicteDialog
      v-model:visible="mostrarDialogConflicte"
      @reload="gestionarConflicte"
      @overwrite="executarOverwrite"
    />
  </div>
</template>

<script setup>
import AvisosTitularsVigilancies from '../components/vigilancies/AvisosTitularsVigilancies.vue'
import AvisErrorCarrega from '../components/AvisErrorCarrega.vue'
import AvisSenseHorari from '../components/AvisSenseHorari.vue'
import { useCarregaVigilancies } from '../composables/useCarregaVigilancies'
import { useRecarregaEnTornar } from '../composables/useRecarregaEnTornar.js'
import { useAssignacioVigilancies } from '../composables/useAssignacioVigilancies.js'
import { useEdicioVigilancies } from '../composables/useEdicioVigilancies.js'
import { useFiltresVigilancies } from '../composables/useFiltresVigilancies.js'
import { useDisponiblesVigilancies } from '../composables/useDisponiblesVigilancies.js'
import PdfVigilanciesDialogs from '../components/vigilancies/PdfVigilanciesDialogs.vue'
import { usePdfVigilancies } from '../composables/usePdfVigilancies.js'
import { ref, computed, watch, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { dataTreball } from '../dataTreball'
import { dataIso, dataLlarga } from '../dates'
import { useToast } from 'primevue/usetoast'
import { useConfirm } from 'primevue/useconfirm'
import { useConfirmaEsborrar } from '../composables/useConfirmaEsborrar'
import Button from 'primevue/button'
import Select from 'primevue/select'
import Message from 'primevue/message'
import ConfirmDialog from 'primevue/confirmdialog'
import Badge from 'primevue/badge'
import ConflicteDialog from '../components/ConflicteDialog.vue'
import FiltreAula from '../components/vigilancies/FiltreAula.vue'
import FormulariVigilancia from '../components/vigilancies/FormulariVigilancia.vue'
import TaulaVigilancies from '../components/vigilancies/TaulaVigilancies.vue'
import { useAjudaVigilant } from '../composables/useAjudaVigilant'
import { useOrdreFiles } from '../composables/useOrdreFiles'
import { useDialegsInterns } from '../dialegsInterns'
import { ordenaAlfabeticament } from '../ordreAlfabetic'
import { opcionsFiltre } from '../filtres'

const emit = defineEmits(['anar-substitucions'])
const toast = useToast()
const confirm = useConfirm()
const confirmaEsborrar = useConfirmaEsborrar()
const { t, locale } = useI18n()

const vigilancies = ref([])
const problemes = ref([])

const obreConfiguracioExamens = () => window.dispatchEvent(new CustomEvent('obre-configuracio-examens'))

const seleccionades = ref([])
const substitucionsCount = ref(0)
const loading = ref(false)
const error = ref(null)
const senseXml = ref(false)

const professors = ref([])
const hores = ref([])
const nivells = ref([])

const configCarregada = ref(false)
const aules = ref([])
const grupsPerNivell = ref({})
const tipusExamens = ref([])
const tipusPerNivell = ref({})

const dataISO = computed(() => dataIso(dataTreball.value))

const dataFormatada = computed(() => {
  return dataLlarga(dataTreball.value, locale.value)
})

// Els diàlegs del PDF reben l'estat sencer; la vista només els obre
const pdf = usePdfVigilancies({
  dataISO, dataTreball, nivells, toast, t
})
const { mostrarDialogPDF, mostrarDialogInterval, mostrarDialogValidacionsVig, mostrarDialegPDF, mostrarDialegInterval } = pdf


const { carregarDisponibles, carregarDisponiblesPerLlista, refrescarDisponiblesHora, getDisponiblesPerHora, getVigilantLabel } = useDisponiblesVigilancies({
  dataISO, vigilancies, locale, t
})

const { allLabel, statusOptions, filtreNivell, filtreHora, filtreEstat, filtreAula, etiquetaFiltre, filtresActius, vigilanciesAssignades, vigilanciesPendents, vigilanciesFiltrades, aulesDelFiltre } = useFiltresVigilancies({
  vigilancies, aules, t
})

const problemesVisibles = computed(() => {
  const ids = new Set(vigilanciesFiltrades.value.map(v => String(v.id)))
  return problemes.value.filter(p => !p.files.length || p.files.some(id => ids.has(id)))
})

const { ressaltades, ressalta } = useOrdreFiles()
const { oblida: oblidaAjudes } = useAjudaVigilant()

const opcionsFiles = computed(() => ({
  hores: hores.value,
  nivells: nivells.value,
  aules: aules.value,
  tipusDe: getTipusOptions,
  grupsDe: (nivell) => getGrupsPerNivell(nivell)
}))
const disponiblesDe = (fila) => getDisponiblesPerHora(fila.hora, fila.tipus, fila.grups, fila.aula, fila.id)
const etiquetaVigilantDe = (fila) =>
  fila.vigilant ? getVigilantLabel(fila.hora, fila.vigilant, fila.tipus, fila.grups, fila.aula, fila.id) : ''

const getGrupsPerNivell = (nivell) => {
  if (!nivell || !grupsPerNivell.value[nivell]) {
    return []
  }
  return grupsPerNivell.value[nivell]
}

// Els tipus d'un nivell (el marcador «-- Tipus --», el posa el camp: opcionsAmbBuit)
const getTipusOptions = (nivell) => {
  if (!nivell) {
    return []
  }
  // Ja amb VIGILÀNCIA primer (vigilancies/services.py: config); un nivell que ja no és a la configuració, els ja usats
  return tipusPerNivell.value[nivell] ?? tipusExamens.value
}

const publicaConfig = (config) => {
  professors.value = ordenaAlfabeticament(config.professors || [])
  hores.value = config.hores
  nivells.value = config.nivells
  aules.value = config.aules
  grupsPerNivell.value = config.grups_per_nivell
  tipusExamens.value = config.tipus_examens
  tipusPerNivell.value = config.tipus_per_nivell || {}
  configCarregada.value = true
}
const { carregarVigilancies, carregarSubstitucionsCount } = useCarregaVigilancies({
  dataISO, loading, error, senseXml, vigilancies, seleccionades, substitucionsCount, problemes,
  carregarDisponiblesPerLlista, publicaConfig, oblidaAjudes, t
})

// En tornar a la pestanya després d'una estona, les dades del dia, en silenci
// (no amb files seleccionades: és un canvi a mig fer)
useRecarregaEnTornar({
  recarrega: () => carregarVigilancies({ silenci: true }),
  ocupada: () => loading.value || seleccionades.value.length > 0
})

const anarASubstitucions = () => {
  emit('anar-substitucions')
}

const { mostrarDialogConflicte, gestionarConflicte, executarOverwrite, canviaCamp, confirmarEliminar, confirmarEliminarSeleccionades, mostrarFormulariNova, creantVigilancia, propostaNova, afegirNovaVigilancia, disponiblesDelFormulari, creaVigilancia, afegirVigilanciaDesprés, mouFiles, recarregaLlistat, siJaNoExisteix } = useEdicioVigilancies({
  dataISO, vigilancies, seleccionades, vigilanciesFiltrades, hores, opcionsFiles, toast, t, confirmaEsborrar, oblidaAjudes, ressalta, carregarVigilancies, carregarSubstitucionsCount, refrescarDisponiblesHora, carregarDisponibles, getDisponiblesPerHora
})

const { titularsHoraLliure, vigilanciesSenseTitular, posantTitular, assignantTitulars, assignantPendents, ordenant, posaTitularHoraLliure, assignarTitulars, assignarPendents, confirmarNetejar, ordenarPerHora, idsTitularsHoraLliure } = useAssignacioVigilancies({
  dataISO, vigilancies, toast, t, confirm, confirmaEsborrar, carregarVigilancies, recarregaLlistat, siJaNoExisteix
})

// «Enrere» tanca aquests diàlegs com la creu (dialegsInterns.js)
useDialegsInterns({
  'vigilancies-nova': mostrarFormulariNova,
  'vigilancies-pdf': mostrarDialogPDF,
  'vigilancies-pdf-avisos': mostrarDialogValidacionsVig,
  'vigilancies-pdf-interval': mostrarDialogInterval,
})

watch(dataTreball, async () => {
  titularsHoraLliure.value = []
  vigilanciesSenseTitular.value = []
  await carregarVigilancies()
})

onMounted(async () => {
  await carregarVigilancies()
})
</script>

<style scoped src="./capcaleraVista.css"></style>

<style scoped src="../components/vigilancies/campsCompactes.css"></style>

<style scoped>
.vigilancies-view {
  width: 100%;
}

/* La barra d'eines, l'enllaç dels recomptes i el mòbil, a capcaleraVista.css */
.day-stat-link {
  color: var(--text-mitja);
}

.toolbar-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--espai-4);
  flex: 1 1 100%;
}

.export-actions {
  display: inline-flex;
  align-items: center;
  gap: var(--espai-2);
  flex-wrap: wrap;
}

.main-actions {
  flex-wrap: wrap;
}

.filters {
  display: flex;
  gap: var(--espai-2);
  flex-wrap: wrap;
  flex-grow: 1; /* Allow filters to take available space */
  justify-content: flex-end; /* Align filters to the right if space allows */
}

/* Amplada dels filtres (abans en línia; al mòbil, .filters .p-select hi guanya amb el 100%) */
.filtre-nivell { width: 180px; }
.filtre-curt { width: 150px; }

/* Stat Cards */
.stats {
  display: flex;
  gap: var(--espai-4);
  flex-wrap: wrap;
  margin-top: var(--espai-4); /* Add some space above stats when wrapped */
  width: 100%; /* Take full width when wrapped */
  justify-content: center; /* Center stats when they wrap */
}

/* Loading i Error */
.loading {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 4rem var(--espai-7);
  background: white;
  border-radius: var(--radi-panell);
  box-shadow: 0 2px 8px rgba(0,0,0,0.1);
  text-align: center;
  gap: var(--espai-4);
  color: var(--principal-500);
}

.error-message {
  margin: var(--espai-7) 0;
}

@media (max-width: 720px) {
  .toolbar {
    gap: var(--espai-3);
  }

  .filters {
    width: 100%;
    justify-content: flex-start;
  }

  .stats {
    margin-top: var(--espai-2);
    gap: var(--espai-2);
  }
}

@media (max-width: 520px) {
  .filters :deep(.p-select) {
    width: 100%;
  }

  /* Botons d'exportar sencers; els filtres (de 40px) agafen l'espai que queda */
  .export-actions { flex-direction: column; align-items: stretch; flex-shrink: 0; }
  .export-actions :deep(.p-button) { white-space: nowrap; }
  .filters { flex: 1 1 0; min-width: 0; }
}

/* Amb un filtre posat no es pot canviar l'ordre de les files */
.avis-ordre-filtres {
  margin: 0 0 var(--espai-3);
}

/* Responsive */
@media (max-width: 720px) {
  .toolbar {
    flex-direction: column;
    align-items: stretch;
  }

  .stats {
    justify-content: center;
  }
}
</style>
