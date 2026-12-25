<template>
  <Dialog
    :visible="visible"
    aria-labelledby="titol-perfil"
    @update:visible="handleVisibleChange"
    :modal="true"
    :style="{ width: '440px' }"
    :contentStyle="{ padding: '1rem 1.25rem' }"
    :closable="true"
  >
    <template #header>
      <div class="profile-header">
        <i class="pi pi-user" />
        <span id="titol-perfil">{{ $t('profile.title') }}</span>
      </div>
    </template>
    <div class="profile-form">
      <div class="profile-info">
        <span class="profile-label">{{ $t('profile.username') }}</span>
        <span class="profile-value">{{ username || '—' }}</span>
      </div>

      <div v-if="isSuperAdmin" class="field">
        <label for="institucio-select">{{ $t('profile.institution') }}</label>
        <Select :aria-label="$t('profile.institution')"
          labelId="institucio-select"
          v-model="institucioSeleccionada"
          :options="institucionsOptions"
          optionLabel="label"
          optionValue="value"

        />
        <div class="profile-actions">
          <Button
            :label="$t('profile.switchInstitution')"
            class="p-button-secondary"
            :loading="canviantInstitucio"
            :disabled="!institucioSeleccionada || institucioSeleccionada === institucio"
            @click="canviarInstitucio"
          />
        </div>
      </div>

      <div class="field">
        <label for="current-password">{{ $t('profile.currentPassword') }}</label>
        <CampContrasenya
          inputId="current-password"
          v-model="currentPassword"
          :inputProps="{ autocomplete: 'current-password', 'data-form-type': 'other', 'data-lpignore': 'true' }"
        />
      </div>

      <div class="field">
        <label for="new-password">{{ $t('profile.newPassword') }}</label>
        <CampContrasenya
          inputId="new-password"
          v-model="newPassword"
          :inputProps="{ autocomplete: 'new-password', 'data-form-type': 'other', 'data-lpignore': 'true' }"
        />
      </div>

      <div class="field">
        <label for="confirm-password">{{ $t('profile.confirmPassword') }}</label>
        <CampContrasenya
          inputId="confirm-password"
          v-model="confirmPassword"
          :inputProps="{ autocomplete: 'new-password', 'data-form-type': 'other', 'data-lpignore': 'true' }"
        />
      </div>

      <div class="field">
        <label>{{ $t('profile.otherSessions') }}</label>
        <small class="profile-help">{{ $t('profile.otherSessionsHelp') }}</small>
        <div class="profile-actions">
          <Button
            :label="$t('profile.closeOtherSessions')"
            class="p-button-secondary"
            :loading="tancantSessions"
            @click="tancarAltresSessions"
          />
        </div>
      </div>

      <p v-if="errorMessage" class="profile-error" aria-hidden="true">{{ errorMessage }}</p>
      <p v-if="successMessage" class="profile-success" aria-hidden="true">{{ successMessage }}</p>
      <!-- Regions vives (sempre hi són, fora del flux): els lectors de pantalla llegeixen els missatges -->
      <p class="nomes-lectors" role="alert">{{ errorMessage }}</p>
      <p class="nomes-lectors" role="status">{{ successMessage }}</p>
    </div>

    <template #footer>
      <Button
        :label="$t('common.cancel')"
        class="p-button-text"
        @click="handleVisibleChange(false)"
      />
      <Button
        :label="$t('common.save')"
        class="p-button-success"
        :loading="saving"
        :disabled="!canSave"
        @click="guardarPassword"
      />
    </template>
  </Dialog>
</template>

