// Un filtre de llista sense cap valor triat: «Tots». És un valor propi, no el text
// traduït (que canvia amb l'idioma i podria coincidir amb un nivell o una aula).
export const TOTS = '__tots__'

// Les opcions d'un desplegable de filtre: «Tots» i cada valor, amb la seva etiqueta.
export const opcionsFiltre = (etiquetaTots, valors) => [
  { label: etiquetaTots, value: TOTS },
  ...valors.map(valor => ({ label: valor, value: valor }))
]

// Si un filtre en deixa passar un valor.
export const passa = (filtre, valor) => !filtre || filtre === TOTS || filtre === valor

// Les opcions d'un camp que es pot deixar buit: la primera, el marcador (p. ex. «-- Grups --»)
// amb el valor '' (el desplegable el veu buit i hi mostra el marcador), i després cada valor.
export const opcionsAmbBuit = (marcador, valors) => [
  { label: marcador, value: '' },
  ...valors.map(valor => ({ label: valor, value: valor }))
]
