<template>
  <!-- Versions XML -->
  <div class="field">
    <!-- Un horari pujat amb data futura encara no es fa servir: s'avisa -->
    <Message v-if="horariFutur" severity="info">
      {{ $t('config.system.futureSchedule', { data: dataAmbAny(horariFutur.data_inici) }) }}
    </Message>
    <div class="toolbar toolbar-versions">
      <label>{{ $t('config.system.xmlVersions') }}</label>
      <Button
        icon="pi pi-refresh"
        @click="carregarXmlVersions"
        size="small"
        class="p-button-secondary"
        v-tooltip.top="$t('common.reload')" :aria-label="$t('common.reload')"
      />
    </div>

    <div v-if="xmlVersionsLoading" class="loading-inline">
      <i class="pi pi-spin pi-spinner" />
      <span>{{ $t('common.loading') }}</span>
    </div>

    <div v-else-if="xmlVersions.length === 0" class="empty-inline">
      {{ $t('config.system.noXmlVersions') }}
    </div>

    <div v-else class="xml-versions">
      <div v-for="version in xmlVersions" :key="version.id" class="xml-version-card">
        <div class="xml-version-header">
          <span class="xml-path">{{ version.path }}</span>
          <span v-if="!version.data_fi" class="xml-current">
            {{ $t('config.system.xmlCurrent') }}
          </span>
        </div>

        <div class="xml-version-row">
          <div class="xml-version-dates">
            <div class="date-field">
              <label :for="prefixEtiquetes + '-camp-2' + '-' + encodeURIComponent(String(version.id))" class="date-inline-label">{{ $t('config.system.xmlStart') }}:</label>
              <DatePicker :inputId="prefixEtiquetes + '-camp-2' + '-' + encodeURIComponent(String(version.id))"
                :modelValue="parseIsoDate(iniciEditat[version.id] ?? version.data_inici)"
                @update:modelValue="value => { iniciEditat = { ...iniciEditat, [version.id]: formatIsoDate(value) } }"
                dateFormat="yy-mm-dd"
                :showIcon="true"
                class="xml-date"
              />
            </div>
            <div class="date-field">
              <label :for="prefixEtiquetes + '-camp-3' + '-' + encodeURIComponent(String(version.id))" class="date-inline-label">{{ $t('config.system.xmlEnd') }}:</label>
              <DatePicker :inputId="prefixEtiquetes + '-camp-3' + '-' + encodeURIComponent(String(version.id))"
                :modelValue="parseIsoDate(version.data_fi)"
                dateFormat="yy-mm-dd"
                :showIcon="true"
                class="xml-date"
                :disabled="true"
              />
            </div>
          </div>

          <div class="xml-version-actions">
            <Button
              v-if="version.anterior_id"
              icon="pi pi-download"
              class="p-button-sm p-button-secondary"
              v-tooltip.top="$t('config.system.diferencies.baixaVersio')"
              :aria-label="$t('config.system.diferencies.baixaVersio')"
              @click="baixa(version.id, version.data_inici)"
            />
            <Button
              icon="pi pi-save"
              :label="$t('common.save')"
              class="p-button-sm p-button-primary"
              @click="desarXmlVersion(version)"
            />
            <Button
              icon="pi pi-trash"
              :label="$t('common.delete')"
              class="p-button-sm p-button-danger"
              @click="eliminarXmlVersion(version)"
            />
          </div>
        </div>
      </div>
    </div>

    <Dialog :visible="!!perEliminar" modal :header="$t('config.confirm.deleteXmlTitle')" :style="{ width: '34rem' }" @update:visible="perEliminar = null">
      <p>{{ $t('config.confirm.deleteXmlMessage', { path: perEliminar.path }) }}</p>
      <p>{{ $t('config.confirm.deleteXmlTeachers', { n: dependents.length }, dependents.length) }}</p>
      <ul class="dependents">
        <li v-for="docent in dependents" :key="docent.nom"><strong>{{ docent.nom }}</strong>: {{ textDeRegistres(docent, t) }}</li>
      </ul>
      <div class="amb-docents">
        <Checkbox v-model="ambDocents" :binary="true" :inputId="prefixEtiquetes + '-amb-docents'" />
        <label :for="prefixEtiquetes + '-amb-docents'">{{ $t('config.confirm.deleteXmlWithTeachers') }}</label>
      </div>
      <small>{{ $t('config.confirm.deleteXmlTeachersHint') }}</small>
      <template #footer>
        <Button :label="$t('common.cancel')" text @click="perEliminar = null" />
        <Button :label="$t('common.delete')" icon="pi pi-trash" severity="danger" @click="esborraVersio(perEliminar)" />
      </template>
    </Dialog>
  </div>
