import clientApi from './client.js'

export const llista = async () => (await clientApi.get('/api/cursos')).data
export const validacioXml = async () => (await clientApi.get('/api/cursos/validacio-xml')).data
export const crea = async (cos) => (await clientApi.post('/api/cursos', cos)).data
export const edita = async (id, cos) => (await clientApi.put(`/api/cursos/${id}`, cos)).data
export const esborra = async (id) => (await clientApi.delete(`/api/cursos/${id}`)).data
