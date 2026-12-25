<template>
  <div id="app">
    <Toast />

    <!-- Hi ha una versió nova al servidor (versioApp.js): cal recarregar -->
    <div v-if="versioNova" class="avis-versio" role="status">
      <span>{{ $t('app.newVersion') }}</span>
      <Button :label="$t('app.reload')" icon="pi pi-refresh" size="small" @click="recarregaPagina" />
    </div>

    <!-- Només a l'executable (programaLocal.js) -->
    <div v-if="programaAturat" class="programa-aturat" role="alertdialog" aria-labelledby="programa-aturat-titol">
      <h1 id="programa-aturat-titol">{{ $t('app.stopped.title') }}</h1>
      <p>{{ $t('app.stopped.text') }}</p>
    </div>

    <div v-if="!autenticat && !comprovantSessio" class="login-screen">
      <div class="login-card">
        <h1 class="login-title">{{ $t('app.login.title') }}</h1>
        <p class="login-subtitle">{{ $t('app.login.subtitle') }}</p>

        <form class="login-form" @submit.prevent="ferLogin">
          <div class="login-field">
            <label for="login-user">{{ $t('app.login.username') }}</label>
            <InputText
              id="login-user"
              v-model="loginUser"
              autocomplete="username"

            />
          </div>
          <div class="login-field">
            <label for="login-pass">{{ $t('app.login.password') }}</label>
            <!-- PrimeVue posa id i autocomplete al contenidor: al camp hi van per inputId i inputProps -->
            <CampContrasenya
              inputId="login-pass"
              v-model="loginPass"
              :inputProps="{ autocomplete: 'current-password' }"
            />
          </div>

          <p v-if="loginError" class="login-error" aria-hidden="true">{{ loginError }}</p>
          <!-- Per als lectors: l'error i, amb el bloqueig, només l'inici i el final de l'espera -->
          <p class="nomes-lectors" role="alert">{{ avisLogin }}</p>

          <Button
            type="submit"
            :label="$t('app.login.submit')"
            icon="pi pi-sign-in"
            :loading="loginLoading"
            :disabled="loginRetrySeconds !== null"
            class="login-submit"
          />
        </form>

        <!-- Només a la demo pública (es construeix amb VITE_DEMO_COMPTES): els comptes de prova a la vista -->
        <section v-if="comptesDemo.length" class="login-demo" :aria-label="$t('app.login.demoTitle')">
          <h2>{{ $t('app.login.demoTitle') }}</h2>
          <p v-for="[usuari, contrasenya] in comptesDemo" :key="usuari">
            {{ $t('app.login.username') }}: <code>{{ usuari }}</code> · {{ $t('app.login.password') }}: <code>{{ contrasenya }}</code>
          </p>
          <p>{{ $t('app.login.demoNote') }}</p>
        </section>
      </div>
    </div>

    <div v-else-if="autenticat">
      <!-- Canvis sense desar en tancar un diàleg o en sortir del planificador (useConfirmaSortida.js) -->
      <ConfirmDialog :group="GRUP_SORTIDA" />
      <SchedulerView
        ref="schedulerRef"
        v-if="isSchedulerRoute"
        @tornar-gestor="tornarAlGestor"
      />
      <template v-else>
      <!-- Navbar superior -->
      <header v-if="!isMobile" class="navbar">
        <div class="navbar-left">
          <div class="date-selector">
            <SelectorData v-model="dataSeleccionada" :es-avui="esAvui" @anterior="diaAnterior" @seguent="diaSeguent" @avui="anarAAvui" />
          </div>
        </div>

        <div class="navbar-center">
          <h1 class="logo"><i class="pi pi-book icona-text" aria-hidden="true"></i>{{ $t('app.title') }}</h1>
          <div class="config-info" v-if="config">
            <span><i class="pi pi-users icona-text" aria-hidden="true"></i>{{ $t('app.nav.teachers') }} {{ config.num_professors }}</span>
            <span><i class="pi pi-clock icona-text" aria-hidden="true"></i>{{ $t('app.nav.hours') }} {{ config.num_hores }}</span>
            <span
              v-if="cursos.length"
              class="curs-indicador"
              :class="{ 'curs-indicador--cap': !cursDeLaData }"
              v-tooltip.bottom="$t('app.nav.course')"
            >
              <i class="pi pi-calendar icona-text" aria-hidden="true"></i>{{ cursDeLaData ? cursDeLaData.nom : $t('app.nav.courseNone') }}
            </span>
          </div>
        </div>

        <div class="navbar-right">
          <Button
            v-for="accio in accionsBarra"
            :key="accio.text"
            :icon="accio.icona"
            class="p-button-rounded p-button-text p-button-plain"
            v-tooltip.bottom="$t(accio.text)" :aria-label="$t(accio.text)"
            @click="accio.fes"
          />
        </div>
      </header>

      <header v-else class="mobile-header">
        <div class="mobile-header-top">
          <h1 class="logo"><i class="pi pi-book icona-text" aria-hidden="true"></i>{{ $t('app.title') }}</h1>
          <Button
            icon="pi pi-bars"
            class="p-button-rounded p-button-text p-button-plain"
            v-tooltip.bottom="$t('app.nav.menu')" :aria-label="$t('app.nav.menu')"
            aria-haspopup="dialog" :aria-expanded="mostrarMenuMobil"
            @click="mostrarMenuMobil = true"
          />
        </div>
        <div class="mobile-date-row">
          <SelectorData v-model="dataSeleccionada" :es-avui="esAvui" @anterior="diaAnterior" @seguent="diaSeguent" @avui="anarAAvui" />
        </div>
      </header>

      <!-- Tabs de navegació -->
      <div v-if="!isMobile" class="tabs-container">
        <div class="tabs">
          <button
            class="tab"
            :class="{ active: tabActiu === 'substitucions' }"
            :aria-current="tabActiu === 'substitucions' ? 'page' : undefined"
            @click="canviaTab('substitucions')"
          >
            {{ $t('app.tabs.substitucions') }}
          </button>
          <button
            class="tab"
            :class="{ active: tabActiu === 'grups' }"
            :aria-current="tabActiu === 'grups' ? 'page' : undefined"
            @click="canviaTab('grups')"
          >
            {{ $t('app.tabs.grups') }}
          </button>
          <button
            class="tab"
            :class="{ active: tabActiu === 'vigilancies' }"
            :aria-current="tabActiu === 'vigilancies' ? 'page' : undefined"
            @click="canviaTab('vigilancies')"
          >
            {{ $t('app.tabs.vigilancies') }}
          </button>
        </div>
      </div>

      <!-- La demo és pública i compartida: qui hi entra ha de saber que el que
           escrigui el veuran altres visitants i que s'esborra cada nit. -->
      <div v-if="esDemo" class="demo-avis">
        <i class="pi pi-info-circle" aria-hidden="true"></i>
        <span>
          <strong>{{ $t('config.system.demoBannerTitle') }}.</strong>
          {{ $t('config.system.demoBannerText') }}
        </span>
      </div>

      <!-- Contingut -->
      <main class="main-content">
        <SubstitucionsView
          ref="substitucionsRef"
          v-if="tabActiu === 'substitucions'"
          :key="institucioKey"
          :es-admin="isAdmin"
          :es-super-admin="userProfile?.role === 'super_admin'"
          @anar-vigilancies="canviaTab('vigilancies')"
        />
        <GrupsView ref="grupsRef" v-if="tabActiu === 'grups'" :key="institucioKey" />
        <VigilanciesView v-if="tabActiu === 'vigilancies'" :key="institucioKey" @anar-substitucions="canviaTab('substitucions')" />
      </main>

      <nav v-if="isMobile" class="mobile-nav">
        <button
          class="mobile-nav-item"
          :class="{ active: tabActiu === 'substitucions' }"
          :aria-current="tabActiu === 'substitucions' ? 'page' : undefined"
          @click="canviaTab('substitucions')"
        >
          <i class="pi pi-list"></i>
          <span>{{ $t('app.tabs.substitucions') }}</span>
        </button>
        <button
          class="mobile-nav-item"
          :class="{ active: tabActiu === 'vigilancies' }"
          :aria-current="tabActiu === 'vigilancies' ? 'page' : undefined"
          @click="canviaTab('vigilancies')"
        >
          <i class="pi pi-eye"></i>
          <span>{{ $t('app.tabs.vigilancies') }}</span>
        </button>
        <button
          class="mobile-nav-item"
          :class="{ active: tabActiu === 'grups' }"
          :aria-current="tabActiu === 'grups' ? 'page' : undefined"
          @click="canviaTab('grups')"
        >
          <i class="pi pi-users"></i>
          <span>{{ $t('app.tabs.grups') }}</span>
        </button>
        <button class="mobile-nav-item" @click="obrirPdfDia">
          <i class="pi pi-file-pdf"></i>
          <span>{{ $t('app.nav.pdfToday') }}</span>
        </button>
      </nav>

      <footer class="footer">
        <p>
          {{ $t('app.footer') }} ·
          <a href="https://github.com/mrtvillaret/fet-substitutions-manager" target="_blank" rel="noopener noreferrer">{{ $t('app.footerLliure') }}</a>
        </p>
      </footer>

      <!-- Diàlegs -->
      <AssistentInicial
        v-if="mostrarAssistent"
        :es-super-admin="userProfile?.role === 'super_admin'"
        :es-demo="esDemo"
        @xml-importat="handleInstitucioCanviada"
        @tanca="tancaAssistent"
      />
      <ConfiguracioDialog
        ref="configuracioRef"
        v-model:visible="mostrarConfiguracio"
        :currentRole="userProfile?.role"
        :currentInstitucio="userProfile?.institucio"
        :currentUsername="userProfile?.username"
        @cursos-canviats="carregarCursos"
        @xml-importat="handleInstitucioCanviada"
      />
      <ConfiguracioExamensDialog ref="configuracioExamensRef" v-model:visible="mostrarConfiguracioExamens" />
      <EstadistiquesDialog
        v-model:visible="mostrarEstadistiques"
        :curs="cursDeLaData"
        :cursos="cursos"
      />
      <AjudaDialog v-model:visible="mostrarAjuda" :es-admin="isAdmin" />
      <ProfileDialog
        v-model:visible="mostrarPerfil"
        :username="userProfile?.username"
        :role="userProfile?.role"
        :institucio="userProfile?.institucio"
        @institucio-canviada="handleInstitucioCanviada"
      />

      <Dialog
        v-model:visible="mostrarMenuMobil"
        :header="$t('app.nav.menu')"
        @after-hide="executaAccioDelMenu"
        :modal="true"
        :style="{ width: '320px' }"
      >
        <div class="mobile-menu">
          <Button
            v-for="accio in accionsBarra"
            :key="accio.text"
            :icon="accio.icona"
            class="p-button-text"
            :label="$t(accio.text)"
            @click="triaDelMenu(accio.fes)"
          />
        </div>
      </Dialog>
      </template>
    </div>
  </div>
