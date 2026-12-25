// Les franges vàlides de cada nivell ({nivell: Set("dia-hora")}), com les desa el backend:
// {nivell: {dia: [hores]}}. La graella antiga que les editava ja no hi és: només es tornen a
// enviar les que s'han carregat.
export function useSchedulerSlotsConfig({ slotsValidsPerNivell }) {
  const serialitzarSlotsValidsPerNivell = () => {
    const payload = {}
    const map = slotsValidsPerNivell.value || {}
    Object.entries(map).forEach(([nivell, set]) => {
      if (!(set instanceof Set)) return
      const perDia = {}
      set.forEach((key) => {
        const [dia, hora] = key.split('-')
        if (!perDia[dia]) perDia[dia] = []
        perDia[dia].push(hora)
      })
      Object.keys(perDia).forEach((dia) => {
        perDia[dia] = Array.from(new Set(perDia[dia]))
      })
      payload[nivell] = perDia
    })
    return payload
  }

  return { serialitzarSlotsValidsPerNivell }
}
