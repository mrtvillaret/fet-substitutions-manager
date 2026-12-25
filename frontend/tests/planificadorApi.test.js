import { provaCrides, COS, LECTURA } from './support/crides.js'
import * as api from '../src/api/planificador.js'

// Cada funció: [funció, mètode HTTP, arguments, URL, arguments HTTP que passen tal qual]
provaCrides([
  [api.horari, 'get', [], '/api/scheduler/horari', LECTURA],
  [api.pins, 'post', [], '/api/scheduler/restriccions/pin', COS],
  [api.recalculaCost, 'post', [], '/api/scheduler/recalcular-cost', COS],
  [api.publica, 'post', [], '/api/scheduler/publicar', COS],
  [api.restriccions, 'get', [], '/api/scheduler/restriccions', LECTURA],
  [api.treuInexistents, 'post', [], '/api/scheduler/restriccions/treure-inexistents', COS],
  [api.ultimResultat, 'get', [], '/api/scheduler/ultim-resultat', LECTURA],
  [api.cursDates, 'get', [], '/api/scheduler/curs-dates', LECTURA],
  [api.desaConfiguracio, 'put', [], '/api/scheduler/config', COS],
  [api.desaDates, 'put', [], '/api/scheduler/dates', COS],
  [api.sessionsInfo, 'get', ['ESO,BATX'], '/api/scheduler/sessions-info?nivells=ESO,BATX', LECTURA],
  [api.configuracio, 'get', [], '/api/scheduler/config', LECTURA],
  [api.dates, 'get', [], '/api/scheduler/dates', LECTURA],
  [api.assignaturesActives, 'get', [], '/api/scheduler/assignatures-actives', LECTURA],
  [api.motors, 'get', [], '/api/scheduler/motors', LECTURA],
  [api.costosProfessors, 'get', [], '/api/scheduler/costos-professors', LECTURA],
  [api.genera, 'post', [], '/api/scheduler/generate', COS],
  [api.analisi, 'post', [], '/api/scheduler/analisi', COS],
  [api.desaRestriccions, 'put', [], '/api/scheduler/restriccions', COS],
  [api.desaCostosProfessors, 'put', [], '/api/scheduler/costos-professors', COS]
])
