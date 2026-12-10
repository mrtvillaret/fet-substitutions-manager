import clientApi from './client.js'

// Resposta HTTP completa: conserva el cos, les capçaleres i el rebuig original.

// Els PDF (i els informes en PDF) arriben com a Blob
const ambBlob = (params) => ({ params, responseType: 'blob' })

export const complet = (data, params) => clientApi.get(`/api/pdf/complete/${data}`, ambBlob(params))

export const vigilanciesDelDia = (data, params) => clientApi.get(`/api/pdf/vigilancies/${data}`, ambBlob(params))

export const vigilanciesInterval = (params) => clientApi.get('/api/pdf/vigilancies/interval', ambBlob(params))

export const informeDireccio = (params) => clientApi.get('/api/informes/direccio', ambBlob(params))

export const informeProfessor = (params) => clientApi.get('/api/informes/professor', ambBlob(params))

export const creaDisponiblesTotsDies = (...args) => clientApi.post('/api/pdf/disponibles-tots-dies', ...args)

export const preferencies = (...args) => clientApi.get('/api/pdf/preferences', ...args)

export const desaPreferencies = (...args) => clientApi.put('/api/pdf/preferences', ...args)

export const validacions = (data, ...args) => clientApi.get(`/api/pdf/${data}/validacions`, ...args)

export const comptesSenseNivell = (...args) => clientApi.get('/api/pdf/vigilancies/comptes-sense-nivell', ...args)
