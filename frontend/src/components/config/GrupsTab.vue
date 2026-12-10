<template>
  <div class="tab-content">
    <!-- Grups del centre: mostra tots i permet amagar-ne -->
    <div class="field" style="margin-bottom: 1.5rem;">
      <div class="toolbar" style="margin-bottom: 0.5rem;">
        <label>{{ $t('config.groups.groupsLabel') }}</label>
        <Button
          icon="pi pi-refresh"
          :label="$t('config.groups.detectButton')"
          @click="() => detectarGrupsXML()"
          class="p-button-secondary"
          size="small"
        />
      </div>

      <!-- Indicador de quin XML/data s'està configurant -->
      <p class="xml-indicator">
        <i class="pi pi-calendar"></i>
        <span>{{ $t('config.groups.xmlContext', { data: dataText }) }}</span>
        <span v-if="xmlDataInici"> · {{ $t('config.groups.xmlVersion', { versio: xmlVersioText }) }}</span>
      </p>

      <p class="info-text" style="margin-top: 0.25rem;">
        <i class="pi pi-info-circle"></i>
        {{ $t('config.groups.hideHint') }}
      </p>

      <div v-if="grupsDetectats.length > 0">
        <div class="working-toolbar">
          <Button :label="$t('config.groups.showAllBtn')" @click="mostrarTots" text size="small" />
          <span v-if="grupsAmagats.length" class="working-count">
            {{ $t('config.groups.hiddenCount', { n: grupsAmagats.length }, grupsAmagats.length) }}
          </span>
        </div>
        <div class="grups-detectats">
          <Tag
            v-for="grup in grupsDetectats"
            :key="grup"
            :value="grup"
            :severity="grupsAmagats.includes(grup) ? 'secondary' : 'success'"
            :class="['grup-chip', { 'grup-amagat': grupsAmagats.includes(grup) }]"
            @click="toggleAmagat(grup)"
          />
        </div>
        <Button
          :label="$t('config.groups.saveHidden')"
          icon="pi pi-save"
          @click="desarGrupsAmagats"
          :loading="desantAmagats"
          class="p-button-success"
          size="small"
          style="margin-top: 0.9rem;"
        />
      </div>
      <div v-else class="empty-message" style="margin-top: 0.5rem;">
        {{ $t('config.groups.detectHint') }}
      </div>
    </div>

    <Divider />

    <!-- Abreviatures -->
    <div class="field">
      <div class="toolbar">
        <label>{{ $t('config.groups.abbrevLabel') }}</label>
        <Button
          :label="$t('config.groups.addAbbrev')"
          icon="pi pi-plus"
          @click="mostrarDialogAfegirAbreviatura = true"
          size="small"
          class="p-button-success"
        />
      </div>

      <div class="abreviatures-list">
        <div
          v-for="abr in abreviatures"
          :key="abr.id"
          class="abreviatura-card"
        >
          <div class="abreviatura-content">
            <span class="grups-originals">{{ abr.grups_originals }}</span>
            <i class="pi pi-arrow-right arrow-icon"></i>
            <span class="abreviatura-text">{{ abr.abreviatura }}</span>
          </div>
          <div class="abreviatura-actions">
            <Button
              icon="pi pi-pencil"
              @click="editarAbreviatura(abr)"
              class="p-button-rounded p-button-text p-button-sm"
              v-tooltip.top="$t('common.edit')" :aria-label="$t('common.edit')"
            />
            <Button
              icon="pi pi-trash"
              @click="eliminarAbreviatura(abr.id)"
              class="p-button-rounded p-button-text p-button-danger p-button-sm"
              v-tooltip.top="$t('common.delete')" :aria-label="$t('common.delete')"
            />
          </div>
        </div>
        <div v-if="abreviatures.length === 0" class="empty-message">
          {{ $t('config.groups.noAbbrev') }}
        </div>
      </div>

      <p class="info-text">
        <i class="pi pi-info-circle"></i>
        {{ $t('config.groups.abbrevHint') }}
      </p>
    </div>

    <!-- Diàleg afegir/editar abreviatura -->
    <Dialog
      v-model:visible="mostrarDialogAfegirAbreviatura"
      :modal="true"
      :style="{ width: '500px' }"
      aria-labelledby="titol-abreviatura"
    >
      <template #header>
        <span id="titol-abreviatura" class="p-dialog-title"><i :class="['pi', abreviaturaEditant ? 'pi-pencil' : 'pi-plus', 'icona-text icona-titol']" aria-hidden="true"></i>{{ abreviaturaEditant ? $t('config.groups.editAbbrevTitle') : $t('config.groups.addAbbrevTitle') }}</span>
      </template>
      <Fluid>
        <div class="field">
          <label :for="prefixEtiquetes + '-camp-1'">{{ $t('config.groups.originalGroups') }}</label>
          <MultiSelect :pt="{ pcFilter: { root: { 'aria-label': $t('common.filterOptions') } } }" :aria-label="$t('config.groups.originalGroups')" :inputId="prefixEtiquetes + '-camp-1'"
            v-model="grupsSeleccionats"
            :options="grupsDetectats"
            :placeholder="$t('config.groups.selectGroups')"
            display="chip"
            :filter="true"
            class="w-full"
          />
          <small class="field-hint">
            {{ $t('config.groups.selectGroupsHint') }}
            <Button link class="boto-icona" :label="$t('config.groups.detectInline')" @click="() => detectarGrupsXML()" />
          </small>
        </div>

        <div class="field">
          <label :for="prefixEtiquetes + '-camp-2'">{{ $t('config.groups.abbrevLabel') }}</label>
          <InputText :id="prefixEtiquetes + '-camp-2'"
            v-model="novaAbreviatura.abreviatura"
            :placeholder="$t('config.groups.abbrevPlaceholder')"
            @keyup.enter="desarAbreviatura"
          />
          <small class="field-hint">{{ $t('config.groups.abbrevHintShort') }}</small>
        </div>
      </Fluid>

      <template #footer>
        <Button
          :label="$t('common.cancel')"
          @click="cancelarAbreviatura"
          class="p-button-text"
        />
        <Button
          :label="$t('common.save')"
          @click="desarAbreviatura"
          class="p-button-success"
          :disabled="grupsSeleccionats.length === 0 || !novaAbreviatura.abreviatura"
        />
      </template>
    </Dialog>
  </div>
