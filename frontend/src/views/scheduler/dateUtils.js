import { dataIso } from '../../dates'

export const formatDateLocal = (date) =>
  (date instanceof Date && !isNaN(date.getTime()) ? dataIso(date) : null)

export const toDomId = (value) => String(value || '')
  .normalize('NFD')
  .replace(/[\u0300-\u036f]/g, '')
  .replace(/[^a-zA-Z0-9_-]/g, '-')
  .replace(/-+/g, '-')
  .replace(/^-|-$/g, '')

export const isSameDay = (date1, date2) => {
  if (!(date1 instanceof Date) || !(date2 instanceof Date)) return false
  return date1.getFullYear() === date2.getFullYear() &&
    date1.getMonth() === date2.getMonth() &&
    date1.getDate() === date2.getDate()
}

export const parseIsoLocal = (iso) => {
  if (typeof iso !== 'string') return null
  const parts = iso.split('-')
  if (parts.length !== 3) return null
  const date = new Date(parseInt(parts[0], 10), parseInt(parts[1], 10) - 1, parseInt(parts[2], 10))
  return isNaN(date.getTime()) ? null : date
}

export const formatLocalDate = (date) => (date instanceof Date ? dataIso(date) : date)

const getWeekNumber = (date) => {
  const d = new Date(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()))
  const dayNum = d.getUTCDay() || 7
  d.setUTCDate(d.getUTCDate() + 4 - dayNum)
  const yearStart = new Date(Date.UTC(d.getUTCFullYear(), 0, 1))
  return Math.ceil((((d - yearStart) / 86400000) + 1) / 7)
}

// Les dates triades, per setmanes i en ordre: [{ numSetmana, diesNom: { Dilluns: Date, ... } }]
// (la graella de resultats i el cos de la publicació)
export const setmanesDeLesDates = (dates) => {
  const setmanes = []
  for (const data of [...dates].sort((a, b) => a - b)) {
    const numSetmana = getWeekNumber(data)
    if (setmanes.at(-1)?.numSetmana !== numSetmana) setmanes.push({ numSetmana, diesNom: {} })
    const diaNom = data.toLocaleDateString('ca-ES', { weekday: 'long' })
    setmanes.at(-1).diesNom[diaNom.charAt(0).toUpperCase() + diaNom.slice(1)] = data
  }
  return setmanes
}
