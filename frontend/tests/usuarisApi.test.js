import { provaCrides, COS, ESBORRA, LECTURA } from './support/crides.js'
import * as api from '../src/api/usuaris.js'

// Cada funció: [funció, mètode HTTP, arguments, URL, arguments HTTP que passen tal qual]
provaCrides([
  [api.surt, 'post', [], '/api/logout', COS],
  [api.perfil, 'get', [], '/api/users/profile', LECTURA],
  [api.entra, 'post', [], '/api/login', COS],
  [api.entraDelegacio, 'post', ['/demo/'], '/demo/api/login', COS],
  [api.canviaContrasenya, 'put', [], '/api/users/profile/password', COS],
  [api.tancaAltresSessions, 'post', [], '/api/users/profile/tancar-altres-sessions', COS],
  [api.canviaCentre, 'post', [], '/api/users/profile/institucio', COS],
  [api.llista, 'get', [], '/api/users', LECTURA],
  [api.edita, 'put', ['7'], '/api/users/7', COS],
  [api.crea, 'post', [], '/api/users', COS],
  [api.desactiva, 'delete', ['7'], '/api/users/7', ESBORRA],
  [api.esborra, 'delete', ['7'], '/api/users/7/hard', ESBORRA]
])
