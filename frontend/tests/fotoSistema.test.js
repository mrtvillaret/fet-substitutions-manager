import { test } from 'node:test'
import assert from 'node:assert/strict'
import { fotoSistema } from '../src/components/config/fotoSistema.js'

test('Sistema: pujar el logo o l\'XML no fa oblidar els canvis pendents del formulari', () => {
  const desat = { institucio: 'centre', institucio_display_name: 'Centre', idioma: 'ca', docents_fora: [], logo_path: '', xml_horari_path: 'a.xml' }
  const foto = fotoSistema(desat)
  // Un logo, un XML o uns altres docents (es desen a part) no són canvis pendents
  assert.equal(fotoSistema({ ...desat, logo_path: 'logo.png', xml_horari_path: 'b.xml', docents_fora: ['Prof 9'] }), foto)
  // L'idioma o el nom del centre sí, encara que després es pugi un logo
  for (const canvi of [{ idioma: 'es' }, { institucio_display_name: 'Un altre' }]) {
    assert.notEqual(fotoSistema({ ...desat, ...canvi, logo_path: 'logo.png' }), foto)
  }
})
