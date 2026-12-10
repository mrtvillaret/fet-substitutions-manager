import clientApi from './client.js'

// Es conserva la resposta HTTP completa (cos i capçaleres) i el rebuig original.
export const llista = (...args) => clientApi.get('/api/settings/institucions', ...args)

export const edita = (slug, ...args) => clientApi.put(`/api/settings/institucions/${slug}`, ...args)

export const crea = (...args) => clientApi.post('/api/settings/institucions', ...args)

export const estat = (slug, ...args) => clientApi.put(`/api/settings/institucions/${slug}/status`, ...args)
