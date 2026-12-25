import { createApp, watch } from 'vue'
import PrimeVue from 'primevue/config'
import { opcionsTema } from './temaPrimeVue'
import ToastService from 'primevue/toastservice'
import ConfirmationService from 'primevue/confirmationservice'
import Tooltip from 'primevue/tooltip'
import i18n, { primeLocales } from './i18n'
import { registraTraductorErrors } from './api/errors.js'
import './escUnDialeg.js'

// Ordre de les capes (el reinici, per sota del tema) abans de cap estil
import './capes.css'
import 'primeicons/primeicons.css'
// Variables de color
import './paleta.css'
import './mides.css'
// Aspecte comú de les taules de dades (Substitucions i Vigilàncies)
import './taules.css'
// Llistes d'opcions compactes per a tots els desplegables
import './desplegables.css'
import './perill.css'

import App from './App.vue'

const app = createApp(App)

app.use(PrimeVue, {
  theme: opcionsTema,
  locale: primeLocales[i18n.global.locale.value] || primeLocales.ca,
  zIndex: { modal: 1200, overlay: 1200, menu: 1200, tooltip: 1100, toast: 1300 }
})
app.use(ToastService)
app.use(ConfirmationService)
app.use(i18n)
// Els errors de domini es tradueixen a l'idioma de la pantalla (api/errors.js)
registraTraductorErrors(i18n.global)
app.directive('tooltip', Tooltip)

const DEFAULT_TOAST_LIFE = 5000
const rawToastService = app.config.globalProperties.$toast

if (rawToastService?.add) {
  const originalToastAdd = rawToastService.add.bind(rawToastService)
  rawToastService.add = (message) => {
    if (Array.isArray(message)) {
      message.forEach((msg) => rawToastService.add(msg))
      return
    }
    const msg = { ...(message || {}) }
    if (msg.sticky !== true && typeof msg.life !== 'number') {
      msg.life = DEFAULT_TOAST_LIFE
    }
    originalToastAdd(msg)
  }
}

watch(i18n.global.locale, (nextLocale) => {
  const primevue = app.config.globalProperties.$primevue
  if (primevue?.config) {
    primevue.config.locale = primeLocales[nextLocale] || primeLocales.ca
  }
})

app.mount('#app')
