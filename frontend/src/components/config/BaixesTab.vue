<template>
  <div class="tab-content">
    <div class="toolbar">
      <Tag severity="info" :value="$t('config.absences.count', professorsBaixa.length)" />
      <Button
        :label="$t('common.add')"
        icon="pi pi-plus"
        @click="mostrarDialogProfessorBaixa = true"
        size="small"
        class="p-button-success"
      />
    </div>

    <div class="baixa-list">
      <div
        v-for="baixa in professorsBaixa"
        :key="baixa.id"
        class="baixa-card"
      >
        <div class="baixa-info">
          <span class="professor-nom">{{ baixa.professor }}</span>
          <span class="baixa-dates">{{ baixa.data_inici }} → {{ baixa.data_final }}</span>
        </div>
        <div class="baixa-actions">
          <Button
            icon="pi pi-pencil"
            @click="editarProfessorBaixa(baixa)"
            class="p-button-rounded p-button-text p-button-sm"
            v-tooltip.top="$t('common.edit')" :aria-label="$t('common.edit')"
          />
          <Button
            icon="pi pi-trash"
            @click="eliminarProfessorBaixa(baixa.id)"
            class="p-button-rounded p-button-text p-button-danger p-button-sm"
            v-tooltip.top="$t('common.delete')" :aria-label="$t('common.delete')"
          />
        </div>
      </div>
      <div v-if="professorsBaixa.length === 0" class="empty-message">
        {{ $t('config.absences.none') }}
      </div>
    </div>

    <p class="info-text">
      <i class="pi pi-info-circle"></i>
      {{ $t('config.absences.hint') }}
    </p>

    <!-- Diàleg afegir/editar professor de baixa -->
    <Dialog
      v-model:visible="mostrarDialogProfessorBaixa"
      :modal="true"
      :style="{ width: '500px' }"
      :contentStyle="{ padding: '1rem 1.25rem' }"
      aria-labelledby="titol-absencia-coberta"
    >
      <template #header>
        <span id="titol-absencia-coberta" class="p-dialog-title"><i :class="['pi', professorBaixaEditant ? 'pi-pencil' : 'pi-plus', 'icona-text icona-titol']" aria-hidden="true"></i>{{ professorBaixaEditant ? $t('config.absences.editTitle') : $t('config.absences.addTitle') }}</span>
      </template>
      <Fluid>
        <div class="field">
          <label :for="prefixEtiquetes + '-camp-1'">{{ $t('config.absences.teacher') }}</label>
          <Select :pt="{ pcFilter: { root: { 'aria-label': $t('common.filterOptions') } } }" :aria-label="$t('config.absences.teacher')" :labelId="prefixEtiquetes + '-camp-1'"
            v-model="novaProfessorBaixa.professor"
            :options="professorsAll"
            :placeholder="$t('config.absences.selectTeacher')"
            :filter="true"
            :editable="true"
            class="w-full"
          />
        </div>

        <div class="field">
          <label :for="prefixEtiquetes + '-camp-2'">{{ $t('config.absences.startDate') }}</label>
          <DatePicker :inputId="prefixEtiquetes + '-camp-2'"
            v-model="novaProfessorBaixa.data_inici"
            dateFormat="yy-mm-dd"
            :showIcon="true"
            class="w-full"
          />
        </div>

        <div class="field">
          <label :for="prefixEtiquetes + '-camp-3'">{{ $t('config.absences.endDate') }}</label>
          <DatePicker :inputId="prefixEtiquetes + '-camp-3'"
            v-model="novaProfessorBaixa.data_final"
            dateFormat="yy-mm-dd"
            :showIcon="true"
            class="w-full"
          />
        </div>

        <Message v-if="comencaAbansDAvui" severity="warn">
          {{ $t('config.absences.startsInPast') }}
        </Message>
      </Fluid>

      <template #footer>
        <Button
          :label="$t('common.cancel')"
          @click="cancelarProfessorBaixa"
          class="p-button-text"
        />
        <Button
          :label="$t('common.save')"
          @click="desarProfessorBaixa"
          class="p-button-success"
          :disabled="!novaProfessorBaixa.professor || !novaProfessorBaixa.data_inici || !novaProfessorBaixa.data_final"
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
import { ambDataTreball } from '../../dataTreball'
import { professorsTots } from '../../api/horari'
import * as apiAbsenciesCobertes from '../../api/absenciesCobertes'
import { dataIso } from '../../dates'
import { useToast } from 'primevue/usetoast'
import { avisaSubstitutsTrets, dataCurta } from '../../substitutsTrets'
import Dialog from 'primevue/dialog'
import Select from 'primevue/select'
import DatePicker from 'primevue/datepicker'
import Button from 'primevue/button'

import Tag from 'primevue/tag'
import Message from 'primevue/message'
import Fluid from 'primevue/fluid'

const prefixEtiquetes = useId()

const toast = useToast()
const { t } = useI18n()

const professorsAll = ref([])
const professorsBaixa = ref([])
const mostrarDialogProfessorBaixa = ref(false)
const professorBaixaEditant = ref(null)
const novaProfessorBaixa = ref({
  professor: '',
  data_inici: null,
  data_final: null
})

// Convertir string YYYY-MM-DD a Date object
// Els dies passats no es modifiquen en desar la baixa (routes/baixes_aplica.py)
const comencaAbansDAvui = computed(() => {
  const inici = novaProfessorBaixa.value.data_inici
  if (!inici) return false
  const avui = new Date()
  avui.setHours(0, 0, 0, 0)
  return new Date(inici).setHours(0, 0, 0, 0) < avui.getTime()
})

const stringToDate = (dateStr) => {
  if (!dateStr) return null
  const [year, month, day] = dateStr.split('-')
  return new Date(parseInt(year), parseInt(month) - 1, parseInt(day))
}

