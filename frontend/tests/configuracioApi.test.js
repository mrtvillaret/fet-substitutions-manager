import { test } from 'node:test'
import assert from 'node:assert/strict'
import { nomsAnonims, textDeRegistres } from '../src/components/config/registresDocent.js'
import * as config from '../src/api/configuracio.js'
import * as cursos from '../src/api/cursos.js'
import * as baixes from '../src/api/absenciesCobertes.js'
import * as dades from '../src/api/dades.js'
import * as prioritats from '../src/api/prioritats.js'
import * as grups from '../src/api/grups.js'
import { clientFals, amb } from './support/crides.js'

const comprova = async (funcio, args, resposta, peticio) => {
  const fals = clientFals(resposta)
  assert.deepEqual(await amb(fals.client, funcio, ...args), resposta)
  assert.deepEqual(fals.peticions, [peticio])
}

test('configuració conserva lectures, blob, multipart i cossos', async () => {
  await comprova(config.llegeix, [], { idioma: 'ca' }, ['get', '/api/settings'])
  await comprova(config.idiomes, [], { idiomes: ['ca'] }, ['get', '/api/settings/idiomes'])
  await comprova(config.versionsXml, [], { versions: [] }, ['get', '/api/settings/xml-versions'])
  await comprova(config.logo, [123], 'blob', [
    'get', '/api/files/logo', { responseType: 'blob', params: { ts: 123 }, _silent: [404] }
  ])
  await comprova(config.editaVersioXml, [7, { data_inici: null }], {}, [
    'put', '/api/settings/xml-versions/7', { data_inici: null }
  ])
  await comprova(config.docentsVersioXml, [7], { docents: [] }, ['get', '/api/settings/xml-versions/7/docents'])
  await comprova(config.esborraVersioXml, [7, { amb_docents: true }], {}, [
    'delete', '/api/settings/xml-versions/7', { params: { amb_docents: true } }
  ])
  const form = { form: true }
  const multipart = { headers: { 'Content-Type': 'multipart/form-data' } }
  await comprova(config.pujaLogo, [form], { path: 'logo' }, ['post', '/api/files/upload-logo', form, multipart])
  await comprova(config.desa, [{ idioma: 'ca' }], { message: 'fet' }, ['put', '/api/settings', { idioma: 'ca' }])
  await comprova(config.pujaXml, [form], { path: 'xml' }, ['post', '/api/files/upload-xml', form, { ...multipart, _silent: [400] }])
})

test('cursos i absències cobertes conserven el contracte CRUD', async () => {
  await comprova(cursos.llista, [], [], ['get', '/api/cursos'])
  await comprova(cursos.validacioXml, [], [], ['get', '/api/cursos/validacio-xml'])
  await comprova(cursos.crea, [{ nom: 'Curs' }], {}, ['post', '/api/cursos', { nom: 'Curs' }])
  await comprova(cursos.edita, [2, { nom: 'Curs' }], {}, ['put', '/api/cursos/2', { nom: 'Curs' }])
  await comprova(cursos.esborra, [2], {}, ['delete', '/api/cursos/2'])
  await comprova(baixes.llista, [], { absencies_cobertes: [] }, ['get', '/api/absencies-cobertes'])
  await comprova(baixes.crea, [{ professor: 'Prof 1' }], {}, ['post', '/api/absencies-cobertes', { professor: 'Prof 1' }])
  await comprova(baixes.edita, [3, { data_final: '2026-03-02' }], {}, ['put', '/api/absencies-cobertes/3', { data_final: '2026-03-02' }])
  await comprova(baixes.esborra, [3], {}, ['delete', '/api/absencies-cobertes/3'])
})

