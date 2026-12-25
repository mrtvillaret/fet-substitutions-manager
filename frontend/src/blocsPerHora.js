// Les files d'una taula del dia per blocs d'hora, en l'ordre en què arriben (el de l'API)
export const blocsPerHora = (files) => {
  const perHora = new Map()
  for (const fila of files) {
    if (!perHora.has(fila.hora)) perHora.set(fila.hora, [])
    perHora.get(fila.hora).push(fila)
  }
  return [...perHora.entries()].map(([hora, files]) => ({ hora, files }))
}
