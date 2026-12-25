import clientApi from './client.js'

// Resposta HTTP completa: conserva el cos, les capçaleres i el rebuig original.
export const franges = (...args) => clientApi.get('/api/estadistiques/franges', ...args)

export const professor = (nom, ...args) =>
  clientApi.get(`/api/estadistiques/professor/${encodeURIComponent(nom)}`, ...args)

export const detallClasses = (...args) => clientApi.get('/api/estadistiques/classes/detall', ...args)

export const batch = (...args) => clientApi.get('/api/estadistiques/batch', ...args)
