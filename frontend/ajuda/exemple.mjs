// L'horari d'exemple (data/exemple/teachers.xml) en cada idioma, per a les captures de l'ajuda.
const COLUMNES = ['es', 'en', 'it']
const NOMS = {
  'Dilluns': ['Lunes', 'Monday', 'Lunedì'],
  'Dimarts': ['Martes', 'Tuesday', 'Martedì'],
  'Dimecres': ['Miércoles', 'Wednesday', 'Mercoledì'],
  'Dijous': ['Jueves', 'Thursday', 'Giovedì'],
  'Divendres': ['Viernes', 'Friday', 'Venerdì'],
  'Guàrdia': ['Guardia', 'Duty', 'Disposizione'],
  'Reforç': ['Refuerzo', 'Support', 'Recupero'],
  'ED': ['Equipo directivo', 'Management', 'Direzione'],
  'C.D.': ['Jefe dep.', 'Head of dept.', 'Capo dip.'],
  'Reunió 1': ['Reunión 1', 'Meeting 1', 'Riunione 1'],
  'Pares': ['Familias', 'Parents', 'Famiglie'],
  'Anglès': ['Inglés', 'English', 'Inglese'],
  'Anglès Complementària': ['Inglés complementaria', 'English extra', 'Inglese extra'],
  'Castellà': ['Castellano', 'Spanish', 'Spagnolo'],
  'Català': ['Catalán', 'Catalan', 'Catalano'],
  'Ciències-BG': ['Ciencias-BG', 'Bio-Geo', 'Scienze-BG'],
  'Ciències-FQ': ['Ciencias-FQ', 'Phys-Chem', 'Scienze-FC'],
  'CiènciesMonContemporani': ['Cultura científica', 'Contemporary science', 'Cultura scientifica'],
  'CiènciesNat': ['Ciencias Nat', 'Science', 'Scienze'],
  'E.F.': ['E.F.', 'P.E.', 'Ed. fisica'],
  'Filosofia': ['Filosofía', 'Philosophy', 'Filosofia'],
  'Història': ['Historia', 'History', 'Storia'],
  'Informàtica': ['Informática', 'Computing', 'Informatica'],
  'Matemàtiques': ['Matemáticas', 'Maths', 'Matematica'],
  'Música': ['Música', 'Music', 'Musica'],
  'Religió': ['Religión', 'R.E.', 'Religione'],
  'Socials': ['Sociales', 'Social studies', 'Studi sociali'],
  'Tecnologia': ['Tecnología', 'Technology', 'Tecnologia'],
  'Tutoria': ['Tutoría', 'Form time', 'Tutoria'],
  'PATI': ['RECREO', 'BREAK', 'INTERVALLO'],
  'Aula Informàtica': ['Aula informática', 'Computer room', 'Aula informatica']
}
const OPTATIVES = ['Optativa', 'Option ', 'Opzionale ']

export const activitatDe = (nom, idioma) => {
  const columna = COLUMNES.indexOf(idioma)
  if (columna < 0) return nom
  return NOMS[nom]?.[columna] ?? nom.replace(/^Optativa(?=\d)/, OPTATIVES[columna])
}

// Les activitats sense grup que no són a la taula de noms (reunions d'equip...) no surten a l'exemple
const senseActivitatsDeMes = (xml) => xml.replace(/<Hour name="[^"]*">([\s\S]*?)<\/Hour>/g, (hora, dins) => {
  const nom = dins.match(/<Subject name="([^"]*)"/)?.[1].trim()
  return nom === undefined || dins.includes('<Students') || nom in NOMS ? hora : hora.replace(dins, '')
})

export const tradueix = (xml, idioma) =>
  senseActivitatsDeMes(xml).replace(/(<(?:Day|Subject|Hour|Room) name=")([^"]*)"/g, (_tot, inici, nom) => `${inici}${activitatDe(nom.trim(), idioma)}"`)

// Els comptes inventats que surten a la pantalla d'usuaris
export const USUARIS = {
  ca: [['cap_estudis', 'admin'], ['guardies', 'user']],
  es: [['jefe_estudios', 'admin'], ['guardias', 'user']],
  en: [['deputy_head', 'admin'], ['cover_desk', 'user']],
  it: [['vicepreside', 'admin'], ['segreteria', 'user']]
}
