// Instància HTTP única de l'aplicació, amb la seva configuració global i la
// política dels errors. L'aplicació (useAplicacio) només hi posa què fer quan
// es perd la sessió i com s'avisa.
import axios from 'axios'
import { esDetallDePantalla, esErrorSilencios } from './errors.js'

// Un 401: la sessió. La resta, un avís, llevat dels que gestiona la pantalla
// (`_silent` o un detall per a la pantalla). L'error sempre arriba a qui ha cridat.
export const gestorErrors = ({ sessioPerduda, avisa }) => async (error) => {
  if (error?.response?.status === 401) sessioPerduda(error)
  else if (!esErrorSilencios(error) && !esDetallDePantalla(error)) await avisa(error)
  return Promise.reject(error)
}

// `base`: la instal·lació on s'ha obert la pàgina ('' o '/demo').
export const configuraClient = ({ base, ...gestors }) => {
  axios.defaults.withCredentials = true
  axios.defaults.baseURL = base.replace(/\/$/, '')
  axios.interceptors.response.use((response) => response, gestorErrors(gestors))
}

export default axios
