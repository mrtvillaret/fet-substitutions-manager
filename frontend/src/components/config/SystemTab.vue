<template>
  <div v-if="loading" class="loading">
    <i class="pi pi-spin pi-spinner" style="font-size: var(--lletra-pagina);"></i>
    <p>{{ $t('common.loadingConfig') }}</p>
  </div>

  <div v-else class="tab-content">
    <!-- Institucio i idioma -->
    <div v-if="isSuperAdmin" class="field">
      <label for="institucio">{{ $t('config.system.institutionCode') }}</label>
      <InputText
        id="institucio"
        v-model="settings.institucio"
        :placeholder="$t('config.system.institutionPlaceholder')"
        class="w-full logo-field"
        readonly
        disabled
      />
      <small class="field-hint">{{ $t('config.system.institutionCodeHint') }}</small>
    </div>

    <div class="field">
      <label for="institucio_display">{{ $t('config.system.institutionName') }}</label>
      <InputText
        id="institucio_display"
        v-model="settings.institucio_display_name"
        :placeholder="$t('config.system.institutionNamePlaceholder')"
        class="w-full logo-field"
        :disabled="!isSuperAdmin"
      />
      <small class="field-hint">{{ $t('config.system.institutionNameHint') }}</small>
    </div>

    <div class="field">
      <label for="logo">{{ $t('config.system.logoLabel') }}</label>
      <InputGroup class="logo-inputgroup uniform-inputgroup">
        <InputText
          id="logo"
          v-model="logoNom"
          :placeholder="$t('config.system.logoPlaceholder')"
          readonly
          class="w-full logo-field"
        />
        <InputGroupAddon>
          <Button icon="pi pi-upload" @click="$refs.logoInput.click()" v-tooltip.top="$t('common.upload')" :aria-label="$t('common.upload')" class="logo-upload-btn" />
        </InputGroupAddon>
      </InputGroup>
      <input
        :aria-label="$t('config.system.logoLabel')" ref="logoInput"
        type="file"
        accept=".png,.jpg,.jpeg"
        style="display: none"
        @change="pujarLogo"
      />
      <div v-if="logoUrl" class="logo-preview">
        <img :src="logoUrl" :alt="$t('config.system.logoAlt')" />
      </div>
      <small class="field-hint">{{ $t('config.system.logoHint') }}</small>
    </div>

    <div class="field">
      <label for="idioma">{{ $t('config.system.language') }}</label>
      <Select :aria-label="$t('config.system.language')"
        labelId="idioma"
        v-model="settings.idioma"
        :options="idiomes"
        optionLabel="name"
        optionValue="code"
        :placeholder="$t('config.system.languagePlaceholder')"
        class="w-full logo-field"
      />
    </div>

    <Divider />

    <!-- Fitxer XML -->
    <div class="field">
      <label for="xml_path">{{ $t('config.system.xmlLabel') }}</label>
      <InputGroup class="uniform-inputgroup">
        <InputText
          id="xml_path"
          v-model="settings.xml_horari_path"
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
        accept=".xml"
        style="display: none"
        @change="pujarXML"
      />
      <small class="field-hint">{{ $t('config.system.xmlHint') }}</small>

      <!-- A la demo, l'XML és l'única via per on hi poden entrar dades reals
           d'un centre de debò (i és d'accés públic i compartit). -->
      <div v-if="esDemo" class="xml-avis-desync">
        <i class="pi pi-exclamation-triangle" aria-hidden="true"></i>
        <div class="xml-avis-text">{{ $t('config.system.xmlDemoWarning') }}</div>
      </div>

      <!-- Avís: un curs arrencaria amb l'horari del curs anterior -->
      <div
        v-for="avis in avisosXml"
        :key="avis.curs_id"
        class="xml-avis-desync"
      >
        <i class="pi pi-exclamation-triangle" aria-hidden="true"></i>
        <div class="xml-avis-text">
          {{ $t('config.system.xmlCourseDesync', {
            curs: avis.curs_nom,
            inici: avis.curs_inici,
            xmlInici: avis.xml_inici
          }) }}
        </div>
        <Button
          :label="$t('config.system.xmlFixDesync')"
          class="p-button-sm p-button-warn"
          @click="xmlVigentDesDe = parseIsoDate(avis.curs_inici)"
        />
      </div>

      <!-- Data de vigència: permet PREPARAR l'horari d'un curs futur -->
      <div class="xml-vigencia">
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
      <small class="field-hint">{{ $t('config.system.xmlEffectiveHint') }}</small>
      <Message v-if="avisosPujada?.avisos.length" severity="info" class="xml-avis-pujada">
        <p>{{ $t('config.system.xmlReviewSummary', avisosPujada.recomptes) }}</p>
        <p>{{ $t('config.system.xmlReviewInfo') }}</p>
        <details :key="avisosPujada" :open="avisosPujada.avisos.length <= 8">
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

    <!-- Versions XML -->
    <div class="field">
      <!-- Un horari pujat amb data futura encara no es fa servir: s'avisa -->
      <Message v-if="horariFutur" severity="info">
        {{ $t('config.system.futureSchedule', { data: dataAmbAny(horariFutur.data_inici) }) }}
      </Message>
      <div class="toolbar" style="margin-bottom: 0.5rem;">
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
        <div v-for="version in xmlVersionsDisplay" :key="version.id" class="xml-version-card">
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
                  :modelValue="parseIsoDate(version.data_inici)"
                  @update:modelValue="value => { version.data_inici = formatIsoDate(value) }"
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
    </div>

    <!-- Últim professor -->
    <div class="field">
      <label for="ultim_professor">{{ $t('config.system.lastTeacher') }}</label>
      <Select :pt="{ pcFilter: { root: { 'aria-label': $t('common.filterOptions') } } }" :aria-label="$t('config.system.lastTeacher')"
        labelId="ultim_professor"
        v-model="settings.ultim_professor_subs"
        :options="ultimProfessorOptions"
        optionLabel="label"
        optionValue="value"
        :placeholder="$t('config.system.allTeachers')"
        :filter="true"
        class="w-full logo-field"
      />
      <small class="field-hint">
        {{ $t('config.system.lastTeacherHintLine1') }}
        {{ $t('config.system.lastTeacherHintLine2') }}
      </small>
    </div>

    <div class="config-save-actions">
      <Tag v-if="teCanvis" severity="warn" icon="pi pi-exclamation-triangle" :value="$t('common.unsavedChanges')" />
      <Button
        :label="$t('common.save')"
        icon="pi pi-save"
        @click="desar"
        class="p-button-success"
        :loading="desant"
        :disabled="!teCanvis"
      />
    </div>
  </div>
