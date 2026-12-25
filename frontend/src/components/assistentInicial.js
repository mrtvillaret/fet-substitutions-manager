// Lògica de l'assistent inicial (AssistentInicial.vue)

// Les que gairebé segur que cobreixen classes, en els idiomes del gestor: surten proposades, i les primeres
const GUARDIES = /gu[aà]rdi|duty|cover|supply|a disposizione|supplenz|sostituzion|sustituc|substituc/i

export const filesDActivitats = (activitats) =>
  activitats.map((nom) => ({ nom, opcio: GUARDIES.test(nom) ? 1 : 0, calCobrir: false }))
    .sort((a, b) => b.opcio - a.opcio)

// Una categoria de Prioritats per opció; davant de tot, qui queda lliure («alliberat»)
export const categoriesDeLesOpcions = (files) => [
  ['alliberat'],
  ...[1, 2, 3].map((n) => files.filter(({ opcio }) => opcio === n).map(({ nom }) => nom)).filter((noms) => noms.length)
]
