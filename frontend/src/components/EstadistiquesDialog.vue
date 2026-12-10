<template>
  <Dialog
    class="dialog-stable-height"
    :visible="visible"
    @update:visible="$emit('update:visible', $event)"
    :modal="true"
    :style="{ width: '1000px', maxHeight: '90vh' }"
    :closable="true"
    aria-labelledby="titol-estadistiques"
  >
    <template #header>
      <span id="titol-estadistiques" class="p-dialog-title"><i class="pi pi-chart-bar icona-text icona-titol" aria-hidden="true"></i>{{ $t('stats.title') }}</span>
    </template>
    <div class="estadistiques-container">
      <!-- Selector de període -->
      <div class="periode-selector">
        <div v-if="cursos && cursos.length" class="field">
          <label :for="prefixEtiquetes + '-camp-1'">{{ $t('stats.period.course') }}</label>
          <Select :aria-label="$t('stats.period.course')" :labelId="prefixEtiquetes + '-camp-1'"
            v-model="cursTriatId"
            :options="cursos"
            optionLabel="nom"
            optionValue="id"
            :placeholder="$t('stats.period.customRange')"
            :showClear="true"
            @change="onCursTriat"
          />
        </div>
        <div class="field">
          <label :for="prefixEtiquetes + '-camp-2'">{{ $t('stats.period.start') }}</label>
          <DatePicker :inputId="prefixEtiquetes + '-camp-2'"
            v-model="dataInici"
            dateFormat="yy-mm-dd"
            :maxDate="dataFinal"
            :showIcon="true"
            :placeholder="$t('stats.period.datePlaceholder')"
          />
        </div>
        <div class="field">
          <label :for="prefixEtiquetes + '-camp-3'">{{ $t('stats.period.end') }}</label>
          <DatePicker :inputId="prefixEtiquetes + '-camp-3'"
            v-model="dataFinal"
            dateFormat="yy-mm-dd"
            :minDate="dataInici"
            :showIcon="true"
            :placeholder="$t('stats.period.datePlaceholder')"
          />
        </div>
        <div class="field">
          <label for="estadistiques-hores">{{ $t('stats.period.hours') }}</label>
          <MultiSelect :aria-label="$t('stats.period.hours')"
            v-model="horesTriades"
            inputId="estadistiques-hores"
            :options="frangesHorari"
            :placeholder="$t('stats.period.allHours')"
            :maxSelectedLabels="3"
            :selectedItemsLabel="$t('stats.period.hoursSelected', { n: '{0}' })"
            @hide="recarregaSiCanviaElFiltre"
          />
        </div>
        <Button
          :label="$t('stats.period.refresh')"
          icon="pi pi-search"
          @click="carregarEstadistiques"
          :loading="loading"
          class="p-button-primary"
        />
      </div>

      <Divider />

      <!-- Carregant -->
      <div v-if="loading" class="loading">
        <i class="pi pi-spin pi-spinner" style="font-size: var(--lletra-pagina);"></i>
        <p>{{ $t('stats.loading') }}</p>
      </div>

      <!-- Contingut -->
      <div v-else-if="resum" class="stats-content">
        <Tabs :value="0" class="app-tabview app-tabview--dialog">
          <TabList>
            <Tab :value="0"><i class="pi pi-chart-bar icona-text" aria-hidden="true"></i>{{ $t('stats.tabs.summary') }}</Tab>
            <Tab :value="1"><i class="pi pi-chart-line icona-text" aria-hidden="true"></i>{{ $t('stats.tabs.temporal') }}</Tab>
            <Tab :value="2"><i class="pi pi-book icona-text" aria-hidden="true"></i>{{ $t('stats.tabs.classes') }}</Tab>
            <Tab :value="3"><i class="pi pi-file-pdf icona-text" aria-hidden="true"></i>{{ $t('stats.tabs.informes') }}</Tab>
          </TabList>
          <TabPanels>
            <TabPanel :value="0">
              <!-- Cards principals -->
              <div class="stats-cards">
                <div class="stat-card primary">
                  <div class="stat-icon"><i class="pi pi-clipboard" aria-hidden="true"></i></div>
                  <div class="stat-content">
                    <div class="stat-value">{{ resum.cobertura.a_cobrir }}</div>
                    <div class="stat-label">{{ $t('stats.summary.toCover') }}</div>
                    <div class="stat-detail">
                      {{ $t('stats.summary.toCoverBreakdown', { absences: resum.cobertura.absencies, services: resum.cobertura.serveis }) }}
                    </div>
                    <div class="stat-detail">
                      {{ $t('stats.summary.coveredDetail', { count: resum.cobertura.cobertes, percent: resum.cobertura.percentatge }, resum.cobertura.cobertes) }}
                    </div>
                  </div>
                </div>

                <div class="stat-card success">
                  <div class="stat-icon"><i class="pi pi-eye" aria-hidden="true"></i></div>
                  <div class="stat-content">
                    <div class="stat-value">{{ resum.vigilancies.total }}</div>
                    <div class="stat-label">{{ $t('stats.summary.totalVigilancies') }}</div>
                    <div class="stat-detail">
                      {{ $t('stats.summary.vigilanciesCovered', { count: resum.vigilancies.cobertes, percent: resum.vigilancies.percentatge }, resum.vigilancies.cobertes) }}
                    </div>
                    <div class="stat-detail">
                      {{ $t('stats.summary.vigilanciesBreakdown', { vigilant: resum.vigilancies.vigilant, substitute: resum.vigilancies.substitut, uncovered: resum.vigilancies.descobertes }) }}
                    </div>
                  </div>
                </div>

                <div class="stat-card info">
                  <div class="stat-icon"><i class="pi pi-calendar" aria-hidden="true"></i></div>
                  <div class="stat-content">
                    <div class="stat-value">{{ resum.activitat.dies_amb_absencies }}</div>
                    <div class="stat-label">{{ $t('stats.summary.daysWithAbsences') }}</div>
                  </div>
                </div>

                <div class="stat-card warning">
                  <div class="stat-icon"><i class="pi pi-calendar-plus" aria-hidden="true"></i></div>
                  <div class="stat-content">
                    <div class="stat-value">{{ resum.activitat.dies_amb_vigilancies }}</div>
                    <div class="stat-label">{{ $t('stats.summary.daysWithVigs') }}</div>
                  </div>
                </div>
              </div>

              <div class="professors-section">
                <div class="section-header">
                  <h3><i class="pi pi-users icona-text" aria-hidden="true"></i>{{ $t('stats.summary.perTeacher') }}</h3>
                  <div class="section-header__hints">
                    <small>{{ $t('stats.summary.perTeacherHint') }}</small>
                    <small>{{ $t('stats.summary.balanceHint') }}</small>
                  </div>
                </div>
                <DataTable
                  :value="professorsResum.professors"
                  stripedRows
                  :paginator="true"
                  :rows="12"
                  :rowsPerPageOptions="[12, 24, 48]"
                  class="professors-table"
                  @row-click="(e) => detallProfessor.obre(e.data?.professor)"
                >
                  <Column field="professor" :header="$t('stats.columns.teacher')" :sortable="true" />
                  <Column field="absencies" :header="$t('stats.columns.absences')" :sortable="true" />
                  <Column field="serveis" :header="$t('stats.columns.services')" :sortable="true" />
                  <Column field="total_absencies" :header="$t('stats.columns.absTotal')" :sortable="true" />
                  <Column field="substitucions_fetes" :header="$t('stats.columns.subsDone')" :sortable="true" />
                  <Column field="vigilancies_fetes" :header="$t('stats.columns.vigsDone')" :sortable="true" />
                  <Column field="balanc" :header="$t('stats.columns.balance')" :sortable="true" />
                  <template #empty>
                    <div class="empty-list">{{ $t('common.noData') }}</div>
                  </template>
                </DataTable>
              </div>

              <Divider />

              <!-- Top lists (Top 5) -->
              <div class="top-lists">
                <div class="top-list">
                  <h3><i class="pi pi-user icona-text" aria-hidden="true"></i>{{ $t('stats.summary.topAbsences') }}</h3>
                  <div v-if="topAbsents.length > 0" class="bar-list">
                    <div v-for="(prof, idx) in topAbsents" :key="prof.professor" class="bar-row">
                      <span class="rank">{{ idx + 1 }}</span>
                      <span class="name">{{ prof.professor }}</span>
                      <div class="bar-track">
                        <div class="bar-fill warning" :style="{ width: formatBarWidth(prof.total, topAbsentsMax) }"></div>
                      </div>
                      <span class="bar-value">{{ prof.total }}</span>
                    </div>
                  </div>
                  <div v-else class="empty-list">{{ $t('common.noData') }}</div>
                </div>

                <div class="top-list">
                  <h3><i class="pi pi-sync icona-text" aria-hidden="true"></i>{{ $t('stats.summary.topSubstitutions') }}</h3>
                  <small class="top-list__hint">{{ $t('stats.summary.doneHint') }}</small>
                  <div v-if="topSubstituts.length > 0" class="bar-list">
                    <div v-for="(prof, idx) in topSubstituts" :key="prof.professor" class="bar-row">
                      <span class="rank">{{ idx + 1 }}</span>
                      <span class="name">{{ prof.professor }}</span>
                      <div class="bar-track">
                        <div class="bar-fill success" :style="{ width: formatBarWidth(prof.total, topSubstitutsMax) }"></div>
                      </div>
                      <span class="bar-value">{{ prof.total }}</span>
                    </div>
                  </div>
                  <div v-else class="empty-list">{{ $t('common.noData') }}</div>
                </div>
              </div>
            </TabPanel>
            <TabPanel :value="1">
              <div class="temporal-grid" v-if="temporalStats">
                <div class="temporal-card">
                  <h3><i class="pi pi-calendar icona-text" aria-hidden="true"></i>{{ $t('stats.temporal.byDay') }}</h3>
                  <div class="temporal-legend">
                    <span class="legend-to-cover">{{ $t('stats.temporal.legendToCover') }}</span>
                    <span class="legend-subs">{{ $t('stats.temporal.legendCovered') }}</span>
                    <span class="legend-vigs">{{ $t('stats.temporal.legendVigs') }}</span>
                  </div>
                  <div v-if="temporalStats.dies.length > 0" class="temporal-list">
                    <div v-for="dia in temporalStats.dies" :key="dia.dia" class="temporal-row">
                      <div class="temporal-label">{{ localizeBackendDayName(dia.dia, t) }}</div>
                      <div class="temporal-bar">
                        <div
                          class="temporal-bar-fill"
                          :style="{ width: formatPercent(dia.a_cobrir, temporalStats.totals.a_cobrir) }"
                        ></div>
                      </div>
                      <div class="temporal-values">
                        <span class="to-cover">{{ dia.a_cobrir }}</span>
                        <span class="subs">{{ dia.cobertes }}</span>
                        <span class="vigs">{{ dia.vigilancies }}</span>
                      </div>
                    </div>
                  </div>
                  <div v-else class="empty-list">{{ $t('common.noData') }}</div>
                </div>

                <div class="temporal-card">
                  <h3><i class="pi pi-clock icona-text" aria-hidden="true"></i>{{ $t('stats.temporal.byHour') }}</h3>
                  <div class="temporal-legend">
                    <span class="legend-to-cover">{{ $t('stats.temporal.legendToCover') }}</span>
                    <span class="legend-subs">{{ $t('stats.temporal.legendCovered') }}</span>
                    <span class="legend-vigs">{{ $t('stats.temporal.legendVigs') }}</span>
                  </div>
                  <div v-if="temporalStats.hores.length > 0" class="temporal-list">
                    <div v-for="hora in temporalStats.hores" :key="hora.hora" class="temporal-row">
                      <div class="temporal-label">{{ hora.hora }}</div>
                      <div class="temporal-bar">
                        <div
                          class="temporal-bar-fill"
                          :style="{ width: formatPercent(hora.a_cobrir, temporalStats.totals.a_cobrir) }"
                        ></div>
                      </div>
                      <div class="temporal-values">
                        <span class="to-cover">{{ hora.a_cobrir }}</span>
                        <span class="subs">{{ hora.cobertes }}</span>
                        <span class="vigs">{{ hora.vigilancies }}</span>
                      </div>
                    </div>
                  </div>
                  <div v-else class="empty-list">{{ $t('common.noData') }}</div>
                </div>
              </div>
              <div class="temporal-actions">
                <Button
                  :label="$t('stats.temporal.summaryBySlot')"
                  icon="pi pi-clock"
                  class="p-button-secondary"
                  @click="franges.obre()"
                />
              </div>
            </TabPanel>
            <TabPanel :value="2">
              <div class="classes-actions">
                <Button
                  :label="$t('stats.classes.detailButton')"
                  icon="pi pi-search"
                  class="p-button-secondary"
                  @click="detallClasses.obre()"
                />
              </div>
              <DataTable
                :value="classesStats.classes"
                stripedRows
                :paginator="true"
                :rows="10"
                :rowsPerPageOptions="[10, 20, 50]"
                class="classes-table"
                @row-click="(e) => detallClasses.obreICarrega(e.data?.grup)"
              >
                <Column field="grup" :header="$t('stats.classes.columns.class')" :sortable="true" />
                <Column field="a_cobrir" :header="$t('stats.classes.columns.toCover')" :sortable="true" />
                <Column field="cobertes" :header="$t('stats.classes.columns.covered')" :sortable="true" />
                <Column field="percentatge" :header="$t('stats.classes.columns.coverage')" :sortable="true">
                  <template #body="{ data }">{{ data.percentatge }}%</template>
                </Column>
                <Column field="assignatura_top" :header="$t('stats.classes.columns.topSubject')" />
                <Column field="professor_top" :header="$t('stats.classes.columns.topTeacher')" />
                <template #empty>
                  <div class="empty-list">{{ $t('common.noData') }}</div>
                </template>
              </DataTable>
            </TabPanel>
            <TabPanel :value="3">
              <div class="informes-container">
                <!-- Informe de direcció -->
                <div class="informe-bloc">
                  <div class="informe-bloc__titol">
                    <i class="pi pi-chart-bar" style="color: var(--navy)"></i>
                    {{ $t('stats.informes.direccio.titol') }}
                  </div>
                  <p class="informe-bloc__desc">{{ $t('stats.informes.direccio.desc') }}</p>
                  <Button
                    :label="$t('stats.informes.direccio.btn')"
                    icon="pi pi-download"
                    class="p-button-primary"
                    :loading="generantDireccio"
                    @click="generarInformeDireccio"
                  />
                </div>

                <Divider />

                <!-- Informe per professor -->
                <div class="informe-bloc">
                  <div class="informe-bloc__titol">
                    <i class="pi pi-user" style="color: var(--teal)"></i>
                    {{ $t('stats.informes.professor.titol') }}
                  </div>
                  <p class="informe-bloc__desc">{{ $t('stats.informes.professor.desc') }}</p>
                  <div class="informe-prof-controls">
                    <Select :aria-label="$t('stats.informes.professor.tots')"
                      v-model="informeProfessorSeleccionat"
                      :options="informeProfessorsOpcions"
                      :placeholder="$t('stats.informes.professor.tots')"
                      :showClear="true"
                      style="min-width: 220px"
                    />
                    <div class="informe-check">
                      <input type="checkbox" id="mostrarTaules" v-model="informeMostrarTaules" />
                      <label for="mostrarTaules">{{ $t('stats.informes.professor.taules') }}</label>
                    </div>
                    <Button
                      :label="$t('stats.informes.professor.btn')"
                      icon="pi pi-download"
                      class="p-button-success"
                      :loading="generantProfessor"
                      @click="generarInformeProfessor"
                    />
                  </div>
                </div>

              </div>
            </TabPanel>
          </TabPanels>
        </Tabs>
      </div>
    </div>

    <template #footer>
      <Button
        :label="$t('common.close')"
        icon="pi pi-times"
        @click="tancar"
        class="p-button-text"
      />
    </template>
  </Dialog>

  <DetallProfessorDialog ref="detallProfessor" :filtre="paramsDelFiltre" />
  <FrangesDialog ref="franges" :filtre="paramsDelFiltre" :diesOpcions="diesOpcions" :horesDisponibles="horesDisponibles" />
  <DetallClassesDialog ref="detallClasses" :filtre="paramsDelFiltre" :classesDisponibles="classesDisponibles" />
