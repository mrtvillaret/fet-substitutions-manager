import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

// PrimeUI va deixar de ser lliure a @primeuix/themes 3 i primeicons 8 (la llicència gratuïta exclou els centres
// educatius): una actualització no ens hi ha de tornar a portar.
test('cap dependència del frontend té una llicència pròpia', () => {
  const { packages } = JSON.parse(readFileSync(new URL('../package-lock.json', import.meta.url), 'utf8'))
  const propies = Object.entries(packages).filter(([, p]) => /SEE LICENSE|UNLICENSED/i.test(p.license || '')).map(([nom]) => nom)
  assert.deepEqual(propies, [])
})
