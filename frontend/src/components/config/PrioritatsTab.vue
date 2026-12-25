<template>
  <!-- Delegació: un clic a la capçalera d'un panell prem el seu botó de plegar, que ja és un botó accessible -->
  <!-- eslint-disable-next-line vuejs-accessibility/click-events-have-key-events, vuejs-accessibility/no-static-element-interactions -->
  <div class="tab-content" @click="handlePanelHeaderClick">
    <p class="info-text info-text--sota">
      <i class="pi pi-info-circle"></i>
      {{ $t('config.priorities.introLine1') }}
      {{ $t('config.priorities.introLine2') }}
    </p>

    <!-- Indicador de quin XML/data s'està configurant (assignatures del selector) -->
    <p class="xml-indicator">
      <i class="pi pi-calendar"></i>
      <span>{{ $t('config.groups.xmlContext', { data: dataText }) }}</span>
      <span v-if="xmlDataInici"> · {{ $t('config.groups.xmlVersion', { versio: xmlVersioText }) }}</span>
    </p>

    <p v-if="foraHorari.size" class="info-text info-text--sota fora-horari">
      <i class="pi pi-eye-slash" aria-hidden="true"></i>
      {{ $t('config.priorities.notInTimetableCount', { n: foraHorari.size }, foraHorari.size) }}
    </p>

    <!-- SECCIÓ 1: Ordre de Categories -->
    <Panel
      :header="$t('config.priorities.orderTitle')"
      :toggleable="true"
      v-model:collapsed="panelsPrioritatsCollapsed.ordre"
      @toggle="guardarEstatPanels"
    >
      <template #header="{ id, class: classe }">
        <span :id="id" :class="classe"><i class="pi pi-clipboard icona-text" aria-hidden="true"></i>{{ $t('config.priorities.orderTitle') }}</span>
      </template>
      <div class="toolbar toolbar--junta">
        <Button
          :label="$t('config.priorities.moveUp')"
          icon="pi pi-arrow-up"
          @click="moureCategoriaAmunt"
          size="small"
          :disabled="categoriaSeleccionadaIndex === null || categoriaSeleccionadaIndex === 0"
          v-tooltip.top="$t('config.priorities.moveUpHint')"
        />
        <Button
          :label="$t('config.priorities.moveDown')"
          icon="pi pi-arrow-down"
          @click="moureCategoriaAvall"
          size="small"
          :disabled="categoriaSeleccionadaIndex === null || categoriaSeleccionadaIndex >= ordreCategories.length - 1"
          v-tooltip.top="$t('config.priorities.moveDownHint')"
        />
        <Button
          :label="$t('config.priorities.addCategory')"
          icon="pi pi-plus"
          @click="mostrarDialogAfegirCategoria = true"
          size="small"
          class="p-button-success"
        />
        <Button
          :label="$t('common.delete')"
          @click="eliminarCategoria"
          size="small"
          class="p-button-danger"
          :disabled="categoriaSeleccionadaIndex === null"
        />
      </div>

      <DataTable
        :value="ordreCategories"
        v-model:selection="categoriaSeleccionada"
        selectionMode="single"
        :stripedRows="true"
        class="p-datatable-sm"
      >
        <Column field="ordre" :header="$t('config.priorities.order')" style="width: 80px;">
          <template #body="slotProps">
            {{ slotProps.index + 1 }}
          </template>
        </Column>
        <Column field="activa" :header="$t('config.priorities.active')" style="width: 100px;">
          <template #body="slotProps">
            <Checkbox
              :aria-label="`${$t('config.priorities.active')} · ${slotProps.data.categories.join(', ')}`" v-model="slotProps.data.activa"
              :binary="true"
            />
          </template>
        </Column>
        <Column field="categories" :header="$t('config.priorities.categories')">
          <template #body="slotProps">
            <template v-for="(assignatura, i) in slotProps.data.categories" :key="assignatura">
              <span v-if="i">, </span>
              <span
                v-if="foraHorari.has(assignatura)"
                class="fora-horari"
                v-tooltip.top="$t('config.priorities.notInTimetable')"
              >{{ assignatura }}<span class="nomes-lectors"> ({{ $t('config.priorities.notInTimetable') }})</span></span>
              <span v-else>{{ assignatura }}</span>
            </template>
          </template>
        </Column>
      </DataTable>
    </Panel>

    <Divider />

    <!-- SECCIÓ 2: Pesos d'Aleatorietat per Categoria -->
    <Panel
      :header="$t('config.priorities.weightsTitle')"
      :toggleable="true"
      v-model:collapsed="panelsPrioritatsCollapsed.pesos"
      @toggle="guardarEstatPanels"
    >
      <template #header="{ id, class: classe }">
        <span :id="id" :class="classe"><i class="pi pi-sliders-h icona-text" aria-hidden="true"></i>{{ $t('config.priorities.weightsTitle') }}</span>
      </template>
      <p class="info-text info-text--sota">
        <i class="pi pi-info-circle"></i>
        {{ $t('config.priorities.weightsHint') }}
      </p>

      <Accordion :multiple="true">
        <AccordionPanel v-for="(cat, idx) in ordreCategories" :key="idx" :value="idx">
          <AccordionHeader>{{ $t('config.priorities.categoryHeader', { index: idx + 1, items: cat.categories.join(', ') }) }}</AccordionHeader>
          <AccordionContent>
            <div class="categoria-pesos">
              <div v-for="(assignatura, aIdx) in cat.categories" :key="aIdx" class="assignatura-row">
                <div class="assignatura-header">
                  <label
                    :class="foraHorari.has(assignatura) ? 'fora-horari' : undefined"
                    v-tooltip.top="foraHorari.has(assignatura) ? $t('config.priorities.notInTimetable') : null"
                  >{{ assignatura || $t('common.empty') }}<span v-if="foraHorari.has(assignatura)" class="nomes-lectors"> ({{ $t('config.priorities.notInTimetable') }})</span></label>
                </div>
                <div class="assignatura-controls">
                  <InputNumber
                    :aria-label="assignatura || $t('common.empty')" v-model="pesos[assignatura]"
                    :min="1"
                    :max="10"
                    :suffix="$t('config.priorities.weightSuffix')"
                    showButtons
                    buttonLayout="horizontal"
                    :step="1"
                  />
                  <Button
                    icon="pi pi-trash"
                    class="p-button-rounded p-button-text p-button-danger p-button-sm"
                    @click="eliminarAssignaturaCategoria(assignatura, idx)"
                    v-tooltip.top="$t('config.priorities.deleteSubject')" :aria-label="$t('config.priorities.deleteSubject')"
                  />
                </div>
                <small v-if="assignatura.toLowerCase() === 'alliberat'" class="field-hint">
                  {{ $t('config.priorities.freeHint') }}
                </small>
              </div>

              <Button
                :label="$t('config.priorities.addSubjectToCategory', { index: idx + 1 })"
                icon="pi pi-plus"
                @click="afegirAssignaturaCategoria(idx)"
                size="small"
                class="p-button-text boto-afegir-assignatura"
              />
            </div>
          </AccordionContent>
        </AccordionPanel>
      </Accordion>
    </Panel>

    <Divider />

    <!-- SECCIÓ 3: Activitats No Substituibles -->
    <Panel
      :header="$t('config.priorities.noSubstTitle')"
      :toggleable="true"
      v-model:collapsed="panelsPrioritatsCollapsed.noSubst"
      @toggle="guardarEstatPanels"
    >
      <template #header="{ id, class: classe }">
        <span :id="id" :class="classe"><i class="pi pi-ban icona-text" aria-hidden="true"></i>{{ $t('config.priorities.noSubstTitle') }}</span>
      </template>
      <p class="info-text info-text--sota">
        <i class="pi pi-info-circle"></i>
        {{ $t('config.priorities.noSubstHint') }}
      </p>

      <div class="toolbar toolbar--junta">
        <Tag severity="info" :value="$t('config.priorities.noSubstCount', { count: noSubstituir.length }, noSubstituir.length)" />
        <Button
          :label="$t('common.add')"
          icon="pi pi-plus"
          @click="obrirDialogNoSubstituir"
          size="small"
          class="p-button-success"
        />
      </div>

      <div class="no-subst-list">
        <Tag
          v-for="(item, idx) in noSubstituir"
          :key="idx"
          :value="item || $t('common.empty')"
          severity="secondary"
          v-tooltip.top="item === '' ? $t('config.priorities.noSubstEmptyHint') : null"
        >
          <template #default>
            {{ item || $t('common.empty') }}
            <small v-if="fiNoSubstituir[item]" class="no-subst-data">{{ $t('config.priorities.noSubstUntil', { data: fiNoSubstituir[item] }) }}</small>
            <Button icon="pi pi-times" text rounded class="boto-icona" :aria-label="$t('config.priorities.deleteSubject')" @click="eliminarNoSubstituir(item)" />
          </template>
        </Tag>
        <!-- Les que comencen més endavant: encara no valen avui -->
        <Tag
          v-for="entrada in futuresNoSubstituir"
          :key="'futura-' + entrada.assignatura + entrada.vigent_des_de"
          severity="warn"
        >
          <template #default>
            {{ entrada.assignatura || $t('common.empty') }}
            <small class="no-subst-data">{{ $t('config.priorities.noSubstFrom', { data: dataAmbAny(entrada.vigent_des_de) }) }}</small>
            <Button icon="pi pi-times" text rounded class="boto-icona" :aria-label="$t('config.priorities.deleteSubject')" @click="eliminarNoSubstituir(entrada.assignatura, entrada.vigent_des_de)" />
          </template>
        </Tag>
      </div>
    </Panel>

    <Divider />

    <!-- SECCIÓ 3b: Activitats alliberables (surten a «Grups i professors alliberats») -->
    <Panel
      :header="$t('config.priorities.freeableTitle')"
      :toggleable="true"
      v-model:collapsed="panelsPrioritatsCollapsed.alliberables"
      @toggle="guardarEstatPanels"
    >
      <template #header="{ id, class: classe }">
        <span :id="id" :class="classe"><i class="pi pi-unlock icona-text" aria-hidden="true"></i>{{ $t('config.priorities.freeableTitle') }}</span>
      </template>
      <p class="info-text info-text--sota">
        <i class="pi pi-info-circle"></i>
        {{ $t('config.priorities.freeableHint') }}
      </p>
      <div class="freeable-toolbar">
        <InputText :aria-label="$t('config.priorities.freeableFilter')" v-model="filtreAlliberables" :placeholder="$t('config.priorities.freeableFilter')" class="freeable-filter" />
        <Button
          :label="$t('common.save')"
          icon="pi pi-check"
          size="small"
          class="p-button-success"
          :loading="desantAlliberables"
          @click="desarActivitatsAlliberables"
        />
      </div>
      <div class="freeable-list">
        <div v-for="act in activitatsFiltrades" :key="act" class="freeable-row">
          <div class="freeable-name">
            <Checkbox v-model="activitatsAlliberables" :inputId="`allib-${act}`" :value="act" />
            <label :for="`allib-${act}`">{{ act }}</label>
          </div>
          <div v-if="activitatsAlliberables.includes(act)">
            <Checkbox v-model="activitatsPerDefecte" :inputId="`perdef-${act}`" :value="act" />
            <label :for="`perdef-${act}`">{{ $t('config.priorities.freeableDefault') }}</label>
          </div>
        </div>
        <p v-if="!activitatsFiltrades.length" class="info-text">{{ $t('config.priorities.freeableNone') }}</p>
      </div>
      <p class="info-text info-text--peu">{{ $t('config.priorities.freeableDefaultHint') }}</p>
    </Panel>

    <Divider />

    <!-- SECCIÓ 4: Llista de Disponibles (PDF) -->
    <Panel
      :header="$t('config.priorities.availableListTitle')"
      :toggleable="true"
      v-model:collapsed="panelsPrioritatsCollapsed.disponibles"
      @toggle="guardarEstatPanels"
    >
      <template #header="{ id, class: classe }">
        <span :id="id" :class="classe"><i class="pi pi-pen-to-square icona-text" aria-hidden="true"></i>{{ $t('config.priorities.availableListTitle') }}</span>
      </template>
      <p class="info-text info-text--sota">
        <i class="pi pi-info-circle"></i>
        {{ $t('config.priorities.availableListHint') }}
      </p>

      <div class="pdf-disponibles">
        <div class="pdf-disponibles-data">
          <label :for="prefixEtiquetes + '-camp-1'" class="pdf-disponibles-etiqueta">
            {{ $t('config.priorities.startDate') }}
          </label>
          <input :id="prefixEtiquetes + '-camp-1'"
            type="date"
            v-model="dataInicialPDF"
            class="pdf-disponibles-input"
          />
          <span class="pdf-disponibles-nota">
            {{ $t('config.priorities.startDateHint') }}
          </span>
        </div>
        <Button
          :label="$t('config.priorities.generateAllDaysPDF')"
          icon="pi pi-file-pdf"
          @click="generarPDFDisponiblesTotsDies"
          severity="danger"
          :loading="generantPDFDisponibles"
          size="large"
        />
      </div>
    </Panel>

    <!-- Botó desar -->
    <div class="desa-tot">
      <Button
        :label="$t('config.priorities.saveAll')"
        icon="pi pi-save"
        @click="desarPrioritats"
        class="p-button-lg p-button-success"
        :loading="desantPrioritats"
        :disabled="!teCanvisPrioritats"
      />
    </div>

    <!-- Diàleg afegir no substituir -->
    <Dialog
      v-model:visible="mostrarDialogNoSubstituir"
      :header="$t('config.priorities.addNoSubstTitle')"
      :modal="true"
      :style="{ width: '500px' }"
      :breakpoints="dialegFinsA(TALL_MOBIL, '95vw')"
    >
      <Fluid>
        <div class="field">
          <label :for="prefixEtiquetes + '-camp-2'">{{ $t('config.priorities.selectSubjectXml') }}</label>
          <MultiSelect :pt="{ pcFilter: { root: { 'aria-label': $t('common.filterOptions') } } }" :aria-label="$t('config.priorities.selectSubjectXml')" :inputId="prefixEtiquetes + '-camp-2'"
            v-model="novesNoSubstituir"
            :options="opcionsNoSubst"
            optionLabel="label"
            optionValue="value"
            :placeholder="$t('config.priorities.selectSubjectPlaceholder')"
            :filter="true"
            display="chip"
            class="w-full"
          >
            <template #option="{ option }">
              <span v-tooltip.right="option.value === '' ? $t('config.priorities.noSubstEmptyHint') : null">
                {{ option.label }}
              </span>
            </template>
          </MultiSelect>
          <small class="field-hint">{{ $t('config.priorities.synthHint') }}</small>
          <!-- Informatiu: no impedeix desar -->
          <p v-if="avisAmbGrup.length" class="avis-amb-grup" role="status">
            <i class="pi pi-exclamation-triangle"></i>
            {{ $t('config.priorities.noSubstWithGroupWarning', { activitats: avisAmbGrup.join(', ') }, avisAmbGrup.length) }}
          </p>
        </div>
        <div class="field">
          <label :for="prefixEtiquetes + '-camp-data-no-subst'">{{ $t('config.priorities.noSubstChangeDate') }}</label>
          <DatePicker :inputId="prefixEtiquetes + '-camp-data-no-subst'"
            v-model="dataCanvisNoSubst"
            dateFormat="dd/mm/yy"
            :showIcon="true"
            class="w-full"
          />
          <small class="field-hint">{{ $t('config.priorities.noSubstChangeDateHint') }}</small>
          <p v-if="dataCanvisNoSubstPassada" class="avis-amb-grup" role="status">
            <i class="pi pi-exclamation-triangle"></i>
            {{ $t('config.priorities.noSubstPastDateWarning') }}
          </p>
        </div>
      </Fluid>

      <template #footer>
        <Button
          :label="$t('common.cancel')"
          @click="cancelarNoSubstituir"
          class="p-button-text"
        />
        <Button
          :label="$t('common.save')"
          @click="desarNoSubstituir"
          class="p-button-success"
        />
      </template>
    </Dialog>

    <!-- Diàleg afegir categoria -->
    <Dialog
      v-model:visible="mostrarDialogAfegirCategoria"
      :modal="true"
      :style="{ width: '500px' }"
      :aria-labelledby="idTitolCategoria"
      @hide="novaCategoria = ''"
    >
      <template #header>
        <span :id="idTitolCategoria" class="p-dialog-title"><i class="pi pi-plus icona-text icona-titol" aria-hidden="true"></i>{{ $t('config.priorities.addCategoryTitle') }}</span>
      </template>
      <Fluid>
        <div class="field">
          <label :for="prefixEtiquetes + '-camp-3'">{{ $t('config.priorities.subjectsComma') }}</label>
          <InputText :id="prefixEtiquetes + '-camp-3'"
            v-model="novaCategoria"
            :placeholder="$t('config.priorities.categoryPlaceholder')"
            @keyup.enter="afegirCategoriaDialog"
          />
          <small class="field-hint">{{ $t('config.priorities.subjectsCommaHint') }}</small>
        </div>
      </Fluid>

      <template #footer>
        <Button
          :label="$t('common.cancel')"
          @click="mostrarDialogAfegirCategoria = false"
          class="p-button-text"
        />
        <Button
          :label="$t('common.add')"
          @click="afegirCategoriaDialog"
          class="p-button-success"
          :disabled="!novaCategoria.trim()"
        />
      </template>
    </Dialog>

    <!-- Diàleg afegir assignatura a categoria -->
    <Dialog
      v-model:visible="mostrarDialogAfegirAssignatura"
      :header="$t('config.priorities.addSubjectTitle', { index: categoriaAfegirAssignaturaIdx !== null ? categoriaAfegirAssignaturaIdx + 1 : '' })"
      :modal="true"
      :style="{ width: '500px' }"
      @hide="assignaturesSeleccionades = []"
    >
      <Fluid>
        <div class="field">
          <label :for="prefixEtiquetes + '-camp-4'">{{ $t('config.priorities.selectSubjectXml') }}</label>
          <MultiSelect :pt="{ pcFilter: { root: { 'aria-label': $t('common.filterOptions') } } }" :aria-label="$t('config.priorities.selectSubjectXml')" :inputId="prefixEtiquetes + '-camp-4'"
            v-model="assignaturesSeleccionades"
            :options="opcionsCategoria"
            :placeholder="$t('config.priorities.selectSubjectPlaceholder')"
            :filter="true"
            display="chip"
            class="w-full"
          />
          <small class="field-hint">{{ $t('config.priorities.synthHint') }}</small>
        </div>
      </Fluid>

      <template #footer>
        <Button
          :label="$t('common.cancel')"
          @click="mostrarDialogAfegirAssignatura = false"
          class="p-button-text"
        />
        <Button
          :label="$t('common.save')"
          @click="desarAssignaturaCategoria"
          class="p-button-success"
        />
      </template>
    </Dialog>
  </div>
