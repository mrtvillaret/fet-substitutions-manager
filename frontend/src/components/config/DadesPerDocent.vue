<template>
  <section>
    <h3><i class="pi pi-user-edit" aria-hidden="true" /> {{ $t('config.dataManagement.byTeacherTitle') }}</h3>
    <p class="descripcio">{{ $t('config.dataManagement.byTeacherDescription') }}</p>

    <!-- Per què només es poden triar alguns docents: sempre a la vista -->
    <Message :severity="illegible ? 'warn' : 'info'" :closable="false">
      <template v-if="illegible">{{ $t('config.dataManagement.ruleUnreadable') }}</template>
      <template v-else>
        <strong>{{ $t('config.dataManagement.rule') }}</strong>
        {{ $t('config.dataManagement.ruleCount', { n: lliures.length, blocked: professors.length - lliures.length }) }}
        {{ $t('config.dataManagement.ruleWhy') }}
      </template>
    </Message>

    <SelectButton
      v-if="!illegible"
      class="mostra"
      v-model="mostra"
      :options="filtres"
      optionLabel="text"
      optionValue="valor"
      :allowEmpty="false"
      :aria-label="$t('config.dataManagement.show')"
    />
    <InputText
      v-model="cerca"
      type="search"
      class="cerca"
      :placeholder="$t('config.system.docents.cerca')"
      :aria-label="$t('config.system.docents.cerca')"
    />
    <DataTable :value="visibles" dataKey="nom" :loading="carregant" scrollable scrollHeight="24rem" class="p-datatable-sm">
      <Column style="width: 2.5rem">
        <template #header>
          <Checkbox
            v-if="triables.length"
            :modelValue="totsTriats"
            :indeterminate="!totsTriats && triables.some(nom => triats.includes(nom))"
            binary
            :aria-label="$t('config.dataManagement.selectVisible')"
            @update:modelValue="triaVisibles"
          />
        </template>
        <template #body="{ data }">
          <Checkbox v-if="!data.horari" v-model="triats" :value="data.nom" :inputId="id(data.nom)" />
          <i v-else class="pi pi-lock detall" aria-hidden="true" />
        </template>
      </Column>
      <Column :header="$t('config.dataManagement.teacher')">
        <template #body="{ data }">
          <label :for="id(data.nom)">{{ data.nom }}</label>
          <div v-if="data.horari"><Tag severity="secondary" :value="motiu(data)" /></div>
        </template>
      </Column>
      <Column :header="$t('config.dataManagement.whatIsSaved')">
        <template #body="{ data }">
          {{ textDeRegistres(data, t) }}
          <div v-if="!data.horari && data.horaris.length" class="detall">
            {{ $t('config.dataManagement.inOldTimetables', { dates: data.horaris.map(dataAmbAny).join(', ') }) }}
          </div>
        </template>
      </Column>
      <Column field="final" sortable :header="$t('config.dataManagement.lastActivity')">
        <template #body="{ data }">{{ data.final ? dataAmbAny(data.final) : '—' }}</template>
      </Column>
      <template #empty>{{ $t(cerca.trim() ? 'config.system.docents.cap' : 'config.dataManagement.noTeachers') }}</template>
    </DataTable>

    <div class="accions">
      <Button
        :label="$t('config.dataManagement.renameSelected', { n: triats.length })"
        icon="pi pi-user-edit"
        :disabled="!triats.length"
        :loading="treballant"
        @click="obreReanomena"
      />
      <Button
        :label="$t('config.dataManagement.deleteSelected', { n: triats.length })"
        icon="pi pi-trash"
        severity="danger"
        outlined
        :disabled="!triats.length"
        :loading="treballant"
        @click="confirmaEsborrat"
      />
    </div>
    <small class="detall">{{ $t('config.dataManagement.oldTimetablesHint') }}</small>

    <Dialog v-model:visible="reanomenant" modal :header="$t('config.dataManagement.renameHeader')" :style="{ width: '32rem' }">
      <p>{{ $t('config.dataManagement.renameHint') }}</p>
      <div v-for="(canvi, i) in canvis" :key="canvi.nom" class="canvi">
        <label :for="prefix + i">{{ canvi.nom }}</label>
        <i class="pi pi-arrow-right detall" aria-hidden="true" />
        <InputText :id="prefix + i" v-model="canvi.nou" />
      </div>
      <template #footer>
        <Button :label="$t('common.cancel')" text @click="reanomenant = false" />
        <Button
          :label="$t('config.dataManagement.anonButton')"
          icon="pi pi-user-edit"
          :loading="treballant"
          :disabled="canvis.some(({ nou }) => !nou.trim())"
          @click="reanomena"
        />
      </template>
    </Dialog>
  </section>
