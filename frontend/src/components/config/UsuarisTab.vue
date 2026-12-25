<template>
  <div class="tab-content">
    <div class="toolbar" style="margin-bottom: 0.75rem;">
      <span>{{ $t('config.users.title') }}</span>
      <div class="user-tools">
        <Select :aria-label="$t('config.users.filterInstitution')" :labelId="prefixEtiquetes + '-camp-1'"
          v-if="props.currentRole === 'super_admin'"
          v-model="userInstitutionFilter"
          :options="userInstitutionOptions"
          optionLabel="label"
          optionValue="value"
          :placeholder="$t('config.users.filterInstitution')"
          class="p-inputtext-sm"
        />
        <Button
          :icon="userSortAsc ? 'pi pi-sort-alpha-down' : 'pi pi-sort-alpha-up'"
          class="p-button-sm p-button-text"
          v-tooltip.top="$t('config.users.sort')" :aria-label="$t('config.users.sort')"
          @click="toggleUserSort"
        />
        <Button
          icon="pi pi-plus"
          class="p-button-sm"
          :label="$t('config.users.add')"
          iconPos="left"
          @click="obrirNouUsuari"
        />
      </div>
    </div>

    <DataTable
      :value="usersFiltered"
      dataKey="id"
      :loading="usersLoading"
      class="p-datatable-sm"
    >
      <Column field="username" :header="$t('config.users.username')" />
      <Column field="role" :header="$t('config.users.role')" style="min-width: 7.5rem">
        <template #body="{ data }">{{ $t(`common.roles.${data.role}`) }}</template>
      </Column>
      <Column v-if="props.currentRole === 'super_admin'" :header="$t('config.users.institucio')">
        <template #body="{ data }">
          {{ data.institucio_display_name || data.institucio }}
        </template>
      </Column>
      <Column :header="$t('config.users.active')">
        <template #body="{ data }">
          {{ data.active ? $t('config.users.activeYes') : $t('config.users.activeNo') }}
        </template>
      </Column>
      <Column :header="$t('common.actions')">
        <template #body="{ data }">
          <div class="table-actions">
            <Button
              icon="pi pi-pencil"
              class="p-button-text p-button-sm"
              :disabled="data.role === 'super_admin'"
              v-tooltip.top="data.role === 'super_admin' ? $t('config.users.superAdminLocked') : $t('common.edit')" :aria-label="$t('common.edit')"
              @click="editarUsuari(data)"
            />
            <Button
              icon="pi pi-ban"
              class="p-button-text p-button-sm p-button-danger"
              v-tooltip.top="$t('config.users.deactivateTitle')" :aria-label="$t('config.users.deactivateTitle')"
              @click="desactivarUsuari(data)"
            />
            <Button
              v-if="isSuperAdmin"
              icon="pi pi-trash"
              class="p-button-text p-button-sm p-button-danger"
              v-tooltip.top="$t('config.users.deleteTitle')" :aria-label="$t('config.users.deleteTitle')"
              @click="eliminarUsuari(data)"
            />
          </div>
        </template>
      </Column>
    </DataTable>

    <!-- Diàleg crear/editar usuari -->
    <Dialog
      v-model:visible="mostrarDialogUsuari"
      aria-labelledby="titol-usuari"
      :modal="true"
      :style="{ width: '480px' }"
      :contentStyle="{ padding: '1rem 1.25rem' }"
      class="user-dialog"
      :key="userDialogKey"
    >
      <template #header>
        <span class="dialog-header">
          <i
            :class="usuariEditant ? 'pi pi-user-edit' : 'pi pi-user-plus'"
            aria-hidden="true"
          ></i>
          <span id="titol-usuari">{{ usuariEditant ? $t('config.users.editTitle') : $t('config.users.addTitle') }}</span>
        </span>
      </template>
      <Fluid>
        <div class="field">
          <label :for="prefixEtiquetes + '-camp-2'">{{ $t('config.users.username') }}</label>
          <InputText :id="prefixEtiquetes + '-camp-2'" v-model="usuariForm.username" autocomplete="new-username" name="new-username" />
        </div>
        <p v-if="editantASiMateix" class="field">{{ $t('config.users.ownPasswordInProfile') }}</p>
        <div v-else class="field">
          <label :for="prefixEtiquetes + '-camp-3'">{{ $t('config.users.password') }}</label>
          <CampContrasenya :inputId="prefixEtiquetes + '-camp-3'"
            v-model="usuariForm.password"
            :placeholder="usuariEditant ? $t('config.users.passwordOptional') : ''"
            class="w-full"
            :inputProps="{ autocomplete: 'new-password', name: 'new-password' }"
          />
        </div>
        <div class="field">
          <label :for="prefixEtiquetes + '-camp-4'">{{ $t('config.users.role') }}</label>
          <Select :aria-label="$t('config.users.role')" :labelId="prefixEtiquetes + '-camp-4'"
            v-model="usuariForm.role"
            :options="roleOptions"
            optionLabel="label"
            optionValue="value"
            class="w-full user-role-dropdown"
          />
        </div>
        <div v-if="props.currentRole === 'super_admin'" class="field">
          <label :for="prefixEtiquetes + '-camp-5'">{{ $t('config.users.institucio') }}</label>
          <Select :aria-label="$t('config.users.institucio')" :labelId="prefixEtiquetes + '-camp-5'"
            v-model="usuariForm.institucio"
            :options="institucionsOptions"
            optionLabel="label"
            optionValue="value"
            class="w-full"
          />
        </div>
        <div class="field checkbox-field">
          <Checkbox :aria-label="$t('config.users.active')" v-model="usuariForm.active" binary />
          <span>{{ $t('config.users.active') }}</span>
        </div>
      </Fluid>

      <template #footer>
        <Button :label="$t('common.cancel')" class="p-button-text" @click="tancarDialogUsuari" />
        <Button
          :label="$t('common.save')"
          class="p-button-success"
          :disabled="!usuariForm.username || (!usuariEditant && !usuariForm.password)"
          @click="desarUsuari"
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
import * as apiCentres from '../../api/centres'
import * as apiUsuaris from '../../api/usuaris'
import { useToast } from 'primevue/usetoast'
import { useConfirmaEsborrar } from '../../composables/useConfirmaEsborrar'
import Dialog from 'primevue/dialog'
import Select from 'primevue/select'
import InputText from 'primevue/inputtext'
import CampContrasenya from '../CampContrasenya.vue'
import Button from 'primevue/button'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import Checkbox from 'primevue/checkbox'
import Fluid from 'primevue/fluid'

