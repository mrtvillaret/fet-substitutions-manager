<template>
  <Dialog
    class="dialog-stable-height"
    :visible="visible"
    @update:visible="$emit('update:visible', $event)"
    :modal="true"
    :style="{ width: '960px' }"
    aria-labelledby="titol-ajudadialog"
  >
    <template #header>
      <span id="titol-ajudadialog" class="p-dialog-title"><i class="pi pi-question-circle icona-text icona-titol" aria-hidden="true"></i>{{ $t('help.title') }}</span>
    </template>
    <!-- A l'ordinador, l'índex al costat del tema; al mòbil, l'un o l'altre -->
    <div class="ajuda" :class="{ 'ajuda--tema': triat }">
      <nav class="ajuda-index" :aria-label="$t('help.topics')">
        <template v-for="grup in grups" :key="grup.titol">
          <h3>{{ grup.titol }}</h3>
          <button
            v-for="tema in grup.temes"
            :key="tema.id"
            type="button"
            :aria-current="tema.id === actual?.id ? 'true' : undefined"
            @click="tria(tema.id)"
          >{{ tema.titol }}</button>
        </template>
      </nav>
      <div v-if="actual" ref="temaRef" class="ajuda-tema" tabindex="-1">
        <Button class="ajuda-torna p-button-text" icon="pi pi-arrow-left" :label="$t('help.topics')" @click="tria(null)" />
        <h2>{{ actual.titol }}</h2>
        <!-- Text propi del programa (src/ajuda), sense res d'escrit pels usuaris -->
        <div class="ajuda-text" v-html="actual.html"></div>
      </div>
    </div>
  </Dialog>
</template>

<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import Dialog from 'primevue/dialog'
import Button from 'primevue/button'

const props = defineProps({
  visible: { type: Boolean, required: true },
  esAdmin: { type: Boolean, default: false }
})
defineEmits(['update:visible'])

const { t, locale } = useI18n()
const grups = ref([])
const triat = ref(null)
const temaRef = ref(null)
const actual = computed(() => {
  const temes = grups.value.flatMap((grup) => grup.temes)
  return temes.find((tema) => tema.id === triat.value) || temes[0]
})

// El text i les captures són en un fitxer a part, que només es baixa en obrir l'ajuda
watch([() => props.visible, locale, () => props.esAdmin], async ([visible]) => {
  if (!visible) return
  const { carregaAjuda } = await import('../ajuda/contingut.js')
  grups.value = await carregaAjuda(locale.value, t, props.esAdmin)
}, { immediate: true })

const tria = async (id) => {
  triat.value = id
  await nextTick()
  temaRef.value?.scrollTo(0, 0)
  if (id) temaRef.value?.focus()
}
</script>

<style src="../ajuda/ajuda.css"></style>

<style scoped>
.ajuda {
  display: grid;
  grid-template-columns: 15rem 1fr;
  gap: var(--espai-6);
  height: 100%;
}

.ajuda-index,
.ajuda-tema {
  overflow-y: auto;
  min-height: 0;
}

.ajuda-tema:focus {
  outline: none;
}

.ajuda-index h3 {
  margin: var(--espai-4) 0 var(--espai-1);
  padding: 0 var(--espai-3);
  font-size: var(--lletra-petita);
  color: var(--text-color-secondary);
}

.ajuda-index button {
  display: block;
  width: 100%;
  padding: var(--espai-2) var(--espai-3);
  border: 0;
  border-radius: var(--radi-control);
  background: none;
  font: inherit;
  font-size: var(--lletra-cos);
  color: var(--pissarra);
  text-align: left;
  cursor: pointer;
}

.ajuda-index button:hover {
  background: var(--fons-suau);
}

.ajuda-index button[aria-current] {
  background: var(--principal-50);
  color: var(--principal-700);
  font-weight: 600;
}

.ajuda-tema h2 {
  margin: 0 0 var(--espai-4);
  color: var(--pissarra);
}

.ajuda-torna {
  display: none;
}

@media (max-width: 720px) {
  .ajuda {
    display: block;
    height: auto;
  }

  .ajuda-index button {
    padding: var(--espai-3);
  }

  .ajuda-index button[aria-current] {
    background: none;
    color: var(--pissarra);
    font-weight: normal;
  }

  .ajuda--tema .ajuda-index,
  .ajuda:not(.ajuda--tema) .ajuda-tema {
    display: none;
  }

  .ajuda-torna {
    display: inline-flex;
  }
}
</style>
