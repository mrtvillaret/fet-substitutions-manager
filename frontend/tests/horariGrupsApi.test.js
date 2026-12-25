import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  configuracio,
  detectaAssignatures,
  detectaGrups,
  hores,
  professors,
  professorsHorari,
  professorsTots
} from '../src/api/horari.js'
import {
  amagats,
  desa,
  desaAmagats,
  desaPeriode,
  llista,
  reforc
} from '../src/api/grups.js'
import { clientFals, amb } from './support/crides.js'

test('les lectures de l’horari conserven URL, paràmetres i retorn', async () => {
  const opcions = { params: { data: '2026-04-20' } }
  const casos = [
    [configuracio, '/api/config'],
    [professors, '/api/professors'],
    [professorsHorari, '/api/horari/professors'],
    [professorsTots, '/api/horari/professors/all'],
    [hores, '/api/hores'],
    [detectaGrups, '/api/horari/grups/detectar'],
    [detectaAssignatures, '/api/horari/assignatures/detectar']
  ]
  for (const [funcio, url] of casos) {
    const { client, peticions } = clientFals({ marca: url })
    assert.deepEqual(await amb(client, funcio, opcions), { marca: url })
    assert.deepEqual(peticions, [['get', url, opcions]])
  }
})

test('carrega un reforç codificant l’activitat i passant la data', async () => {
  const { client, peticions } = clientFals({ dies: ['dilluns'] })
  assert.deepEqual(await amb(client, reforc, 'Act / 1', '2026-04-20'), { dies: ['dilluns'] })
  assert.deepEqual(peticions, [[
    'get', '/api/grups/reforcos/Act%20%2F%201', { params: { data: '2026-04-20' } }
  ]])
})

test('les operacions de grups conserven el cos i retornen les dades', async () => {
  const cos = { grups: { '08:00': ['Grup 1'] } }
  const casos = [
    [desaPeriode, ['/api/grups/periode', cos], 'post', [cos]],
    [llista, ['/api/grups/2026-04-20'], 'get', ['2026-04-20']],
    [desa, ['/api/grups/2026-04-20', cos], 'put', ['2026-04-20', cos]],
    [amagats, ['/api/grups-amagats'], 'get', []],
    [desaAmagats, ['/api/grups-amagats', { grups: ['Grup 1'] }], 'put', [['Grup 1']]]
  ]
  for (const [funcio, peticio, metode, args] of casos) {
    const { client, peticions } = clientFals({ ok: true })
    assert.deepEqual(await amb(client, funcio, ...args), { ok: true })
    assert.deepEqual(peticions, [[metode, ...peticio]])
  }
})
