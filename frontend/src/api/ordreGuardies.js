import clientApi from './client.js'

// L'«Ordre de guàrdies» (pantalla de Substitucions): què mostra el diàleg, els
// valors per defecte del centre (només un admin) i l'exportació (Blob; no desa res).
export const dialeg = async (data) => (await clientApi.get('/api/ordre-guardies', { params: { data } })).data

export const desaPerDefecte = (data, tria) => clientApi.put('/api/ordre-guardies', tria, { params: { data } })

// `orientacio`: només per a l'ODT i el DOCX (sense, horitzontal). `opcions`: `fetes`, el «(n/total)» al costat de
// cada nom; només superadmin, `tocava` (fetes / part de la quota a la franja) i `anteriors` (els que ja no hi són)
export const exporta = (data, format, tria, orientacio, { fetes = false, tocava = false, anteriors = false } = {}) =>
  clientApi.post('/api/ordre-guardies/exporta', tria, {
    params: { data, format, orientacio, fetes, tocava, anteriors },
    responseType: 'blob'
  })