</template>

<script setup>
// Les versions de l'XML de l'horari: quan comença cadascuna (es pot canviar),
// esborrar-les i baixar-ne les diferències amb l'anterior.
import { avisaFallada, detallDError } from '../../api/errors.js'
import { computed, ref, useId } from 'vue'
import { useI18n } from 'vue-i18n'
import * as apiConfiguracio from '../../api/configuracio'
import { dataAmbAny, dataIso } from '../../dates'
import { useToast } from 'primevue/usetoast'
import { useConfirmaEsborrar } from '../../composables/useConfirmaEsborrar'
import Checkbox from 'primevue/checkbox'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Button from 'primevue/button'
import { useCursos } from './useCursos.js'
import { textDeRegistres } from './registresDocent.js'
import { baixaDiferencies } from './baixaDiferencies.js'

// Les versions, les llegeix SystemTab amb la resta de la configuració
const xmlVersions = defineModel('versions', { type: Array, default: () => [] })

const prefixEtiquetes = useId()
const toast = useToast()
const { t } = useI18n()
const confirmaEsborrar = useConfirmaEsborrar()
const { parseIsoDate, formatIsoDate } = useCursos()

const xmlVersionsLoading = ref(false)
// La primera versió de l'horari que encara no és vigent (pujada amb data futura); l'API
// les dona per data d'inici, i no n'hi ha dues amb la mateixa
const horariFutur = computed(() => {
  const avui = dataIso(new Date())
  return xmlVersions.value.find(v => v.data_inici > avui) || null
})

const baixa = (versioId, dataInici) => baixaDiferencies(versioId, dataInici, { toast, t })

const carregarXmlVersions = async () => {
  xmlVersionsLoading.value = true
  try {
    const resposta = await apiConfiguracio.versionsXml()
    xmlVersions.value = resposta.versions || []
    iniciEditat.value = {}
  } catch (error) {
    console.error('Error carregant versions XML:', error)
    avisaFallada(toast, t, error, t('config.errors.loadXmlVersions'))
  } finally {
    xmlVersionsLoading.value = false
  }
}

// La data d'inici que s'està editant, a part de la desada ({id: data}): la
// llista s'ordena per la desada (la targeta no salta abans de desar) i, si no
// es desa, en tornar a carregar les versions es mostra la desada
const iniciEditat = ref({})

// Les dates de fi les calcula el backend (el dia abans que comenci la següent)

const desarXmlVersion = async (version) => {
  try {
    // Només l'inici: el backend torna a encadenar totes les versions
    await apiConfiguracio.editaVersioXml(version.id, {
      data_inici: (iniciEditat.value[version.id] ?? version.data_inici) || null
    })
    toast.add({
      severity: 'success',
      summary: t('common.saved'),
      detail: t('config.system.xmlSaved'),
      life: 2500
    })
    await carregarXmlVersions()
  } catch (error) {
    console.error('Error desant versió XML:', error)
    avisaFallada(toast, t, error, detallDError(error) || t('config.errors.saveXmlVersion'))
  }
}

