<template>
  <div class="items-list">
    <div v-for="(item, idx) in items" :key="idx" class="item-card">
      <span class="item-name">{{ item }}</span>
      <div class="item-actions">
        <Button
          icon="pi pi-pencil"
          @click="emit('edita', item)"
          class="p-button-rounded p-button-text p-button-warn p-button-sm"
          v-tooltip.top="$t('common.edit')" :aria-label="$t('common.edit')"
        />
        <Button
          icon="pi pi-trash"
          @click="emit('esborra', item)"
          class="p-button-rounded p-button-text p-button-danger p-button-sm"
          v-tooltip.top="$t('common.delete')" :aria-label="$t('common.delete')"
        />
      </div>
    </div>
    <div v-if="items.length === 0" class="empty-message">
      {{ buit }}
    </div>
  </div>
</template>

<script setup>
// La llista d'un catàleg d'exàmens (assignatures, grups o aules): cada element
// amb editar i esborrar, i el text quan és buida
import Button from 'primevue/button'

defineProps({ items: { type: Array, required: true }, buit: { type: String, required: true } })
const emit = defineEmits(['edita', 'esborra'])
</script>

<style scoped src="./configuracioExamens.css"></style>
