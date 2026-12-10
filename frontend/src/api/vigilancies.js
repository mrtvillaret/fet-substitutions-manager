// Crides HTTP de les vigilàncies d'un dia (/api/vigilancies). Només les crides:
// cap estat ni cap missatge a l'usuari, que són de qui les fa servir.
import clientApi from './client.js'

const base = (data) => `/api/vigilancies/${data}`

// Les vigilàncies del dia, en l'ordre desat dins de cada hora
export const llista = async (data, ...opcions) => (await clientApi.get(base(data), ...opcions)).data

// Crea una vigilància; retorna la fila creada (amb l'id)
export const crea = async (data, fila) => (await clientApi.post(base(data), fila)).data.vigilancia

// Canvia els camps de `canvis`; retorna la resposta (amb el nou updated_at)
export const edita = async (data, id, canvis, ...opcions) =>
  (await clientApi.put(`${base(data)}/${id}`, canvis, ...opcions)).data

export const esborra = async (data, id, { updatedAt = null, force = false, silent = false } = {}) => {
  const params = {}
  if (updatedAt) params.updated_at = updatedAt
  if (force) params.force = true
  const opcions = { params }
  if (silent) opcions._silent = true
  await clientApi.delete(`${base(data)}/${id}`, opcions)
}

// Disponibles d'una consulta ({tipus, grups, aula}); els paràmetres buits no
// s'envien, igual que feia la vista quan construïa l'URL.
export const disponibles = async (data, hora, { tipus, grups, aula, vigilancia_id } = {}) => {
  let url = `${base(data)}/${encodeURIComponent(hora)}/disponibles`
  const params = new URLSearchParams()
  if (tipus) params.append('tipus', tipus)
  if (grups) params.append('grups', grups)
  if (aula) params.append('aula', aula)
  if (vigilancia_id) params.append('vigilancia_id', vigilancia_id)
  if (params.toString()) url += `?${params.toString()}`
  return (await clientApi.get(url)).data
}

// Disponibles per a moltes consultes ({hora, tipus, grups, aula}): {clau: [professors]}
export const disponiblesEnBloc = async (data, queries, ...opcions) =>
  (await clientApi.post(`${base(data)}/disponibles-batch`, { queries }, ...opcions)).data?.results || {}

// Tot el que té un professor a una hora (l'ajuda del vigilant)
export const ajudaVigilant = async (data, hora, nom) =>
  (await clientApi.get(`${base(data)}/${encodeURIComponent(hora)}/professor`, { params: { nom }, _silent: true })).data

export const configuracio = async (opcions) => (await clientApi.get('/api/vigilancies/config', opcions)).data

// Si l'ordre del dia té retocs fets a mà (que «Ordena» perdria)
export const teOrdreManual = async (data) => (await clientApi.get(`${base(data)}/ordre`)).data.ordre_manual

// Desa l'ordre de les files d'una hora (els ids, de la primera a l'última)
export const desaOrdre = async (data, hora, ids) => {
  await clientApi.put(`${base(data)}/ordre`, { hora, ids })
}

// «Ordena»: desa l'ordre automàtic de totes les hores
export const ordena = async (data) => (await clientApi.post(`${base(data)}/sort`)).data

export const assignaTitulars = async (data) => (await clientApi.post(`${base(data)}/assign/titulars`)).data

export const assignaPendents = async (data, disponibles) =>
  (await clientApi.post(`${base(data)}/assign/pendents?disponibles=${disponibles}`)).data

export const neteja = async (data) => (await clientApi.post(`${base(data)}/clear`)).data


// Conflictes del dia: la mateixa regla que la revisió i els PDF.
export const analisi = async (data, ...opcions) => (await clientApi.get(`${base(data)}/analisi`, ...opcions)).data