</template>

<script setup>
import { avisaFallada, detallDError } from '../../api/errors.js'
import { useId } from 'vue'
import { ref, computed, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { ambDataTreball, dataTreball } from '../../dataTreball'
import { dataCurta } from '../../dates'
import { detectaGrups } from '../../api/horari'
import * as apiGrups from '../../api/grups'
import { useToast } from 'primevue/usetoast'
import Dialog from 'primevue/dialog'
import MultiSelect from 'primevue/multiselect'
import InputText from 'primevue/inputtext'
import Button from 'primevue/button'
import Tag from 'primevue/tag'
import Divider from 'primevue/divider'
import Fluid from 'primevue/fluid'


const prefixEtiquetes = useId()

const toast = useToast()
const { t, locale } = useI18n()

// Data en format ISO (per l'endpoint) i text (per mostrar)
const dataText = computed(() => dataCurta(dataTreball.value, locale.value))
const xmlDataInici = ref(null)
const xmlVersioText = computed(() => {
  if (!xmlDataInici.value) return ''
  const [y, m, d] = xmlDataInici.value.split('-')
  return `${d}/${m}/${y}`
})

const abreviatures = ref([])
const mostrarDialogAfegirAbreviatura = ref(false)
const abreviaturaEditant = ref(null)
const novaAbreviatura = ref({
  grups_originals: '',
  abreviatura: ''
})

// Grups detectats de l'XML
const grupsDetectats = ref([])
const grupsSeleccionats = ref([])

// Grups amagats: llista d'exclusió (es mostren tots menys aquests)
const grupsAmagats = ref([])
const desantAmagats = ref(false)

const carregarAbreviatures = async () => {
  try {
    const resposta = await apiGrups.abreviatures()
    abreviatures.value = resposta.abreviatures
  } catch (error) {
    console.error('Error carregant abreviatures:', error)
  }
}

const detectarGrupsXML = async (silent = false) => {
  try {
    // Detecta sobre l'XML vigent per la data del calendari general
    const resposta = await detectaGrups(ambDataTreball())

    // Guardar grups detectats (usem grups_raw, els grups originals sense abreviar)
    grupsDetectats.value = resposta.grups_raw
    xmlDataInici.value = resposta.xml_data_inici || null

    if (!silent) {
      toast.add({
        severity: 'success',
        summary: t('common.detected'),
        detail: t('config.groups.detectedCount', { count: resposta.total_raw }, resposta.total_raw),
        life: 3000
      })
    }
  } catch (error) {
    console.error('Error detectant grups:', error)
    if (!silent) {
      avisaFallada(toast, t, error, detallDError(error) || t('config.errors.detectGroups'))
    }
  }
}

// ===== Grups amagats (llista d'exclusió) =====
const carregarGrupsAmagats = async () => {
  try {
    const resposta = await apiGrups.amagats()
    grupsAmagats.value = resposta.grups || []
  } catch (error) {
    console.error('Error carregant grups amagats:', error)
  }
}

const toggleAmagat = (grup) => {
  const idx = grupsAmagats.value.indexOf(grup)
  if (idx >= 0) grupsAmagats.value.splice(idx, 1)
  else grupsAmagats.value.push(grup)
}

const mostrarTots = () => {
  grupsAmagats.value = []
}

const desarGrupsAmagats = async () => {
  desantAmagats.value = true
  try {
    await apiGrups.desaAmagats(grupsAmagats.value)
    toast.add({
      severity: 'success',
      summary: t('common.saved'),
      detail: t('config.groups.hiddenSaved'),
      life: 3000
    })
  } catch (error) {
    console.error('Error desant grups amagats:', error)
    avisaFallada(toast, t, error, detallDError(error) || t('config.groups.hiddenSaveError'))
  } finally {
    desantAmagats.value = false
  }
}

const desarAbreviatura = async () => {
  // Convertir array de grups seleccionats a string separats per comes
  const grupsOriginalsString = grupsSeleccionats.value.join(',')

  if (!grupsOriginalsString || !novaAbreviatura.value.abreviatura) {
    return
  }

  try {
    if (abreviaturaEditant.value) {
      // Actualitzar existent
      await apiGrups.editaAbreviatura(abreviaturaEditant.value, {
        grups_originals: grupsOriginalsString.trim(),
        abreviatura: novaAbreviatura.value.abreviatura.trim()
      })

      toast.add({
        severity: 'success',
        summary: t('common.updated'),
        detail: t('config.groups.abbrevUpdated'),
        life: 3000
      })
    } else {
      // Crear nova
      await apiGrups.creaAbreviatura({
        grups_originals: grupsOriginalsString.trim(),
        abreviatura: novaAbreviatura.value.abreviatura.trim()
      })

      toast.add({
        severity: 'success',
        summary: t('common.added'),
        detail: t('config.groups.abbrevAdded'),
        life: 3000
      })
    }

    // Recarregar abreviatures
    const resposta = await apiGrups.abreviatures()
    abreviatures.value = resposta.abreviatures

    // Tancar diàleg i netejar
    cancelarAbreviatura()
  } catch (error) {
    console.error('Error desant abreviatura:', error)
    avisaFallada(toast, t, error, detallDError(error) || t('config.errors.saveAbbrev'))
  }
}

const editarAbreviatura = (abr) => {
  abreviaturaEditant.value = abr.id
  novaAbreviatura.value = {
    grups_originals: abr.grups_originals,
    abreviatura: abr.abreviatura
  }

  // Convertir string separats per comes a array per al MultiSelect
  grupsSeleccionats.value = abr.grups_originals.split(',').map(g => g.trim())

  mostrarDialogAfegirAbreviatura.value = true
}

const eliminarAbreviatura = async (id) => {
  try {
    await apiGrups.esborraAbreviatura(id)

    toast.add({
      severity: 'success',
      summary: t('common.deleted'),
      detail: t('config.groups.abbrevDeleted'),
      life: 3000
    })

    // Recarregar abreviatures
    const resposta = await apiGrups.abreviatures()
    abreviatures.value = resposta.abreviatures
  } catch (error) {
    console.error('Error eliminant abreviatura:', error)
    avisaFallada(toast, t, error, detallDError(error) || t('config.errors.deleteAbbrev'))
  }
}

const cancelarAbreviatura = () => {
  mostrarDialogAfegirAbreviatura.value = false
  abreviaturaEditant.value = null
  novaAbreviatura.value = {
    grups_originals: '',
    abreviatura: ''
  }
  grupsSeleccionats.value = []
}

onMounted(async () => {
  await carregarAbreviatures()
  await carregarGrupsAmagats()
  await detectarGrupsXML(true)   // silenciós: omple els grups per poder-los amagar
})
</script>

<style scoped src="./configComu.css"></style>

<style scoped>

.abreviatures-list {
  display: flex;
  flex-direction: column;
  gap: var(--espai-3);
  max-height: 300px;
  overflow-y: auto;
  margin-bottom: var(--espai-4);
}

.abreviatura-card {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: var(--espai-3) var(--espai-4);
  background: var(--fons-suau);
  border: 1px solid var(--border-color);
  border-radius: var(--radi-control);
  transition: all 0.2s;
}

.abreviatura-card:hover {
  background: var(--fons-gris);
  border-color: var(--vora-forta);
}

.abreviatura-content {
  display: flex;
  align-items: center;
  gap: var(--espai-4);
  flex: 1;
}

.grups-originals {
  font-weight: 500;
  color: var(--text-fort);
  min-width: 150px;
}

.arrow-icon {
  color: var(--principal-500);
  font-size: var(--lletra-cos);
}

.abreviatura-text {
  color: var(--principal-500);
  font-weight: 600;
  font-size: var(--lletra-base);
}

.abreviatura-actions {
  display: flex;
  gap: var(--espai-1);
}

.grups-detectats {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
}

.grup-chip {
  cursor: pointer;
  user-select: none;
  transition: opacity 0.15s;
}

.grup-chip:hover {
  opacity: 0.8;
}

.grup-amagat {
  opacity: 0.5;
  text-decoration: line-through;
}

.xml-indicator {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  flex-wrap: wrap;
  margin: 0 0 var(--espai-1);
  padding: 0.4rem 0.6rem;
  background: var(--fons-gris);
  border-radius: var(--radi-control);
  color: var(--text-mitja);
  font-size: var(--lletra-sm);
}

.xml-indicator i {
  color: var(--text-color-secondary);
}

.working-toolbar {
  display: flex;
  align-items: center;
  gap: var(--espai-2);
  margin-bottom: 0.6rem;
}

.working-count {
  margin-left: auto;
  color: var(--text-color-secondary);
  font-size: var(--lletra-sm);
}
</style>
