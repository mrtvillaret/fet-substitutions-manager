// Els tres diàlegs de detall d'Estadístiques: cadascun carrega amb el filtre que
// rep (el període i les hores) i el que s'ha clicat; sense res a carregar, no consulta.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { carregaComponent } from './support/carregaComponent.js'

const FILTRE = { data_inici: '2026-03-21', data_final: '2026-04-20', hores: ['08:00'] }

function carrega(nom, props) {
  const peticions = [], avisos = []
  const apiEstadistiques = {
    professor: async (prof, opcions) => { peticions.push(['professor', prof, opcions.params]); return { data: { prof } } },
    franges: async (opcions) => { peticions.push(['franges', opcions.params]); return { data: { franges: [] } } },
    detallClasses: async (opcions) => { peticions.push(['classes', opcions.params]); return { data: { resultats: [] } } }
  }
  const dependencies = {
    apiEstadistiques, useI18n: () => ({ t: (x) => x }), useToast: () => ({ add: (x) => avisos.push(x) }),
    avisaError: (_e, mostra) => mostra()
  }
  const c = carregaComponent(`components/estadistiques/${nom}.vue`, dependencies, { filtre: () => FILTRE, ...props })
  return { ...c, peticions, avisos }
}

test('Detall del professor: carrega amb el filtre; sense professor, res', async () => {
  const p = carrega('DetallProfessorDialog', {})
  await p.exposat.obre(undefined)
  assert.deepEqual(p.peticions, [])
  await p.exposat.obre('Prof 1')
  assert.deepEqual(p.peticions, [['professor', 'Prof 1', FILTRE]])
  assert.equal(p.professorDetailVisible.value, true)
  assert.deepEqual(p.professorDetail.value, { prof: 'Prof 1' })
  assert.equal(p.detailLoading.value, false)
})

test('Franges: s\'obre amb el primer dia i hora i carrega amb el filtre; sense dies, sense consulta', async () => {
  const p = carrega('FrangesDialog', { diesOpcions: [{ label: 'dilluns', value: 'Dilluns' }], horesDisponibles: ['08:00', '09:00'] })
  p.exposat.obre()
  await Promise.resolve()
  assert.deepEqual(p.peticions, [['franges', { ...FILTRE, dia: 'Dilluns', hora: '08:00' }]])
  assert.equal(p.frangesVisible.value, true)
  const buit = carrega('FrangesDialog', { diesOpcions: [], horesDisponibles: [] })
  buit.exposat.obre()
  assert.equal(buit.frangesVisible.value, true)
  assert.deepEqual(buit.peticions, [])
})

test('Detall de classes: la primera o la clicada, amb el filtre; sense classes, avís i cap consulta', async () => {
  const p = carrega('DetallClassesDialog', { classesDisponibles: [{ label: 'G1', value: 'G1' }, { label: 'G2', value: 'G2' }] })
  p.exposat.obre()
  assert.deepEqual(p.classesSeleccionades.value, ['G1'])
  await p.carregarDetallClasses()
  p.exposat.obreICarrega('G2')
  await Promise.resolve()
  assert.deepEqual(p.peticions, [['classes', { ...FILTRE, grups: ['G1'] }], ['classes', { ...FILTRE, grups: ['G2'] }]])
  const buit = carrega('DetallClassesDialog', { classesDisponibles: [] })
  buit.exposat.obre()
  await buit.carregarDetallClasses()
  assert.deepEqual(buit.peticions, [])
  assert.equal(buit.avisos[0].severity, 'warn')
})