test('gestió de dades conserva URL, cos i retorn', async () => {
  await comprova(dades.professors, [], { professors: [] }, ['get', '/api/dades/professors'])
  await comprova(dades.reanomenaProfessor, [{ antic: 'A', nou: 'B' }], {}, [
    'post', '/api/dades/professors/reanomena', { antic: 'A', nou: 'B' }
  ])
  await comprova(dades.esborraProfessors, [{ noms: ['A'] }], {}, ['post', '/api/dades/professors/esborra', { noms: ['A'] }])
  await comprova(dades.restes, [], {}, ['get', '/api/dades/restes'])
  await comprova(dades.esborraRestes, [{ docents: [] }], {}, ['post', '/api/dades/restes/esborra', { docents: [] }])
  await comprova(dades.analitzaPurga, [{ curs_id: 1 }], {}, ['post', '/api/dades/purga/analitzar', { curs_id: 1 }])
  await comprova(dades.executaPurga, [{ curs_id: 1 }], {}, ['post', '/api/dades/purga/executar', { curs_id: 1 }])
})

test('prioritats conserva totes les rutes i codifica No substituir', async () => {
  const opcions = { params: { data: '2026-04-20' } }
  await comprova(prioritats.activitatsAlliberables, [opcions], {}, [
    'get', '/api/prioritats/activitats-alliberables', opcions
  ])
  await comprova(prioritats.desaActivitatsAlliberables, [{ activitats: [] }], {}, [
    'put', '/api/prioritats/activitats-alliberables', { activitats: [] }
  ])
  await comprova(prioritats.noSubstituir, [], {}, ['get', '/api/prioritats/no-substituir'])
  await comprova(prioritats.assignatures, ['2026-04-20'], {}, ['get', '/api/prioritats/assignatures', { params: { data: '2026-04-20' } }])
  await comprova(prioritats.categories, [], {}, ['get', '/api/prioritats/categories'])
  await comprova(prioritats.desaTot, [{ pesos: {} }], {}, ['put', '/api/prioritats/desar-tot', { pesos: {} }])
  await comprova(prioritats.afegeixNoSubstituir, ['Act 1'], {}, [
    'post', '/api/prioritats/no-substituir', { assignatura: 'Act 1' }
  ])
  await comprova(prioritats.esborraNoSubstituir, ['Act / #1?'], {}, [
    'delete', '/api/prioritats/no-substituir/Act%20%2F%20%231%3F'
  ])
  // Amb la data del canvi (vigència per dates)
  await comprova(prioritats.afegeixNoSubstituir, ['Act 1', '2026-09-01'], {}, [
    'post', '/api/prioritats/no-substituir', { assignatura: 'Act 1', data: '2026-09-01' }
  ])
  await comprova(prioritats.esborraNoSubstituir, ['Act 1', '2026-09-01'], {}, [
    'delete', '/api/prioritats/no-substituir/Act%201', { params: { data: '2026-09-01' } }
  ])
})

test('abreviatures de grup conserven el contracte CRUD', async () => {
  await comprova(grups.abreviatures, [], { abreviatures: [] }, ['get', '/api/config/abreviatures'])
  await comprova(grups.creaAbreviatura, [{ abreviatura: 'G' }], {}, ['post', '/api/config/abreviatures', { abreviatura: 'G' }])
  await comprova(grups.editaAbreviatura, [4, { abreviatura: 'G' }], {}, ['put', '/api/config/abreviatures/4', { abreviatura: 'G' }])
  await comprova(grups.esborraAbreviatura, [4], {}, ['delete', '/api/config/abreviatures/4'])
})

test('els noms anònims segueixen els que ja hi ha, i els registres es diuen amb paraules', () => {
  assert.deepEqual(nomsAnonims(['A', 'B'], ['Ex-docent 2', 'A', 'B']), [
    { nom: 'A', nou: 'Ex-docent 3' }, { nom: 'B', nou: 'Ex-docent 4' }
  ])
  const t = (clau, { n } = {}) => `${clau.split('.').at(-1)}=${n}`
  const docent = { registres: { vigilancies: 2, baixes: 1 }, inici: '2026-03-02', final: '2026-03-02' }
  assert.equal(textDeRegistres(docent, t), 'vigilancies=2, baixes=1 (02/03/2026)')
})
