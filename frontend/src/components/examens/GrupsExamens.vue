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

            <div v-if="nivellSeleccionatGrups" class="items-list">
              <div
                v-for="(grup, idx) in grups"
                :key="idx"
                class="item-card"
              >
                <span class="item-name">{{ grup }}</span>
                <div class="item-actions">
                  <Button
                    icon="pi pi-pencil"
                    @click="prepararRenomGrup(grup)"
                    class="p-button-rounded p-button-text p-button-warn p-button-sm"
                    v-tooltip.top="$t('common.edit')" :aria-label="$t('common.edit')"
                  />
                  <Button
                    icon="pi pi-trash"
                    @click="eliminarGrup(grup)"
                    class="p-button-rounded p-button-text p-button-danger p-button-sm"
                    v-tooltip.top="$t('common.delete')" :aria-label="$t('common.delete')"
                  />
                </div>
              </div>
              <div v-if="grups.length === 0" class="empty-message">
                {{ $t('examConfig.groups.empty') }}
              </div>
            </div>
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
