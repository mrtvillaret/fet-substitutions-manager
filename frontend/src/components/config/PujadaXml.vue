<template>
  <!-- Fitxer XML -->
  <div class="field">
    <Button v-if="primer" :label="$t('common.noTimetable.button')" icon="pi pi-upload" class="xml-primer" @click="$refs.fileInput.click()" />
    <Button v-if="primer && PROGRAMA_LOCAL" :label="$t('assistent.sample')" outlined class="xml-primer" @click="pujaExemple" />
    <label v-else for="xml_path">{{ $t('config.system.xmlLabel') }}</label>
    <InputGroup v-if="!primer" class="uniform-inputgroup">
      <InputText
        id="xml_path"
        :modelValue="xmlHorariPath"
        :placeholder="$t('config.system.xmlPlaceholder')"
        readonly
        class="w-full"
      />
      <InputGroupAddon>
        <Button icon="pi pi-upload" @click="$refs.fileInput.click()" v-tooltip.top="$t('config.system.xmlUpload')" :aria-label="$t('config.system.xmlUpload')" />
      </InputGroupAddon>
    </InputGroup>
    <input
      :aria-label="$t('config.system.xmlLabel')" ref="fileInput"
      type="file"
      accept=".xml,.fet"
      class="selector-amagat"
      @change="pujarXML"
    />
    <small class="field-hint">{{ $t('config.system.xmlHint') }}</small>

    <!-- Un .fet amb activitats per col·locar no es puja: la llista es queda a la pantalla -->
    <Message v-if="fetIncomplet" ref="avisFet" severity="error" closable class="xml-avis-pujada" @close="fetIncomplet = null">
      <p><strong>{{ $t('config.system.fetNoPujat') }}</strong></p>
      <p>{{ $t('errors.fet_activitats_sense_hora', { n: fetIncomplet.n }) }}</p>
      <ul v-if="fetIncomplet.activitats.length" class="fet-activitats">
        <li v-for="(a, index) in fetIncomplet.activitats" :key="index">
          {{ [a.assignatura, a.professors.join(', '), a.grups.join(', ')].filter(Boolean).join(' · ') }}
        </li>
        <li v-if="fetIncomplet.n > fetIncomplet.activitats.length">{{ $t('config.system.fetMes', { n: fetIncomplet.n - fetIncomplet.activitats.length }) }}</li>
      </ul>
    </Message>

    <!-- A la demo, l'XML és l'única via per on hi poden entrar dades reals
         d'un centre de debò (i és d'accés públic i compartit). -->
    <Message v-if="esDemo" severity="warn" class="xml-avis-pujada">{{ $t('config.system.xmlDemoWarning') }}</Message>

    <!-- Avís: un curs arrencaria amb l'horari del curs anterior -->
    <Message v-for="avis in avisosXml" :key="avis.curs_id" severity="warn" class="xml-avis-pujada">
      <p>
        {{ $t('config.system.xmlCourseDesync', {
          curs: avis.curs_nom,
          inici: avis.curs_inici,
          xmlInici: avis.xml_inici
        }) }}
      </p>
      <Button
        :label="$t('config.system.xmlFixDesync')"
        size="small"
        severity="warn"
        @click="xmlVigentDesDe = parseIsoDate(avis.curs_inici)"
      />
    </Message>

    <!-- Data de vigència: permet PREPARAR l'horari d'un curs futur -->
    <div v-if="!primer" class="xml-vigencia">
      <label :for="prefixEtiquetes + '-camp-1'" class="date-inline-label">{{ $t('config.system.xmlEffectiveFrom') }}:</label>
      <DatePicker :inputId="prefixEtiquetes + '-camp-1'"
        v-model="xmlVigentDesDe"
        dateFormat="yy-mm-dd"
        :showIcon="true"
        :showButtonBar="true"
        class="xml-date"
      />
      <Button
        v-if="cursFuturSuggerit"
        :label="$t('config.system.xmlUseCourseStart', { nom: cursFuturSuggerit.nom })"
        class="p-button-text p-button-sm"
        @click="xmlVigentDesDe = parseIsoDate(cursFuturSuggerit.data_inici)"
      />
    </div>
    <small v-if="!primer" class="field-hint">{{ $t('config.system.xmlEffectiveHint') }}</small>
    <Message v-if="avisosPujada?.avisos.length" severity="info" class="xml-avis-pujada">
      <p>{{ $t('config.system.xmlReviewSummary', avisosPujada.recomptes) }}</p>
      <p>{{ $t('config.system.xmlReviewInfo') }}</p>
      <details :key="avisosPujada.versio_id" :open="avisosPujada.avisos.length <= 8">
        <summary>{{ $t('config.system.xmlReviewDetails') }}</summary>
        <section v-for="(avisos, data) in avisosPujadaPerDia" :key="data">
          <strong>{{ dataAmbAny(data) }}</strong>
          <ul>
            <li v-for="(avis, index) in avisos" :key="index">
              <template v-if="avis.motiu">
                {{ avis.hora }} · {{ avis.professor }}: {{ $t(`substitutions.substitutsTrets.${avis.motiu}`, { grup: avis.grup }) }}
              </template>
              <template v-else>{{ avis.missatge }}</template>
            </li>
          </ul>
        </section>
      </details>
    </Message>
    <!-- Què canvia respecte de l'horari que substitueix (backend: horari/diferencies.py) -->
    <Message v-if="avisosPujada?.diferencies" severity="info" class="xml-avis-pujada">
      <p><strong>{{ $t('config.system.diferencies.titol', { data: dataAmbAny(avisosPujada.diferencies.anterior.data_inici) }) }}</strong></p>
      <template v-if="avisosPujada.diferencies.recomptes.total">
        <p>{{ resumDiferencies(avisosPujada.diferencies.recomptes, t) }}</p>
        <details>
          <summary>{{ $t('config.system.diferencies.primers') }}</summary>
          <ul>
            <li v-for="(diferencia, index) in avisosPujada.diferencies.primeres" :key="index">{{ textDiferencia(diferencia, t) }}</li>
          </ul>
        </details>
        <Button icon="pi pi-download" :label="$t('config.system.diferencies.baixa')" size="small" severity="secondary"
          class="xml-diferencies-baixa" @click="baixa(avisosPujada.versio_id, avisosPujada.data_inici)" />
      </template>
      <p v-else>{{ $t('config.system.diferencies.cap') }}</p>
      <small>{{ $t('config.system.diferencies.nota') }}</small>
    </Message>
    <Message v-if="avisosPujada?.diferencies_no_comparades" severity="warn" class="xml-avis-pujada">
      {{ $t('config.system.diferencies.noComparades') }}
    </Message>
    <!-- Qui no és a l'XML nou ja no hi treballa: es proposa acabar-ne les absències cobertes (no es fa sol) -->
    <Message v-if="avisosPujada?.absencies_a_tancar?.length" severity="warn" class="xml-avis-pujada">
      <p>{{ $t('config.system.xmlAbsATancarTitol') }}</p>
      <ul>
        <li v-for="a in avisosPujada.absencies_a_tancar" :key="a.id">
          {{ $t('config.system.xmlAbsATancar', { professor: a.professor, abans: dataAmbAny(a.data_final), data: dataAmbAny(a.data_final_nova) }) }}
        </li>
      </ul>
      <p>{{ $t('config.system.xmlAbsATancarAjuda') }}</p>
      <Button :label="$t('config.system.xmlAbsTancaBoto')" size="small" severity="warn" @click="tancaAbsencies" />
    </Message>
    <Message v-if="avisosPujada?.absencies_fora_de_l_horari?.length" severity="warn" class="xml-avis-pujada">
      <p>{{ $t('config.system.xmlAbsForaTitol') }}</p>
      <ul>
        <li v-for="a in avisosPujada.absencies_fora_de_l_horari" :key="a.professor + a.data_inici">
          {{ $t('config.system.xmlAbsFora', { professor: a.professor, inici: dataAmbAny(a.data_inici), final: dataAmbAny(a.data_final) }) }}
        </li>
      </ul>
      <p>{{ $t('config.system.xmlAbsForaAjuda') }}</p>
    </Message>
  </div>