const prefixEtiquetes = useId()

const toast = useToast()
const { t, locale } = useI18n()
const confirmaEsborrar = useConfirmaEsborrar()

const props = defineProps({
  currentRole: {
    type: String,
    default: null
  },
  currentInstitucio: {
    type: String,
    default: null
  },
  currentUsername: {
    type: String,
    default: null
  }
})

const institucions = ref([])
const users = ref([])
const userInstitutionFilter = ref('')
const userSortAsc = ref(true)
const usersLoading = ref(false)
const mostrarDialogUsuari = ref(false)
const usuariEditant = ref(null)
const userDialogKey = ref(0)
const usuariForm = ref({
  id: null,
  username: '',
  password: '',
  role: 'user',
  institucio: '',
  active: true
})

const isSuperAdmin = computed(() => props.currentRole === 'super_admin')
// La contrasenya pròpia es canvia des del Perfil, que demana l'actual (el backend no l'accepta aquí)
const editantASiMateix = computed(() => usuariEditant.value?.username === props.currentUsername)
const institucionsOptions = computed(() => (
  institucions.value
    .filter((inst) => inst.active !== false)
    .map((inst) => ({
      label: inst.display_name || inst.slug,
      value: inst.slug
    }))
))
const userInstitutionOptions = computed(() => ([
  { label: t('common.all'), value: '' },
  ...institucionsOptions.value
]))
const usersFiltered = computed(() => {
  const baseList = users.value
  const filteredList = (props.currentRole === 'super_admin' && userInstitutionFilter.value)
    ? baseList.filter((user) => user.institucio === userInstitutionFilter.value)
    : baseList
  return filteredList.sort((a, b) => {
  const cmp = (a.username || '').localeCompare(
    b.username || '',
    locale.value || 'ca',
    { sensitivity: 'base' }
  )
    return userSortAsc.value ? cmp : -cmp
  })
})
const roleOptions = computed(() => {
  if (props.currentRole === 'super_admin') {
    return [
      { label: t('common.roles.super_admin'), value: 'super_admin' },
      { label: t('common.roles.admin'), value: 'admin' },
      { label: t('common.roles.user'), value: 'user' }
    ]
  }
  return [
    { label: t('common.roles.admin'), value: 'admin' },
    { label: t('common.roles.user'), value: 'user' }
  ]
})

const carregarInstitucions = async () => {
  const resp = await apiCentres.llista()
  institucions.value = resp.data.institucions || []
}

const carregarUsuaris = async () => {
  usersLoading.value = true
  try {
    const response = await apiUsuaris.llista()
    users.value = response.data || []
  } catch (error) {
    console.error('Error carregant usuaris:', error)
    avisaFallada(toast, t, error, t('config.users.loadError'))
  } finally {
    usersLoading.value = false
  }
}

