<template>
<Dialog
  v-model:visible="professorDetailVisible"
  :modal="true"
  :style="{ width: '920px', maxHeight: '90vh' }"
  :closable="true"
  aria-labelledby="titol-detallprofessordialog"
>
  <template #header>
    <span id="titol-detallprofessordialog" class="p-dialog-title"><i class="pi pi-user icona-text icona-titol" aria-hidden="true"></i>{{ $t('stats.detail.title', { name: professorDetail?.professor || '' }) }}</span>
  </template>
  <div v-if="detailLoading" class="loading">
    <i class="pi pi-spin pi-spinner" style="font-size: var(--lletra-pagina);"></i>
    <p>{{ $t('stats.detail.loading') }}</p>
  </div>
  <div v-else-if="professorDetail" class="detail-content">
    <div class="detail-section">
      <h3><i class="pi pi-user-minus icona-text" aria-hidden="true"></i>{{ $t('stats.detail.absencesTitle') }}</h3>
      <DataTable
        :value="professorDetail.absencies"
        stripedRows
        :paginator="true"
        :rows="8"
        :rowsPerPageOptions="[8, 16, 32]"
        class="detail-table"
      >
        <Column field="dia_setmana" :header="$t('stats.detail.columns.day')" />
        <Column field="data" :header="$t('stats.detail.columns.date')" />
        <Column field="hora" :header="$t('stats.detail.columns.hour')" />
        <Column field="grup" :header="$t('stats.detail.columns.group')" />
        <Column field="assignatura" :header="$t('stats.detail.columns.subject')" />
        <Column field="substitut" :header="$t('stats.detail.columns.substitute')" />
        <Column field="tipus_absencia" :header="$t('stats.detail.columns.absenceType')">
          <template #body="{ data }">{{ nomTipusFila(data.tipus_absencia) }}</template>
        </Column>
        <template #empty>
          <div class="empty-list">{{ $t('stats.detail.emptyAbsences') }}</div>
        </template>
      </DataTable>
    </div>

    <Divider />

    <div class="detail-section">
      <h3><i class="pi pi-sync icona-text" aria-hidden="true"></i>{{ $t('stats.detail.substitutionsTitle') }}</h3>
      <DataTable
        :value="professorDetail.substitucions"
        stripedRows
        :paginator="true"
        :rows="8"
        :rowsPerPageOptions="[8, 16, 32]"
        class="detail-table"
      >
        <Column field="dia_setmana" :header="$t('stats.detail.columns.day')" />
        <Column field="data" :header="$t('stats.detail.columns.date')" />
        <Column field="hora" :header="$t('stats.detail.columns.hour')" />
        <Column field="professor_absent" :header="$t('stats.detail.columns.absentTeacher')" />
        <Column field="grup" :header="$t('stats.detail.columns.group')" />
        <Column field="assignatura" :header="$t('stats.detail.columns.subject')" />
        <Column field="tipus_absencia" :header="$t('stats.detail.columns.rowType')">
          <template #body="{ data }">{{ nomTipusFila(data.tipus_absencia) }}</template>
        </Column>
        <Column field="tipus_substitut" :header="$t('stats.detail.columns.substituteType')" />
        <template #empty>
          <div class="empty-list">{{ $t('stats.detail.emptySubs') }}</div>
        </template>
      </DataTable>
    </div>
  </div>
</Dialog>
</template>

<script setup>
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useToast } from 'primevue/usetoast'
import Dialog from 'primevue/dialog'
import Divider from 'primevue/divider'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import { avisaFallada } from '../../api/errors.js'
import * as apiEstadistiques from '../../api/estadistiques'

// El detall d'un professor (absències i substitucions) amb el filtre de les estadístiques
const props = defineProps({
  filtre: { type: Function, required: true } // () => el període i les hores (paramsDelFiltre)
})
const { t } = useI18n()
const toast = useToast()

const professorDetailVisible = ref(false)
const professorDetail = ref(null)
const detailLoading = ref(false)

// El tipus de fila de substitució (ABSENCIA, SERVEI...), en l'idioma triat
const nomTipusFila = (tipus) => (tipus ? t(`stats.detail.types.${tipus}`) : '')

const obre = async (prof) => {
  if (!prof) return
  detailLoading.value = true
  professorDetailVisible.value = true
  try {
    const params = props.filtre()
    const resp = await apiEstadistiques.professor(prof, { params })
    professorDetail.value = resp.data
  } catch (error) {
    console.error('Error carregant detall professor:', error)
    avisaFallada(toast, t, error, t('stats.errors.teacherDetail'))
  } finally {
    detailLoading.value = false
  }
}

defineExpose({ obre })
</script>

<style scoped src="./estadistiquesComu.css"></style>

<style scoped>
.detail-content {
  display: flex;
  flex-direction: column;
  gap: var(--espai-4);
}

.detail-section h3 {
  margin: 0 0 var(--espai-3);
  font-size: var(--lletra-base);
  color: var(--text-color-primary);
}
</style>
