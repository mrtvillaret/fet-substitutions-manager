<template>
  <Message severity="info" icon="pi pi-upload" class="avis-sense-horari">{{ $t('common.noTimetable') }}</Message>
</template>
<script setup>
import Message from 'primevue/message'
</script>
<style scoped>
.avis-sense-horari { margin-bottom: var(--espai-4); }
</style>
