// Diàleg de l'Ordre de guàrdies: cada casella, la seva etiqueta.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { carregaComponent } from './support/carregaComponent.js'
import { readFileSync } from 'node:fs'
import { createI18n } from 'vue-i18n'

test('Ordre de guàrdies: dos noms diferents mai no comparteixen l’id de la casella', () => {
  // Codex (revisió 5, I1.12): «A B» i «A_20B» donaven el mateix id, i l'etiqueta
  // del segon marcava la casella del primer
  const { id } = carregaComponent('components/substitucions/OrdreGuardiesDialog.vue', {
    useI18n: () => ({ t: (x) => x }), useToast: () => ({ add() {} }), apiOrdreGuardies: {}
  }, { data: '2026-04-20', esAdmin: false, visible: false })
  const noms = ['A B', 'A_20B', 'A%20B', 'A·B', 'A_B']
  assert.equal(new Set(noms.map(n => id('p', n))).size, noms.length)
  assert.notEqual(id('a', 'A B'), id('p', 'A B'))
})

test('Ordre de guàrdies: en reobrir, una resposta antiga no desfà l’edició (Codex, revisió 6, F6)', async () => {
  const pendents = []
  const c = carregaComponent('components/substitucions/OrdreGuardiesDialog.vue', {
    useI18n: () => ({ t: (x) => x }), useToast: () => ({ add() {} }),
    apiOrdreGuardies: { dialeg: () => new Promise(resol => pendents.push(resol)) }
  }, { data: '2026-04-20', esAdmin: false, visible: true })
  const dialeg = (abreviatura) => ({ categories: [{ nom: 'C', activitats: [{ nom: 'Guàrdia', abreviatura }] }], professors: [] })
  const primera = c.carrega()
  c.descartaCarrega() // es tanca
  const segona = c.carrega() // es reobre
  pendents[1](dialeg('G'))
  await segona
  c.dades.value.categories[0].activitats[0].abreviatura = 'GU'
  pendents[0](dialeg('G'))
  await primera
  assert.equal(c.dades.value.categories[0].activitats[0].abreviatura, 'GU')
  assert.equal(c.carregant.value, false)
})

test('Ordre de guàrdies: les fletxes mouen la marcada dins de la categoria, i l’ODT o el DOCX porten l’orientació triada', async () => {
  let enviada, exportada
  const c = carregaComponent('components/substitucions/OrdreGuardiesDialog.vue', {
    useI18n: () => ({ t: (x) => x }), useToast: () => ({ add() {} }),
    apiOrdreGuardies: {
      dialeg: async () => ({
        categories: [{ nom: 'X', activitats: ['Z'] }, { nom: 'Y', activitats: ['A', 'B', 'C'] }]
          .map(({ nom, activitats }) => ({ nom, activitats: activitats.map(a => ({ nom: a, abreviatura: a, surt: true })) })),
        professors: []
      }),
      desaPerDefecte: async (_data, tria) => { enviada = tria },
      exporta: async (...args) => { exportada = args; return { data: '' } }
    },
    desaFitxer: () => {}
  }, { data: '2026-04-20', esAdmin: true, visible: true })
  await c.carrega()
  assert.equal(c.marcada.value, null) // cap de marcada: les fletxes, desactivades
  c.nomMarcat.value = 'C'
  c.mou(-1)
  c.mou(-1)
  assert.equal(c.marcada.value.i, 0) // ja és la primera de la seva categoria, no passa a la de dalt
  await c.desa()
  assert.deepEqual(enviada.activitats.map(a => a.nom), ['Z', 'C', 'A', 'B'])
  assert.equal('orientacio' in enviada, false)
  await c.orientacions.value[1].command()
  assert.deepEqual([exportada[1], exportada[3]], ['odt', 'vertical'])
  c.format.value = 'docx' // el mateix menú
  await c.orientacions.value[0].command()
  assert.deepEqual([exportada[1], exportada[3]], ['docx', 'horitzontal'])
  assert.deepEqual(exportada[4], { fetes: false, tocava: false, anteriors: false }) // només si es marca la casella
  c.ambFetes.value = true
  c.ambTocava.value = c.ambAnteriors.value = true // sense superadmin no s'envien
  await c.orientacions.value[0].command()
  assert.deepEqual(exportada[4], { fetes: true, tocava: false, anteriors: false })
  await c.desa()
  assert.equal('fetes' in enviada, false) // no es desa
})

test('Ordre de guàrdies: el superadmin envia el que tocava i els que ja no hi són, sense desar-ho', async () => {
  let enviada, exportada
  const c = carregaComponent('components/substitucions/OrdreGuardiesDialog.vue', {
    useI18n: () => ({ t: (x) => x }), useToast: () => ({ add() {} }),
    apiOrdreGuardies: {
      dialeg: async () => ({ categories: [{ nom: 'X', activitats: [{ nom: 'G', abreviatura: 'G', surt: true }] }], professors: [] }),
      desaPerDefecte: async (_data, tria) => { enviada = tria },
      exporta: async (...args) => { exportada = args; return { data: '' } }
    },
    desaFitxer: () => {}
  }, { data: '2026-04-20', esAdmin: true, esSuperAdmin: true, visible: true })
  await c.carrega()
  await c.orientacions.value[0].command()
  assert.deepEqual(exportada[4], { fetes: false, tocava: false, anteriors: false }) // per defecte, desmarcades
  c.ambTocava.value = c.ambAnteriors.value = true
  await c.orientacions.value[0].command()
  assert.deepEqual(exportada[4], { fetes: false, tocava: true, anteriors: true })
  await c.desa()
  assert.deepEqual(Object.keys(enviada), ['activitats', 'professors'])
})

test('Ordre de guàrdies: l’avís de les activitats sense hores, amb plural als 4 idiomes', () => {
  const messages = Object.fromEntries(['ca', 'es', 'en', 'it'].map(l => [l, JSON.parse(readFileSync(new URL(`../src/locales/${l}.json`, import.meta.url), 'utf8'))]))
  const { t } = createI18n({ legacy: false, locale: 'ca', messages }).global
  assert.equal(t('substitutions.guardOrder.hiddenActivities', 1), '1 activitat de Prioritats no té cap hora aquesta setmana')
  assert.equal(t('substitutions.guardOrder.hiddenActivities', 4), '4 activitats de Prioritats no tenen cap hora aquesta setmana')
  for (const l of ['es', 'en', 'it']) {
    const [u, molts] = [1, 4].map(n => t('substitutions.guardOrder.hiddenActivities', n, { locale: l }))
    assert.ok(u.startsWith('1 ') && molts.startsWith('4 ') && u !== molts, l)
  }
})
