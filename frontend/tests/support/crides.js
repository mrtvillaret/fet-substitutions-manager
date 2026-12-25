import { test } from 'node:test'
import assert from 'node:assert/strict'
import clientApi from '../../src/api/client.js'

// Arguments HTTP de prova que les funcions de src/api/ han de passar tal qual
export const LECTURA = [{ params: { hores: ['08:00', '09:00'] }, responseType: 'blob', _silent: true, signal: null }]
export const COS = [{ valor: 7 }, { headers: { 'Content-Type': 'multipart/form-data' }, timeout: 300000, baseURL: '' }]
export const ESBORRA = [{ data: { ids: [7] }, params: { amb_assignacions: true } }]

// Crida una funció de src/api/ amb un client HTTP fals: el posa al client
// compartit (cada mètode delega al fals en el moment de la crida, de manera que
// el fals es pot canviar a mig test), hi crida la funció i en acabar el treu.
const METODES = ['get', 'post', 'put', 'patch', 'delete']
export const amb = async (client, funcio, ...args) => {
  const originals = METODES.map(metode => clientApi[metode])
  for (const metode of METODES) clientApi[metode] = (...a) => client[metode](...a)
  try {
    return await funcio(...args)
  } finally {
    METODES.forEach((metode, i) => { clientApi[metode] = originals[i] })
  }
}

// Per a cada fila [funció de src/api/, mètode, arguments, URL, arguments HTTP]:
// fa una sola petició amb el mètode i la URL, hi passa els arguments HTTP tal
// qual, retorna la resposta sencera i deixa passar l'error original.
export const provaCrides = (files) => {
  for (const [funcio, metode, args, url, argumentsHttp] of files) {
    test(`${funcio.name}: URL, mètode, arguments, resposta i errors intactes`, async () => {
      const resposta = { data: { resultat: true }, headers: { 'content-disposition': 'filename="prova.pdf"' } }
      const peticions = []
      const client = { [metode]: async (...a) => { peticions.push(a); return resposta } }
      assert.equal(await amb(client, funcio, ...args, ...argumentsHttp), resposta)
      assert.deepEqual(peticions, [[url, ...argumentsHttp]])
      const error = new Error('error original')
      client[metode] = async () => { throw error }
      await assert.rejects(amb(client, funcio, ...args, ...argumentsHttp), e => e === error)
    })
  }
}

// Un client HTTP fals: desa cada petició ([mètode, ...arguments]) i respon `{ data: resposta }`
export const clientFals = (resposta = {}) => {
  const peticions = []
  const client = {}
  for (const metode of ['get', 'post', 'put', 'patch', 'delete']) {
    client[metode] = async (...args) => {
      peticions.push([metode, ...args])
      return { data: resposta }
    }
  }
  return { client, peticions }
}
