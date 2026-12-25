// Només a l'executable (es construeix amb VITE_PROGRAMA_LOCAL): el programa s'atura
// quan es tanca l'última pestanya (executable/gestor.py). La pestanya hi està
// connectada i, en tancar-se, s'acomiada: si només es talla (el navegador l'adorm,
// l'ordinador se suspèn), el programa continua engegat i s'hi torna a connectar.
import { ref } from 'vue'

export const PROGRAMA_LOCAL = Boolean(import.meta.env.VITE_PROGRAMA_LOCAL)
export const programaAturat = ref(false)

let canal = null
const digues = (que) => { if (canal?.readyState === WebSocket.OPEN) canal.send(que) }
const connecta = () => {
  canal = new WebSocket(`ws://${window.location.host}/pestanya`)
  canal.onopen = () => { programaAturat.value = false }
  canal.onclose = () => {
    programaAturat.value = true
    setTimeout(connecta, 2000)
  }
}

export const aturaPrograma = () => digues('atura')

if (PROGRAMA_LOCAL) {
  connecta()
  window.addEventListener('pagehide', () => digues('adeu'))
}
