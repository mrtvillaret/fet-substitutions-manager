<template>
  <Dialog
    class="dialog-stable-height"
    :visible="visible"
    @update:visible="handleVisibleChange"
    :modal="true"
    :style="{ width: '900px', maxHeight: '90vh' }"
    :closable="true"
    aria-labelledby="titol-configuracio"
  >
    <template #header>
      <span id="titol-configuracio" class="p-dialog-title"><i class="pi pi-cog icona-text icona-titol" aria-hidden="true"></i>{{ $t('config.title') }}</span>
    </template>
    <div class="config-container">
      <Tabs :value="0" class="app-tabview app-tabview--dialog">
        <TabList>
          <Tab :value="0">
            <span class="tab-header-lines">
              <span>{{ $t('config.tabs.systemLine1') }}</span>
              <span>{{ $t('config.tabs.systemLine2') }}</span>
            </span>
          </Tab>
          <Tab :value="1">
            <span class="tab-header-lines">
              <span>{{ $t('config.tabs.groupsLine1') }}</span>
              <span>{{ $t('config.tabs.groupsLine2') }}</span>
            </span>
          </Tab>
          <Tab :value="2">
            <span class="tab-header-lines">
              <span>{{ $t('config.tabs.leaveLine1') }}</span>
              <span>{{ $t('config.tabs.leaveLine2') }}</span>
            </span>
          </Tab>
          <Tab :value="3">
            <span class="tab-header-lines">
              <span>{{ $t('config.tabs.prioritiesLine1') }}</span>
              <span>&nbsp;</span>
            </span>
          </Tab>
          <Tab v-if="canManageUsers" :value="4">
            <span class="tab-header-lines">
              <span>{{ $t('config.tabs.coursesLine1') }}</span>
              <span>&nbsp;</span>
            </span>
          </Tab>
          <Tab v-if="canManageUsers" :value="5">
            <span class="tab-header-lines">
              <span>{{ $t('config.tabs.dataLine1') }}</span>
              <span>{{ $t('config.tabs.dataLine2') }}</span>
            </span>
          </Tab>
          <Tab v-if="canManageUsers" :value="6">
            <span class="tab-header-lines">
              <span>{{ $t('config.tabs.usersLine1') }}</span>
              <span>&nbsp;</span>
            </span>
          </Tab>
          <Tab v-if="isSuperAdmin" :value="7">
            <span class="tab-header-lines">
              <span>{{ $t('config.tabs.institutionsLine1') }}</span>
              <span>&nbsp;</span>
            </span>
          </Tab>
        </TabList>
        <TabPanels>
          <!-- TAB 1: SISTEMA I FITXERS -->
          <TabPanel :value="0">
            <SystemTab :current-role="currentRole" @update:dirty="systemDirty = $event" @xml-importat="emit('xml-importat')" />
          </TabPanel>
          <!-- TAB 2: GRUPS I ABREVIATURES -->
          <TabPanel :value="1">
            <GrupsTab />
          </TabPanel>
          <!-- TAB 3: PROFESSORS DE BAIXA -->
          <TabPanel :value="2">
            <BaixesTab />
          </TabPanel>
          <!-- TAB 4: PRIORITATS -->
          <TabPanel :value="3">
            <PrioritatsTab @update:dirty="prioritatsDirty = $event" />
          </TabPanel>
          <!-- TAB 5: CURSOS -->
          <TabPanel v-if="canManageUsers" :value="4">
            <CursosTab @cursos-canviats="emit('cursos-canviats')" />
          </TabPanel>
          <!-- TAB: GOVERNANÇA DE DADES (RGPD) -->
          <TabPanel v-if="canManageUsers" :value="5">
            <GestioDadesTab />
          </TabPanel>
          <!-- TAB 6: USUARIS -->
          <TabPanel v-if="canManageUsers" :value="6">
            <UsuarisTab :current-role="currentRole" :current-institucio="currentInstitucio" :current-username="currentUsername" />
          </TabPanel>
          <!-- TAB 6: INSTITUCIONS (SUPER ADMIN) -->
          <TabPanel v-if="isSuperAdmin" :value="7">
            <InstitucionsTab />
          </TabPanel>
        </TabPanels>
      </Tabs>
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
</template>

<script setup>
import { ref, computed } from 'vue'
import { useConfirmaSortida, useAvisTancarPestanya } from '../composables/useConfirmaSortida'
import Dialog from 'primevue/dialog'
import Button from 'primevue/button'
import Tabs from 'primevue/tabs'
import TabList from 'primevue/tablist'
import Tab from 'primevue/tab'
import TabPanels from 'primevue/tabpanels'
import TabPanel from 'primevue/tabpanel'
import SystemTab from './config/SystemTab.vue'
import GrupsTab from './config/GrupsTab.vue'
import BaixesTab from './config/BaixesTab.vue'
import PrioritatsTab from './config/PrioritatsTab.vue'
import CursosTab from './config/CursosTab.vue'
import GestioDadesTab from './config/GestioDadesTab.vue'
import UsuarisTab from './config/UsuarisTab.vue'
import InstitucionsTab from './config/InstitucionsTab.vue'


const props = defineProps({
  visible: {
    type: Boolean,
    required: true
  },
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

const emit = defineEmits(['update:visible', 'cursos-canviats', 'xml-importat'])

const canManageUsers = computed(() => ['admin', 'super_admin'].includes(props.currentRole || ''))
const isSuperAdmin = computed(() => props.currentRole === 'super_admin')

// Canvis sense desar a Sistema o a Prioritats: es pregunta abans de tancar el diàleg
const systemDirty = ref(false)
const prioritatsDirty = ref(false)

const confirmaSortida = useConfirmaSortida()
const teCanvis = computed(() => props.visible && (systemDirty.value || prioritatsDirty.value))
useAvisTancarPestanya(() => teCanvis.value)

const handleVisibleChange = async (newVal) => {
  if (newVal) {
    emit('update:visible', true)
    return
  }
  if (await confirmaSortida(teCanvis.value)) emit('update:visible', false)
}

const tancar = () => {
  handleVisibleChange(false)
}

// App.vue: «Enrere» amb canvis sense desar pregunta com el botó de tancar
defineExpose({ teCanvis, tanca: tancar })
</script>

<style scoped>
.config-container {
  padding: var(--espai-3) var(--espai-3) var(--espai-2);
}

.tab-header-lines {
  display: inline-flex;
  flex-direction: column;
  justify-content: center;
  line-height: 1.08;
}

.tab-header-lines span {
  display: block;
  white-space: nowrap;
}
</style>
