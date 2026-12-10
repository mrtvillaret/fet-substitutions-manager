import clientApi from './client.js'

export const llegeix = async () => (await clientApi.get('/api/settings')).data
export const idiomes = async () => (await clientApi.get('/api/settings/idiomes')).data
export const versionsXml = async () => (await clientApi.get('/api/settings/xml-versions')).data
export const logo = async (ts) =>
  (await clientApi.get('/api/files/logo', { responseType: 'blob', params: { ts }, _silent: [404] })).data
export const editaVersioXml = async (id, cos) => (await clientApi.put(`/api/settings/xml-versions/${id}`, cos)).data
export const esborraVersioXml = async (id) => (await clientApi.delete(`/api/settings/xml-versions/${id}`)).data
const multipart = { headers: { 'Content-Type': 'multipart/form-data' } }
export const pujaLogo = async (formData) => (await clientApi.post('/api/files/upload-logo', formData, multipart)).data
export const desa = async (cos) => (await clientApi.put('/api/settings', cos)).data
// Els 400 de la pujada els diu la pantalla (SystemTab): uns són preguntes, no errors
export const pujaXml = async (formData) =>
  (await clientApi.post('/api/files/upload-xml', formData, { ...multipart, _silent: [400] })).data
