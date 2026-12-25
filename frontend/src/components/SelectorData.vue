<template>
  <Button
    icon="pi pi-chevron-left"
    class="p-button-rounded p-button-text p-button-plain nav-date-btn"
    v-tooltip.bottom="$t('app.nav.prevDay')" :aria-label="$t('app.nav.prevDay')"
    @click="emit('anterior')"
  />
  <DatePicker :aria-label="$t('app.nav.selectDate')"
    v-model="data"
    dateFormat="dd/mm/yy"
    :showIcon="true"
    :showButtonBar="true"
    :placeholder="$t('app.nav.selectDate')"
    :pt="{ pcInputText: { root: { autocomplete: 'nope', 'data-form-type': 'other', 'data-lpignore': 'true' } } }"
  />
  <Button
    icon="pi pi-chevron-right"
    class="p-button-rounded p-button-text p-button-plain nav-date-btn"
    v-tooltip.bottom="$t('app.nav.nextDay')" :aria-label="$t('app.nav.nextDay')"
    @click="emit('seguent')"
  />
  <Button
    v-if="!esAvui"
    :label="$t('app.nav.today')"
    class="p-button-text p-button-plain nav-date-btn nav-avui-btn"
    v-tooltip.bottom="$t('app.nav.goToday')" :aria-label="$t('app.nav.goToday')"
    @click="emit('avui')"
  />
</template>

<script setup>
// El dia de treball de la barra (ordinador i mòbil): dia anterior, calendari,
// dia següent i «Avui». Els estils són els globals d'app.css.
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'

const data = defineModel()
defineProps({ esAvui: { type: Boolean, default: false } })
const emit = defineEmits(['anterior', 'seguent', 'avui'])
</script>
