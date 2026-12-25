<!-- Sense cap horari no s'hi pot fer res: en lloc del contingut, què cal fer (i on, als admins) -->
<template>
  <div class="sense-horari" role="status">
    <i class="pi pi-calendar-plus" aria-hidden="true"></i>
    <h3>{{ $t('common.noTimetable.title') }}</h3>
    <p>{{ $t(pujaHorari ? 'common.noTimetable.upload' : 'common.noTimetable.ask') }}</p>
    <Button v-if="pujaHorari" :label="$t('common.noTimetable.button')" icon="pi pi-upload" @click="pujaHorari" />
  </div>
</template>
<script setup>
import { computed, inject } from 'vue'
import Button from 'primevue/button'
// App.vue: obre Configuració > Sistema i Fitxers; null per a qui no és admin
const pujaHorari = inject('pujaHorari', computed(() => null))
</script>
<style scoped>
.sense-horari { display: flex; flex-direction: column; align-items: center; gap: var(--espai-4); max-width: 34rem; margin: 0 auto; padding: 3rem var(--espai-4); text-align: center; }
.sense-horari > i { font-size: 3rem; color: var(--principal-600); }
.sense-horari h3, .sense-horari p { margin: 0; }
.sense-horari h3 { font-size: var(--lletra-titol); }
</style>
