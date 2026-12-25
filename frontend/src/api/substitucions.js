// Crides HTTP de les substitucions d'un dia (/api/substitucions).
import clientApi from './client.js'

const base = (data) => `/api/substitucions/${data}`

export const llista = async (data, ordre) =>
  (await clientApi.get(base(data), { params: { ordre }, _silent: true })).data

export const llistaSimple = async (data, ...opcions) => (await clientApi.get(base(data), ...opcions)).data

export const llistaTotes = async (data, { silent = false } = {}) => {
  const url = `${base(data)}?include_all=true`
  return (await (silent ? clientApi.get(url, { _silent: true }) : clientApi.get(url))).data
}

export const genera = async (data, regenerarTot) =>
  (await clientApi.post(`${base(data)}/generar?regenerar_tot=${regenerarTot}`)).data

export const actualitza = async (data, hora, professorAbsent, cos, { silent = false } = {}) => {
  const peticio = [
    `${base(data)}/${encodeURIComponent(hora)}/${encodeURIComponent(professorAbsent)}`,
    cos
  ]
  if (silent) peticio.push({ _silent: true })
  return (await clientApi.put(...peticio)).data
}

export const desaAbsencies = async (data, professor, cos, { silent = false } = {}) => {
  const peticio = [`${base(data)}/absencies/${encodeURIComponent(professor)}`, cos]
  if (silent) peticio.push({ _silent: true })
  return (await clientApi.put(...peticio)).data
}

export const horesProfessor = async (data, professor) =>
  (await clientApi.get(`${base(data)}/hores-professor/${encodeURIComponent(professor)}`)).data

export const reassignaProblematiques = async (data) =>
  (await clientApi.post(`${base(data)}/reassign-problematics`)).data

// Totes les hores en una sola petició
export const disponiblesEnBloc = async (data, hores) =>
  (await clientApi.post(`${base(data)}/disponibles-batch`, { hores }, { _silent: true })).data?.results || {}

