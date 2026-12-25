<template>

          <div class="tab-content">
            <div class="toolbar">
              <div class="toolbar-left">
                <Tag severity="info" :value="$t('examConfig.levels.count', { count: nivells.length }, nivells.length)" />
              </div>
              <div class="toolbar-right">
                <Button
                  :label="$t('common.add')"
                  icon="pi pi-plus"
                  @click="mostrarDialogAfegirNivell = true"
                  size="small"
                  class="p-button-success"
                />
              </div>
            </div>

            <div class="items-list">
              <div
                v-for="(nivell, idx) in nivells"
                :key="nivell"
                class="item-card"
              >
                <span class="item-name">{{ nivell }}</span>
                <!-- Un nivell no s'edita: el codi és la clau del planificador -->
                <div class="item-actions">
                  <Button
                    icon="pi pi-arrow-up"
                    @click="mouNivell(nivell, -1)"
                    :disabled="idx === 0"
                    :aria-label="$t('examConfig.levels.moveUp')"
                    class="p-button-rounded p-button-text p-button-sm"
                    v-tooltip.top="$t('examConfig.levels.moveUp')"
                  />
                  <Button
                    icon="pi pi-arrow-down"
                    @click="mouNivell(nivell, 1)"
                    :disabled="idx === nivells.length - 1"
                    :aria-label="$t('examConfig.levels.moveDown')"
                    class="p-button-rounded p-button-text p-button-sm"
                    v-tooltip.top="$t('examConfig.levels.moveDown')"
                  />
                  <Button
                    icon="pi pi-trash"
                    @click="eliminarNivell(nivell)"
                    class="p-button-rounded p-button-text p-button-danger p-button-sm"
                    v-tooltip.top="$t('common.delete')" :aria-label="$t('common.delete')"
                  />
                </div>
              </div>
              <div v-if="nivells.length === 0" class="empty-message">
                {{ $t('examConfig.levels.empty') }}
              </div>
            </div>
            <p class="info-text">
              <i class="pi pi-info-circle"></i>
              {{ $t('examConfig.levels.hint') }}
            </p>
          </div>

    <DialegAfegirCatalegExamens
      v-model:visible="mostrarDialogAfegirNivell"
      v-model:valor="nouNivell"
      id-titol="titol-nou-nivell"
      :titol="$t('examConfig.levels.addTitle')"
      :etiqueta="$t('examConfig.levels.codeLabel')"
      :placeholder="$t('examConfig.levels.codePlaceholder')"
      :afegeix="afegirNivell"
    />

</template>

<script setup>
import Button from 'primevue/button'
import DialegAfegirCatalegExamens from './DialegAfegirCatalegExamens.vue'
import Tag from 'primevue/tag'

const mostrarDialogAfegirNivell = defineModel('mostrarDialogAfegirNivell', { required: true })
const nouNivell = defineModel('nouNivell', { required: true })
defineProps({
  nivells: Array,
  afegirNivell: Function,
  eliminarNivell: Function,
  mouNivell: Function,
})
</script>

<style scoped src="./configuracioExamens.css"></style>
