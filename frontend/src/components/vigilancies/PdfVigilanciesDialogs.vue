<template>
    <RevisioPdfDialog
      v-model:visible="mostrarDialogValidacionsVig"
      v-model:confirmacioImportants="confirmacioImportants"
      :validacions="validacionsVig"
      :generant="generantPDF"
      @cancela="cancelarPDFVig()"
      @continua="continuarPDFVig()"
    />

    <!-- Diàleg Exportar PDF -->
    <Dialog
      v-model:visible="mostrarDialogPDF"
      :modal="true"
      :style="{ width: '500px', maxWidth: 'calc(100vw - 2rem)' }"
      :closable="true"
      aria-labelledby="titol-pdf-vigilancies"
    >
      <template #header>
        <span id="titol-pdf-vigilancies" class="p-dialog-title"><i class="pi pi-file-pdf icona-text icona-titol" aria-hidden="true"></i>{{ $t('vigilancies.dialogs.pdfTitle') }}</span>
      </template>
      <Fluid>
        <div class="field">
          <label :for="prefixEtiquetes + '-camp-1'">{{ $t('vigilancies.dialogs.levelsLabel') }}</label>
          <MultiSelect :aria-label="$t('vigilancies.dialogs.levelsLabel')" :inputId="prefixEtiquetes + '-camp-1'"
            v-model="pdfConfig.nivells"
            :options="opcionsNivellsPdfDia"
            optionLabel="etiqueta"
            optionValue="valor"
            :placeholder="$t('vigilancies.dialogs.levelsPlaceholder')"
            display="chip"
            :showToggleAll="true"
            style="width: 100%;"
          />
          <small style="color: var(--text-color-secondary);">{{ $t('vigilancies.dialogs.levelsHint') }}</small>
        </div>

        <PdfOpcionsComunes
          v-model:config="pdfConfig"
          prefix="vig"
          :opcions-propies="[{ clau: 'includeSubstitucions', etiqueta: 'vigilancies.dialogs.includeSubstitucions' }]"
        />
      </Fluid>

      <template #footer>
        <Button :label="$t('common.cancel')" @click="mostrarDialogPDF = false" class="p-button-text" />
        <Button
          :label="$t('vigilancies.dialogs.generatePdf')"
          icon="pi pi-file-pdf"
          @click="generarPDF()"
          class="p-button-success"
          :disabled="opcionsNivellsPdfDia.length > 0 && !pdfConfig.nivells?.length"
          :loading="generantPDF"
        />
      </template>
    </Dialog>

    <!-- Diàleg PDF Interval -->
    <Dialog
      v-model:visible="mostrarDialogInterval"
      :modal="true"
      :style="{ width: '550px', maxWidth: 'calc(100vw - 2rem)' }"
      :closable="true"
      aria-labelledby="titol-pdf-interval"
    >
      <template #header>
        <span id="titol-pdf-interval" class="p-dialog-title"><i class="pi pi-calendar icona-text icona-titol" aria-hidden="true"></i>{{ $t('vigilancies.dialogs.intervalTitle') }}</span>
      </template>
      <Fluid>
        <div class="field">
          <label :for="prefixEtiquetes + '-camp-2'">{{ $t('vigilancies.dialogs.startDateLabel') }}</label>
          <DatePicker :inputId="prefixEtiquetes + '-camp-2'"
            v-model="intervalConfig.dataInici"
            dateFormat="yy-mm-dd"
            :placeholder="$t('vigilancies.dialogs.startDate')"
            :showIcon="true"
          />
        </div>

        <div class="field">
          <label :for="prefixEtiquetes + '-camp-3'">{{ $t('vigilancies.dialogs.endDateLabel') }}</label>
          <DatePicker :inputId="prefixEtiquetes + '-camp-3'"
            v-model="intervalConfig.dataFinal"
            dateFormat="yy-mm-dd"
            :placeholder="$t('vigilancies.dialogs.endDate')"
            :showIcon="true"
          />
        </div>

        <div class="field">
          <label :for="prefixEtiquetes + '-camp-4'">{{ $t('vigilancies.dialogs.levelsLabel') }}</label>
          <MultiSelect :aria-label="$t('vigilancies.dialogs.levelsLabel')" :inputId="prefixEtiquetes + '-camp-4'"
            v-model="intervalConfig.nivells"
            :options="opcionsNivellsPdfInterval"
            optionLabel="etiqueta"
            optionValue="valor"
            :placeholder="$t('vigilancies.dialogs.levelsPlaceholder')"
            display="chip"
            :showToggleAll="true"
            style="width: 100%;"
          />
        </div>

        <PdfOpcionsComunes
          v-model:config="intervalConfig"
          prefix="interval"
          amb-dia-per-pagina
          :opcions-propies="[
            { clau: 'includeWeekends', etiqueta: 'vigilancies.dialogs.includeWeekends' },
            { clau: 'includeEmptyDays', etiqueta: 'vigilancies.dialogs.includeEmpty' },
            { clau: 'includeSubstitucions', etiqueta: 'vigilancies.dialogs.includeSubstitucions' }
          ]"
        />
      </Fluid>

      <template #footer>
        <Button :label="$t('common.cancel')" @click="mostrarDialogInterval = false" class="p-button-text" />
        <Button
          :label="$t('vigilancies.dialogs.generatePdf')"
          icon="pi pi-file-pdf"
          @click="generarPDFInterval()"
          class="p-button-success"
          :disabled="!intervalConfig.dataInici || !intervalConfig.dataFinal || (opcionsNivellsPdfInterval.length > 0 && !intervalConfig.nivells?.length)"
          :loading="generantPDFInterval"
        />
      </template>
    </Dialog>

</template>

<script setup>
import { useId } from 'vue'
import Dialog from 'primevue/dialog'
import Button from 'primevue/button'
import MultiSelect from 'primevue/multiselect'
import DatePicker from 'primevue/datepicker'
import Fluid from 'primevue/fluid'
import PdfOpcionsComunes from '../PdfOpcionsComunes.vue'
import RevisioPdfDialog from '../RevisioPdfDialog.vue'

const prefixEtiquetes = useId()

// L'estat i les accions són els d'usePdfVigilancies (la vista el crea i el passa sencer)
const props = defineProps({ pdf: { type: Object, required: true } })
const {
  mostrarDialogValidacionsVig, mostrarDialogPDF, mostrarDialogInterval, confirmacioImportants, pdfConfig, intervalConfig,
  validacionsVig, generantPDF, opcionsNivellsPdfDia, opcionsNivellsPdfInterval, generantPDFInterval,
  cancelarPDFVig, continuarPDFVig, generarPDF, generarPDFInterval
} = props.pdf
</script>


<style scoped>
.field label {
  display: block;
  margin-bottom: var(--espai-2);
  font-weight: 500;
  color: var(--text-fort);
}
</style>