const falladaEnEliminar = (error) => {
  console.error('Error eliminant versió XML:', error)
  avisaFallada(toast, t, error, detallDError(error) || t('config.errors.deleteXmlVersion'))
}

// La versió que es vol eliminar i els docents amb registres que només hi són a ella:
// si n'hi ha, cal decidir què se'n fa
const perEliminar = ref(null)
const dependents = ref([])
const ambDocents = ref(false)

const eliminarXmlVersion = async (version) => {
  try {
    dependents.value = (await apiConfiguracio.docentsVersioXml(version.id)).docents
  } catch (error) {
    falladaEnEliminar(error)
    return
  }
  ambDocents.value = false
  if (dependents.value.length) {
    perEliminar.value = version
    return
  }
  confirmaEsborrar({
    message: t('config.confirm.deleteXmlMessage', { path: version.path }),
    header: t('config.confirm.deleteXmlTitle'),
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: t('common.delete'),
    rejectLabel: t('common.cancel'),
    accept: () => esborraVersio(version)
  })
}

const esborraVersio = async (version) => {
  try {
    await apiConfiguracio.esborraVersioXml(version.id, { amb_docents: ambDocents.value })
    perEliminar.value = null
    toast.add({
      severity: 'success',
      summary: t('common.deleted'),
      detail: t('config.system.xmlDeleted'),
      life: 2500
    })
    await carregarXmlVersions()
  } catch (error) {
    falladaEnEliminar(error)
  }
}

defineExpose({ carregarXmlVersions })
</script>

<style scoped src="./configComu.css"></style>
<style scoped src="./sistemaComu.css"></style>

<style scoped>
.toolbar-versions {
  margin-bottom: 0.5rem;
}

.loading-inline {
  display: flex;
  align-items: center;
  gap: var(--espai-2);
  color: var(--text-color-secondary);
  font-size: var(--lletra-cos);
}

.empty-inline {
  color: var(--text-color-secondary);
  font-size: var(--lletra-cos);
  padding: var(--espai-2) 0;
}

.dependents {
  max-height: 14rem;
  overflow-y: auto;
  padding-left: 1.1rem;
}
.amb-docents {
  display: flex;
  align-items: center;
  gap: var(--espai-2);
  margin: var(--espai-3) 0 var(--espai-1);
}

.xml-versions {
  display: flex;
  flex-direction: column;
  gap: var(--espai-3);
}

.xml-version-card {
  border: 1px solid var(--border-color);
  border-radius: var(--radi-panell);
  padding: var(--espai-3);
  background: var(--fons-suau);
}

.xml-version-row {
  display: flex;
  align-items: flex-end;
  gap: var(--espai-3);
  flex-wrap: wrap;
}

.xml-version-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--espai-2);
  margin-bottom: var(--espai-2);
}

.xml-path {
  font-size: var(--lletra-sm);
  color: var(--text-fort);
  word-break: break-all;
}

.xml-current {
  background: var(--principal-100);
  color: var(--principal-700);
  font-size: var(--lletra-xs);
  font-weight: 600;
  padding: 0.15rem var(--espai-2);
  border-radius: var(--radi-capsula);
  white-space: nowrap;
}

.xml-version-dates {
  display: flex;
  gap: var(--espai-2);
  align-items: center;
}

.date-field {
  display: flex;
  align-items: baseline;
  gap: 0.4rem;
}

.xml-version-actions {
  display: flex;
  gap: var(--espai-2);
  margin-left: auto;
  align-self: flex-end;
}

@media (max-width: 720px) {
  .xml-version-row {
    gap: var(--espai-2);
  }
  .xml-version-actions {
    width: 100%;
    justify-content: space-between;
  }
  .xml-version-dates {
    width: 100%;
    justify-content: space-between;
  }
  .date-field {
    flex-direction: column;
    align-items: flex-start;
    gap: var(--espai-1);
  }
}
</style>
