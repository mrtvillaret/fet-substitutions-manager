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

            <div v-if="nivellSeleccionat" class="items-list">
              <div
                v-for="(assignatura, idx) in assignatures"
                :key="idx"
                class="item-card"
              >
                <span class="item-name">{{ assignatura }}</span>
                <div class="item-actions">
                  <Button
                    icon="pi pi-pencil"
                    @click="prepararRenomAssignatura(assignatura)"
                    class="p-button-rounded p-button-text p-button-warn p-button-sm"
                    v-tooltip.top="$t('common.edit')" :aria-label="$t('common.edit')"
                  />
                  <Button
                    icon="pi pi-trash"
                    @click="eliminarAssignatura(assignatura)"
                    class="p-button-rounded p-button-text p-button-danger p-button-sm"
                    v-tooltip.top="$t('common.delete')" :aria-label="$t('common.delete')"
                  />
                </div>
              </div>
              <div v-if="assignatures.length === 0" class="empty-message">
                {{ $t('examConfig.subjects.empty') }}
              </div>
            </div>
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
