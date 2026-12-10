<template>
  <!-- Filtre per aula (Vigilàncies i Configuració d'exàmens). Amb «ENLLAÇ» es
       veu de seguida qui fa d'enllaç. Amb cerca: hi pot haver moltes aules. -->
  <Select :pt="{ pcFilter: { root: { 'aria-label': $t('common.filterOptions') } } }"
    v-model="aula"
    :options="opcionsFiltre(etiquetaTotes, aules)"
    optionLabel="label"
    optionValue="value"
    :placeholder="$t('vigilancies.filters.room')"
    :aria-label="$t('vigilancies.filters.room')"
    filter
    class="p-inputtext-sm filtre-aula"
  >
    <template v-if="ambNom" #value="{ value }">
      {{ !value || value === TOTS ? $t('vigilancies.filters.roomAll') : $t('vigilancies.filters.roomValue', { valor: value }) }}
    </template>
  </Select>
</template>

<script setup>
import Select from 'primevue/select'
import { TOTS, opcionsFiltre } from '../../filtres.js'

// El valor és l'aula triada, o TOTS (sense filtre); `etiquetaTotes`, el text d'aquesta opció
const aula = defineModel({ type: String, default: '' })
defineProps({
  aules: { type: Array, default: () => [] },
  etiquetaTotes: { type: String, required: true },
  ambNom: { type: Boolean, default: false } // «Aula: totes», «Aula: ENLLAÇ» (sense etiqueta a fora)
})
</script>

<style scoped>
.filtre-aula {
  width: 150px;
}
</style>
