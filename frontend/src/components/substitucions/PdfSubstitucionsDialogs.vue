<template>
    <RevisioPdfDialog
      v-model:visible="mostrarDialogValidacions"
      v-model:confirmacioImportants="confirmacioImportants"
      :validacions="validacions"
      :generant="generantPDF"
      :maxim="10"
      amb-total
      @cancela="cancelarPDF()"
      @continua="continuarPDF()"
    >
      <div v-if="reassignChanges.length > 0" style="margin-bottom: 1.5rem;">
        <p style="font-weight: 600; color: var(--pissarra); margin-bottom: 0.5rem;"><i class="pi pi-sync icona-text" aria-hidden="true"></i>{{ $t('substitutions.dialogs.pdfValidation.appliedChanges') }}</p>
        <ul style="margin: 0; padding-left: 1.5rem;">
          <li v-for="(change, idx) in reassignChanges.slice(0, 10)" :key="idx" style="margin-bottom: 0.25rem;">
            {{ change }}
          </li>
        </ul>
        <p v-if="reassignChanges.length > 10" style="margin-top: 0.5rem; font-style: italic; color: var(--text-color-secondary);">
          {{ $t('common.moreItems', { count: reassignChanges.length - 10 }) }}
        </p>
      </div>
      <template #accions>
        <Button
          :label="$t('substitutions.dialogs.pdfValidation.reassign')"
          icon="pi pi-refresh"
          @click="reassignarProblematics()"
          :loading="reassignantProblematics"
          class="p-button-secondary"
        />
      </template>
    </RevisioPdfDialog>

    <!-- Diàleg per exportar PDF -->
    <Dialog
      v-model:visible="mostrarDialogPDF"
      :modal="true"
      :style="{ width: '500px' }"
      aria-labelledby="titol-pdf-substitucions"
    >
      <template #header>
        <span id="titol-pdf-substitucions" class="p-dialog-title"><i class="pi pi-file-pdf icona-text icona-titol" aria-hidden="true"></i>{{ $t('substitutions.dialogs.pdf.title') }}</span>
      </template>
      <Fluid>
<PdfOpcionsComunes
          v-model:config="pdfConfig"
          prefix="subs"
          amb-conflictes
          titol-contingut="substitutions.dialogs.pdf.includeContent"
          :contingut="[
            { clau: 'includeSubstitutions', etiqueta: 'substitutions.dialogs.pdf.substitutions' },
            { clau: 'includeVigilancies', etiqueta: 'substitutions.dialogs.pdf.vigilancies' }
          ]"
          :opcions-propies="[{
            clau: 'blankRows',
            etiqueta: 'substitutions.dialogs.pdf.blankRows',
            ajuda: 'substitutions.dialogs.pdf.blankRowsHint',
            amagada: !pdfConfig.includeSubstitutions
          }]"
        />

        <Message v-if="!pdfConfig.includeSubstitutions && !pdfConfig.includeVigilancies" severity="warn">
          {{ $t('substitutions.dialogs.pdf.selectAtLeastOne') }}
        </Message>
      </Fluid>

      <template #footer>
        <Button
          :label="$t('common.cancel')"
          icon="pi pi-times"
          @click="mostrarDialogPDF = false"
          class="p-button-text"
        />
        <Button
          :label="$t('substitutions.dialogs.pdf.generate')"
          icon="pi pi-file-pdf"
          @click="generarPDFComplet()"
          :loading="generantPDF"
          :disabled="!pdfConfig.includeSubstitutions && !pdfConfig.includeVigilancies"
          class="p-button-success"
        />
      </template>
    </Dialog>
</template>

<script setup>
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Fluid from 'primevue/fluid'
import PdfOpcionsComunes from '../PdfOpcionsComunes.vue'
import RevisioPdfDialog from '../RevisioPdfDialog.vue'

// L'estat i les accions són els d'usePdfSubstitucions (la vista el crea i el passa sencer)
const props = defineProps({ pdf: { type: Object, required: true } })
const {
  mostrarDialogValidacions, mostrarDialogPDF, confirmacioImportants, pdfConfig,
  validacions, reassignChanges, reassignantProblematics, generantPDF,
  cancelarPDF, reassignarProblematics, continuarPDF, generarPDFComplet
} = props.pdf
</script>