const toggleUserSort = () => {
  userSortAsc.value = !userSortAsc.value
}

const resetUsuariForm = () => {
  const fallbackInstitucio = institucionsOptions.value[0]?.value || ''
  usuariForm.value = {
    id: null,
    username: '',
    password: '',
    role: 'user',
    institucio: props.currentInstitucio || fallbackInstitucio,
    active: true
  }
}

const obrirNouUsuari = () => {
  resetUsuariForm()
  usuariEditant.value = null
  userDialogKey.value += 1
  mostrarDialogUsuari.value = true
}

const editarUsuari = (user) => {
  if (user.role === 'super_admin') {
    toast.add({
      severity: 'warn',
      summary: t('common.warning'),
      detail: t('config.users.superAdminLocked'),
      life: 3000
    })
    return
  }
  usuariEditant.value = user
  usuariForm.value = {
    id: user.id,
    username: user.username,
    password: '',
    role: user.role,
    institucio: user.institucio,
    active: user.active
  }
  mostrarDialogUsuari.value = true
}

const tancarDialogUsuari = () => {
  mostrarDialogUsuari.value = false
  resetUsuariForm()
}

const desarUsuari = async () => {
  try {
    if (usuariEditant.value) {
      const payload = {
        username: usuariForm.value.username,
        role: usuariForm.value.role,
        active: usuariForm.value.active
      }
      if (props.currentRole === 'super_admin') {
        payload.institucio = usuariForm.value.institucio
      }
      if (usuariForm.value.password) {
        payload.password = usuariForm.value.password
      }
      await apiUsuaris.edita(usuariForm.value.id, payload)
    } else {
      const payload = {
        username: usuariForm.value.username,
        password: usuariForm.value.password,
        role: usuariForm.value.role
      }
      if (props.currentRole === 'super_admin') {
        payload.institucio = usuariForm.value.institucio
      }
      await apiUsuaris.crea(payload)
    }
    toast.add({
      severity: 'success',
      summary: t('common.saved'),
      detail: t('config.users.saved'),
      life: 2500
    })
    mostrarDialogUsuari.value = false
    await carregarUsuaris()
    resetUsuariForm()
  } catch (error) {
    console.error('Error desant usuari:', error)
    avisaFallada(toast, t, error, detallDError(error) || t('config.users.saveError'))
  }
}

const desactivarUsuari = (user) => {
  confirmaEsborrar({
    message: t('config.users.deactivateConfirm', { username: user.username }),
    header: t('config.users.deactivateTitle'),
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: t('config.users.deactivateAction'),
    rejectLabel: t('common.cancel'),
    accept: async () => {
      try {
        await apiUsuaris.desactiva(user.id)
        toast.add({
          severity: 'success',
          summary: t('common.deleted'),
          detail: t('config.users.deactivated'),
          life: 2500
        })
        await carregarUsuaris()
      } catch (error) {
        console.error('Error desactivant usuari:', error)
        avisaFallada(toast, t, error, detallDError(error) || t('config.users.deleteError'))
      }
    }
  })
}

const eliminarUsuari = (user) => {
  confirmaEsborrar({
    message: t('config.users.deleteConfirm', { username: user.username }),
    header: t('config.users.deleteTitle'),
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: t('common.delete'),
    rejectLabel: t('common.cancel'),
    accept: async () => {
      try {
        await apiUsuaris.esborra(user.id)
        toast.add({
          severity: 'success',
          summary: t('common.deleted'),
          detail: t('config.users.deleted'),
          life: 2500
        })
        await carregarUsuaris()
      } catch (error) {
        console.error('Error eliminant usuari:', error)
        avisaFallada(toast, t, error, detallDError(error) || t('config.users.deleteError'))
      }
    }
  })
}

onMounted(() => {
  carregarInstitucions()
  carregarUsuaris()
})
</script>

<style scoped src="./configComu.css"></style>

<style scoped>

.user-tools {
  display: inline-flex;
  align-items: center;
  gap: var(--espai-2);
}

/* «Nou usuari» en una línia */
.user-tools :deep(.p-button) {
  white-space: nowrap;
  flex-shrink: 0;
}

/* Al mòbil, la taula es desplaça en lloc de deixar fora la columna d'accions */
:deep(.p-datatable-table-container) {
  overflow-x: auto;
}

.checkbox-field {
  display: flex;
  align-items: center;
  gap: var(--espai-2);
}

.user-role-dropdown {
  width: 100%;
}
@media (max-width: 720px) {
  .toolbar, .user-tools { flex-wrap: wrap; gap: var(--espai-2); min-width: 0; }
  .user-tools { width: 100%; }
  .user-tools > .p-select { flex: 1 1 100%; min-width: 0; }
}
</style>