</template>

<script setup>
import { computed, provide } from 'vue'
import { PROGRAMA_LOCAL, aturaPrograma, programaAturat } from './programaLocal'
import { useI18n } from 'vue-i18n'
import Toast from 'primevue/toast'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Dialog from 'primevue/dialog'
import ConfirmDialog from 'primevue/confirmdialog'
import SubstitucionsView from './views/SubstitucionsView.vue'
import GrupsView from './views/GrupsView.vue'
import VigilanciesView from './views/VigilanciesView.vue'
import SchedulerView from './views/SchedulerView.vue'
import AssistentInicial from './components/AssistentInicial.vue'
import ConfiguracioDialog from './components/ConfiguracioDialog.vue'
import ConfiguracioExamensDialog from './components/ConfiguracioExamensDialog.vue'
import EstadistiquesDialog from './components/EstadistiquesDialog.vue'
import AjudaDialog from './components/AjudaDialog.vue'
import ProfileDialog from './components/ProfileDialog.vue'
import CampContrasenya from './components/CampContrasenya.vue'
import SelectorData from './components/SelectorData.vue'
import { useAplicacio } from './composables/useAplicacio'
import { GRUP_SORTIDA } from './composables/useConfirmaSortida'

const { t } = useI18n()
const toast = useToast()

