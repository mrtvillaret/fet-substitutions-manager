<template>
<Dialog
  v-model:visible="classesDetailVisible"
  :modal="true"
  :style="{ width: '920px', maxHeight: '90vh' }"
  :closable="true"
  class="classes-detail-dialog"
  aria-labelledby="titol-detallclassesdialog"
>
  <template #header>
    <span id="titol-detallclassesdialog" class="p-dialog-title"><i class="pi pi-book icona-text icona-titol" aria-hidden="true"></i>{{ $t('stats.classes.detailTitle') }}</span>
  </template>
  <div class="classes-detail-body">
    <div class="classes-detail-controls">
      <div>
        <label :for="prefixEtiquetes + '-camp-6'">{{ $t('stats.classes.detailClasses') }}</label>
        <MultiSelect :aria-label="$t('stats.classes.detailClasses')" :inputId="prefixEtiquetes + '-camp-6'"
          v-model="classesSeleccionades"
          :options="classesDisponibles"
          optionLabel="label"
          optionValue="value"
          :placeholder="$t('stats.classes.detailPlaceholder')"

          display="chip"
        />
      </div>
      <Button
        :label="$t('common.load')"
        class="p-button-primary"
        :loading="classesDetailLoading"
        @click="carregarDetallClasses"
      />
    </div>

    <div v-if="classesDetailLoading" class="loading">
      <i class="pi pi-spin pi-spinner" style="font-size: var(--lletra-pagina);"></i>
      <p>{{ $t('stats.classes.detailLoading') }}</p>
    </div>

    <div v-else-if="classesDetailData" class="classes-detail-content">
      <div class="classes-detail-summary">
        <Tag :value="$t('stats.classes.summary.totalHours', { count: classesDetailData.resum.total })" />
        <Tag
          v-if="classesDetailData.resum.top_assignatura"
          :value="$t('stats.classes.summary.topSubject', { name: classesDetailData.resum.top_assignatura.nom, total: classesDetailData.resum.top_assignatura.total })"
        />
        <Tag
          v-if="classesDetailData.resum.top_professor"
          :value="$t('stats.classes.summary.topTeacher', { name: classesDetailData.resum.top_professor.nom, total: classesDetailData.resum.top_professor.total })"
        />
        <Tag
          v-if="classesDetailData.resum.top_substitut"
          :value="$t('stats.classes.summary.topSubstitute', { name: classesDetailData.resum.top_substitut.nom, total: classesDetailData.resum.top_substitut.total })"
        />
      </div>
      <div v-if="classesDetailData.resum.per_grup?.length" class="classes-detail-groups">
        <span v-for="g in classesDetailData.resum.per_grup" :key="g.grup" class="group-chip">
          {{ $t('stats.classes.summary.groupTotal', { group: g.grup, total: g.total }) }}
        </span>
      </div>
      <DataTable
        :value="classesDetailData.resultats"
        stripedRows
        :paginator="true"
        :rows="12"
        :rowsPerPageOptions="[12, 24, 48]"
        class="classes-detail-table"
      >
        <Column field="data" :header="$t('stats.detail.columns.date')" />
        <Column field="hora" :header="$t('stats.detail.columns.hour')" />
        <Column field="grup" :header="$t('stats.detail.columns.group')" />
        <Column field="assignatura" :header="$t('stats.detail.columns.subject')" />
        <Column field="professor_absent" :header="$t('stats.detail.columns.absentTeacher')" />
        <Column field="substitut" :header="$t('stats.detail.columns.substitute')" />
        <Column field="tipus_substitut" :header="$t('stats.detail.columns.substituteType')" />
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
import MultiSelect from 'primevue/multiselect'
import { avisaFallada } from '../../api/errors.js'
import * as apiEstadistiques from '../../api/estadistiques'

// El detall de les classes triades (hores, assignatures i substituts), amb el filtre de les estadístiques
const props = defineProps({
  filtre: { type: Function, required: true }, // () => el període i les hores (paramsDelFiltre)
  classesDisponibles: { type: Array, required: true } // [{ label, value }]
})
const prefixEtiquetes = useId()
const { t } = useI18n()
const toast = useToast()

const classesDetailVisible = ref(false)
const classesDetailLoading = ref(false)
const classesDetailData = ref(null)
const classesSeleccionades = ref([])

const carregarDetallClasses = async () => {
  if (!classesSeleccionades.value.length) {
    toast.add({
      severity: 'warn',
      summary: t('stats.classes.selectionRequired'),
      detail: t('stats.classes.selectAtLeastOne'),
      life: 2500
    })
    return
  }

  classesDetailLoading.value = true
  try {
    const params = {
      ...props.filtre(),
      grups: classesSeleccionades.value
    }
    const resp = await apiEstadistiques.detallClasses({ params })
    classesDetailData.value = resp.data
  } catch (error) {
    console.error('Error carregant detall classes:', error)
    avisaFallada(toast, t, error, t('stats.errors.classesDetail'))
  } finally {
    classesDetailLoading.value = false
  }
}

// Amb un grup (clic a la taula), aquell; si no, el primer si encara no se n'ha triat cap
const obre = (grup) => {
  if (grup) {
    classesSeleccionades.value = [grup]
  } else if (!classesSeleccionades.value.length && props.classesDisponibles.length) {
    classesSeleccionades.value = [props.classesDisponibles[0].value]
  }
  classesDetailVisible.value = true
}

// Clic a una classe de la taula: s'obre amb aquella i es carrega
const obreICarrega = (grup) => {
  if (!grup) return
  obre(grup)
  carregarDetallClasses()
}

defineExpose({ obre, obreICarrega })
</script>

<style scoped src="./estadistiquesComu.css"></style>

<style scoped>
.classes-detail-controls {
  grid-template-columns: 1fr auto;
}

.classes-detail-summary {
  display: flex;
  flex-wrap: wrap;
  gap: var(--espai-2);
  margin-bottom: var(--espai-2);
}

.classes-detail-groups {
  display: flex;
  flex-wrap: wrap;
  gap: var(--espai-2);
  margin-bottom: var(--espai-3);
  color: var(--text-mitja);
}

.classes-detail-groups .group-chip {
  background: var(--fons-gris);
  border: 1px solid var(--border-color);
  padding: var(--espai-1) 0.6rem;
  border-radius: var(--radi-capsula);
  font-size: var(--lletra-sm);
  font-weight: 600;
}

.classes-detail-table :deep(.p-datatable-thead > tr > th),
.classes-detail-table :deep(.p-datatable-tbody > tr > td) {
  padding: var(--espai-3) 0.7rem;
}
</style>
