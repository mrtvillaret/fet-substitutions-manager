import clientApi from './client.js'

const get = async (url, opcions) => (await clientApi.get(url, opcions)).data

export const configuracio = (opcions) => get('/api/config', opcions)

export const professors = (opcions) => get('/api/professors', opcions)

export const professorsHorari = (opcions) => get('/api/horari/professors', opcions)

export const professorsTots = (opcions) => get('/api/horari/professors/all', opcions)

export const hores = (opcions) => get('/api/hores', opcions)

export const detectaGrups = (opcions) => get('/api/horari/grups/detectar', opcions)

export const detectaAssignatures = (opcions) => get('/api/horari/assignatures/detectar', opcions)
