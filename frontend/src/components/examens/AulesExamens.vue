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

            <LlistaCatalegExamens
              :items="aules"
              :buit="$t('examConfig.rooms.empty')"
              @edita="prepararRenomAula"
              @esborra="eliminarAula"
            />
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
import LlistaCatalegExamens from './LlistaCatalegExamens.vue'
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
