import { test } from 'node:test'
import assert from 'node:assert/strict'
import { tancaUnaPerUna } from '../src/components/config/tancaUnaPerUna.js'

test('Sistema: tancar absències s\'atura al primer error i diu quines s\'han tancat', async () => {
  const fetes = []
  const tanca = async (a) => { if (a.id === 2) throw Error('xarxa'); fetes.push(a.id) }
  const absencies = [{ id: 1 }, { id: 2 }, { id: 3 }]
  const { tancades, error } = await tancaUnaPerUna(absencies, tanca)
  assert.deepEqual(tancades.map(a => a.id), [1])
  assert.equal(error.message, 'xarxa')
  assert.deepEqual(fetes, [1]) // la 3 no s'intenta: queda a la llista amb la 2
  assert.deepEqual(await tancaUnaPerUna([{ id: 1 }, { id: 3 }], tanca), { tancades: [{ id: 1 }, { id: 3 }], error: null })
})
