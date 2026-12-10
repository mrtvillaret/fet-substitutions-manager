<template>
  <div class="step-panel animate-fade-in">
    <div class="card">
      <h3><i class="pi pi-calendar icona-text" aria-hidden="true"></i>{{ t('scheduler.steps.config.title') }}</h3>

      <div>
        <label for="nivells-select">{{ t('scheduler.steps.config.levelsLabel') }}</label>
        <MultiSelect :aria-label="t('scheduler.steps.config.levelsLabel')"
          inputId="nivells-select"
          :modelValue="nivellsActius"
          @update:modelValue="emit('update:nivellsActius', $event)"
          :options="config?.nivells || []"
          :placeholder="t('scheduler.steps.config.levelsPlaceholder')"

          style="max-width: 400px"
        />
      </div>

      <Tabs v-if="nivellsActius?.length" v-model:value="nivellActiu" class="nivell-alliberaments-tabs app-tabview">
        <TabList>
          <Tab v-for="nivell in nivellsOrdenats" :key="nivell" :value="nivell">{{ nivell }}</Tab>
        </TabList>
        <TabPanels>
          <TabPanel v-for="nivell in nivellsOrdenats" :key="nivell" :value="nivell">
            <div class="nivell-config-layout">
              <div class="calendari-section">
                <h4><i class="pi pi-calendar icona-text" aria-hidden="true"></i>{{ t('scheduler.steps.config.examDaysTitle') }}</h4>
                <DatePicker
                  :aria-label="`${t('scheduler.steps.config.levelsLabel')} · ${nivell}`" :modelValue="datesPerNivellModel[nivell]"
                  @update:modelValue="onDatesChange(nivell, $event)"
                  selectionMode="multiple"
                  inline
                  :showWeek="true"
                />
              </div>

              <div class="alliberaments-section">
                <div class="alliberaments-header">
                  <h4>🟩 {{ t('scheduler.steps.config.freeAndStartTitle') }}</h4>
                  <div class="llegenda">
                    <span class="llegenda-item"><span class="cb-demo cb-alliberat-demo"></span> {{ t('scheduler.steps.config.legend.free') }}</span>
                    <span class="llegenda-item"><span class="cb-demo cb-inici-demo"></span> {{ t('scheduler.steps.config.legend.start') }}</span>
                  </div>
                </div>

                <div class="alliberaments-grid-container" v-if="getDatesPerNivellOrdenades(nivell).length">
                  <table class="alliberaments-grid">
                    <thead>
                      <tr>
                        <th class="dia-header"></th>
                        <th
                          v-for="hora in llistaHoresDisponibles"
                          :key="`h-${nivell}-${hora}`"
                          class="hora-header"
                          @click="mostrarMenuColumna($event, nivell, hora)"
                        >
                          {{ hora }}
                          <i class="pi pi-chevron-down"></i>
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr v-for="data in getDatesPerNivellOrdenades(nivell)" :key="`d-${nivell}-${data}`">
                        <td class="dia-label" v-tooltip.top="formatDataSencera(data)" :aria-label="formatDataSencera(data)" @click="mostrarMenuFila($event, nivell, data)">
                          {{ formatDataCurta(data) }}
                          <i class="pi pi-chevron-right"></i>
                        </td>
                        <td
                          v-for="hora in llistaHoresDisponibles"
                          :key="`c-${nivell}-${data}-${hora}`"
                          class="alliberament-cell"
                        >
                          <div class="cell-checkboxes">
                            <input
                              type="checkbox"
                              :checked="isAlliberat(nivell, data, hora)"
                              @change="toggleAlliberat(nivell, data, hora)"
                              :aria-label="`${t('scheduler.steps.config.legend.free')} · ${nivell} · ${data} · ${hora}`" class="cb-alliberat"
                              :title="t('scheduler.steps.config.legend.free')"
                            />
                            <input
                              type="checkbox"
                              :checked="isIniciExamen(nivell, data, hora)"
                              @change="toggleIniciExamen(nivell, data, hora)"
                              :aria-label="`${t('scheduler.steps.config.legend.start')} · ${nivell} · ${data} · ${hora}`" class="cb-inici"
                              :disabled="!isAlliberat(nivell, data, hora)"
                              :title="t('scheduler.steps.config.legend.start')"
                            />
                            <span
                              v-if="isIniciExamen(nivell, data, hora) && iniciNoHiCap(nivell, hora)"
                              class="inici-no-hi-cap" role="img"
                              :aria-label="t('scheduler.steps.config.startDoesNotFit', { hores: iniciNoHiCap(nivell, hora) })"
                              :title="t('scheduler.steps.config.startDoesNotFit', { hores: iniciNoHiCap(nivell, hora) })"
                            >⚠️</span>
                          </div>
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>
                <div v-else class="no-dates-message">
                  <i class="pi pi-info-circle"></i>
                  {{ t('scheduler.steps.config.noDatesMessage') }}
                </div>
              </div>
            </div>
          </TabPanel>
        </TabPanels>
      </Tabs>

      <div v-else class="no-nivells-message">
        <i class="pi pi-info-circle"></i>
        {{ t('scheduler.steps.config.noLevelsMessage') }}
      </div>
    </div>
  </div>
</template>

<script setup>

import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { comparaSegonsOrdre } from '../textUtils'
import MultiSelect from 'primevue/multiselect'
import Tabs from 'primevue/tabs'
import TabList from 'primevue/tablist'
import Tab from 'primevue/tab'
import TabPanels from 'primevue/tabpanels'
import TabPanel from 'primevue/tabpanel'
import DatePicker from 'primevue/datepicker'
const props = defineProps({
  config: { type: Object, default: null },
  nivellsActius: { type: Array, default: () => [] },
  datesPerNivellModel: { type: Object, required: true },
  llistaHoresDisponibles: { type: Array, default: () => [] },
  onDatesChange: { type: Function, required: true },
  getDatesPerNivellOrdenades: { type: Function, required: true },
  formatDataCurta: { type: Function, required: true },
  formatDataSencera: { type: Function, required: true },
  isAlliberat: { type: Function, required: true },
  toggleAlliberat: { type: Function, required: true },
  isIniciExamen: { type: Function, required: true },
  toggleIniciExamen: { type: Function, required: true },
  iniciNoHiCap: { type: Function, default: () => 0 },
  mostrarMenuColumna: { type: Function, required: true },
  mostrarMenuFila: { type: Function, required: true }
})

const emit = defineEmits(['update:nivellsActius'])
// Les pestanyes, en l'ordre de la configuració. La selecció es desa tal com s'ha fet:
// el motor construeix els exàmens en aquest ordre.
const nivellsOrdenats = computed(() => [...(props.nivellsActius || [])].sort(comparaSegonsOrdre(props.config?.nivells)))

// La pestanya oberta, pel nom del nivell (no per la posició): si se'n treu un de la llista, la
// posició ja no correspon; si el nivell obert desapareix, s'obre el primer que queda
const nivellActiu = ref(null)
watch(nivellsOrdenats, (llista) => {
  if (!llista.includes(nivellActiu.value)) nivellActiu.value = llista[0] ?? null
}, { immediate: true })
const { t } = useI18n()
</script>