</template>

<script setup>
import { ref, useId } from 'vue'
import { useI18n } from 'vue-i18n'
import { localizeBackendDayName } from '../dates'
import { useToast } from 'primevue/usetoast'
import Dialog from 'primevue/dialog'
import DatePicker from 'primevue/datepicker'
import Button from 'primevue/button'
import Divider from 'primevue/divider'
import Tabs from 'primevue/tabs'
import TabList from 'primevue/tablist'
import Tab from 'primevue/tab'
import TabPanels from 'primevue/tabpanels'
import TabPanel from 'primevue/tabpanel'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import Select from 'primevue/select'
import MultiSelect from 'primevue/multiselect'
import { useEstadistiques } from '../composables/useEstadistiques'
import DetallProfessorDialog from './estadistiques/DetallProfessorDialog.vue'
import FrangesDialog from './estadistiques/FrangesDialog.vue'
import DetallClassesDialog from './estadistiques/DetallClassesDialog.vue'

const prefixEtiquetes = useId()
// Els diàlegs de detall: cadascun té el seu estat; d'aquí, només el filtre i el que s'ha clicat
const detallProfessor = ref(null)
const franges = ref(null)
const detallClasses = ref(null)

const toast = useToast()
const { t } = useI18n()

const props = defineProps({
  visible: {
    type: Boolean,
    required: true
  },
  // Curs de la data on s'està treballant. Marca el rang de dates per defecte.
  curs: {
    type: Object,
    default: null
  },
  // Tots els cursos, com a presets del selector de període.
  cursos: {
    type: Array,
    default: () => []
  }
})

const emit = defineEmits(['update:visible'])

const {
  loading,
  dataInici,
  dataFinal,
  resum,
  temporalStats,
  classesStats,
  professorsResum,
  generantDireccio,
  generantProfessor,
  informeProfessorSeleccionat,
  informeMostrarTaules,
  informeProfessorsOpcions,
  frangesHorari,
  paramsDelFiltre,
  horesTriades,
  diesOpcions,
  horesDisponibles,
  topAbsents,
  topSubstituts,
  topAbsentsMax,
  topSubstitutsMax,
  classesDisponibles,
  cursTriatId,
  onCursTriat,
  recarregaSiCanviaElFiltre,
  carregarEstadistiques,
  formatPercent,
  formatBarWidth,
  tancar,
  generarInformeDireccio,
  generarInformeProfessor,
} = useEstadistiques({ props, emit, t, toast })
</script>

<style scoped src="./estadistiquesDialog.css"></style>
