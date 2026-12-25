// Punts de tall per al JS: el matchMedia del menú i els breakpoints dels
// diàlegs de PrimeVue. Al CSS no hi pot haver variables dins de @media: allà
// són números, amb aquests mateixos valors.
export const TALL_MOBIL = 720 // menú del mòbil i diàlegs a gairebé tota l'amplada (el de PrimeVue)
export const TALL_COMPACTE = 520 // botons a tota l'amplada i diàlegs estrets

export const finsA = (px) => `(max-width: ${px}px)`
export const dialegFinsA = (px, amplada) => ({ [`${px}px`]: amplada })
