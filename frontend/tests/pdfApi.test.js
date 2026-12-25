import { test } from 'node:test'
import assert from 'node:assert/strict'
import { provaCrides, COS, LECTURA, amb } from './support/crides.js'
import * as api from '../src/api/pdf.js'

for (const [funcio, args, url] of [
  ['complet', ['2026-11-03'], '/api/pdf/complete/2026-11-03'],
  ['vigilanciesDelDia', ['2026-11-03'], '/api/pdf/vigilancies/2026-11-03'],
  ['vigilanciesInterval', [], '/api/pdf/vigilancies/interval'],
  ['informeDireccio', [], '/api/informes/direccio'],
  ['informeProfessor', [], '/api/informes/professor']
]) test(`${funcio}: URL, Blob amb els paràmetres, resposta i errors intactes`, async () => {
  const resposta = { data: { resultat: true }, headers: { 'content-disposition': 'filename="prova.pdf"' } }
  const params = { format: 'hores', ordre: 'curs' }
  const peticions = []
  const client = { get: async (...a) => { peticions.push(a); return resposta } }
  assert.equal(await amb(client, api[funcio], ...args, params), resposta)
  assert.deepEqual(peticions, [[url, { params, responseType: 'blob' }]])
  const error = new Error('error original')
  client.get = async () => { throw error }
  await assert.rejects(amb(client, api[funcio], ...args, params), e => e === error)
})

// Cada funció: [funció, mètode HTTP, arguments, URL, arguments HTTP que passen tal qual]
provaCrides([
  [api.creaDisponiblesTotsDies, 'post', [], '/api/pdf/disponibles-tots-dies', COS],
  [api.preferencies, 'get', [], '/api/pdf/preferences', LECTURA],
  [api.desaPreferencies, 'put', [], '/api/pdf/preferences', COS],
  [api.validacions, 'get', ['2026-11-03'], '/api/pdf/2026-11-03/validacions', LECTURA],
  [api.comptesSenseNivell, 'get', [], '/api/pdf/vigilancies/comptes-sense-nivell', LECTURA]
])
