// L'ajuda: un fitxer HTML per idioma (ca.html...), l'única font del diàleg i del PDF.
// Es carrega només en obrir-la. Dins del text:
//   {{substitutions.actions.savePdf}}  el text del programa amb aquesta clau (vue-i18n)
//   data-nomes="admin"                 un grup, un tema o un tros que només veu un administrador
//   <img data-captura="absencies">     captures/<idioma>/absencies.webp; si no hi és, no surt.
//                                      Amb absencies-mobil.webp, al mòbil surt aquesta
import { finsA, TALL_MOBIL } from '../puntsDeTall.js'

const TEXTOS = import.meta.glob('./*.html', { query: '?raw', import: 'default' })
const CAPTURES = import.meta.glob('./captures/*/*.webp', { query: '?url', import: 'default', eager: true })

const escapa = (text) => text.replaceAll('&', '&amp;').replaceAll('<', '&lt;')

// [{ titol, nomesAdmin, temes: [{ id, titol, html }] }]
export async function carregaAjuda(idioma, t, esAdmin) {
  // Mentre un idioma no té text, l'anglès
  const fitxer = TEXTOS[`./${idioma}.html`] || TEXTOS['./en.html']
  const font = (await fitxer()).replace(/\{\{([\w.]+)\}\}/g, (_tot, clau) => escapa(t(clau)))
  const document = new DOMParser().parseFromString(font, 'text/html')
  if (!esAdmin) document.querySelectorAll('[data-nomes="admin"]').forEach((element) => element.remove())
  for (const imatge of document.querySelectorAll('img[data-captura]')) {
    const adreca = (variant = '') => CAPTURES[`./captures/${idioma}/${imatge.dataset.captura}${variant}.webp`]
    if (!adreca()) imatge.closest('figure').remove()
    else imatge.src = adreca()
    if (adreca('-mobil')) {
      const quadre = document.createElement('picture')
      const mobil = Object.assign(document.createElement('source'), { srcset: adreca('-mobil'), media: finsA(TALL_MOBIL) })
      imatge.replaceWith(quadre)
      quadre.append(mobil, imatge)
    }
  }
  return [...document.querySelectorAll('article')].map((grup) => ({
    titol: grup.dataset.titol,
    nomesAdmin: grup.dataset.nomes === 'admin',
    temes: [...grup.querySelectorAll('section')].map((tema) => ({
      id: tema.id, titol: tema.dataset.titol, html: tema.innerHTML
    }))
  }))
}
