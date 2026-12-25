import { test } from 'node:test'
import assert from 'node:assert/strict'
import * as api from '../src/api/configuracioExamens.js'
import { clientFals, amb } from './support/crides.js'

const comprova = async (funcio, args, resposta, peticio) => {
  const fals = clientFals(resposta)
  assert.deepEqual(await amb(fals.client, funcio, ...args), resposta)
  assert.deepEqual(fals.peticions, [peticio])
}

test('configuració mestra conserva el contracte de nivells, assignatures, grups i aules', async () => {
  await comprova(api.nivells, [], { nivells: ['ESO'] }, ['get', '/api/config/nivells'])
  await comprova(api.creaNivell, [{ codi: 'ESO' }], {}, ['post', '/api/config/nivells', { codi: 'ESO' }])
  await comprova(api.assignatures, ['ESO'], { assignatures: [] }, ['get', '/api/config/assignatures/ESO'])
  await comprova(api.creaAssignatura, ['ESO', { nom: 'MAT' }], {}, ['post', '/api/config/assignatures/ESO', { nom: 'MAT' }])
  await comprova(api.esborraAssignatura, ['ESO', 'A / B'], {}, ['delete', '/api/config/assignatures/ESO/A%20%2F%20B'])
  await comprova(api.grups, ['ESO'], { grups: [] }, ['get', '/api/config/grups/ESO'])
  await comprova(api.creaGrup, ['ESO', { codi: '1A' }], {}, ['post', '/api/config/grups/ESO', { codi: '1A' }])
  await comprova(api.aules, [], { aules: [] }, ['get', '/api/config/aules'])
  await comprova(api.creaAula, [{ codi: 'A1' }], {}, ['post', '/api/config/aules', { codi: 'A1' }])
  await comprova(api.esborraAula, ['A / 1'], {}, ['delete', '/api/config/aules/A%20%2F%201'])
})

test('esborrat amb assignacions i edició dinàmica conserven URL, paràmetres i cos', async () => {
  const url = '/api/config/grups/G%201'
  await comprova(api.comptaAssignacions, [url], { assignacions: 2 }, ['get', `${url}/assignacions`])
  await comprova(api.esborraElement, [url, true], {}, ['delete', url, { params: { amb_assignacions: true } }])
  await comprova(api.editaElement, [url, { nou_nom: 'G2' }], {}, ['put', url, { nou_nom: 'G2' }])
})

test('assignacions conserva totes les variants de lectura i escriptura', async () => {
  await comprova(api.assignacionsObsoletes, [], { assignacions: [] }, ['get', '/api/config/assignacions-obsoletes'])
  await comprova(api.assignacions, [], { assignacions: [] }, ['get', '/api/config/assignacions'])
  await comprova(api.creaAssignacio, [{ grup: '1A' }], { id: 3 }, ['post', '/api/config/assignacions', { grup: '1A' }])
  await comprova(api.editaAssignacio, [3, { aula: 'A1' }], {}, ['put', '/api/config/assignacions/3', { aula: 'A1' }])
  await comprova(api.esborraAssignacio, [3], {}, ['delete', '/api/config/assignacions/3'])
  await comprova(api.esborraAssignacions, [{ ids: [3] }], { eliminades: 1 }, [
    'delete', '/api/config/assignacions', { data: { ids: [3] } }
  ])
})

test('importacions conserva els cossos i les capçaleres multipart', async () => {
  const form = { form: true }
  const multipart = { headers: { 'Content-Type': 'multipart/form-data' } }
  await comprova(api.previsualitzaImportacio, [], { propostes: [] }, ['get', '/api/config/importar-assignacions/preview'])
  await comprova(api.simulaImportacio, [{ propostes: [] }], {}, [
    'post', '/api/config/importar-assignacions/dry-run', { propostes: [] }
  ])
  await comprova(api.simulaImportacioCsv, [form], {}, [
    'post', '/api/config/importar-assignacions-csv/dry-run', form, multipart
  ])
  await comprova(api.importaCsv, [form], {}, [
    'post', '/api/config/importar-assignacions-csv', form, multipart
  ])
  await comprova(api.importa, [{ propostes: [] }], {}, [
    'post', '/api/config/importar-assignacions', { propostes: [] }
  ])
})

test('afinitats conserva lectura, cos i retorn', async () => {
  await comprova(api.afinitats, [], { afinitats: [] }, ['get', '/api/config/afinitats'])
  await comprova(api.desaAfinitats, [{ afinitats: [] }], { afinitats: [] }, [
    'put', '/api/config/afinitats', { afinitats: [] }
  ])
})