</template>

<script setup>
import { TALL_MOBIL, dialegFinsA } from '../../puntsDeTall'
import { useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useToast } from 'primevue/usetoast'
import { useConfirmaEsborrar } from '../../composables/useConfirmaEsborrar'
import Dialog from 'primevue/dialog'
import MultiSelect from 'primevue/multiselect'
import InputText from 'primevue/inputtext'
import InputNumber from 'primevue/inputnumber'
import Button from 'primevue/button'
import Divider from 'primevue/divider'
import Tag from 'primevue/tag'
import Panel from 'primevue/panel'
import Accordion from 'primevue/accordion'
import AccordionPanel from 'primevue/accordionpanel'
import AccordionHeader from 'primevue/accordionheader'
import AccordionContent from 'primevue/accordioncontent'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import Checkbox from 'primevue/checkbox'
import DatePicker from 'primevue/datepicker'
import Fluid from 'primevue/fluid'
import { dataAmbAny } from '../../dates'
import { usePrioritats } from '../../composables/usePrioritats'

const prefixEtiquetes = useId()
const idTitolCategoria = useId()

const toast = useToast()
const { t, locale } = useI18n()
const confirmaEsborrar = useConfirmaEsborrar()

const {
  dataText,
  foraHorari,
  xmlDataInici,
  xmlVersioText,
  noSubstituir,
  mostrarDialogNoSubstituir,
  novesNoSubstituir,
  dataCanvisNoSubst,
  dataCanvisNoSubstPassada,
  fiNoSubstituir,
  futuresNoSubstituir,
  ordreCategories,
  pesos,
  categoriaSeleccionada,
  categoriaSeleccionadaIndex,
  mostrarDialogAfegirCategoria,
  novaCategoria,
  desantPrioritats,
  mostrarDialogAfegirAssignatura,
  categoriaAfegirAssignaturaIdx,
  opcionsCategoria,
  opcionsNoSubst,
  assignaturesSeleccionades,
  avisAmbGrup,
  activitatsAlliberables,
  activitatsPerDefecte,
  desantAlliberables,
  filtreAlliberables,
  activitatsFiltrades,
  desarActivitatsAlliberables,
  generantPDFDisponibles,
  dataInicialPDF,
  panelsPrioritatsCollapsed,
  guardarEstatPanels,
  teCanvisPrioritats,
  moureCategoriaAmunt,
  moureCategoriaAvall,
  afegirCategoriaDialog,
  eliminarCategoria,
  afegirAssignaturaCategoria,
  desarAssignaturaCategoria,
  eliminarAssignaturaCategoria,
  desarPrioritats,
  generarPDFDisponiblesTotsDies,
  obrirDialogNoSubstituir,
  desarNoSubstituir,
  eliminarNoSubstituir,
  cancelarNoSubstituir,
  handlePanelHeaderClick,
} = usePrioritats({ t, locale, toast, confirmaEsborrar })

// ConfiguracioDialog pregunta abans de tancar (com amb Sistema)
const emit = defineEmits(['update:dirty'])
watch(teCanvisPrioritats, (value) => emit('update:dirty', value), { immediate: true })
</script>

<style scoped src="./configComu.css"></style>

<style scoped src="./prioritatsTab.css"></style>