</template>

<script setup>
// La pujada de l'XML de l'horari: el fitxer, la data de vigència, els avisos
// de desincronització i de la demo, i el resultat de la pujada (revisió del
// dia, diferències amb l'horari anterior i absències cobertes a tancar).
import { avisaError, avisaFallada, detallDError } from '../../api/errors.js'
import { computed, nextTick, ref, useId } from 'vue'
import { useI18n } from 'vue-i18n'
import * as apiConfiguracio from '../../api/configuracio'
import * as apiAbsencies from '../../api/absenciesCobertes'
import { dataAmbAny, nomsDies } from '../../dates'
import { useToast } from 'primevue/usetoast'
import { useConfirm } from 'primevue/useconfirm'
import InputText from 'primevue/inputtext'
import DatePicker from 'primevue/datepicker'
import Message from 'primevue/message'
import Button from 'primevue/button'
import InputGroup from 'primevue/inputgroup'
import InputGroupAddon from 'primevue/inputgroupaddon'
import { PROGRAMA_LOCAL } from '../../programaLocal'
import { useCursos } from './useCursos.js'
import { tancaUnaPerUna } from './tancaUnaPerUna.js'
import { baixaDiferencies } from './baixaDiferencies.js'
import { resumDiferencies, textDiferencia } from '../../diferenciesHorari.js'

