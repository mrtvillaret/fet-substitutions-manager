<template>
  <div v-if="loading" class="loading">
    <i class="pi pi-spin pi-spinner loading-icona"></i>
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
        class="selector-amagat"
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

    <PujadaXml v-model:xml-horari-path="settings.xml_horari_path" :es-demo="esDemo"
      :recarrega-versions="() => versionsXml.carregarXmlVersions()" @xml-importat="xmlImportat" @docents-nous="docentsNous = $event" />

    <VersionsXml ref="versionsXml" v-model:versions="xmlVersions" />

    <DocentsDelGestor v-model:fora="settings.docents_fora" v-model:nous="docentsNous" :docents="professorsAll"
      @desat="emit('xml-importat')" />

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
import { avisaFallada, detallDError } from '../../api/errors.js'
import { ref, computed, watch, nextTick, onMounted, onBeforeUnmount } from 'vue'
import { useI18n } from 'vue-i18n'
import { ambDataTreball } from '../../dataTreball'
import { professorsTots } from '../../api/horari'
import * as apiConfiguracio from '../../api/configuracio'
import { useToast } from 'primevue/usetoast'
import Select from 'primevue/select'
import InputText from 'primevue/inputtext'
import Button from 'primevue/button'
import Divider from 'primevue/divider'
import Tag from 'primevue/tag'
import InputGroup from 'primevue/inputgroup'
import InputGroupAddon from 'primevue/inputgroupaddon'
import { useCursos } from './useCursos.js'
import DocentsDelGestor from './DocentsDelGestor.vue'
import { docentsDeLaResposta } from './docentsDelGestor.js'
import PujadaXml from './PujadaXml.vue'
import VersionsXml from './VersionsXml.vue'
import { fotoSistema } from './fotoSistema.js'
import { setLocale } from '../../i18n'

const toast = useToast()
const { t } = useI18n()

const props = defineProps({
  currentRole: {
    type: String,
    default: null
  }
})

const emit = defineEmits(['update:dirty', 'xml-importat'])

const loading = ref(false)
// Les versions de l'XML: es llegeixen amb la resta i les mostra (i recarrega) VersionsXml
const xmlVersions = ref([])
const versionsXml = ref(null)
const desant = ref(false)
const settingsOriginal = ref(null)
const settings = ref({
  institucio: null,
  idioma: 'ca',
  xml_horari_path: '',
  docents_fora: [],
  institucio_display_name: '',
  logo_path: '',
  te_logo: false
})

// La instància de demostració és pública i compartida: qualsevol pot entrar-hi
// amb les credencials del README i veure el que hi hagi.
const esDemo = computed(() => settings.value.institucio === 'demo')

const idiomes = ref([])
const professorsAll = ref([])
// Els de l'XML acabat de pujar que no s'havien vist mai: DocentsDelGestor pregunta si hi han de sortir
const docentsNous = ref([])

const logoUrl = ref('')
let logoObjectUrl = ''
const logoNom = ref('')

const esAdmin = computed(() => ['admin', 'super_admin'].includes(props.currentRole || ''))
const isSuperAdmin = computed(() => props.currentRole === 'super_admin')

// Cursos: estat compartit (avisos XML + suggeriment de curs futur).
const { carregarCursos, carregarAvisosXml } = useCursos()

const getSettingsSnapshot = () => fotoSistema(settings.value)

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

    // Sense nom visible desat, el backend hi posa el codi del centre
    settings.value = settingsResp
    // Sense logo no es demana: no en tenir és normal, no un error (404)
    if (settings.value.te_logo) {
      await carregarLogo()
    } else {
      logoUrl.value = ''
    }
    logoNom.value = settings.value.logo_path ? settings.value.logo_path.split('/').pop() : ''
    idiomes.value = idiomesResp.idiomes
    // Ordre XML + nom cru (per veure els espais); sense XML no n'hi ha cap
    professorsAll.value = docentsDeLaResposta(professorsAllResp)
    xmlVersions.value = xmlVersionsResp.versions || []

    if (esAdmin.value) {
      await Promise.all([carregarCursos(), carregarAvisosXml()])
    }

    actualitzarSnapshot()
  } catch (error) {
    console.error('Error carregant configuració:', error)
    avisaFallada(toast, t, error, t('config.errors.loadConfig'))
  } finally {
    loading.value = false
  }
  // Sense horari, el primer que cal és pujar-lo: el camp, a la vista
  if (settings.value.xml_missing) {
    await nextTick()
    document.getElementById('xml_path')?.scrollIntoView({ block: 'center' })
  }
}

// Un horari nou ja vigent: la llista de docents (i la resta de l'aplicació) és una altra
const xmlImportat = async () => {
  emit('xml-importat')
  try {
    professorsAll.value = docentsDeLaResposta(await professorsTots(ambDataTreball()))
  } catch (error) {
    console.error('Error carregant els docents:', error)
    avisaFallada(toast, t, error, t('config.errors.loadConfig'))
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
    toast.add({
      severity: 'success',
      summary: t('config.system.logoUploaded'),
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
    await apiConfiguracio.desa({
      ...(isSuperAdmin.value ? { institucio_display_name: settings.value.institucio_display_name } : {}),
      idioma: settings.value.idioma
    })

    toast.add({
      severity: 'success',
      summary: t('common.saved'),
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

onMounted(() => {
  carregarSettings()
})

// L'adreça del logo (un blob) s'allibera en tancar la pestanya
onBeforeUnmount(() => {
  if (logoObjectUrl) URL.revokeObjectURL(logoObjectUrl)
})
</script>

<style scoped src="./configComu.css"></style>
<style scoped src="./sistemaComu.css"></style>

<style scoped>
.loading-icona {
  font-size: var(--lletra-pagina);
}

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
</style>
