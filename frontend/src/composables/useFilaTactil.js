import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'

// En pantalles tàctils (sense ratolí per passar per damunt de la fila), les
// accions d'una fila surten en tocar-la (AccionsFila.vue): només les d'aquella
// fila, i en tocar-ne una altra canvien. Tocar un camp editable l'edita i no
// mostra les accions. A l'ordinador no fa res: les accions surten en passar-hi
// el ratolí (taules.css).

// El que es toca per editar, no per triar la fila
const CAMPS = 'input, textarea, select, button, a, label, .p-select, .p-checkbox, .camp-desplegable, [contenteditable]'

export function useFilaTactil() {
  const tactil = ref(false)
  // { clau, element, x }: la clau identifica la fila; l'element (el <tr>) i la x
  // del toc situen les accions
  const activa = shallowRef(null)
  let consulta = null

  const actualitza = () => {
    tactil.value = consulta.matches
    if (!tactil.value) activa.value = null
  }

  onMounted(() => {
    consulta = window.matchMedia('(hover: none)')
    actualitza()
    consulta.addEventListener('change', actualitza)
  })
  onBeforeUnmount(() => consulta?.removeEventListener('change', actualitza))

  // event: el clic (o toc) dins de la fila; clau: la de la fila tocada
  const tocaFila = (event, clau) => {
    if (!tactil.value) return
    if (event.target.closest(CAMPS)) {
      activa.value = null
      return
    }
    const element = event.target.closest('tr')
    activa.value = activa.value?.clau === clau ? null : { clau, element, x: event.clientX }
  }

  // Teclat en una pantalla tàctil: la cel·la de la fila marcada amb data-accions-fila és enfocable i
  // amb Retorn o Espai obre les mateixes accions; en tancar-les, el focus hi torna
  const teclaFila = (event, clau) => {
    if (!tactil.value || (event.key !== 'Enter' && event.key !== ' ')) return
    if (!event.target.matches?.('[data-accions-fila]')) return
    event.preventDefault()
    const r = event.target.getBoundingClientRect()
    activa.value = { clau, element: event.target.closest('tr'), x: r.left + r.width / 2, origen: event.target }
  }

  const tanca = () => {
    const origen = activa.value?.origen
    activa.value = null
    origen?.focus()
  }

  const esActiva = (clau) => activa.value?.clau === clau

  // Els gestors de tota la taula (@click i @keydown): la fila és el <tr> amb data-fila-id
  const deLaFila = (gestor) => (event) => {
    const tr = event.target.closest('tr[data-fila-id]')
    if (tr) gestor(event, tr.dataset.filaId)
  }

  return { tactil, activa, tocaFila, teclaFila, tocaTaula: deLaFila(tocaFila), teclaTaula: deLaFila(teclaFila), tanca, esActiva }
}