const props = defineProps({
  // L'XML vigent (el camp de dalt); canvia quan se'n puja un de vigent avui
  xmlHorariPath: { type: String, default: '' },
  esDemo: { type: Boolean, default: false },
  // El primer horari del centre (AssistentInicial): només un botó, sense data
  primer: { type: Boolean, default: false },
  // Torna a llegir les versions de l'XML (VersionsXml) després de pujar-ne un
  recarregaVersions: { type: Function, required: true }
})
const emit = defineEmits(['update:xmlHorariPath', 'xml-importat', 'docents-nous'])

const prefixEtiquetes = useId()
const toast = useToast()
const { t, locale } = useI18n()
const confirm = useConfirm()
const { avisosXml, parseIsoDate, formatIsoDate, carregarAvisosXml, cursFuturSuggerit } = useCursos()

// Data de vigència del pròxim XML que es pugi (null = avui)
const xmlVigentDesDe = ref(null)
const avisosPujada = ref(null)
// Les activitats sense hora de l'últim .fet rebutjat: { n, activitats } (backend: horari/fet.py)
const fetIncomplet = ref(null)
const avisFet = ref(null)
const avisosPujadaPerDia = computed(() => {
  const dies = {}
  for (const avis of avisosPujada.value?.avisos || []) (dies[avis.data] ||= []).push(avis)
  return dies
})

const baixa = (versioId, dataInici) => baixaDiferencies(versioId, dataInici, { toast, t })

// El text de la pujada d'un XML, en l'idioma de la pantalla (el backend en diu el resultat)
const TEXT_RESULTAT_XML = {
  identic_actual: 'config.system.xmlIdenticalCurrent',
  identic_anterior: 'config.system.xmlIdenticalPrevious'
}
const textResultatXml = (resposta, nom) => t(TEXT_RESULTAT_XML[resposta.resultat] || 'config.system.xmlUploaded', { name: nom })

// El que el backend pregunta abans de desar l'XML (horari/services._comprova_horari):
// el primer avís i la resta a `seguents`, tots en una sola pregunta
const AVISOS_A_CONFIRMAR = ['xml_dies_desconeguts', 'xml_dies_que_falten', 'xml_dies_per_ordre']
const textAvisXml = ({ codi, params }) => t(`config.system.${codi}`, {
  ...params,
  dies: nomsDies(params?.dies, locale.value),
})

