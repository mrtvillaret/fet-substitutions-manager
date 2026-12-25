<!-- La llista de docents de l'horari amb una casella cada un: a Configuració (DocentsDelGestor) i a l'assistent inicial -->
<template>
  <div>
    <InputText
      v-if="!nous"
      v-model="cerca"
      type="search"
      class="w-full"
      :placeholder="$t('config.system.docents.cerca')"
      :aria-label="$t('config.system.docents.cerca')"
    />
    <div class="docents__eines">
      <span class="docents__recompte" aria-live="polite">{{ nous ? '' : $t('config.system.docents.resum', { n: marcats, total: delDia.length }) }}</span>
      <Button v-if="seguents.length" :label="$t('config.system.docents.seguents', { n: seguents.length }, seguents.length)" text size="small" @click="marca(seguents, false)" />
      <Button :label="$t('common.all')" text size="small" @click="marca(filesVisibles, true)" />
      <Button :label="$t('groups.none')" text size="small" @click="marca(filesVisibles, false)" />
    </div>
    <div class="docents__llista">
      <div v-for="fila in filesVisibles" :key="fila.nom" class="docents__fila">
        <Checkbox v-model="fila.surt" :inputId="id(fila.nom)" :binary="true" @update:modelValue="darrerTret = $event ? null : fila" />
        <label :for="id(fila.nom)">{{ fila.etiqueta }}
          <small v-if="fila.desDe" class="docents__des-de">{{ $t('config.system.docents.desDe', { data: dataAmbAny(fila.desDe) }) }}</small>
        </label>
      </div>
    </div>
    <p v-if="!filesVisibles.length">{{ $t('config.system.docents.cap') }}</p>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import { dataAmbAny } from '../../dates.js'
import { senseAccents } from './docentsDelGestor.js'

// { nom, etiqueta, surt } de cada docent (docentsDelGestor.filesDeDocents)
const files = defineModel({ type: Array, required: true })
defineProps({
  // Només els d'un horari acabat de pujar que no s'havien vist mai: sense cerca ni recompte
  nous: { type: Boolean, default: false }
})

const cerca = ref('')
const darrerTret = ref(null)
const id = (nom) => `docent-gestor-${encodeURIComponent(nom)}`

const filesVisibles = computed(() => {
  const text = senseAccents(cerca.value.trim())
  return files.value.filter(({ nom }) => senseAccents(nom).includes(text))
})
const delDia = computed(() => files.value.filter(({ desDe }) => !desDe))
const marcats = computed(() => delDia.value.filter(({ surt }) => surt).length)
// Els que vénen darrere de l'últim que s'ha tret: a FET, els que no compten solen ser junts al final
const seguents = computed(() => {
  if (!darrerTret.value || cerca.value.trim()) return []
  return files.value.slice(files.value.indexOf(darrerTret.value) + 1).filter(({ surt }) => surt)
})
const marca = (triades, surt) => {
  for (const fila of triades) fila.surt = surt
  darrerTret.value = null
}
</script>

<style scoped src="./configComu.css"></style>

<style scoped>
.docents__eines {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--espai-1) var(--espai-3);
}
/* Fixa en desplaçar la llista: els botons serveixen des de qualsevol nom */
.docents__eines {
  position: sticky;
  top: 0;
  z-index: 1;
  padding: var(--espai-2) 0;
  background: var(--blanc);
}
.docents__recompte {
  margin-right: auto;
  color: var(--text-color-secondary);
}
.docents__llista {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(12rem, 1fr));
}
.docents__fila {
  display: flex;
  align-items: center;
  gap: var(--espai-2);
  min-height: 2.25rem;
}
.docents__fila label {
  flex: 1;
}
.docents__des-de {
  display: block;
  color: var(--text-color-secondary);
}
</style>
