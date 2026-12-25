import clientApi from './client.js'

export const llista = async () => (await clientApi.get('/api/absencies-cobertes')).data
export const crea = async (cos) => (await clientApi.post('/api/absencies-cobertes', cos)).data
export const edita = async (id, cos) => (await clientApi.put(`/api/absencies-cobertes/${id}`, cos)).data
export const esborra = async (id) => (await clientApi.delete(`/api/absencies-cobertes/${id}`)).data
