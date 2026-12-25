<template>
  <div class="field">
    <span id="docents-gestor-etiqueta" class="docents__etiqueta">{{ $t('config.system.docents.titol') }}</span>
    <div class="docents__resum">
      <span>{{ $t('config.system.docents.resum', { n: delDia.length - quantsFora, total: delDia.length }) }}</span>
      <Button
        id="docents-gestor-tria"
        :label="$t('config.system.docents.tria')"
        icon="pi pi-users"
        size="small"
        outlined
        aria-labelledby="docents-gestor-tria docents-gestor-etiqueta"
        :disabled="!docents.length"
        @click="obre(docents)"
      />
    </div>
    <small class="field-hint">{{ $t('config.system.docents.hint') }}</small>

    <Dialog
      v-model:visible="visible"
      :modal="true"
      :header="$t(nous.length ? 'config.system.docents.nousTitol' : 'config.system.docents.titol')"
      :style="{ width: '680px' }"
      :breakpoints="{ '720px': '100vw' }"
      :pt="{ footer: { style: 'flex-wrap: wrap' } }"
      @after-hide="nous = []"
    >
      <p class="docents__ajuda">{{ $t(nous.length ? 'config.system.docents.nousAjuda' : 'config.system.docents.ajuda') }}</p>
      <TriaDocents v-model="files" :nous="nous.length > 0" />

      <template #footer>
        <!-- Es queda a la vista: diu quins docents tenen feina posada i quin dia -->
        <Message v-if="errorDesant" severity="error" class="docents__error">{{ errorDesant }}</Message>
        <Button :label="$t('common.cancel')" severity="secondary" text @click="visible = false" />
        <Button :label="$t('common.save')" icon="pi pi-save" :loading="desant" :disabled="!potDesar" @click="desa" />
      </template>
    </Dialog>
  </div>
</template>

<script setup>
// Quins docents de l'horari surten al gestor. Es desa qui NO hi surt (`fora`): un nom nou hi surt
// si ningú no diu el contrari, i en pujar un horari només es pregunta pels que no s'havien vist mai.
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import * as apiConfiguracio from '../../api/configuracio'
import { avisaError, detallDError } from '../../api/errors.js'
import TriaDocents from './TriaDocents.vue'
import { filesDeDocents, foraDespresDeTriar } from './docentsDelGestor.js'

const props = defineProps({
  // Els de l'horari, en l'ordre de l'XML ({ nom, nom_cru }), i els d'un de futur (amb des_de)
  docents: { type: Array, required: true }
})
const emit = defineEmits(['desat'])
const fora = defineModel('fora', { type: Array, required: true })
// Els de l'horari acabat de pujar que no s'havien vist mai: si n'hi ha, s'obre sol i només amb aquests
const nous = defineModel('nous', { type: Array, required: true })

const { t } = useI18n()
const toast = useToast()

const visible = ref(false)
const desant = ref(false)
const files = ref([])
const errorDesant = ref('')

// El resum compta els de l'horari de la data, no els que encara han de venir
const delDia = computed(() => props.docents.filter(({ des_de }) => !des_de))
const quantsFora = computed(() => delDia.value.filter(({ nom }) => fora.value.includes(nom)).length)

const obre = (docents) => {
  files.value = filesDeDocents(docents, fora.value)
  errorDesant.value = ''
  visible.value = true
}
watch(nous, (docents) => { if (docents.length) obre(docents) })

const marcats = computed(() => files.value.filter(({ surt }) => surt).length)
// Dels nous es poden treure tots: al gestor hi queden els d'abans (i, si no, el backend ho rebutja)
const potDesar = computed(() => marcats.value > 0 || nous.value.length > 0)
const desa = async () => {
  desant.value = true
  errorDesant.value = ''
  try {
    const nova = foraDespresDeTriar(fora.value, files.value)
    await apiConfiguracio.desaDocentsFora(nova)
    fora.value = nova
    visible.value = false
    toast.add({ severity: 'success', summary: t('common.saved'), life: 3000 })
    emit('desat')
  } catch (error) {
    console.error('Error desant els docents del gestor:', error)
    avisaError(error, () => { errorDesant.value = detallDError(error) || t('config.errors.saveConfig') })
  } finally {
    desant.value = false
  }
}
</script>

<style scoped src="./configComu.css"></style>

<style scoped>
.docents__etiqueta {
  font-weight: 600;
}
.docents__resum {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--espai-1) var(--espai-3);
}
.docents__error {
  flex: 1 1 100%;
  max-height: 8rem;
  overflow-y: auto;
  overflow-wrap: anywhere;
}
.docents__ajuda {
  margin: 0 0 var(--espai-3);
  color: var(--text-color-secondary);
}
</style>
