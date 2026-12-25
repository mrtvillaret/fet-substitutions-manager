// Pantalles tàctils: les accions d'una fila (useFilaTactil).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { ref, shallowRef } from 'vue'
import { carregaBlocVista } from './support/carregaBlocVista.js'

function prepara(tactil) {
  const window = { matchMedia: () => ({ matches: tactil, addEventListener() {}, removeEventListener() {} }) }
  return carregaBlocVista('useFilaTactil', { dependents: {}, ref, shallowRef, onMounted: (f) => f(), onBeforeUnmount() {}, window })
}
const cella = () => {
  const c = { enfocada: 0, matches: (s) => s === '[data-accions-fila]', closest: () => 'tr', getBoundingClientRect: () => ({ left: 10, width: 20 }), focus() { c.enfocada++ } }
  return c
}

test('fila tàctil: la cel·la marcada obre les accions amb Retorn o Espai, i en tancar el focus hi torna (Codex, revisió 6, F3)', () => {
  const p = prepara(true)
  const c = cella()
  let evitat = 0
  p.teclaFila({ key: 'Enter', target: c, preventDefault: () => { evitat++ } }, '7')
  assert.equal(p.esActiva('7'), true)
  assert.deepEqual([p.activa.value.element, p.activa.value.x, evitat], ['tr', 20, 1])
  p.tanca()
  assert.equal(p.esActiva('7'), false)
  assert.equal(c.enfocada, 1)
  p.teclaFila({ key: ' ', target: c, preventDefault() {} }, '8')
  assert.equal(p.esActiva('8'), true)
})

test('fila tàctil: a l’ordinador, o amb una altra tecla o una altra cel·la, no fa res (Codex, revisió 6, F3)', () => {
  const amb = (tactil, key, target) => { const p = prepara(tactil); p.teclaFila({ key, target, preventDefault() {} }, '7'); return p.esActiva('7') }
  assert.equal(amb(false, 'Enter', cella()), false)
  assert.equal(amb(true, 'Tab', cella()), false)
  assert.equal(amb(true, 'Enter', { ...cella(), matches: () => false }), false)
})
