<template>
  <section>
    <h3><i class="pi pi-eraser" aria-hidden="true" /> {{ $t('config.dataManagement.leftoversTitle') }}</h3>
    <p class="descripcio">{{ $t('config.dataManagement.leftoversDescription') }}</p>
    <p v-if="!docents.length && !fitxers.length" class="res-buit">{{ $t('config.dataManagement.noLeftovers') }}</p>
    <template v-if="docents.length">
      <h4>{{ $t('config.dataManagement.unusedTeachers') }}</h4>
      <ul class="llista-caselles">
        <li v-for="(nom, i) in docents" :key="nom" class="casella">
          <Checkbox v-model="docentsTriats" :value="nom" :inputId="`${prefix}-d${i}`" />
          <label :for="`${prefix}-d${i}`">{{ nom }}</label>
        </li>
      </ul>
    </template>
    <template v-if="fitxers.length">
      <h4>{{ $t('config.dataManagement.orphanFiles') }}</h4>
      <p class="detall">{{ $t('config.dataManagement.orphanFilesHint') }}</p>
      <ul class="llista-caselles">
        <li v-for="(fitxer, i) in fitxers" :key="fitxer.path" class="casella">
          <Checkbox v-model="fitxersTriats" :value="fitxer.path" :inputId="`${prefix}-f${i}`" />
          <label :for="`${prefix}-f${i}`" class="path">{{ fitxer.path }}</label>
          <span class="detall">{{ dataAmbAny(fitxer.data) }}<template v-if="fitxer.docents !== null"> · {{ $t('config.dataManagement.fileTeachers', { n: fitxer.docents }, fitxer.docents) }}</template></span>
        </li>
      </ul>
    </template>
    <div v-if="docents.length || fitxers.length" class="accions">
      <Button :label="$t('common.all')" text size="small" @click="triaTot" />
      <Button
        :label="$t('config.dataManagement.deleteSelected', { n: triades })"
        icon="pi pi-trash"
        severity="danger"
        :disabled="!triades"
        :loading="treballant"
        @click="confirma"
      />
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, ref, useId } from 'vue'
import { useI18n } from 'vue-i18n'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import { useToast } from 'primevue/usetoast'
import * as apiDades from '../../api/dades'
import { avisaFallada, detallDError } from '../../api/errors.js'
import { useConfirmaEsborrar } from '../../composables/useConfirmaEsborrar'
import { dataAmbAny } from '../../dates.js'

const emit = defineEmits(['canvi'])
const { t } = useI18n()
const toast = useToast()
const confirmaEsborrar = useConfirmaEsborrar()
const prefix = useId()

const docents = ref([])
const fitxers = ref([])
const docentsTriats = ref([])
const fitxersTriats = ref([])
const treballant = ref(false)
const triades = computed(() => docentsTriats.value.length + fitxersTriats.value.length)

const falla = (e) => avisaFallada(toast, t, e, detallDError(e) || t('app.errors.unexpected'))

async function carrega() {
  try {
    const restes = await apiDades.restes()
    docents.value = restes.docents
    fitxers.value = restes.fitxers
    docentsTriats.value = []
    fitxersTriats.value = []
  } catch (e) {
    falla(e)
  }
}

function triaTot() {
  docentsTriats.value = [...docents.value]
  fitxersTriats.value = fitxers.value.map(({ path }) => path)
}

const confirma = () => confirmaEsborrar({
  header: t('config.dataManagement.deleteHeader'),
  message: t('config.dataManagement.deleteLeftoversMessage', { teachers: docentsTriats.value.length, files: fitxersTriats.value.length }),
  acceptLabel: t('config.dataManagement.deleteAccept'),
  rejectLabel: t('common.cancel'),
  accept: esborra
})

async function esborra() {
  treballant.value = true
  try {
    const fet = await apiDades.esborraRestes({ docents: docentsTriats.value, fitxers: fitxersTriats.value })
    toast.add({
      severity: 'success', summary: t('common.deleted'), life: 5000,
      detail: t('config.dataManagement.deletedLeftovers', { teachers: fet.docents, files: fet.fitxers })
    })
    emit('canvi')
  } catch (e) {
    falla(e)
  } finally {
    treballant.value = false
  }
}

onMounted(carrega)
defineExpose({ carrega })
</script>

<style scoped src="./dadesComu.css"></style>

<style scoped>
.path {
  word-break: break-all;
}
</style>
