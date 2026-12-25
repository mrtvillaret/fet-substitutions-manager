// CampDesplegable: en tancar el desplegable, on va el focus.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { carregaComponent } from './support/carregaComponent.js'

test('CampDesplegable: tancat amb el teclat, el focus torna al botó; amb un clic fora, no (Codex, revisió 6, F4)', async () => {
  for (const [teniaElFocus, esperat] of [[true, 1], [false, 0]]) {
    const c = carregaComponent('components/vigilancies/CampDesplegable.vue', { rodaSenseCanviarValor: () => {} }, {})
    let enfocat = 0
    globalThis.document = { activeElement: {} }
    c.arrel.value = { contains: () => teniaElFocus }
    c.boto.value = { focus: () => { enfocat++ } }
    c.actiu.value = true
    await c.tanca()
    assert.equal(c.actiu.value, false)
    assert.equal(enfocat, esperat)
  }
  delete globalThis.document
})
