// Tanca les absències una per una i s'atura al primer error: retorna les que
// s'han tancat i l'error, si n'hi ha hagut (les altres queden a la llista).
export const tancaUnaPerUna = async (absencies, tanca) => {
  const tancades = []
  for (const absencia of absencies) {
    try {
      await tanca(absencia)
    } catch (error) {
      return { tancades, error }
    }
    tancades.push(absencia)
  }
  return { tancades, error: null }
}
