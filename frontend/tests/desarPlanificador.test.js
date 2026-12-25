import { mock, test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { computed, nextTick, ref, watch } from 'vue'
import { ambElQueNoConeix, restriccionsDeLesFiles } from '../src/views/scheduler/restriccionsDesades.js'
import { costosDesats } from '../src/views/scheduler/costos.js'

// Els composables reals i la funció de la vista que aplica les restriccions, amb un backend que
// recorda el que se li desaPendents
const llegeix = (fitxer) => readFileSync(new URL(`../src/views/${fitxer}`, import.meta.url), 'utf8')
const composable = (nom) => llegeix(`scheduler/${nom}.js`).replace(/^import .*\n/gm, '').replace(/^export /gm, '')
const vista = llegeix('SchedulerView.vue')
const inici = vista.indexOf('const aplicarRestriccions = ')
const aplicarRestriccions = vista.slice(inici, vista.indexOf('\n}\n', inici) + 3)
const copia = (x) => JSON.parse(JSON.stringify(x))

mock.timers.enable({ apis: ['setTimeout'] })
const buida = async () => { for (let i = 0; i < 100; i++) await Promise.resolve() }
const espera = async (ms) => { await nextTick(); mock.timers.tick(ms); await buida() }

// `falla`: noms de les crides de l'API que fallen (es pot canviar durant la prova)
async function obre(falla = []) {
  const p = { crides: [], avisos: [], falla: new Set(falla), quan: {} }
  p.bd = {
    restriccions: {
      antiga: 1, // el que la pantalla no coneix
      restriccions_dures: { assignatures_hora_fix: { Mates: '09:00', _pes_Mates: 7 }, mateix_slot: [['Física', 'Dibuix']], altra: [2] },
      preferencies: { mateix_dia: [{ assignatures: ['Física', 'Mates'] }] },
      pesos_optimitzacio: { restriccio_dura: 900, desconegut: 3 }
    },
    costos: { globals: { substitucio: 33 }, individuals: { 'Prof 7': { substitucio: 5 } } }
  }
  const respostes = {
    horari: () => ({ data_referencia: '2026-11-30' }),
    configuracio: () => ({ nivells: [] }),
    dates: () => ({}),
    motors: () => ({ motors: [] }),
    sessionsInfo: () => [],
    restriccions: () => ({ restriccions: copia(p.bd.restriccions) }),
    costosProfessors: () => ({ costos_professors: copia(p.bd.costos) }),
    desaConfiguracio: (cos) => { p.bd.config = copia(cos) },
    desaDates: () => {},
    desaRestriccions: (cos) => { p.bd.restriccions = copia(cos.restriccions) },
    desaCostosProfessors: (cos) => { p.bd.costos = copia(cos) },
    pins: ({ pins }) => { for (const { nom, dia } of pins) (p.bd.restriccions.restriccions_dures.assignatures_dia_fix ||= {})[nom] = dia },
    treuInexistents: () => ({ trets: ['Dibuix'], restriccions: copia(p.bd.restriccions) }),
    genera: () => ({ horari: { metadata: { cost_desglossament: [] } } })
  }
  const LECTURES = ['horari', 'configuracio', 'dates', 'motors', 'sessionsInfo', 'restriccions', 'costosProfessors']
  const apiPlanificador = new Proxy({}, {
    get: (_, nom) => async (...args) => {
      if (!LECTURES.includes(nom)) p.crides.push(nom)
      await p.quan[nom]?.()
      if (p.falla.has(nom)) throw new Error(nom)
      return { data: respostes[nom](...args) }
    }
  })
  const llistes = ['restriccionsProfessors', 'restriccionsDiesHores', 'restriccionsPreferencies', 'restriccionsIncompatibilitats',
    'restriccionsMateixSlot', 'professorsHorariEstricte', 'llistaSessions', 'llistaProfessors', 'llistaHoresDisponibles',
    'genConfigHoresArray', 'selectedDates', 'duradesGrups', 'motorsMetadata', 'intentsLog']
  const estat = {
    ...Object.fromEntries(llistes.map((nom) => [nom, ref([])])),
    ...Object.fromEntries(['config', 'result', 'horariPlanificacio'].map((nom) => [nom, ref(null)])),
    ...Object.fromEntries(['configReady', 'carregaFallida', 'loading', 'generating', 'senseXml', 'mostrarDialogIntents'].map((nom) => [nom, ref(false)])),
    genConfig: ref({ nivells_actius: [] }), pesos: ref({ restriccio_dura: 1000 }), duradaExamen: ref(1), pasActiu: ref(0),
    costosProfessors: ref({ globals: { substitucio: 80 }, individuals: {} }),
    restriccionsCarregades: ref({}), slotsValidsPerNivell: ref({}), alliberamentsPerNivell: ref({})
  }
  let id = 0
  const deps = {
    ...estat, computed, ref, watch, apiPlanificador, ambElQueNoConeix, costosDesats,
    apiHorari: { professors: async () => ({}), hores: async () => ({}) },
    avisaError: (_e, mostra) => mostra(), missatgeDError: async (e) => e.message, avisDeCercaTallada: () => null,
    t: (clau) => clau, toast: { add: (avis) => p.avisos.push(avis) }, buildId: () => ++id, extreuNivell: () => '',
    formatLocalDate: (d) => d, sincronitzarDatesGlobals() {}, aplicarDefaultsMotor() {}, getDataReferenciaScheduler() {},
    cosDeConfiguracio: () => ({ durada_examen: estat.duradaExamen.value }), datesTriades: () => estat.selectedDates.value,
    restriccionsDeLaPantalla: () => restriccionsDeLesFiles({
      professors: estat.restriccionsProfessors.value, diesHores: estat.restriccionsDiesHores.value,
      preferencies: estat.restriccionsPreferencies.value, incompatibilitats: estat.restriccionsIncompatibilitats.value,
      mateixSlot: estat.restriccionsMateixSlot.value, horariEstricte: estat.professorsHorariEstricte.value, slotsValids: {}
    })
  }
  Object.assign(p, estat, new Function('deps', ...Object.keys(deps), `
    ${composable('useDesamentPlanificador')} ${composable('useSchedulerRestrictions')} ${composable('useSchedulerApi')} ${aplicarRestriccions}
    const desament = useDesamentPlanificador({ ...deps, aplicarRestriccions })
    return {
      ...desament,
      ...useSchedulerRestrictions({ ...deps, ...desament }),
      ...useSchedulerApi({ ...deps, ...desament, aplicarRestriccions })
    }`)(deps, ...Object.values(deps)))
  await p.carregarDades()
  await espera(1000)
  return p
}

const novaPreferencia = (p) => {
  p.obrirDialogPreferenciaDia()
  p.formulariPreferencia.value = { assignatures: ['Física', 'Dibuix'], tipus: 'mateix_dia', pes: 10 }
  p.desarDialogPreferenciaDia()
}
const nombrePreferencies = (p) => p.bd.restriccions.preferencies.mateix_dia.length

test('planificador: carregar sense tocar res no desa res, encara que la pantalla normalitzi dades antigues', async () => {
  const p = await obre()
  assert.equal(p.configReady.value, true)
  assert.equal(p.teCanvis.value, false)
  assert.equal(await p.desaPendents(), true)
  assert.deepEqual(p.crides, [])
})

for (const lectura of ['configuracio', 'restriccions', 'costosProfessors']) {
  test(`planificador: si falla la càrrega (${lectura}), no es desa ni es genera res fins que es torna a carregar`, async () => {
    const p = await obre([lectura])
    assert.deepEqual([p.configReady.value, p.carregaFallida.value], [false, true])
    p.pesos.value.restriccio_dura = 5
    p.canviaConfig()
    novaPreferencia(p)
    await espera(1000)
    p.selectedDates.value = [new Date(2026, 10, 30)]
    await p.generarHorari()
    assert.deepEqual([p.crides, p.teCanvis.value], [[], false])

    p.falla.clear()
    await p.carregarDades()
    assert.deepEqual([p.configReady.value, p.carregaFallida.value], [true, false])
    assert.equal(p.costosProfessors.value.individuals['Prof 7'].substitucio, 5)
  })
}

for (const [nom, canvia, crides] of [
  ['un pes', (p) => { p.pesos.value.restriccio_dura = 5 }, ['desaRestriccions']],
  ['un professor estricte', (p) => p.professorsHorariEstricte.value.push('Prof 1'), ['desaRestriccions']],
  ['un cost general', (p) => { p.costosProfessors.value.globals.substitucio = 5 }, ['desaCostosProfessors']],
  ['una durada', (p) => { p.duradaExamen.value = 2; p.canviaConfig() }, ['desaConfiguracio', 'desaDates']],
]) {
  test(`planificador: ${nom} es desa sol al cap d'una estona, i només la part que ha canviat`, async () => {
    const p = await obre()
    canvia(p)
    assert.equal(p.teCanvis.value, true)
    await espera(399)
    assert.deepEqual(p.crides, [])
    await espera(1)
    assert.deepEqual([p.crides, p.teCanvis.value], [crides, false])
    await espera(1000)
    assert.deepEqual(p.crides, crides)
  })
}

test('planificador: desar una finestra o esborrar-ne una fila ho desa a l’instant, amb el que la pantalla no coneix', async () => {
  const p = await obre()
  novaPreferencia(p)
  await buida()
  assert.deepEqual(p.bd.restriccions.preferencies.mateix_dia, [{ assignatures: ['Física', 'Mates'], pes: 50 }, { assignatures: ['Física', 'Dibuix'], pes: 10 }])
  assert.equal(p.bd.restriccions.antiga, 1)
  assert.deepEqual(p.bd.restriccions.restriccions_dures.altra, [2])
  assert.deepEqual(p.bd.restriccions.restriccions_dures.assignatures_hora_fix, { Mates: '09:00', _pes_Mates: 7 })
  assert.deepEqual(p.bd.restriccions.pesos_optimitzacio, { restriccio_dura: 900, desconegut: 3 })
  p.eliminarAgrupacio(p.restriccionsMateixSlot.value[0].id)
  await buida()
  assert.deepEqual(p.bd.restriccions.restriccions_dures.mateix_slot, [])
  p.eliminarCostProfessor('Prof 7')
  await buida()
  assert.deepEqual(p.bd.costos.individuals, {})
  await espera(1000)
  assert.deepEqual(p.crides, ['desaRestriccions', 'desaRestriccions', 'desaCostosProfessors'])
})

test('planificador: una sola cua, i el que es canvia mentre es desa es desa després', async () => {
  const p = await obre()
  let alhora = 0
  let deixa
  p.quan.desaRestriccions = async () => {
    assert.equal(++alhora, 1)
    await new Promise((fet) => { deixa = fet })
    alhora--
  }
  p.pesos.value.restriccio_dura = 5
  const primer = p.desaPendents()
  await buida()
  p.pesos.value.restriccio_dura = 6
  const segon = p.desaPendents()
  await espera(1000)
  assert.deepEqual(p.crides, ['desaRestriccions'])
  assert.equal(p.teCanvis.value, true)
  deixa(); await buida(); deixa()
  assert.deepEqual(await Promise.all([primer, segon]), [true, true])
  assert.deepEqual(p.crides, ['desaRestriccions', 'desaRestriccions'])
  assert.deepEqual([p.bd.restriccions.pesos_optimitzacio.restriccio_dura, p.teCanvis.value], [6, false])
})

for (const crida of ['desaDates', 'desaRestriccions', 'desaCostosProfessors']) {
  test(`planificador: si falla ${crida}, un avís fix fins que es desa amb el canvi següent o amb el botó`, async () => {
    const p = await obre([crida])
    p.canviaConfig()
    p.pesos.value.restriccio_dura = 5
    p.costosProfessors.value.globals.substitucio = 5
    await espera(400)
    assert.deepEqual([p.avisDesament.value, p.teCanvis.value], [`config.errors.saveConfig. ${crida}`, true])
    assert.deepEqual(p.avisos, []) // cap notificació
    const intents = p.crides.length
    await espera(5000)
    assert.equal(p.crides.length, intents) // no insisteix sol
    p.pesos.value.restriccio_dura = 6
    await espera(400)
    assert.ok(p.crides.length > intents)
    p.falla.clear()
    assert.equal(await p.desaPendents(), true) // el botó
    assert.deepEqual([p.avisDesament.value, p.teCanvis.value], ['', false])
    assert.equal(p.bd.restriccions.pesos_optimitzacio.restriccio_dura, 6)
    assert.equal(p.bd.costos.globals.substitucio, 5)
  })
}

test('planificador: l’avís també marxa si el canvi es desfà a mà', async () => {
  const p = await obre(['desaCostosProfessors'])
  p.costosProfessors.value.globals.substitucio = 5
  await espera(400)
  assert.notEqual(p.avisDesament.value, '')
  p.costosProfessors.value.globals.substitucio = 33
  assert.deepEqual([p.avisDesament.value, p.teCanvis.value], ['', false])
})

for (const [nom, fes, crida] of [
  ['fixar un examen', (p) => p.fixaExamens({ pins: [{ nom: 'Física', dia: '2026-11-30' }], unpins: [] }), 'pins'],
  ['treure assignatures inexistents', (p) => p.treuInexistents(), 'treuInexistents'],
]) {
  test(`planificador: ${nom} no perd el que hi havia pendent; si no es pot desar, no es fa`, async () => {
    const p = await obre(['desaRestriccions'])
    p.restriccionsPreferencies.value.push({ id: 'nova', tipus: 'mateix_dia', assignatures: ['Física', 'Dibuix'], pes: 10 })
    await fes(p)
    assert.equal(p.crides.includes(crida), false)
    assert.equal(p.restriccionsPreferencies.value.length, 2)
    assert.notEqual(p.avisDesament.value, '')

    p.falla.clear()
    await fes(p)
    assert.deepEqual(p.crides.slice(-2), ['desaRestriccions', crida])
    assert.deepEqual([p.restriccionsPreferencies.value.length, nombrePreferencies(p), p.teCanvis.value], [2, 2, false])
    assert.equal(p.restriccionsDiesHores.value.some((r) => r.dia === '2026-11-30'), crida === 'pins')
    await espera(1000)
    assert.equal(p.crides.at(-1), crida) // el que ve del backend ja és desat
  })
}

test('planificador: si després de fixar no es poden rellegir les restriccions, cal tornar a carregar', async () => {
  const p = await obre()
  p.falla.add('restriccions')
  await assert.rejects(p.fixaExamens({ pins: [{ nom: 'Física', dia: '2026-11-30' }], unpins: [] }))
  assert.deepEqual([p.configReady.value, p.carregaFallida.value], [false, true])
  p.pesos.value.restriccio_dura = 5
  await espera(1000)
  assert.equal(p.bd.restriccions.restriccions_dures.assignatures_dia_fix.Física, '2026-11-30') // el fixat no s'esborra
})

test('planificador: generar ho desa tot abans, i es para si falla', async () => {
  const p = await obre(['desaCostosProfessors'])
  p.selectedDates.value = [new Date(2026, 10, 30)]
  p.costosProfessors.value.globals.substitucio = 5
  await p.generarHorari()
  assert.equal(p.crides.includes('genera'), false)
  assert.equal(p.generating.value, false)
  p.falla.clear()
  p.crides.length = 0
  await p.generarHorari()
  assert.deepEqual(p.crides, ['desaConfiguracio', 'desaDates', 'desaRestriccions', 'desaCostosProfessors', 'genera'])
})
