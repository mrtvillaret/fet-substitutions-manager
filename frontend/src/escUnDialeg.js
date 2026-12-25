// Esc tanca només el diàleg de dalt de tot. A PrimeVue, cada diàleg obert escolta la tecla pel
// seu compte: amb un formulari dins de Configuració, es tancaven tots dos de cop.
import Dialog from 'primevue/dialog'

const capa = (mascara) => Number(mascara?.style.zIndex) || 0
const { onKeyDown } = Dialog.methods

Dialog.methods.onKeyDown = function (event) {
  const nHiHaUnASobre = [...document.querySelectorAll('.p-dialog-mask')].some((mascara) => capa(mascara) > capa(this.mask))
  if (event.code !== 'Escape' || !nHiHaUnASobre) onKeyDown.call(this, event)
}
