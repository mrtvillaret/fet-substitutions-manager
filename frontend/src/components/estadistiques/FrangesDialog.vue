<template>
<Dialog
  v-model:visible="frangesVisible"
  :modal="true"
  :style="{ width: '720px', maxHeight: '90vh' }"
  :closable="true"
  class="franges-dialog"
  aria-labelledby="titol-frangesdialog"
>
  <template #header>
    <span id="titol-frangesdialog" class="p-dialog-title"><i class="pi pi-clock icona-text icona-titol" aria-hidden="true"></i>{{ $t('stats.slots.title') }}</span>
  </template>
  <div class="franges-body">
    <div class="franges-controls">
      <div>
        <label :for="prefixEtiquetes + '-camp-4'">{{ $t('stats.slots.day') }}</label>
        <Select :aria-label="$t('stats.slots.day')" :labelId="prefixEtiquetes + '-camp-4'"
          v-model="frangesDia"
          :options="diesOpcions"
          optionLabel="label"
          optionValue="value"
          :placeholder="$t('stats.slots.selectDay')"

        />
      </div>
      <div>
        <label :for="prefixEtiquetes + '-camp-5'">{{ $t('stats.slots.hour') }}</label>
        <Select :aria-label="$t('stats.slots.hour')" :labelId="prefixEtiquetes + '-camp-5'"
          v-model="frangesHora"
          :options="horesDisponibles"
          :placeholder="$t('stats.slots.selectHour')"

        />
      </div>
      <Button
        :label="$t('common.load')"
        class="p-button-primary"
        :loading="frangesLoading"
        @click="carregarFranges"
      />
    </div>

    <div v-if="frangesLoading" class="loading">
      <i class="pi pi-spin pi-spinner" style="font-size: var(--lletra-pagina);"></i>
      <p>{{ $t('stats.slots.loading') }}</p>
    </div>

    <div v-else-if="frangesData" class="franges-content">
      <div class="franges-summary">
        <Tag :value="$t('stats.slots.summarySlots', { count: frangesData.total_slots })" />
        <Tag :value="$t('stats.slots.summarySubs', { count: frangesData.total_substitucions })" />
      </div>
      <DataTable
        :value="frangesData.franges"
        stripedRows
        class="franges-table"
      >
        <Column field="num_substitucions" :header="$t('stats.slots.columns.concurrentSubs')" />
        <Column :header="$t('stats.slots.columns.teachers')">
          <template #body="slotProps">
            <span class="franges-professors">{{ formatProfessors(slotProps.data.professors) }}</span>
          </template>
        </Column>
        <template #empty>
          <div class="empty-list">{{ $t('common.noData') }}</div>
        </template>
      </DataTable>
    </div>
  </div>
</Dialog>
</template>

<script setup>
import { useId, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useToast } from 'primevue/usetoast'
import Dialog from 'primevue/dialog'
import Button from 'primevue/button'
import Tag from 'primevue/tag'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import Select from 'primevue/select'
import { avisaFallada } from '../../api/errors.js'
import * as apiEstadistiques from '../../api/estadistiques'

// Quantes substitucions hi ha alhora en una franja (dia i hora), amb el filtre de les estadístiques
const props = defineProps({
  filtre: { type: Function, required: true }, // () => el període i les hores (paramsDelFiltre)
  diesOpcions: { type: Array, required: true }, // [{ label, value }] dels dies amb dades
  horesDisponibles: { type: Array, required: true }
})
const prefixEtiquetes = useId()
const { t } = useI18n()
const toast = useToast()

const frangesVisible = ref(false)
const frangesLoading = ref(false)
const frangesData = ref(null)
const frangesDia = ref('')
const frangesHora = ref('')

const formatProfessors = (professors) => {
  if (!professors || professors.length === 0) return '-'
  return professors.map((p) => `${p.professor} (${p.total})`).join(', ')
}

const carregarFranges = async () => {
  if (!frangesDia.value || !frangesHora.value) return
  frangesLoading.value = true
  try {
    const params = {
      ...props.filtre(),
      dia: frangesDia.value,
      hora: frangesHora.value
    }
    const resp = await apiEstadistiques.franges({ params })
    frangesData.value = resp.data
  } catch (error) {
    console.error('Error carregant franges:', error)
    avisaFallada(toast, t, error, t('stats.errors.slots'))
  } finally {
    frangesLoading.value = false
  }
}

// S'obre amb el primer dia i la primera hora si encara no se n'ha triat cap
const obre = () => {
  if (!frangesDia.value) {
    frangesDia.value = props.diesOpcions[0]?.value || ''
  }
  if (!frangesHora.value) {
    frangesHora.value = props.horesDisponibles[0] || ''
  }
  frangesVisible.value = true
  if (frangesDia.value && frangesHora.value) {
    carregarFranges()
  }
}

defineExpose({ obre })
</script>

<style scoped src="./estadistiquesComu.css"></style>

<style scoped>
.franges-controls {
  grid-template-columns: 1fr 1fr auto;
}

.franges-content {
  display: flex;
  flex-direction: column;
  gap: var(--espai-3);
}

.franges-summary {
  display: flex;
  gap: var(--espai-2);
}

.franges-dialog :deep(.p-dialog-header) {
  background: var(--fons-suau);
  border-bottom: 1px solid var(--border-color);
}

.franges-dialog :deep(.p-tag) {
  font-weight: 600;
  border-radius: var(--radi-capsula);
  background: var(--principal-50);
  color: var(--indigo-800);
}

.franges-dialog :deep(.p-tag + .p-tag) {
  background: var(--fons-exit-suau);
  color: var(--exit-800);
}

.franges-professors {
  color: var(--text-fort);
  font-size: var(--lletra-cos);
}

.franges-table :deep(.p-datatable-thead > tr > th) {
  padding: 0.8rem 0.8rem;
}

.franges-table :deep(.p-datatable-tbody > tr > td) {
  padding: 0.8rem 0.8rem;
}
</style>
