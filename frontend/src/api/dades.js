import clientApi from './client.js'

export const professors = async () => (await clientApi.get('/api/dades/professors')).data
export const reanomenaProfessor = async (cos) => (await clientApi.post('/api/dades/professors/reanomena', cos)).data
export const analitzaPurga = async (cos) => (await clientApi.post('/api/dades/purga/analitzar', cos)).data
export const executaPurga = async (cos) => (await clientApi.post('/api/dades/purga/executar', cos)).data
