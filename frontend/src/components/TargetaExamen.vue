<template>
  <div
    class="item-card"
    :class="{ 'item-error': element._conflicte, 'item-pinned': fixat }"
    :style="{ borderLeftColor: color }"
  >
    <div class="item-nom">
      <span class="item-title">{{ element.nom || element.nom_base }}</span>
      <span
        v-if="icones.length"
        class="item-warnings-inline"
        v-tooltip.top="{ value: avisos, escape: false }"
      >
        <span v-for="(icon, idx) in icones" :key="idx">{{ icon }}</span>
      </span>
      <Button
        text
        class="boto-icona item-pin-icon"
        :class="{ 'pinned': fixat }"
        :label="fixat ? '📌' : '📍'"
        :title="fixat ? t('scheduler.editable.unpin') : t('scheduler.editable.pin')"
        :aria-label="fixat ? t('scheduler.editable.unpin') : t('scheduler.editable.pin')"
        :aria-pressed="fixat"
        @click.stop="emit('commuta-fixat')"
      />
    </div>
  </div>
</template>

<script setup>
// Un examen d'una franja (SlotDropZone): dins d'una agrupació o solt. Els estils, els de la franja.
import { useI18n } from 'vue-i18n'
import Button from 'primevue/button'

defineProps({
  element: { type: Object, required: true },
  fixat: { type: Boolean, default: false },
  color: { type: String, default: '' },
  icones: { type: Array, default: () => [] },
  avisos: { type: String, default: '' }
})
const emit = defineEmits(['commuta-fixat'])
const { t } = useI18n()
</script>

<style scoped src="./slotDropZone.css"></style>
