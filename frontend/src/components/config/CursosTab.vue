<template>
  <div class="tab-content">
    <div class="toolbar" style="margin-bottom: 0.75rem;">
      <label>{{ $t('config.courses.title') }}</label>
      <Button
        :label="$t('config.courses.new')"
        icon="pi pi-plus"
        size="small"
        @click="obrirNouCurs"
      />
    </div>

    <p class="camp-ajuda" style="margin-bottom: 0.75rem;">
      {{ $t('config.courses.help') }}
    </p>

    <DataTable :value="cursos" size="small" dataKey="id" :loading="carregantCursos">
      <template #empty>{{ $t('config.courses.empty') }}</template>

      <Column field="nom" :header="$t('config.courses.name')" />

      <Column :header="$t('config.courses.start')">
        <template #body="{ data }">{{ data.data_inici }}</template>
      </Column>

      <Column :header="$t('config.courses.end')">
        <template #body="{ data }">
          <span v-if="data.data_fi">{{ data.data_fi }}</span>
          <Tag v-else severity="success" :value="$t('config.courses.open')" />
        </template>
      </Column>

      <Column :header="$t('common.actions')" style="width: 110px;">
        <template #body="{ data }">
          <Button
            icon="pi pi-pencil"
            class="p-button-text p-button-sm"
            v-tooltip.top="$t('common.edit')" :aria-label="$t('common.edit')"
            @click="obrirEditarCurs(data)"
          />
          <Button
            icon="pi pi-trash"
            class="p-button-text p-button-sm p-button-danger"
            v-tooltip.top="$t('common.delete')" :aria-label="$t('common.delete')"
            @click="eliminarCurs(data)"
          />
        </template>
      </Column>
    </DataTable>

    <!-- Diàleg: nou / editar curs -->
    <Dialog
      v-model:visible="mostrarDialegCurs"
      aria-labelledby="titol-curs"
      :modal="true"
      :style="{ width: '460px' }"
      :contentStyle="{ padding: '1rem 1.25rem' }"
    >
      <template #header>
        <span class="dialog-header">
          <i class="pi pi-calendar" aria-hidden="true"></i>
          <span id="titol-curs">{{ cursForm.id ? $t('config.courses.editTitle') : $t('config.courses.newTitle') }}</span>
        </span>
      </template>

      <Fluid>
        <div class="field">
          <label :for="prefixEtiquetes + '-camp-1'">{{ $t('config.courses.name') }}</label>
          <InputText :id="prefixEtiquetes + '-camp-1'" v-model="cursForm.nom" :placeholder="$t('config.courses.namePlaceholder')" />
        </div>
        <div class="field">
          <label :for="prefixEtiquetes + '-camp-2'">{{ $t('config.courses.start') }}</label>
          <DatePicker :inputId="prefixEtiquetes + '-camp-2'" v-model="cursForm.data_inici" dateFormat="dd/mm/yy" :showIcon="true" />
          <small class="field-hint">{{ $t('config.courses.startHint') }}</small>
        </div>
      </Fluid>

      <template #footer>
        <Button :label="$t('common.cancel')" class="p-button-text" @click="mostrarDialegCurs = false" />
        <Button
          :label="$t('common.save')"
          icon="pi pi-check"
          :disabled="!cursForm.nom || !cursForm.data_inici"
          :loading="desantCurs"
          @click="desarCurs"
        />
      </template>
    </Dialog>
  </div>
</template>

<script setup>
import { avisaError, avisaFallada, detallDError } from '../../api/errors.js'
import { useId } from 'vue'
import { ref, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import * as apiCursos from '../../api/cursos'
import { useToast } from 'primevue/usetoast'
import { useConfirmaEsborrar } from '../../composables/useConfirmaEsborrar'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import DatePicker from 'primevue/datepicker'
import Button from 'primevue/button'
import Tag from 'primevue/tag'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import Fluid from 'primevue/fluid'
import { useCursos } from './useCursos.js'

const prefixEtiquetes = useId()

const toast = useToast()
const { t } = useI18n()
const confirmaEsborrar = useConfirmaEsborrar()

const emit = defineEmits(['cursos-canviats'])

const {
  cursos,
  carregantCursos,
  parseIsoDate,
  formatIsoDate,
  carregarCursos,
  carregarAvisosXml,
} = useCursos()

const desantCurs = ref(false)
const mostrarDialegCurs = ref(false)
// Un curs només té nom + data d'inici: la data de fi la deriva el sistema
// (= inici del curs següent − 1 dia; l'últim queda obert).
const cursForm = ref({ id: null, nom: '', data_inici: null })

const carregarCursosAmbToast = async () => {
  try {
    await carregarCursos()
  } catch (errorCapturat) {
    avisaFallada(toast, t, errorCapturat, t('config.courses.loadError'))
  }
}

const obrirNouCurs = () => {
  cursForm.value = { id: null, nom: '', data_inici: null }
  mostrarDialegCurs.value = true
}

const obrirEditarCurs = (curs) => {
  cursForm.value = {
    id: curs.id,
    nom: curs.nom,
    data_inici: parseIsoDate(curs.data_inici)
  }
  mostrarDialegCurs.value = true
}

const desarCurs = async () => {
  desantCurs.value = true
  try {
    const payload = {
      nom: cursForm.value.nom,
      data_inici: formatIsoDate(cursForm.value.data_inici)
    }
    if (cursForm.value.id) {
      await apiCursos.edita(cursForm.value.id, payload)
    } else {
      await apiCursos.crea(payload)
    }
    mostrarDialegCurs.value = false
    await carregarCursos()
    await carregarAvisosXml()
    emit('cursos-canviats')
    toast.add({ severity: 'success', summary: t('common.saved'), life: 2000 })
  } catch (error) {
    const detail = detallDError(error) || t('config.courses.saveError')
    avisaError(error, () => toast.add({ severity: 'error', summary: t('common.error'), detail, life: 4000 }))
  } finally {
    desantCurs.value = false
  }
}

const eliminarCurs = (curs) => {
  confirmaEsborrar({
    message: t('config.courses.deleteConfirm', { nom: curs.nom }),
    header: t('common.confirmation'),
    icon: 'pi pi-exclamation-triangle',
    accept: async () => {
      try {
        await apiCursos.esborra(curs.id)
        await carregarCursos()
        await carregarAvisosXml()
        emit('cursos-canviats')
        toast.add({ severity: 'success', summary: t('common.deleted'), life: 2000 })
      } catch (errorCapturat) {
        avisaError(errorCapturat, () => toast.add({ severity: 'error', summary: t('common.error'), life: 3000 }))
      }
    }
  })
}

onMounted(carregarCursosAmbToast)
</script>

<style scoped src="./configComu.css"></style>

<style scoped>

.camp-ajuda {
  color: var(--text-color-secondary);
  font-size: var(--lletra-cos);
}
</style>