</template>

<script setup>
import { computed, onMounted, ref, useId } from 'vue'
import { useI18n } from 'vue-i18n'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import SelectButton from 'primevue/selectbutton'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'
import * as apiDades from '../../api/dades'
import { avisaFallada, detallDError } from '../../api/errors.js'
import { useConfirmaEsborrar } from '../../composables/useConfirmaEsborrar'
import { dataAmbAny } from '../../dates.js'
import { senseAccents } from './docentsDelGestor.js'
import { nomsAnonims, textDeRegistres } from './registresDocent.js'

const emit = defineEmits(['canvi'])
const { t } = useI18n()
const toast = useToast()
const confirmaEsborrar = useConfirmaEsborrar()
const prefix = useId()

const professors = ref([])
const triats = ref([])
const cerca = ref('')
const mostra = ref('fora') // fora (ja no són a l'horari: es poden triar), horari o tots
const carregant = ref(false)
const treballant = ref(false)
const reanomenant = ref(false)
const canvis = ref([]) // { nom, nou } dels triats

const id = (nom) => `${prefix}-${encodeURIComponent(nom)}`
const lliures = computed(() => professors.value.filter(({ horari }) => !horari))
const illegible = computed(() => professors.value.some(({ horari }) => horari === 'illegible'))
const visibles = computed(() => {
  const text = senseAccents(cerca.value.trim())
  return professors.value.filter(({ nom, horari }) =>
    senseAccents(nom).includes(text) && (illegible.value || mostra.value === 'tots' || (mostra.value === 'fora') === !horari))
})
const filtres = computed(() => [
  ['fora', lliures.value.length],
  ['horari', professors.value.length - lliures.value.length],
  ['tots', professors.value.length]
].map(([valor, n]) => ({ valor, text: t(`config.dataManagement.filter.${valor}`, { n }) })))

// La casella de la capçalera: els que es veuen; els triats que no es veuen no canvien
const triables = computed(() => visibles.value.filter(({ horari }) => !horari).map(({ nom }) => nom))
const totsTriats = computed(() => triables.value.every(nom => triats.value.includes(nom)))
const triaVisibles = (marca) => {
  const altres = triats.value.filter(nom => !triables.value.includes(nom))
  triats.value = marca ? [...altres, ...triables.value] : altres
}
const motiu = ({ horari, des_de }) => t(`config.dataManagement.locked.${horari}`, { data: dataAmbAny(des_de) })

const falla = (e) => avisaFallada(toast, t, e, detallDError(e) || t('app.errors.unexpected'))

async function carrega() {
  carregant.value = true
  try {
    professors.value = (await apiDades.professors()).professors
    const queden = new Set(lliures.value.map(({ nom }) => nom))
    triats.value = triats.value.filter(nom => queden.has(nom))
  } catch (e) {
    falla(e)
  } finally {
    carregant.value = false
  }
}

function obreReanomena() {
  canvis.value = nomsAnonims(triats.value, professors.value.map(({ nom }) => nom))
  reanomenant.value = true
}

async function reanomena() {
  treballant.value = true
  let fets = 0
  try {
    // D'un en un: cada docent és un canvi sencer, i si un nom no val els anteriors ja són fets
    for (const { nom, nou } of canvis.value) {
      await apiDades.reanomenaProfessor({ nom_actual: nom, nom_nou: nou.trim() })
      fets++
    }
    reanomenant.value = false
  } catch (e) {
    canvis.value = canvis.value.slice(fets)
    falla(e)
  } finally {
    treballant.value = false
  }
  if (!fets) return
  toast.add({ severity: 'success', summary: t('common.updated'), detail: t('config.dataManagement.renamed', { n: fets }, fets), life: 5000 })
  emit('canvi')
}

const confirmaEsborrat = () => confirmaEsborrar({
  header: t('config.dataManagement.deleteHeader'),
  message: t('config.dataManagement.deleteMessage', { names: triats.value.join('; ') }),
  acceptLabel: t('config.dataManagement.deleteAccept'),
  rejectLabel: t('common.cancel'),
  accept: esborra
})

async function esborra() {
  treballant.value = true
  try {
    const { docents, files } = await apiDades.esborraProfessors({ noms: triats.value })
    toast.add({
      severity: 'success', summary: t('common.deleted'), life: 5000,
      detail: t('config.dataManagement.deletedTeachers', { n: docents.length, rows: files }, docents.length)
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
.mostra {
  margin-top: var(--espai-3);
}
.cerca {
  width: 100%;
  margin: var(--espai-3) 0;
}
.canvi {
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
  gap: var(--espai-2);
  margin-bottom: var(--espai-2);
}
.canvi .p-inputtext {
  min-width: 0;
}
</style>
