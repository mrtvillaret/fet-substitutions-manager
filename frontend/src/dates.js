// Una data (Date) com a AAAA-MM-DD, en hora local: el format de les dates de
// l'API. (toISOString() faria servir l'hora UTC i podria canviar de dia.)
export const dataIso = (d) => {
  if (!d) return null
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const dd = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${dd}`
}

// "2026-10-19" → "19/10/2026"
export const dataAmbAny = (iso) => {
  const [any, mes, dia] = (iso || '').split('-')
  return any && mes && dia ? `${dia}/${mes}/${any}` : iso
}

// Els dies de la setmana d'una llista de codis ("wednesday,friday", els de
// l'API) a l'idioma de la pantalla i units com toca: «dimecres i divendres»,
// «Wednesday and Friday». 1 de gener de 2024 va ser dilluns.
const CODIS_DIES = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
export const nomsDies = (codis, locale) => {
  const dia = new Intl.DateTimeFormat(locale, { weekday: 'long', timeZone: 'UTC' })
  const noms = (codis || '').split(',').filter(c => CODIS_DIES.includes(c))
    .map(c => dia.format(new Date(Date.UTC(2024, 0, 1 + CODIS_DIES.indexOf(c)))))
  return new Intl.ListFormat(locale, { type: 'conjunction' }).format(noms)
}

// El nom d'un dia tal com el dona el backend («Dilluns», «Dilluns 20/04») a
// l'idioma de la pantalla; si no es reconeix, tal qual.
const normalizeText = (value) => (value || '')
  .normalize('NFD')
  .replace(/[\u0300-\u036f]/g, '')
  .replace(/[_-]+/g, ' ')
  .replace(/[^a-zA-Z0-9\s]/g, ' ')
  .replace(/\s+/g, ' ')
  .trim()
  .toLowerCase()

// Els noms dels dies tal com els dona el backend, per l'índex de Date.getDay() (0 = diumenge)
export const NOMS_DIES_BACKEND = ['Diumenge', 'Dilluns', 'Dimarts', 'Dimecres', 'Dijous', 'Divendres', 'Dissabte']
export const nomDiaBackend = (data) => NOMS_DIES_BACKEND[data.getDay()]

// «dilluns» → 'scheduler.days.monday' (CODIS_DIES comença per dilluns; getDay, per diumenge)
const BACKEND_DAY_I18N_KEYS = Object.fromEntries(
  NOMS_DIES_BACKEND.map((nom, i) => [normalizeText(nom), `scheduler.days.${CODIS_DIES[(i + 6) % 7]}`])
)
export const localizeBackendDayName = (dayName, t) => {
  // «Dilluns 20/04»: el backend hi afegeix la data; es tradueix el nom del dia
  const [, nom, resta] = String(dayName || '').match(/^(\S+)(.*)$/s) || [null, dayName, '']
  const key = BACKEND_DAY_I18N_KEYS[normalizeText(nom)]
  if (!key || typeof t !== 'function') return dayName
  const translated = t(key)
  return translated ? `${translated}${resta}` : dayName
}

// Una data a l'idioma de la pantalla: «dilluns, 20 d'abril del 2026» i «20/04/2026»
const LOCALE_PER_DEFECTE = 'ca-ES'

// El locale de l'Intl per a l'idioma de la pantalla (ca, es, en, it); l'anglès, en-GB (dia/mes)
const LOCALES = { ca: 'ca-ES', es: 'es-ES', en: 'en-GB', it: 'it-IT' }
export const localeDeLIdioma = (idioma) => LOCALES[idioma] || LOCALE_PER_DEFECTE
export const dataLlarga = (data, locale) =>
  data.toLocaleDateString(locale || LOCALE_PER_DEFECTE, { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' })
export const dataCurta = (data, locale) =>
  data.toLocaleDateString(locale || LOCALE_PER_DEFECTE, { day: '2-digit', month: '2-digit', year: 'numeric' })
