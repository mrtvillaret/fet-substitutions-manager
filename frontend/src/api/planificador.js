import clientApi from './client.js'

// Es conserva la resposta HTTP completa (cos i capçaleres) i el rebuig original.
export const horari = (...args) => clientApi.get('/api/scheduler/horari', ...args)

export const pins = (...args) => clientApi.post('/api/scheduler/restriccions/pin', ...args)

export const recalculaCost = (...args) => clientApi.post('/api/scheduler/recalcular-cost', ...args)

export const publica = (...args) => clientApi.post('/api/scheduler/publicar', ...args)

export const restriccions = (...args) => clientApi.get('/api/scheduler/restriccions', ...args)

export const treuInexistents = (...args) => clientApi.post('/api/scheduler/restriccions/treure-inexistents', ...args)

export const ultimResultat = (...args) => clientApi.get('/api/scheduler/ultim-resultat', ...args)

export const cursDates = (...args) => clientApi.get('/api/scheduler/curs-dates', ...args)

export const desaConfiguracio = (...args) => clientApi.put('/api/scheduler/config', ...args)

export const desaDates = (...args) => clientApi.put('/api/scheduler/dates', ...args)

export const sessionsInfo = (nivells, ...args) =>
  clientApi.get(`/api/scheduler/sessions-info?nivells=${nivells}`, ...args)

export const configuracio = (...args) => clientApi.get('/api/scheduler/config', ...args)

export const dates = (...args) => clientApi.get('/api/scheduler/dates', ...args)

export const assignaturesActives = (...args) => clientApi.get('/api/scheduler/assignatures-actives', ...args)

export const motors = (...args) => clientApi.get('/api/scheduler/motors', ...args)

export const costosProfessors = (...args) => clientApi.get('/api/scheduler/costos-professors', ...args)

export const genera = (...args) => clientApi.post('/api/scheduler/generate', ...args)

export const analisi = (...args) => clientApi.post('/api/scheduler/analisi', ...args)

export const desaRestriccions = (...args) => clientApi.put('/api/scheduler/restriccions', ...args)

export const desaCostosProfessors = (...args) => clientApi.put('/api/scheduler/costos-professors', ...args)
