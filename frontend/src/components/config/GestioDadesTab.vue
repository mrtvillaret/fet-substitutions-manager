<!-- Gestió de dades (RGPD): treure o reanomenar docents, esborrar per dates i netejar restes -->
<template>
  <div class="gestio-dades">
    <DadesPerDocent ref="perDocent" @canvi="recarrega" />
    <Divider />
    <DadesPerDates @canvi="recarrega" />
    <Divider />
    <DadesRestes ref="restes" @canvi="recarrega" />
  </div>
</template>

<script setup>
import { ref } from 'vue'
import Divider from 'primevue/divider'
import DadesPerDates from './DadesPerDates.vue'
import DadesPerDocent from './DadesPerDocent.vue'
import DadesRestes from './DadesRestes.vue'

const perDocent = ref(null)
const restes = ref(null)

// El que s'esborra en un apartat canvia el que hi ha als altres
const recarrega = () => Promise.all([perDocent.value.carrega(), restes.value.carrega()])
</script>

<style scoped>
.gestio-dades {
  padding: var(--espai-2) var(--espai-1);
}
.gestio-dades :deep(.p-divider.p-divider-horizontal) {
  margin: 2.75rem 0;
}
</style>
