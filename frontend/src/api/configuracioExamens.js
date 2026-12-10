import clientApi from './client.js'

const multipart = { headers: { 'Content-Type': 'multipart/form-data' } }
const get = async (url) => (await clientApi.get(url)).data
const post = async (url, cos, opcions) =>
  (await (opcions ? clientApi.post(url, cos, opcions) : clientApi.post(url, cos))).data
const put = async (url, cos) => (await clientApi.put(url, cos)).data
const del = async (url, opcions) => (await (opcions ? clientApi.delete(url, opcions) : clientApi.delete(url))).data

export const nivells = () => get('/api/config/nivells')
export const creaNivell = (cos) => post('/api/config/nivells', cos)
export const mouNivell = (codi, direccio) => put(`/api/config/nivells/${encodeURIComponent(codi)}/ordre`, { direccio })
export const assignatures = (nivell) => get(`/api/config/assignatures/${nivell}`)
export const creaAssignatura = (nivell, cos) => post(`/api/config/assignatures/${nivell}`, cos)
export const esborraAssignatura = (nivell, nom) => del(`/api/config/assignatures/${nivell}/${encodeURIComponent(nom)}`)
export const grups = (nivell) => get(`/api/config/grups/${nivell}`)
export const creaGrup = (nivell, cos) => post(`/api/config/grups/${nivell}`, cos)
export const aules = () => get('/api/config/aules')
export const creaAula = (cos) => post('/api/config/aules', cos)
export const esborraAula = (codi) => del(`/api/config/aules/${encodeURIComponent(codi)}`)
export const comptaAssignacions = (url) => get(`${url}/assignacions`)
export const esborraElement = (url, ambAssignacions) => del(url, { params: { amb_assignacions: ambAssignacions } })

export const assignacionsObsoletes = () => get('/api/config/assignacions-obsoletes')
export const assignacions = () => get('/api/config/assignacions')
export const creaAssignacio = (cos) => post('/api/config/assignacions', cos)
export const editaAssignacio = (id, cos) => put(`/api/config/assignacions/${id}`, cos)
export const esborraAssignacio = (id) => del(`/api/config/assignacions/${id}`)
export const esborraAssignacions = (cos) => del('/api/config/assignacions', { data: cos })

export const previsualitzaImportacio = () => get('/api/config/importar-assignacions/preview')
export const simulaImportacio = (cos) => post('/api/config/importar-assignacions/dry-run', cos)
export const simulaImportacioCsv = (formData) =>
  post('/api/config/importar-assignacions-csv/dry-run', formData, multipart)
export const importaCsv = (formData) => post('/api/config/importar-assignacions-csv', formData, multipart)
export const importa = (cos) => post('/api/config/importar-assignacions', cos)

export const afinitats = () => get('/api/config/afinitats')
export const desaAfinitats = (cos) => put('/api/config/afinitats', cos)
export const editaElement = (url, cos) => put(url, cos)
