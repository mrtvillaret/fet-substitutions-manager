<template>
  <!-- Afegir un element a un catàleg d'exàmens (aula, nivell, grup, assignatura): un sol camp -->
  <Dialog
    v-model:visible="visible"
    :modal="true"
    :style="{ width: '400px' }"
    :aria-labelledby="idTitol"
  >
    <template #header>
      <span :id="idTitol" class="p-dialog-title"><i class="pi pi-plus icona-text icona-titol" aria-hidden="true"></i>{{ titol }}</span>
    </template>
    <Fluid>
      <div class="field">
        <label :for="idCamp">{{ etiqueta }}</label>
        <InputText :id="idCamp"
          v-model="valor"
          :placeholder="placeholder"
          @keyup.enter="afegeix"
        />
      </div>
    </Fluid>

    <template #footer>
      <Button :label="$t('common.cancel')" @click="visible = false" class="p-button-text" />
      <Button
        :label="$t('common.add')"
        @click="afegeix"
        class="p-button-success"
        :disabled="!valor"
      />
    </template>
  </Dialog>
</template>

<script setup>
import { useId } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Fluid from 'primevue/fluid'

const idCamp = `${useId()}-camp-1`

const visible = defineModel('visible', { required: true })
const valor = defineModel('valor', { required: true })
defineProps({
  idTitol: { type: String, required: true },
  titol: { type: String, required: true },
  etiqueta: { type: String, required: true },
  placeholder: { type: String, required: true },
  afegeix: { type: Function, required: true },
})
</script>

<style scoped src="./configuracioExamens.css"></style>
