import { test } from 'node:test'
import assert from 'node:assert/strict'
import { provaCrides, LECTURA, amb } from './support/crides.js'
import * as api from '../src/api/estadistiques.js'

// Cada funció: [funció, mètode HTTP, arguments, URL, arguments HTTP que passen tal qual]
provaCrides([
  [api.franges, 'get', [], '/api/estadistiques/franges', LECTURA],
  [api.professor, 'get', ['A / B'], '/api/estadistiques/professor/A%20%2F%20B', LECTURA],
  [api.detallClasses, 'get', [], '/api/estadistiques/classes/detall', LECTURA]
])

test('batch: una petició amb dates i hores, resposta i errors originals', async () => {
  const params = { data_inici: '2026-01-01', data_final: '2026-12-31', hores: ['08:00'] }
  const resposta = { data: { resum: {}, professors_informe: [] } }
  const client = { get: async (...args) => {
    assert.deepEqual(args, ['/api/estadistiques/batch', { params }])
    return resposta
  } }
  assert.equal(await amb(client, api.batch, { params }), resposta)
  const error = new Error('error del lot')
  client.get = async () => { throw error }
  await assert.rejects(amb(client, api.batch, { params }), e => e === error)
})