// Puja l'XML; amb `confirma`, després que l'usuari hagi acceptat els avisos del backend
const enviaXml = async (file, confirma) => {
  fetIncomplet.value = null
  try {
    const formData = new FormData()
    formData.append('file', file)
    // Si no s'indica, el backend l'aplica des d'avui
    if (xmlVigentDesDe.value) {
      formData.append('data_inici', formatIsoDate(xmlVigentDesDe.value))
    }
    if (confirma) formData.append('confirma', 'true')

    // A l'assistent, el resultat és el pas següent: els avisos el taparien
    if (!props.primer) toast.add({
      severity: 'info',
      summary: t('common.uploading'),
      detail: t('config.system.uploadingFile', { name: file.name }),
      life: 2000
    })

    const resposta = await apiConfiguracio.pujaXml(formData)
    avisosPujada.value = resposta

    // El path "actual" només canvia si la versió nova ja és vigent avui.
    // Si s'ha programat per a un curs futur, l'horari vigent segueix sent l'anterior.
    if (resposta.vigent_avui !== false) {
      emit('update:xmlHorariPath', resposta.path)
    }

    if (!props.primer) toast.add({
      severity: 'success',
      summary: t('common.uploaded'),
      detail: resposta.vigent_avui === false
        ? t('config.system.xmlScheduled', { data: dataAmbAny(resposta.data_inici) })
        : textResultatXml(resposta, file.name),
      life: 4000
    })

    // Refrescar versions i avisos (pujar un XML pot resoldre una desincronització)
    await props.recarregaVersions()
    await carregarAvisosXml()
    xmlVigentDesDe.value = null

    // Si el nou horari ja és vigent, la resta de l'aplicació (professors,
    // hores, substitucions...) s'ha de tornar a carregar amb ell.
    if (resposta.vigent_avui !== false) {
      emit('xml-importat')
    }
    if (resposta.docents_nous.length) emit('docents-nous', resposta.docents_nous)
  } catch (error) {
    const cos = error?.response?.data
    if (!confirma && AVISOS_A_CONFIRMAR.includes(cos?.codi)) {
      // No s'ha desat res: es pregunta i, si l'accepten, es torna a enviar el mateix fitxer amb `confirma`
      confirm.require({
        icon: 'pi pi-exclamation-triangle',
        header: t('config.system.xmlRevisioTitol'),
        message: [cos, ...(cos.params?.seguents || [])].map(textAvisXml).join(' '),
        acceptLabel: t('config.system.xmlPujaIgualment'),
        rejectLabel: t('common.cancel'),
        accept: () => enviaXml(file, true)
      })
      return
    }
    if (cos?.codi === 'fet_activitats_sense_hora') {
      avisaError(error, () => { fetIncomplet.value = cos.params })
      await nextTick()
      avisFet.value?.$el.scrollIntoView({ block: 'center' })
      return
    }
    console.error('Error pujant XML:', error)
    avisaError(error, () => toast.add({
      severity: 'error',
      summary: t('common.error'),
      detail: cos?.codi === 'xml_dies_repetits'
        ? t('errors.xml_dies_repetits', { dies: nomsDies(cos.params?.dies, locale.value) })
        : detallDError(error) || t('config.errors.uploadXml'),
      life: 6000
    }))
  }
}

// El selector es buida de seguida (el fitxer ja és a la mà): així, triar el
// mateix fitxer una altra vegada torna a pujar-lo
const pujarXML = (event) => {
  const file = event.target.files[0]
  event.target.value = ''
  if (file) enviaXml(file, false)
}

// L'horari d'exemple que porta el programa per a un sol ordinador
const pujaExemple = async () => enviaXml(await apiConfiguracio.horariDExemple(), false)

// Acaba, amb l'edició de sempre, les absències cobertes que l'XML nou ha deixat sense professor
const tancaAbsencies = () => {
  const absencies = avisosPujada.value.absencies_a_tancar
  confirm.require({
    icon: 'pi pi-exclamation-triangle',
    header: t('config.system.xmlAbsTancaBoto'),
    message: t('config.system.xmlAbsTancaConfirm'),
    acceptLabel: t('config.system.xmlAbsTancaBoto'),
    rejectLabel: t('common.cancel'),
    accept: async () => {
      const { tancades, error } = await tancaUnaPerUna(absencies, a => apiAbsencies.edita(a.id, { data_final: a.data_final_nova }))
      // Les tancades surten de la llista; si n'ha fallat alguna, la resta s'hi queda
      avisosPujada.value = { ...avisosPujada.value, absencies_a_tancar: absencies.filter(a => !tancades.includes(a)) }
      if (tancades.length) {
        toast.add({ severity: 'success', summary: t('common.saved'), detail: t('config.system.xmlAbsTancades', { n: tancades.length }, tancades.length), life: 4000 })
      }
      if (error) {
        console.error('Error tancant absències cobertes:', error)
        avisaFallada(toast, t, error, detallDError(error) || t('config.errors.closeAbsences'))
      }
    }
  })
}
</script>

<style scoped src="./configComu.css"></style>
<style scoped src="./sistemaComu.css"></style>

<style scoped>
.xml-avis-pujada { overflow-wrap: anywhere; }

.xml-avis-pujada summary { cursor: pointer; }

.xml-avis-pujada section { margin-top: var(--espai-3); }

.xml-avis-pujada ul { padding-left: var(--espai-5); }

/* Un botó com cal: l'amplada del text, no la del camp */
.xml-primer { align-self: flex-start; margin: 0 var(--espai-2) var(--espai-2) 0; }

.fet-activitats { max-height: 14rem; overflow-y: auto; }

.xml-diferencies-baixa { display: flex; margin: var(--espai-3) 0; }

/* Data de vigència del pròxim XML a pujar (preparar curs futur) */
.xml-vigencia {
  display: flex;
  align-items: center;
  gap: var(--espai-2);
  flex-wrap: wrap;
  margin-top: var(--espai-2);
}

</style>
