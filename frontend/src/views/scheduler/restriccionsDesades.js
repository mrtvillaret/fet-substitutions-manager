// Desar les restriccions sense perdre el que la pantalla no coneix: les claus que no
// edita (de les restriccions dures, les preferències i els pesos) es tornen a enviar tal com
// es van carregar, i també el pes (`_pes_<assignatura>`) dels exàmens que continuen fixats.
const CLAUS_FIXES = ['assignatures_dia_fix', 'assignatures_hora_fix']

export function ambElQueNoConeix(carregades, noves) {
  const abans = carregades || {}
  const duresAbans = abans.restriccions_dures || {}
  const dures = { ...duresAbans, ...noves.restriccions_dures }
  for (const clau of CLAUS_FIXES) {
    const fixades = { ...(noves.restriccions_dures?.[clau] || {}) }
    for (const [k, v] of Object.entries(duresAbans[clau] || {})) {
      if (k.startsWith('_pes_') && k.slice(5) in fixades) fixades[k] = v
    }
    dures[clau] = fixades
  }
  return {
    ...abans,
    ...noves,
    restriccions_dures: dures,
    preferencies: { ...(abans.preferencies || {}), ...noves.preferencies },
    pesos_optimitzacio: { ...(abans.pesos_optimitzacio || {}), ...noves.pesos_optimitzacio }
  }
}

// Les files de la pantalla, amb la forma que tenen al backend
export function restriccionsDeLesFiles({ professors, diesHores, preferencies, incompatibilitats, mateixSlot, horariEstricte, slotsValids }) {
  const dures = {
    no_mateix_dia: [],
    no_mateix_slot: {},
    mateix_slot: [],
    assignatures_dia_fix: {},
    assignatures_hora_fix: {},
    assignatures_slot_prohibit: [],
    professors_horari_estricte: [...horariEstricte],
    professors_limit_dies_especifics: {},
    slots_valids_per_nivell: slotsValids
  }
  const prefs = { mateix_dia: [], dies_diferents: [], mateix_slot: [] }

  diesHores.forEach((row) => {
    if (row.tipus === 'prohibir') {
      dures.assignatures_slot_prohibit.push({
        assignatures: row.assignatures || [],
        dia: row.dia || '',
        hora: row.hora || ''
      })
    } else {
      // tipus === 'fixar' (o legacy sense tipus)
      for (const ass of (row.assignatures || [])) {
        if (row.dia) dures.assignatures_dia_fix[ass] = row.dia
        if (row.hora) dures.assignatures_hora_fix[ass] = row.hora
      }
    }
  })

  incompatibilitats.forEach((row) => {
    dures.no_mateix_slot[row.nom] = row.assignatures || []
    dures.no_mateix_slot[`_pes_${row.nom}`] = row.pes ?? 100
  })

  dures.mateix_slot = mateixSlot
    .map((row) => ({
      nom: row.nom || '',
      assignatures: row.assignatures || []
    }))
    .filter((row) => (row.assignatures || []).length >= 1)

  professors.forEach((row) => {
    dures.professors_limit_dies_especifics[row.professor] = {
      assignatures: row.assignatures || [],
      dies_restringits: row.dies || [],
      max_examens: row.max_examens ?? 0,
      pes_penalitzacio: row.pes ?? 0
    }
  })

  preferencies.forEach((row) => {
    const assignatures = row.assignatures || []
    if (!assignatures.length) return
    const pes = row.pes ?? 75
    if (row.tipus === 'mateix_dia') {
      prefs.mateix_dia.push({ assignatures, pes })
      return
    }
    if (row.tipus === 'dies_diferents') {
      if (pes >= 100) dures.no_mateix_dia.push(assignatures)
      else prefs.dies_diferents.push({ assignatures, pes })
      return
    }
    if (row.tipus === 'mateix_slot') {
      prefs.mateix_slot.push({ assignatures, pes })
      return
    }
    if (row.tipus === 'no_mateix_dia') dures.no_mateix_dia.push(assignatures)
  })

  return { restriccions_dures: dures, preferencies: prefs }
}
