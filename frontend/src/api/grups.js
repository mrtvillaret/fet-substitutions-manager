import clientApi from './client.js'

export const reforc = async (activitat, data) =>
  (await clientApi.get(`/api/grups/reforcos/${encodeURIComponent(activitat)}`, { params: { data } })).data

export const desaPeriode = async (cos) => (await clientApi.post('/api/grups/periode', cos)).data

export const llista = async (data, ...opcions) => (await clientApi.get(`/api/grups/${data}`, ...opcions)).data

export const desa = async (data, cos) => (await clientApi.put(`/api/grups/${data}`, cos)).data

export const amagats = async () => (await clientApi.get('/api/grups-amagats')).data

export const desaAmagats = async (grups) => (await clientApi.put('/api/grups-amagats', { grups })).data

export const abreviatures = async () => (await clientApi.get('/api/config/abreviatures')).data
export const creaAbreviatura = async (cos) => (await clientApi.post('/api/config/abreviatures', cos)).data
export const editaAbreviatura = async (id, cos) => (await clientApi.put(`/api/config/abreviatures/${id}`, cos)).data
export const esborraAbreviatura = async (id) => (await clientApi.delete(`/api/config/abreviatures/${id}`)).data
