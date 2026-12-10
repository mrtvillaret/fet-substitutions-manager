import clientApi from './client.js'

// Es conserva la resposta HTTP completa (cos i capçaleres) i el rebuig original.
export const surt = (...args) => clientApi.post('/api/logout', ...args)

export const perfil = (...args) => clientApi.get('/api/users/profile', ...args)

export const entra = (...args) => clientApi.post('/api/login', ...args)
// Si una petició és la d'entrar (la d'aquesta instal·lació o d'una altra)
export const esEntrada = (url) => String(url || '').split('?')[0].endsWith('/api/login')

export const entraDelegacio = (delegacio, ...args) =>
  clientApi.post(`${delegacio.replace(/\/$/, '')}/api/login`, ...args)

export const canviaContrasenya = (...args) => clientApi.put('/api/users/profile/password', ...args)

export const tancaAltresSessions = (...args) => clientApi.post('/api/users/profile/tancar-altres-sessions', ...args)

export const canviaCentre = (...args) => clientApi.post('/api/users/profile/institucio', ...args)

export const llista = (...args) => clientApi.get('/api/users', ...args)

export const edita = (id, ...args) => clientApi.put(`/api/users/${id}`, ...args)

export const crea = (...args) => clientApi.post('/api/users', ...args)

export const desactiva = (id, ...args) => clientApi.delete(`/api/users/${id}`, ...args)

export const esborra = (id, ...args) => clientApi.delete(`/api/users/${id}/hard`, ...args)