<script setup>
import { avisaError, detallDError } from '../api/errors.js'
import { ref, computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import * as apiUsuaris from '../api/usuaris'
import * as apiCentres from '../api/centres'
import Dialog from 'primevue/dialog'
import Button from 'primevue/button'
import Select from 'primevue/select'
import CampContrasenya from './CampContrasenya.vue'

const { t } = useI18n()

const props = defineProps({
  visible: {
    type: Boolean,
    required: true
  },
  username: {
    type: String,
    default: ''
  },
  role: {
    type: String,
    default: ''
  },
  institucio: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['update:visible', 'institucio-canviada'])

const currentPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const errorMessage = ref('')
const successMessage = ref('')
const saving = ref(false)
const institucions = ref([])
const institucioSeleccionada = ref('')
const canviantInstitucio = ref(false)
const tancantSessions = ref(false)

const isSuperAdmin = computed(() => props.role === 'super_admin')

const institucionsOptions = computed(() => {
  return institucions.value.map(inst => ({
    label: inst.display_name || inst.slug,
    value: inst.slug
  }))
})

const canSave = computed(() => {
  return currentPassword.value && newPassword.value && confirmPassword.value && newPassword.value === confirmPassword.value
})

const resetForm = () => {
  currentPassword.value = ''
  newPassword.value = ''
  confirmPassword.value = ''
  errorMessage.value = ''
  successMessage.value = ''
  saving.value = false
  canviantInstitucio.value = false
  tancantSessions.value = false
}

const handleVisibleChange = (value) => {
  emit('update:visible', value)
  if (!value) {
    resetForm()
  }
}

const guardarPassword = async () => {
  if (newPassword.value !== confirmPassword.value) {
    errorMessage.value = t('profile.passwordMismatch')
    return
  }

  saving.value = true
  errorMessage.value = ''
  successMessage.value = ''
  try {
    await apiUsuaris.canviaContrasenya({
      current_password: currentPassword.value,
      new_password: newPassword.value
    }, { _silent: true })
    successMessage.value = t('profile.passwordUpdated')
    currentPassword.value = ''
    newPassword.value = ''
    confirmPassword.value = ''
  } catch (error) {
    avisaError(error, () => { errorMessage.value = detallDError(error) || t('profile.passwordError') })
  } finally {
    saving.value = false
  }
}

watch(
  () => props.visible,
  (next) => {
    if (!next) {
      resetForm()
    }
    if (next && isSuperAdmin.value) {
      carregarInstitucions()
    }
  }
)

const carregarInstitucions = async () => {
  try {
    const response = await apiCentres.llista()
    institucions.value = response.data?.institucions || []
    institucioSeleccionada.value = props.institucio || response.data?.actual || ''
  } catch (error) {
    console.error('Error carregant institucions:', error)
  }
}

// Tanca la sessió a tots els altres dispositius (p.ex. un ordinador compartit
// on no es va tancar). Aquesta continua oberta.
const tancarAltresSessions = async () => {
  tancantSessions.value = true
  errorMessage.value = ''
  successMessage.value = ''
  try {
    await apiUsuaris.tancaAltresSessions(undefined, { _silent: true })
    successMessage.value = t('profile.otherSessionsClosed')
  } catch (error) {
    avisaError(error, () => { errorMessage.value = detallDError(error) || t('profile.otherSessionsError') })
  } finally {
    tancantSessions.value = false
  }
}

const canviarInstitucio = async () => {
  if (!institucioSeleccionada.value || institucioSeleccionada.value === props.institucio) {
    return
  }
  canviantInstitucio.value = true
  errorMessage.value = ''
  successMessage.value = ''
  try {
    await apiUsuaris.canviaCentre({
      institucio: institucioSeleccionada.value
    }, { _silent: true })
    successMessage.value = t('profile.institutionSwitched')
    emit('institucio-canviada')
  } catch (error) {
    avisaError(error, () => { errorMessage.value = detallDError(error) || t('profile.institutionError') })
  } finally {
    canviantInstitucio.value = false
  }
}
</script>

<style scoped>
.profile-form {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
}

.profile-form .field {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
}

.profile-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 0.4rem;
}

.profile-info {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: var(--fons-gris);
  border-radius: var(--radi-targeta);
  padding: var(--espai-2) var(--espai-3);
  font-size: var(--lletra-cos);
}

.profile-label {
  color: var(--text-color-secondary);
  font-weight: 600;
}

.profile-help {
  color: var(--text-color-secondary);
  font-size: var(--lletra-sm);
}

.profile-value {
  color: var(--text-titol);
  font-weight: 600;
}

.profile-error {
  color: var(--perill-700);
  font-size: var(--lletra-cos);
}

.profile-success {
  color: var(--exit-800);
  font-size: var(--lletra-cos);
}

:deep(.p-password) {
  width: 100%;
}

.profile-header {
  display: inline-flex;
  align-items: center;
  gap: var(--espai-2);
  font-weight: 600;
}
</style>