</template>

<script setup>
import { avisaError, avisaFallada, detallDError } from '../../api/errors.js'
import { useId } from 'vue'
import { ref, computed, watch, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { ambDataTreball } from '../../dataTreball'
import { professorsTots } from '../../api/horari'
import * as apiConfiguracio from '../../api/configuracio'
import * as apiAbsencies from '../../api/absenciesCobertes'
import { dataAmbAny, dataIso, nomsDies } from '../../dates'
import { useToast } from 'primevue/usetoast'
import { useConfirmaEsborrar } from '../../composables/useConfirmaEsborrar'
import { useConfirm } from 'primevue/useconfirm'
import Select from 'primevue/select'
import InputText from 'primevue/inputtext'
import DatePicker from 'primevue/datepicker'
import Message from 'primevue/message'
import Button from 'primevue/button'
import Divider from 'primevue/divider'
import Tag from 'primevue/tag'
import InputGroup from 'primevue/inputgroup'
import InputGroupAddon from 'primevue/inputgroupaddon'
import { useCursos } from './useCursos.js'
import { setLocale } from '../../i18n'

const prefixEtiquetes = useId()

const toast = useToast()
const { t, locale } = useI18n()
const confirmaEsborrar = useConfirmaEsborrar()
const confirm = useConfirm()

const props = defineProps({
  currentRole: {
    type: String,
    default: null
  }
})

const emit = defineEmits(['update:dirty', 'xml-importat'])

const loading = ref(false)
const xmlVersionsLoading = ref(false)
const xmlVersions = ref([])
// La primera versió de l'horari que encara no és vigent (pujada amb data futura)
const horariFutur = computed(() => {
  const avui = dataIso(new Date())
  return [...xmlVersions.value].filter(v => v.data_inici > avui)
    .sort((a, b) => a.data_inici.localeCompare(b.data_inici))[0] || null
})
const desant = ref(false)
const settingsOriginal = ref(null)
const settings = ref({
  institucio: null,
  idioma: 'ca',
  xml_horari_path: '',
  ultim_professor_subs: '',
  institucio_display_name: '',
  logo_path: '',
  te_logo: false
})

// La instància de demostració és pública i compartida: qualsevol pot entrar-hi
// amb les credencials del README i veure el que hi hagi.
const esDemo = computed(() => settings.value.institucio === 'demo')

const idiomes = ref([])
const professorsAll = ref([])

const logoUrl = ref('')
let logoObjectUrl = ''
const logoNom = ref('')

const canManageUsers = computed(() => ['admin', 'super_admin'].includes(props.currentRole || ''))
const isSuperAdmin = computed(() => props.currentRole === 'super_admin')

// Els professors venen en ordre de l'XML (el mateix que fa servir el límit) i
// amb el nom cru: els espais inicials (secundària vs primària a FET) es mostren
// com a sagnat visible (nbsp, perquè l'HTML no col·lapsi), però el valor desat
// és sempre el nom net.
const indentaEspaisInicials = (prof) => {
  const nLead = prof.nom_cru.length - prof.nom_cru.trimStart().length
  return '\u00A0'.repeat(nLead) + prof.nom
}

const ultimProfessorOptions = computed(() => ([
  { label: t('common.all'), value: '' },
  ...professorsAll.value.map((prof) => ({ label: indentaEspaisInicials(prof), value: prof.nom }))
]))

// Cursos: estat compartit (avisos XML + suggeriment de curs futur).
const {
  avisosXml,
  parseIsoDate,
  formatIsoDate,
  carregarCursos,
  carregarAvisosXml,
  cursFuturSuggerit,
} = useCursos()

// Data de vigència del pròxim XML que es pugi (null = avui)
const xmlVigentDesDe = ref(null)
const avisosPujada = ref(null)
const avisosPujadaPerDia = computed(() => {
  const dies = {}
  for (const avis of avisosPujada.value?.avisos || []) (dies[avis.data] ||= []).push(avis)
  return dies
})

const getSettingsSnapshot = () => JSON.stringify({
  institucio: settings.value.institucio || '',
  institucio_display_name: settings.value.institucio_display_name || '',
  idioma: settings.value.idioma || '',
  xml_horari_path: settings.value.xml_horari_path || '',
  ultim_professor_subs: settings.value.ultim_professor_subs || '',
  logo_path: settings.value.logo_path || ''
})

const teCanvis = computed(() => {
  if (!settingsOriginal.value) return false
  return getSettingsSnapshot() !== settingsOriginal.value
})

// Comunicar l'estat "hi ha canvis sense desar" al pare, que gestiona la
// confirmació de tancament del diàleg.
watch(teCanvis, (value) => emit('update:dirty', value), { immediate: true })

const actualitzarSnapshot = () => {
  settingsOriginal.value = getSettingsSnapshot()
}

const carregarSettings = async () => {
  loading.value = true
  try {
    const [
      settingsResp,
      idiomesResp,
      professorsAllResp,
      xmlVersionsResp
    ] = await Promise.all([
      apiConfiguracio.llegeix(),
      apiConfiguracio.idiomes(),
      professorsTots(ambDataTreball()),
      apiConfiguracio.versionsXml()
    ])

    settings.value = settingsResp
    if (!settings.value.institucio_display_name) {
      settings.value.institucio_display_name = settings.value.institucio || ''
    }
    // Sense logo no es demana: no en tenir és normal, no un error (404)
    if (settings.value.te_logo) {
      await carregarLogo()
    } else {
      logoUrl.value = ''
    }
    logoNom.value = settings.value.logo_path ? settings.value.logo_path.split('/').pop() : ''
    idiomes.value = idiomesResp.idiomes
    // Ordre XML + nom cru (per veure els espais); sense XML no n'hi ha cap
    professorsAll.value = professorsAllResp.professors_ordenats || []
    xmlVersions.value = xmlVersionsResp.versions || []

    if (canManageUsers.value) {
      await carregarCursos()
      await carregarAvisosXml()
    }

    actualitzarSnapshot()
  } catch (error) {
    console.error('Error carregant configuració:', error)
    avisaFallada(toast, t, error, t('config.errors.loadConfig'))
  } finally {
    loading.value = false
  }
}

const carregarXmlVersions = async () => {
  xmlVersionsLoading.value = true
  try {
    const resposta = await apiConfiguracio.versionsXml()
    xmlVersions.value = resposta.versions || []
  } catch (error) {
    console.error('Error carregant versions XML:', error)
    avisaFallada(toast, t, error, t('config.errors.loadXmlVersions'))
  } finally {
    xmlVersionsLoading.value = false
  }
}

const carregarLogo = async () => {
  if (logoObjectUrl) {
    URL.revokeObjectURL(logoObjectUrl)
    logoObjectUrl = ''
  }

  try {
    const blob = await apiConfiguracio.logo(Date.now())
    logoObjectUrl = URL.createObjectURL(blob)
    logoUrl.value = logoObjectUrl
  } catch (error) {
    if (error.response?.status !== 404) {
      console.error('Error carregant logo:', error)
    }
    logoUrl.value = ''
  }
}

// Les dates de fi les calcula el backend (el dia abans que comenci la següent)
const xmlVersionsDisplay = computed(() =>
  [...xmlVersions.value].sort((a, b) => (a.data_inici || '').localeCompare(b.data_inici || '')))

const desarXmlVersion = async (version) => {
  try {
    // Només l'inici: el backend torna a encadenar totes les versions
    await apiConfiguracio.editaVersioXml(version.id, {
      data_inici: version.data_inici || null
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

const eliminarXmlVersion = async (version) => {
  confirmaEsborrar({
    message: t('config.confirm.deleteXmlMessage', { path: version.path }),
    header: t('config.confirm.deleteXmlTitle'),
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: t('common.delete'),
    rejectLabel: t('common.cancel'),
    accept: async () => {
      try {
        await apiConfiguracio.esborraVersioXml(version.id)
        toast.add({
          severity: 'success',
          summary: t('common.deleted'),
          detail: t('config.system.xmlDeleted'),
          life: 2500
        })
        await carregarXmlVersions()
      } catch (error) {
        console.error('Error eliminant versió XML:', error)
        avisaFallada(toast, t, error, detallDError(error) || t('config.errors.deleteXmlVersion'))
      }
    }
  })
}

const pujarLogo = async (event) => {
  const file = event.target.files[0]
  if (!file) return

  const formData = new FormData()
  formData.append('file', file)

  try {
    const resposta = await apiConfiguracio.pujaLogo(formData)
    settings.value.logo_path = resposta.path
    settings.value.te_logo = true
    logoNom.value = resposta.filename
    await carregarLogo()
    actualitzarSnapshot()
    toast.add({
      severity: 'success',
      summary: t('config.system.logoUploaded'),
      detail: resposta.message,
      life: 3000
    })
  } catch (error) {
    console.error('Error pujant logo:', error)
    avisaFallada(toast, t, error, detallDError(error) || t('config.errors.uploadLogo'))
  } finally {
    event.target.value = ''
  }
}

const desar = async () => {
  desant.value = true
  try {
    const resposta = await apiConfiguracio.desa({
      institucio: settings.value.institucio,
      ...(isSuperAdmin.value ? { institucio_display_name: settings.value.institucio_display_name } : {}),
      idioma: settings.value.idioma,
      // '' = "Tots" (el backend l'accepta i esborra el límit); no enviem null,
      // que el backend interpreta com "no modificar".
      ultim_professor_subs: settings.value.ultim_professor_subs || ''
    })

    toast.add({
      severity: 'success',
      summary: t('common.saved'),
      detail: resposta.message,
      life: 3000
    })

    actualitzarSnapshot()
    setLocale(settings.value.idioma)
    // Mantindre obert: permet continuar configurant
  } catch (error) {
    console.error('Error desant configuració:', error)
    avisaFallada(toast, t, error, detallDError(error) || t('config.errors.saveConfig'))
  } finally {
    desant.value = false
  }
}

// El que el backend pregunta abans de desar l'XML (horari/services._comprova_horari):
// el primer avís i la resta a `seguents`, tots en una sola pregunta
const AVISOS_A_CONFIRMAR = ['xml_dies_que_falten', 'xml_dies_per_ordre', 'xml_sense_ultim_professor']
const textAvisXml = ({ codi, params }) => t(`config.system.${codi}`, {
  ...params,
  dies: nomsDies(params?.dies, locale.value),
})

const enviaXml = async (event, confirma) => {
  const input = event.target
  const file = input.files[0]
  if (!file) return

  try {
    const formData = new FormData()
    formData.append('file', file)
    // Si no s'indica, el backend l'aplica des d'avui
    if (xmlVigentDesDe.value) {
      formData.append('data_inici', formatIsoDate(xmlVigentDesDe.value))
    }
    if (confirma) formData.append('confirma', 'true')

    toast.add({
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
      settings.value.xml_horari_path = resposta.path
      actualitzarSnapshot()
    }

    toast.add({
      severity: 'success',
      summary: t('common.uploaded'),
      detail: resposta.vigent_avui === false
        ? t('config.system.xmlScheduled', { data: resposta.data_inici })
        : resposta.message,
      life: 4000
    })

    // Refrescar versions i avisos (pujar un XML pot resoldre una desincronització)
    await carregarXmlVersions()
    await carregarAvisosXml()
    xmlVigentDesDe.value = null
    input.value = ''

    // Si el nou horari ja és vigent, la resta de l'aplicació (professors,
    // hores, substitucions...) s'ha de tornar a carregar amb ell.
    if (resposta.vigent_avui !== false) {
      emit('xml-importat')
    }
  } catch (error) {
    const cos = error?.response?.data
    if (!confirma && AVISOS_A_CONFIRMAR.includes(cos?.codi)) {
      // No s'ha desat res: es pregunta i, si l'accepten, es torna a enviar igual amb `confirma`
      // L'event es conserva per tornar a enviar el mateix fitxer; el selector
      // es buida en tancar el diàleg de qualsevol manera (també Esc o la creu)
      const reenviament = { target: { files: [file], value: '' } }
      confirm.require({
        icon: 'pi pi-exclamation-triangle',
        header: t('config.system.xmlRevisioTitol'),
        message: [cos, ...(cos.params?.seguents || [])].map(textAvisXml).join(' '),
        acceptLabel: t('config.system.xmlPujaIgualment'),
        rejectLabel: t('common.cancel'),
        accept: () => enviaXml(reenviament, true),
        onHide: () => { input.value = '' }
      })
      return
    }
    console.error('Error pujant XML:', error)
    input.value = ''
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

const pujarXML = (event) => enviaXml(event, false)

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
      for (const a of absencies) await apiAbsencies.edita(a.id, { data_final: a.data_final_nova })
      avisosPujada.value = { ...avisosPujada.value, absencies_a_tancar: [] }
      toast.add({ severity: 'success', summary: t('common.saved'), detail: t('config.system.xmlAbsTancades', { n: absencies.length }, absencies.length), life: 4000 })
    }
  })
}

onMounted(() => {
  carregarSettings()
})
</script>

<style scoped src="./configComu.css"></style>

<style scoped>
.xml-avis-pujada { overflow-wrap: anywhere; }
.xml-avis-pujada summary { cursor: pointer; }
.xml-avis-pujada section { margin-top: var(--espai-3); }
.xml-avis-pujada ul { padding-left: var(--espai-5); }

.loading {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 3rem var(--espai-7);
  text-align: center;
  gap: var(--espai-4);
  color: var(--principal-500);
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

.date-inline-label {
  font-size: var(--lletra-xs);
  color: var(--text-color-secondary);
  white-space: nowrap;
  line-height: 1;
}

.xml-date {
  max-width: 150px;
}

/* Data de vigència del pròxim XML a pujar (preparar curs futur) */
.xml-vigencia {
  display: flex;
  align-items: center;
  gap: var(--espai-2);
  flex-wrap: wrap;
  margin-top: var(--espai-2);
}

/* Avís: un curs arrencaria amb l'horari del curs anterior */
.xml-avis-desync {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  margin-top: 0.6rem;
  padding: 0.6rem var(--espai-3);
  border: 1px solid #fcd34d;
  border-left: 4px solid var(--avis-500);
  border-radius: var(--radi-petit);
  background: var(--avis-50);
  color: #78350f;
  font-size: var(--lletra-sm);
}

.xml-avis-desync .pi {
  color: var(--avis-600);
  font-size: var(--lletra-subtitol);
}

.xml-avis-text {
  flex: 1;
  line-height: 1.35;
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
  .date-inline-label {
    line-height: 1.2;
  }
  .xml-date {
    max-width: 100%;
    width: 100%;
  }
}

.config-save-actions {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: var(--espai-3);
  padding-top: var(--espai-3);
  border-top: 1px solid var(--border-color);
}

.logo-preview {
  margin-top: var(--espai-3);
  display: flex;
  align-items: center;
}

.logo-preview img {
  max-height: 64px;
  max-width: 220px;
  border: 1px solid var(--border-color);
  background: var(--blanc);
  border-radius: var(--radi-control);
  padding: var(--espai-1) var(--espai-2);
}

:deep(.logo-field.p-inputtext),
:deep(.logo-field.p-select) {
  height: 2.4rem;
  min-height: 2.4rem;
  max-height: 2.4rem;
}

:deep(.logo-field.p-inputtext) {
  padding: 0.65rem var(--espai-3);
}

:deep(.logo-field.p-select .p-select-label) {
  padding: 0.65rem var(--espai-3);
  line-height: 1.4rem;
}

:deep(.uniform-inputgroup .p-inputtext),
:deep(.uniform-inputgroup .p-button) {
  height: 2.4rem;
}

:deep(.uniform-inputgroup .p-button) {
  padding: 0;
  width: 2.4rem;
}
</style>
