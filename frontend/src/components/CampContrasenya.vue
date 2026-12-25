<template>
  <!-- Un camp de contrasenya amb l'ull per mostrar-la. PrimeVue el dibuixa com una icona
       (aria-hidden, sense tabulació): aquí és un botó natiu amb la mateixa icona i el mateix
       lloc, que es pot fer servir amb el teclat i té nom. Els atributs (v-model, inputId,
       inputProps...) van al Password. -->
  <Password :feedback="false" toggleMask class="password-with-eye">
    <template #maskicon="{ toggleCallback, class: classe }">
      <button type="button" :class="[classe, 'camp-contrasenya__ull']" :aria-label="$t('common.hidePassword')" @click="toggleCallback">
        <EyeSlashIcon aria-hidden="true" />
      </button>
    </template>
    <template #unmaskicon="{ toggleCallback, class: classe }">
      <button type="button" :class="[classe, 'camp-contrasenya__ull']" :aria-label="$t('common.showPassword')" @click="toggleCallback">
        <EyeIcon aria-hidden="true" />
      </button>
    </template>
  </Password>
</template>

<script setup>
import Password from 'primevue/password'
import EyeIcon from '@primevue/icons/eye'
import EyeSlashIcon from '@primevue/icons/eyeslash'
</script>

<style scoped>
/* El botó ocupa el lloc de la icona, sense aspecte de botó */
.camp-contrasenya__ull {
  display: inline-flex;
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
  cursor: pointer;
}
</style>