const {
  config,
  autenticat,
  comprovantSessio,
  tabActiu,
  grupsRef,
  schedulerRef,
  configuracioRef,
  configuracioExamensRef,
  canviaTab,
  substitucionsRef,
  dataSeleccionada,
  mostrarConfiguracio,
  mostrarConfiguracioExamens,
  mostrarEstadistiques,
  mostrarAjuda,
  mostrarPerfil,
  mostrarMenuMobil,
  triaDelMenu,
  executaAccioDelMenu,
  loginUser,
  loginPass,
  loginError,
  avisLogin,
  loginLoading,
  loginRetrySeconds,
  isMobile,
  userProfile,
  institucioKey,
  isAdmin,
  esDemo,
  isSchedulerRoute,
  cursos,
  cursDeLaData,
  carregarCursos,
  handleInstitucioCanviada,
  tornarAlGestor,
  anarScheduler,
  versioNova,
  recarregaPagina,
  ferLogin,
  ferLogout,
  obrirConfiguracio,
  pujaHorari,
  mostrarAssistent,
  tancaAssistent,
  obrirConfiguracioExamens,
  obrirEstadistiques,
  obrirPerfil,
  obrirAjuda,
  obrirPdfDia,
  diaAnterior,
  diaSeguent,
  esAvui,
  anarAAvui,
} = useAplicacio({ t, toast })
provide('pujaHorari', pujaHorari) // AvisSenseHorari, a qualsevol pantalla

// Les accions de la barra i, al mòbil, del menú: les quatre primeres, només per a l'admin
const accionsBarra = computed(() => [
  ...(isAdmin.value
    ? [
        { icona: 'pi pi-cog', text: 'app.nav.settings', fes: obrirConfiguracio },
        { icona: 'pi pi-bolt', text: 'app.nav.examSettings', fes: obrirConfiguracioExamens },
        { icona: 'pi pi-calendar', text: 'app.nav.scheduler', fes: anarScheduler },
        { icona: 'pi pi-chart-bar', text: 'app.nav.stats', fes: obrirEstadistiques }
      ]
    : []),
  { icona: 'pi pi-user', text: 'app.nav.profile', fes: obrirPerfil },
  { icona: 'pi pi-question-circle', text: 'app.nav.help', fes: obrirAjuda },
  PROGRAMA_LOCAL
    ? { icona: 'pi pi-power-off', text: 'app.nav.stopProgram', fes: async () => { if (await canviaTab('substitucions')) aturaPrograma() } }
    : { icona: 'pi pi-sign-out', text: 'app.nav.logout', fes: ferLogout }
])

// «usuari:contrasenya,usuari:contrasenya»; buit fora de la demo
const comptesDemo = (import.meta.env.VITE_DEMO_COMPTES || '')
  .split(',')
  .filter(Boolean)
  .map((compte) => compte.split(':'))
</script>

<style src="./app.css"></style>
