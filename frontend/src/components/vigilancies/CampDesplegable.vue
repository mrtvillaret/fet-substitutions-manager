<template>
  <!-- Un camp que es mostra com a text i només crea el desplegable quan s'hi
       fa clic (o s'hi prem Retorn). Una taula amb molts camps així és lleugera:
       crear-hi tots els desplegables de cop era el que la feia lenta. -->
  <div ref="arrel" class="camp-desplegable" :class="`camp-desplegable--${aspecte}`" @wheel.capture="rodeta">
    <Select
      v-if="actiu"
      ref="desplegable"
      :pt="{ overlay: { onWheelCapture: rodeta }, pcFilter: { root: { 'aria-label': $t('common.filterOptions') } } }"
      :modelValue="modelValue"
      :options="options"
      :optionLabel="optionLabel"
      :optionValue="optionValue"
      :filter="filter"
      :placeholder="placeholder"
      :aria-label="etiqueta"
      class="camp-desplegable__dropdown"
      @update:modelValue="tria"
      @hide="tanca"
    >
      <template v-if="$slots.option" #option="opcio">
        <slot name="option" v-bind="opcio" />
      </template>
    </Select>
    <button
      v-else
      ref="boto"
      type="button"
      class="camp-desplegable__text"
      :class="{ 'camp-desplegable__text--buit': buit }"
      :aria-label="etiqueta"
      :title="senseTitol ? null : titol"
      @click="obre"
    >
      <span class="camp-desplegable__valor"><slot name="valor">{{ buit ? placeholder : modelValue }}</slot></span>
      <i class="pi pi-chevron-down camp-desplegable__fletxa" aria-hidden="true"></i>
    </button>
  </div>
</template>

<script setup>
import { computed, nextTick, ref } from 'vue'
import Select from 'primevue/select'
import { rodaSenseCanviarValor } from './rodetaDesplegable.js'

const props = defineProps({
  modelValue: { type: [String, Number, null], default: null },
  options: { type: Array, default: () => [] },
  optionLabel: { type: String, default: undefined },
  optionValue: { type: String, default: undefined },
  filter: { type: Boolean, default: false },
  placeholder: { type: String, default: '' },
  etiqueta: { type: String, default: '' }, // per als lectors de pantalla
  text: { type: String, default: '' }, // el text que es mostra, si no és el valor (per al title)
  senseTitol: { type: Boolean, default: false }, // quan ja hi ha una altra ajuda (el vigilant)
  // 'cella': discret, per a la taula; 'camp': amb vora, per als formularis
  aspecte: { type: String, default: 'cella' }
})
const emit = defineEmits(['update:modelValue', 'change'])

const actiu = ref(false)
const desplegable = ref(null)
// La captura s'executa abans dels gestors del widget, també al panell que
// PrimeVue teletransporta al body. No interfereix amb teclat ni tacte.
const rodeta = (event) => rodaSenseCanviarValor(event, desplegable.value)
// El text sencer en passar-hi per damunt (a la cel·la es pot tallar amb «…»)
const titol = computed(() => (props.text || (buit.value ? '' : String(props.modelValue))) || props.etiqueta)
const buit = computed(() => props.modelValue === null || props.modelValue === undefined || props.modelValue === '')

const obre = async () => {
  actiu.value = true
  await nextTick()
  desplegable.value?.show(true)
}

// En tancar amb Esc o triant una opció, el focus era al desplegable, que desapareix: torna al
// botó que el substitueix. Si s'ha tancat fent clic en un altre lloc, el focus ja hi és.
const arrel = ref(null)
const boto = ref(null)
const tanca = async () => {
  const teniaElFocus = arrel.value?.contains(document.activeElement)
  actiu.value = false
  if (!teniaElFocus) return
  await nextTick()
  boto.value?.focus()
}

// «Cap» és l'opció de valor '' (opcionsAmbBuit): no cal convertir res
const tria = (valor) => {
  emit('update:modelValue', valor)
  emit('change', valor)
}
</script>

<style scoped>
.camp-desplegable {
  min-width: 0;
}

.camp-desplegable__dropdown {
  width: 100%;
}

.camp-desplegable__text {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  width: 100%;
  min-height: 2rem;
  padding: 0.3rem 0.4rem;
  border: 1px solid transparent;
  border-radius: var(--radi-control);
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

/* Una sola línia: el text sencer surt en passar-hi per damunt (title) */
.camp-desplegable__valor {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.camp-desplegable--camp .camp-desplegable__text {
  min-height: 2.5rem;
  border-color: var(--vora-clara);
  background: var(--blanc);
}

.camp-desplegable__text:hover,
.camp-desplegable__text:focus-visible {
  border-color: var(--principal-500);
  background: var(--blanc);
  outline: none;
}

.camp-desplegable__text--buit {
  color: var(--text-color-secondary);
}

.camp-desplegable__fletxa {
  margin-left: auto;
  font-size: var(--lletra-mini);
  opacity: 0.6;
  flex: 0 0 auto;
}

/* A la cel·la, la fletxa només en passar-hi per damunt: amagada no ocupa lloc */
.camp-desplegable--cella .camp-desplegable__fletxa {
  display: none;
}

.camp-desplegable--cella .camp-desplegable__text:hover .camp-desplegable__fletxa,
.camp-desplegable--cella .camp-desplegable__text:focus-visible .camp-desplegable__fletxa {
  display: inline;
}
</style>