const dateToString = dataIso

const carregarProfessorsAll = async () => {
  try {
    const resposta = await professorsTots(ambDataTreball())
    professorsAll.value = resposta.professors
  } catch (error) {
    console.error('Error carregant professors:', error)
  }
}

const carregarProfessorsBaixa = async () => {
  try {
    const resposta = await apiAbsenciesCobertes.llista()
    professorsBaixa.value = resposta.absencies_cobertes
  } catch (error) {
    console.error('Error carregant professors de baixa:', error)
  }
}

// El que s'ha tret en desar la baixa, d'avui endavant (routes/baixes_aplica.py)
// Avisos sense bloquejar: classes de l'absent que no tenen cap substitut a l'XML
const avisaSenseSubstitut = (avisos) => {
  const classes = (avisos || []).filter(a => a.codi === 'classe_sense_substitut')
  if (!classes.length) return
  toast.add({
    severity: 'warn',
    summary: t('config.absences.noSubstituteTitle'),
    detail: classes.map(a => t('config.absences.noSubstitute', a.params)).join('\n'),
    life: 12000
  })
}

const avisaCanvis = (canvis) => {
  if (!canvis) return
  const linies = [
    ...canvis.absencies_esborrades.map(a => `${dataCurta(a.data)} ${a.hora} — ${t('config.absences.applied.absence')}`),
    ...canvis.vigilancies_buidades.map(v => `${dataCurta(v.data)} ${v.hora} — ${t('config.absences.applied.vigilance', { tipus: v.tipus })}`)
  ]
  if (linies.length) {
    toast.add({
      severity: 'info',
      summary: t('config.absences.applied.title', { count: linies.length }),
      detail: linies.join('\n'),
      life: 15000
    })
  }
  avisaSubstitutsTrets(toast, t, canvis.substituts_trets, { ambData: true })
}

const desarProfessorBaixa = async () => {
  if (!novaProfessorBaixa.value.professor || !novaProfessorBaixa.value.data_inici || !novaProfessorBaixa.value.data_final) {
    return
  }

  try {
    const baixaData = {
      professor: novaProfessorBaixa.value.professor,
      data_inici: dateToString(novaProfessorBaixa.value.data_inici),
      data_final: dateToString(novaProfessorBaixa.value.data_final)
    }

    if (professorBaixaEditant.value) {
      // Actualitzar existent
      const resposta = await apiAbsenciesCobertes.edita(professorBaixaEditant.value, baixaData)
      toast.add({
        severity: 'success',
        summary: t('common.updated'),
        detail: t('config.absences.updated'),
        life: 3000
      })
      avisaCanvis(resposta.canvis)
      avisaSenseSubstitut(resposta.avisos)
    } else {
      // Crear nou
      const resposta = await apiAbsenciesCobertes.crea(baixaData)
      toast.add({
        severity: 'success',
        summary: t('common.added'),
        detail: t('config.absences.added'),
        life: 3000
      })
      avisaCanvis(resposta.canvis)
      avisaSenseSubstitut(resposta.avisos)
    }

    // Recarregar professors baixa
    const resposta = await apiAbsenciesCobertes.llista()
    professorsBaixa.value = resposta.absencies_cobertes

    // Tancar diàleg i netejar
    cancelarProfessorBaixa()
  } catch (error) {
    console.error('Error desant professor baixa:', error)
    avisaFallada(toast, t, error, detallDError(error) || t('config.errors.saveAbsence'))
  }
}

const editarProfessorBaixa = (baixa) => {
  professorBaixaEditant.value = baixa.id
  novaProfessorBaixa.value = {
    professor: baixa.professor,
    data_inici: stringToDate(baixa.data_inici),
    data_final: stringToDate(baixa.data_final)
  }
  mostrarDialogProfessorBaixa.value = true
}

const eliminarProfessorBaixa = async (id) => {
  try {
    await apiAbsenciesCobertes.esborra(id)

    toast.add({
      severity: 'success',
      summary: t('common.deleted'),
      detail: t('config.absences.deleted'),
      life: 3000
    })

    // Recarregar professors baixa
    const resposta = await apiAbsenciesCobertes.llista()
    professorsBaixa.value = resposta.absencies_cobertes
  } catch (error) {
    console.error('Error eliminant professor baixa:', error)
    avisaFallada(toast, t, error, detallDError(error) || t('config.errors.deleteAbsence'))
  }
}

const cancelarProfessorBaixa = () => {
  mostrarDialogProfessorBaixa.value = false
  professorBaixaEditant.value = null
  novaProfessorBaixa.value = {
    professor: '',
    data_inici: null,
    data_final: null
  }
}

onMounted(() => {
  carregarProfessorsAll()
  carregarProfessorsBaixa()
})
</script>

<style scoped src="./configComu.css"></style>

<style scoped>

.baixa-list {
  display: flex;
  flex-direction: column;
  gap: var(--espai-3);
  margin: var(--espai-4) 0;
  max-height: 400px;
  overflow-y: auto;
}

.baixa-card {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: var(--espai-3) var(--espai-4);
  background: var(--fons-suau);
  border: 1px solid var(--border-color);
  border-radius: var(--radi-control);
  transition: all 0.2s;
}

.baixa-card:hover {
  background: var(--fons-gris);
  border-color: var(--vora-forta);
}

.baixa-info {
  display: flex;
  flex-direction: column;
  gap: var(--espai-1);
  flex: 1;
}

.professor-nom {
  font-weight: 600;
  color: var(--text-fort);
  font-size: var(--lletra-base);
}

.baixa-dates {
  color: var(--text-color-secondary);
  font-size: var(--lletra-cos);
}

.baixa-actions {
  display: flex;
  gap: var(--espai-1);
}
</style>
