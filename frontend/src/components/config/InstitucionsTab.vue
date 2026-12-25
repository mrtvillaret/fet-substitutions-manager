<template>
  <div class="tab-content">
    <div class="toolbar" style="margin-bottom: 0.75rem;">
      <label>{{ $t('config.institutions.title') }}</label>
      <Button
        icon="pi pi-plus"
        class="p-button-sm"
        :label="$t('config.institutions.add')"
        @click="obrirNovaInstitucio"
      />
    </div>

    <DataTable
      :value="institucions"
      dataKey="slug"
      class="p-datatable-sm"
    >
      <Column field="display_name" :header="$t('config.institutions.name')" />
      <Column field="slug" :header="$t('config.institutions.code')" style="width: 180px;" />
      <Column :header="$t('config.institutions.status')">
        <template #body="{ data }">
          {{ data.active ? $t('config.institutions.active') : $t('config.institutions.inactive') }}
        </template>
      </Column>
      <Column :header="$t('common.actions')">
        <template #body="{ data }">
          <div class="table-actions">
            <Button
              icon="pi pi-pencil"
              class="p-button-text p-button-sm"
              v-tooltip.top="$t('common.edit')" :aria-label="$t('common.edit')"
              @click="editarInstitucio(data)"
            />
            <Button
              :icon="data.active ? 'pi pi-ban' : 'pi pi-check-circle'"
              class="p-button-text p-button-sm"
              v-tooltip.top="data.active ? $t('config.institutions.deactivate') : $t('config.institutions.activate')" :aria-label="data.active ? $t('config.institutions.deactivate') : $t('config.institutions.activate')"
              @click="confirmarCanviEstatInstitucio(data)"
            />
          </div>
        </template>
      </Column>
    </DataTable>

    <!-- Diàleg crear/editar institució -->
    <Dialog
      v-model:visible="mostrarDialogInstitucio"
      aria-labelledby="titol-institucio"
      :modal="true"
      :style="{ width: '480px' }"
      :contentStyle="{ padding: '1rem 1.25rem' }"
    >
      <template #header>
        <span class="dialog-header">
          <i
            :class="institucioEditant ? 'pi pi-pencil' : 'pi pi-plus'"
            aria-hidden="true"
          ></i>
          <span id="titol-institucio">{{ institucioEditant ? $t('config.institutions.editTitle') : $t('config.institutions.addTitle') }}</span>
        </span>
      </template>
      <Fluid>
        <div class="field">
          <label :for="prefixEtiquetes + '-camp-1'">{{ $t('config.institutions.code') }}</label>
          <InputText :id="prefixEtiquetes + '-camp-1'"
            v-model="institucioForm.slug"
            maxlength="64"
            :placeholder="$t('config.institutions.codePlaceholder')"
            :disabled="!!institucioEditant"
          />
        </div>
        <div class="field">
          <label :for="prefixEtiquetes + '-camp-2'">{{ $t('config.institutions.name') }}</label>
          <InputText :id="prefixEtiquetes + '-camp-2'"
            v-model="institucioForm.display_name"
            :placeholder="$t('config.institutions.namePlaceholder')"
          />
        </div>
      </Fluid>

      <template #footer>
        <Button :label="$t('common.cancel')" class="p-button-text" @click="tancarDialogInstitucio" />
        <Button
          :label="$t('common.save')"
          class="p-button-success"
          :disabled="!institucioForm.slug || !institucioForm.display_name"
          @click="desarInstitucio"
        />
      </template>
    </Dialog>

    <!-- Diàleg confirmació forta institució -->
    <Dialog
      v-model:visible="mostrarConfirmInstitucio"
      aria-labelledby="titol-confirma-institucio"
      :modal="true"
      :style="{ width: '520px' }"
      :contentStyle="{ padding: '1rem 1.25rem' }"
    >
      <template #header>
        <span class="dialog-header">
          <i class="pi pi-exclamation-triangle" aria-hidden="true"></i>
          <span id="titol-confirma-institucio">{{ confirmInstitucioTitle }}</span>
        </span>
      </template>
      <Fluid>
        <p class="field-hint">{{ confirmInstitucioMessage }}</p>
        <div class="field">
          <label :for="prefixEtiquetes + '-camp-3'">{{ $t('config.institutions.confirmLabel') }}</label>
          <InputText :id="prefixEtiquetes + '-camp-3'" v-model="confirmInstitucioInput" />
        </div>
      </Fluid>

      <template #footer>
        <Button :label="$t('common.cancel')" class="p-button-text" @click="tancarConfirmInstitucio" />
        <Button
          :label="confirmInstitucioActionLabel"
          class="p-button-danger"
          :disabled="!confirmInstitucioInput"
          @click="executarAccioInstitucio"
        />
      </template>
    </Dialog>
  </div>
