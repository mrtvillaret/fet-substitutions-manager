// La «foto» dels camps de Sistema que desa el botó Desar, per saber si hi ha
// canvis sense desar. El logo, l'XML i els docents es desen a part: no hi són, i
// canviar-los no ha de fer oblidar els altres canvis pendents.
export const fotoSistema = (settings) => JSON.stringify({
  institucio_display_name: settings.institucio_display_name || '',
  idioma: settings.idioma || ''
})
