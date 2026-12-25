<template>

          <div class="tab-content">
            <div class="toolbar">
              <Select :aria-label="$t('examConfig.groups.selectLevel')"
                v-model="nivellSeleccionatGrups"
                :options="nivells"
                :placeholder="$t('examConfig.groups.selectLevel')"
                @change="carregarGrups"
                class="nivell-selector"
              />
              <Button
                :label="$t('common.add')"
                icon="pi pi-plus"
                @click="mostrarDialogAfegirGrup = true"
                size="small"
                class="p-button-success"
              />
            </div>

            <LlistaCatalegExamens v-if="nivellSeleccionatGrups"
              :items="grups"
              :buit="$t('examConfig.groups.empty')"
              @edita="prepararRenomGrup"
              @esborra="eliminarGrup"
            />
            <div v-else class="select-nivell-message">
              {{ $t('examConfig.groups.selectLevelHint') }}
            </div>
          </div>

    <DialegAfegirCatalegExamens
      v-model:visible="mostrarDialogAfegirGrup"
      v-model:valor="nouGrup"
      id-titol="titol-nou-grup"
      :titol="$t('examConfig.groups.addTitle')"
      :etiqueta="$t('examConfig.groups.codeLabel')"
      :placeholder="$t('examConfig.groups.codePlaceholder')"
      :afegeix="afegirGrup"
    />

</template>

<script setup>
import Button from 'primevue/button'
import DialegAfegirCatalegExamens from './DialegAfegirCatalegExamens.vue'
import LlistaCatalegExamens from './LlistaCatalegExamens.vue'
import Select from 'primevue/select'

const nivellSeleccionatGrups = defineModel('nivellSeleccionatGrups', { required: true })
const mostrarDialogAfegirGrup = defineModel('mostrarDialogAfegirGrup', { required: true })
const nouGrup = defineModel('nouGrup', { required: true })
defineProps({
  nivells: Array,
  grups: Array,
  carregarGrups: Function,
  afegirGrup: Function,
  prepararRenomGrup: Function,
  eliminarGrup: Function,
})
</script>

<style scoped src="./configuracioExamens.css"></style>
