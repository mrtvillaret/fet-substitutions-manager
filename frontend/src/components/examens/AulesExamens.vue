<template>

          <div class="tab-content">
            <div class="toolbar">
              <div class="toolbar-left">
                <Tag severity="info" :value="$t('examConfig.rooms.count', { count: aules.length }, aules.length)" />
              </div>
              <Button
                :label="$t('common.add')"
                icon="pi pi-plus"
                @click="mostrarDialogAfegirAula = true"
                size="small"
                class="p-button-success"
              />
            </div>

            <div class="items-list">
              <div
                v-for="(aula, idx) in aules"
                :key="idx"
                class="item-card"
              >
                <span class="item-name">{{ aula }}</span>
                <div class="item-actions">
                  <Button
                    icon="pi pi-pencil"
                    @click="prepararRenomAula(aula)"
                    class="p-button-rounded p-button-text p-button-warn p-button-sm"
                    v-tooltip.top="$t('common.edit')" :aria-label="$t('common.edit')"
                  />
                  <Button
                    icon="pi pi-trash"
                    @click="eliminarAula(aula)"
                    class="p-button-rounded p-button-text p-button-danger p-button-sm"
                    v-tooltip.top="$t('common.delete')" :aria-label="$t('common.delete')"
                  />
                </div>
              </div>
              <div v-if="aules.length === 0" class="empty-message">
                {{ $t('examConfig.rooms.empty') }}
              </div>
            </div>
          </div>

    <DialegAfegirCatalegExamens
      v-model:visible="mostrarDialogAfegirAula"
      v-model:valor="novaAula"
      id-titol="titol-nova-aula"
      :titol="$t('examConfig.rooms.addTitle')"
      :etiqueta="$t('examConfig.rooms.codeLabel')"
      :placeholder="$t('examConfig.rooms.codePlaceholder')"
      :afegeix="afegirAula"
    />

</template>

<script setup>
import Button from 'primevue/button'
import DialegAfegirCatalegExamens from './DialegAfegirCatalegExamens.vue'
import Tag from 'primevue/tag'

const mostrarDialogAfegirAula = defineModel('mostrarDialogAfegirAula', { required: true })
const novaAula = defineModel('novaAula', { required: true })
defineProps({
  aules: Array,
  afegirAula: Function,
  prepararRenomAula: Function,
  eliminarAula: Function,
})
</script>

<style scoped src="./configuracioExamens.css"></style>
