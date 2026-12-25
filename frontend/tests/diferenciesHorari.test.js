import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { createI18n } from 'vue-i18n'
import { nomCsvDiferencies, resumDiferencies, textDiferencia } from '../src/diferenciesHorari.js'

const messages = Object.fromEntries(['ca', 'es', 'en', 'it'].map(lang => [lang, JSON.parse(readFileSync(new URL(`../src/locales/${lang}.json`, import.meta.url), 'utf8'))]))
const i18n = createI18n({ legacy: false, locale: 'ca', fallbackLocale: false, messages })
const t = i18n.global.t
const recomptes = (extra) => ({ total: 0, professor_afegit: 0, professor_retirat: 0, dia_afegit: 0, dia_tret: 0, hora_afegida: 0, hora_treta: 0, activitat_nova: 0, activitat_treta: 0, activitat_canviada: 0, ...extra })

test('diferències de l\'horari: el resum, amb plurals i només els tipus que n\'hi ha', () => {
  i18n.global.locale.value = 'ca'
  assert.equal(resumDiferencies(recomptes({ total: 12, professor_afegit: 2, activitat_canviada: 10 }), t), '12 canvis: 2 professors nous, 10 activitats canviades')
  assert.equal(resumDiferencies(recomptes({ total: 1, dia_tret: 1 }), t), '1 canvi: 1 dia tret')
})

test('diferències de l\'horari: cada fila, amb el que hi havia i el que hi ha', () => {
  i18n.global.locale.value = 'ca'
  const activitat = (assignatura, grup, aula = '') => ({ assignatura, grup, aula })
  assert.equal(textDiferencia({ dia: 'Dilluns', hora: '09:00', professor: 'Prof 1', canvi: 'activitat_canviada', abans: activitat('E.F.', '3-ESO-A'), despres: activitat('Mates', '3-ESO-A', 'A1') }, t),
    'Dilluns 09:00 · Prof 1: Activitat canviada (E.F. · 3-ESO-A → Mates · 3-ESO-A · A1)')
  assert.equal(textDiferencia({ dia: 'Dilluns', hora: '08:00', professor: 'Prof 1', canvi: 'activitat_nova', abans: null, despres: activitat('Guàrdia', '') }, t),
    'Dilluns 08:00 · Prof 1: Activitat nova (Guàrdia)')
  assert.equal(textDiferencia({ dia: '', hora: '', professor: 'Prof 99', canvi: 'professor_afegit', abans: null, despres: null }, t), 'Prof 99: Professor nou')
  assert.equal(textDiferencia({ dia: 'Divendres', hora: '', professor: '', canvi: 'dia_tret', abans: null, despres: null }, t), 'Divendres: Dia tret')
  assert.equal(nomCsvDiferencies('2027-09-01'), 'horari-diferencies-2027-09-01.csv')
})

test('diferències de l\'horari: cap text en català als altres idiomes', () => {
  for (const lang of ['es', 'en', 'it']) {
    i18n.global.locale.value = lang
    const text = resumDiferencies(recomptes({ total: 3, professor_retirat: 1, activitat_treta: 2 }), t)
    for (const catala of ['canvis', 'retirat', 'tretes']) assert.ok(!text.includes(catala), `${lang}: ${text}`)
  }
  i18n.global.locale.value = 'ca'
})
