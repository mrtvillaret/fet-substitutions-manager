import clientApi from './client.js'

export const activitatsAlliberables = async (opcions) =>
  (await clientApi.get('/api/prioritats/activitats-alliberables', opcions)).data
export const desaActivitatsAlliberables = async (cos) =>
  (await clientApi.put('/api/prioritats/activitats-alliberables', cos)).data
export const noSubstituir = async () => (await clientApi.get('/api/prioritats/no-substituir')).data
export const assignatures = async () => (await clientApi.get('/api/prioritats/assignatures')).data
export const categories = async () => (await clientApi.get('/api/prioritats/categories')).data
export const desaTot = async (cos) => (await clientApi.put('/api/prioritats/desar-tot', cos)).data
// `data` (AAAA-MM-DD, opcional): des de quan val el canvi; sense, avui.
export const afegeixNoSubstituir = async (assignatura, data) =>
  (await clientApi.post('/api/prioritats/no-substituir', data ? { assignatura, data } : { assignatura })).data
export const esborraNoSubstituir = async (assignatura, data) => {
  const url = `/api/prioritats/no-substituir/${encodeURIComponent(assignatura)}`
  return (await (data ? clientApi.delete(url, { params: { data } }) : clientApi.delete(url))).data
}