</template>

<script setup>
import { avisaFallada, detallDError } from '../../api/errors.js'
import { useId } from 'vue'
import { ref, computed, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import * as apiCentres from '../../api/centres'
import { useToast } from 'primevue/usetoast'
import Dialog from 'primevue/dialog'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Fluid from 'primevue/fluid'

const prefixEtiquetes = useId()

const toast = useToast()
const { t } = useI18n()

const institucions = ref([])
const mostrarDialogInstitucio = ref(false)
const institucioEditant = ref(null)
const institucioForm = ref({
  slug: '',
  display_name: ''
})
const mostrarConfirmInstitucio = ref(false)
const confirmInstitucioInput = ref('')
const confirmInstitucioAction = ref('')
const confirmInstitucioTarget = ref(null)

// L'esborrat definitiu d'un centre es fa des del servidor (backend/scripts/esborra_centre.py)
const confirmInstitucioRequired = computed(() => confirmInstitucioTarget.value?.slug || '')
// L'acció és 'activate' o 'deactivate' (buida només mentre el diàleg es tanca)
const confirmInstitucioTitle = computed(() =>
  t(confirmInstitucioAction.value === 'activate' ? 'config.institutions.activateTitle' : 'config.institutions.deactivateTitle'))
const confirmInstitucioMessage = computed(() => {
  if (!confirmInstitucioTarget.value) return ''
  return t('config.institutions.deactivateMessage', { slug: confirmInstitucioTarget.value.slug, confirm: confirmInstitucioRequired.value })
})
const confirmInstitucioActionLabel = computed(() =>
  t(confirmInstitucioAction.value === 'activate' ? 'config.institutions.activate' : 'config.institutions.deactivate'))

const carregarInstitucions = async () => {
  const resp = await apiCentres.llista()
  institucions.value = resp.data.institucions || []
}

const obrirNovaInstitucio = () => {
  institucioEditant.value = null
  institucioForm.value = { slug: '', display_name: '' }
  mostrarDialogInstitucio.value = true
}

const editarInstitucio = (inst) => {
  institucioEditant.value = inst
  institucioForm.value = { slug: inst.slug, display_name: inst.display_name || '' }
  mostrarDialogInstitucio.value = true
}

const tancarDialogInstitucio = () => {
  mostrarDialogInstitucio.value = false
  institucioEditant.value = null
  institucioForm.value = { slug: '', display_name: '' }
}

const desarInstitucio = async () => {
  try {
    if (institucioEditant.value) {
      await apiCentres.edita(institucioForm.value.slug, {
        display_name: institucioForm.value.display_name
      })
    } else {
      await apiCentres.crea({
        nom: institucioForm.value.slug,
        display_name: institucioForm.value.display_name
      })
    }
    toast.add({
      severity: 'success',
      summary: t('common.saved'),
      detail: t('config.institutions.saved'),
      life: 2500
    })
    tancarDialogInstitucio()
    await carregarInstitucions()
  } catch (error) {
    console.error('Error desant institució:', error)
    avisaFallada(toast, t, error, detallDError(error) || t('config.institutions.saveError'))
  }
}

const confirmarCanviEstatInstitucio = (inst) => {
  confirmInstitucioTarget.value = inst
  confirmInstitucioInput.value = ''
  confirmInstitucioAction.value = inst.active ? 'deactivate' : 'activate'
  mostrarConfirmInstitucio.value = true
}

const tancarConfirmInstitucio = () => {
  mostrarConfirmInstitucio.value = false
  confirmInstitucioInput.value = ''
  confirmInstitucioTarget.value = null
  confirmInstitucioAction.value = ''
}

const executarAccioInstitucio = async () => {
  if (!confirmInstitucioTarget.value) return
  if (confirmInstitucioInput.value !== confirmInstitucioRequired.value) {
    toast.add({
      severity: 'warn',
      summary: t('common.warning'),
      detail: t('config.institutions.confirmMismatch'),
      life: 2500
    })
    return
  }

  try {
    await apiCentres.estat(confirmInstitucioTarget.value.slug, {
      active: confirmInstitucioAction.value === 'activate'
    })
    toast.add({
      severity: 'success',
      summary: t('common.saved'),
      detail: t('config.institutions.updated'),
      life: 2500
    })
    await carregarInstitucions()
  } catch (error) {
    console.error('Error actualitzant institució:', error)
    avisaFallada(toast, t, error, detallDError(error) || t('config.institutions.saveError'))
  } finally {
    tancarConfirmInstitucio()
  }
}

onMounted(carregarInstitucions)
</script>

<style scoped src="./configComu.css"></style>

