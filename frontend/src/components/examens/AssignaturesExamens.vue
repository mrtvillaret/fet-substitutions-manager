<template>

          <div class="tab-content">
            <div class="toolbar">
              <Select :aria-label="$t('examConfig.subjects.selectLevel')"
                v-model="nivellSeleccionat"
                :options="nivells"
                :placeholder="$t('examConfig.subjects.selectLevel')"
                @change="carregarAssignatures"
                class="nivell-selector"
              />
              <Button
                :label="$t('common.add')"
                icon="pi pi-plus"
                @click="mostrarDialogAfegirAssignatura = true"
                size="small"
                class="p-button-success"
              />
            </div>

            <LlistaCatalegExamens v-if="nivellSeleccionat"
              :items="assignatures"
              :buit="$t('examConfig.subjects.empty')"
              @edita="prepararRenomAssignatura"
              @esborra="eliminarAssignatura"
            />
            <div v-else class="select-nivell-message">
              {{ $t('examConfig.subjects.selectLevelHint') }}
            </div>
          </div>

    <DialegAfegirCatalegExamens
      v-model:visible="mostrarDialogAfegirAssignatura"
      v-model:valor="novaAssignatura"
      id-titol="titol-nova-assignatura"
      :titol="$t('examConfig.subjects.addTitle')"
      :etiqueta="$t('examConfig.subjects.nameLabel')"
      :placeholder="$t('examConfig.subjects.namePlaceholder')"
      :afegeix="afegirAssignatura"
    />

</template>

<script setup>
import Button from 'primevue/button'
import DialegAfegirCatalegExamens from './DialegAfegirCatalegExamens.vue'
import LlistaCatalegExamens from './LlistaCatalegExamens.vue'
import Select from 'primevue/select'

const nivellSeleccionat = defineModel('nivellSeleccionat', { required: true })
const mostrarDialogAfegirAssignatura = defineModel('mostrarDialogAfegirAssignatura', { required: true })
const novaAssignatura = defineModel('novaAssignatura', { required: true })
defineProps({
  nivells: Array,
  assignatures: Array,
  carregarAssignatures: Function,
  afegirAssignatura: Function,
  prepararRenomAssignatura: Function,
  eliminarAssignatura: Function,
})
</script>

<style scoped src="./configuracioExamens.css"></style>
