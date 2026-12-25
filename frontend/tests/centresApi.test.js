import { provaCrides, COS, LECTURA } from './support/crides.js'
import * as api from '../src/api/centres.js'

// Cada funció: [funció, mètode HTTP, arguments, URL, arguments HTTP que passen tal qual]
provaCrides([
  [api.llista, 'get', [], '/api/settings/institucions', LECTURA],
  [api.edita, 'put', ['7'], '/api/settings/institucions/7', COS],
  [api.crea, 'post', [], '/api/settings/institucions', COS],
  [api.estat, 'put', ['7'], '/api/settings/institucions/7/status', COS]
])
