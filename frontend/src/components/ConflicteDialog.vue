<template>
  <Dialog
    :visible="visible"
    modal
    :closable="false"
    :header="$t('common.conflict.title')"
    class="conflicte-dialog"
    @update:visible="onVisibleChange"
  >
    <p class="conflicte-message">{{ $t('common.conflict.message') }}</p>
    <template #footer>
      <Button
        :label="$t('common.conflict.reload')"
        class="p-button-text"
        @click="handleReload"
      />
      <Button
        :label="$t('common.conflict.overwrite')"
        class="p-button-warn"
        @click="handleOverwrite"
      />
    </template>
  </Dialog>
</template>

<script setup>
import Dialog from 'primevue/dialog'
import Button from 'primevue/button'

// Els textos són sempre els mateixos (common.conflict.*): el diàleg els posa
defineProps({
  visible: { type: Boolean, default: false }
})

const emit = defineEmits(['update:visible', 'reload', 'overwrite'])

const onVisibleChange = (value) => {
  emit('update:visible', value)
}

const handleReload = () => {
  emit('reload')
  emit('update:visible', false)
}

const handleOverwrite = () => {
  emit('overwrite')
  emit('update:visible', false)
}
</script>

<style scoped>
.conflicte-message {
  margin: 0;
}
</style>
