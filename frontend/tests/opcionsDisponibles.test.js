import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { createI18n } from 'vue-i18n'
import { colorSubstitut, colorVigilant, etiquetaSubstitut, etiquetaVigilant } from '../src/opcionsDisponibles.js'

const messages = Object.fromEntries(['ca', 'es', 'en', 'it'].map(lang => [lang, JSON.parse(readFileSync(new URL(`../src/locales/${lang}.json`, import.meta.url), 'utf8'))]))
const i18n = createI18n({ legacy: false, locale: 'ca', fallbackLocale: false, messages })
const t = i18n.global.t

const vigilant = (extra) => ({ value: 'Prof 7', estat: 'LLIURE', assignatura: '', grup: '', tipus_absencia: null, ja_assignat: false, es_titular: false, substituint: false, ...extra })

// En català, el mateix text i color que muntava abans el backend (vigilancies/services.py),
// llevat del tipus d'absència, ara traduït (un codi sense traducció surt tal qual)
test('desplegable de vigilants: text i color de cada estat, en català com abans', () => {
  i18n.global.locale.value = 'ca'
  for (const [opcio, tipus, text, color] of [
    [{ estat: 'DE BAIXA', assignatura: 'Mates', grup: '1-ESO-A' }, null, '🏥 Prof 7 (DE BAIXA - tenia Mates - 1-ESO-A)', '--vigilant-baixa'],
    [{ estat: 'ABSENT', tipus_absencia: 'ABSENCIA', assignatura: 'Mates' }, null, '⚠️ Prof 7 (absent (Absència) - tenia Mates)', '--vigilant-absent'],
    [{ estat: 'ABSENT', tipus_absencia: 'SERVEI' }, null, '⚠️ Prof 7 (absent (Servei))', '--vigilant-absent'],
    [{ estat: 'ALLIBERAT', assignatura: 'Mates', grup: '1-ESO-A' }, null, '✅ Prof 7 (alliberat (tenia Mates - 1-ESO-A))', '--vigilant-alliberat'],
    [{ estat: 'DISPONIBLE', assignatura: 'Guàrdia' }, null, '🟢 Prof 7 (Guàrdia)', '--vigilant-disponible'],
    [{ estat: 'CLASSE', assignatura: 'Mates', grup: '1-ESO-A', ja_assignat: true, substituint: true, es_titular: true }, 'Prova', '👨‍🏫 🔴 Prof 7 (TITULAR Prova) (Mates - 1-ESO-A [JA ASSIGNAT] [SUBSTITUCIÓ])', '--vigilant-classe'],
    [{ estat: 'ABSENT', tipus_absencia: 'NOU' }, null, '⚠️ Prof 7 (absent (NOU))', '--vigilant-absent'],
    [{ estat: 'LLIURE' }, null, '⚪ Prof 7 (lliure)', '--vigilant-lliure'],
    [{ estat: 'LLIURE', assignatura: 'Reunió' }, null, '⚪ Prof 7 (Reunió)', '--vigilant-lliure'],
    [{ estat: 'DISPONIBLE', assignatura: 'Guàrdia', es_titular: true, ja_assignat: true }, 'Prova', '👨‍🏫 🟢 Prof 7 (TITULAR Prova) (Guàrdia [JA ASSIGNAT])', '--vigilant-titular'],
    [{ estat: 'ALLIBERAT', assignatura: 'Mates', grup: '1-ESO-A', ja_assignat: true, substituint: true }, null, '✅ Prof 7 (alliberat (tenia Mates - 1-ESO-A) [JA ASSIGNAT] [SUBSTITUCIÓ])', '--vigilant-ja-assignat'],
    [{ estat: 'LLIURE', substituint: true }, null, '⚪ Prof 7 (lliure [SUBSTITUCIÓ])', '--vigilant-substituint']
  ]) {
    assert.equal(etiquetaVigilant(vigilant(opcio), tipus, t), text)
    assert.equal(colorVigilant(vigilant(opcio)), `var(${color})`)
  }
})

test('desplegable de substituts: text i color, en català com abans (substitucions/consultes.py)', () => {
  i18n.global.locale.value = 'ca'
  const substitut = (extra) => ({ professor: 'Prof 3', tipus: 'Guàrdia', detall: 'Guàrdia', emoji: '🛡️', absent: false, de_baixa: false, ocupat_vigilancia: false, ja_assignat: false, fetes_franja: 1, fetes_total: 4, ...extra })
  assert.equal(etiquetaSubstitut(substitut({}), t), '🛡️ Prof 3 (Guàrdia) (1/4)')
  assert.equal(etiquetaSubstitut(substitut({ tipus: 'Alliberat', emoji: '✅', detall: '1-ESO-A' }), t), '✅ Prof 3 (1-ESO-A) (1/4) [alliberat]')
  assert.equal(etiquetaSubstitut(substitut({ de_baixa: true, ocupat_vigilancia: true }), t), '🛡️ Prof 3 (Guàrdia) (1/4) 🏥 [DE BAIXA] [VIGILÀNCIA]')
  // El color, el primer motiu que el fa no disponible (poden coincidir), com feia el backend amb `status`
  for (const [estat, color] of [
    [{ absent: true, de_baixa: true, ja_assignat: true }, 'absent'],
    [{ de_baixa: true, ocupat_vigilancia: true }, 'baixa'],
    [{ ocupat_vigilancia: true, ja_assignat: true }, 'vigilancia'],
    [{ ja_assignat: true, tipus: 'Alliberat' }, 'ja-assignat'],
    [{ tipus: 'Alliberat' }, 'alliberat'],
    [{}, 'disponible']
  ]) {
    assert.equal(colorSubstitut(substitut(estat)), `var(--substitut-${color})`)
  }
})

test('desplegables: en els altres idiomes, cap text en català', () => {
  for (const lang of ['es', 'en', 'it']) {
    i18n.global.locale.value = lang
    const text = etiquetaVigilant(vigilant({ estat: 'LLIURE', es_titular: true, ja_assignat: true, substituint: true }), 'Prova', t)
    for (const catala of ['lliure', 'JA ASSIGNAT', 'SUBSTITUCIÓ']) assert.ok(!text.includes(catala), `${lang}: ${text}`)
  }
  i18n.global.locale.value = 'ca'
})
