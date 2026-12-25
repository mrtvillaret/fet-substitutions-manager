import { test } from 'node:test'
import assert from 'node:assert/strict'
import { categoriesDeLesOpcions, filesDActivitats } from '../src/components/assistentInicial.js'
import { foraDespresDeTriar, indentaEspaisInicials, senseAccents } from '../src/components/config/docentsDelGestor.js'

test('Docents del gestor: triar conserva els que són fora i no surten a la llista', () => {
  const files = [{ nom: 'Prof 1', surt: true }, { nom: 'Prof 2', surt: false }, { nom: 'Prof 3', surt: true }]
  // «Prof 9» és d'un altre horari; «Prof 1» torna a entrar
  assert.deepEqual(foraDespresDeTriar(['Prof 1', 'Prof 9'], files), ['Prof 9', 'Prof 2'])
})

test('Docents del gestor: sagnat dels espais inicials i cerca sense accents', () => {
  assert.equal(indentaEspaisInicials({ nom: 'Prof 1', nom_cru: '  Prof 1 ' }), '\u00A0\u00A0Prof 1')
  assert.equal(senseAccents('Àngela'), 'angela')
})

test('Assistent inicial: les guàrdies surten proposades i cada opció és una categoria, darrere dels alliberats', () => {
  const files = filesDActivitats(['Reunió', 'Guàrdia', 'Cover duty', 'Reforç'])
  assert.deepEqual(files.map(({ nom, opcio }) => [nom, opcio]), [['Guàrdia', 1], ['Cover duty', 1], ['Reunió', 0], ['Reforç', 0]])
  files[3].opcio = 3 // sense cap de segona, no hi ha categoria buida
  assert.deepEqual(categoriesDeLesOpcions(files), [['alliberat'], ['Guàrdia', 'Cover duty'], ['Reforç']])
})
