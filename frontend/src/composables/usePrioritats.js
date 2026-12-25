import { avisaError, avisaFallada, detallDError } from '../api/errors.js'
import { ref, computed, onMounted, watch } from 'vue'
import * as apiPdf from '../api/pdf'
import { desaPdf } from '../desaPdf.js'
import { ambDataTreball, dataTreball } from '../dataTreball'
import { detectaAssignatures } from '../api/horari'
import * as apiPrioritats from '../api/prioritats'
import { dataAmbAny, dataCurta, dataIso } from '../dates'
import { novesAmbGrup } from '../noSubstituirAmbGrup'

export function usePrioritats(dependents) {
  const { t, locale, toast, confirmaEsborrar } = dependents

  // Data en format ISO (per l'endpoint) i text (per mostrar), + versió d'XML vigent
  const dataISO = computed(() => dataIso(dataTreball.value))
  const dataText = computed(() => dataCurta(dataTreball.value, locale.value))
  const xmlDataInici = ref(null)
  const teBuits = ref(false)
  const xmlVersioText = computed(() => (xmlDataInici.value ? dataAmbAny(xmlDataInici.value) : ''))

  // Assignatures que no surten a l'XML però es poden assignar (grups sense classe)
  const ASSIGNATURES_SINTETIQUES = ['alliberat']

  // No substituir: les vigents avui (`noSubstituir`) i, amb dates, les que
  // comencen o acaben més endavant (`entradesNoSubstituir`)
  const noSubstituir = ref([])
  const entradesNoSubstituir = ref([])
  const mostrarDialogNoSubstituir = ref(false)
  const novesNoSubstituir = ref([])
  // La llista de partida del diàleg: el que ja hi ha. Si un desar falla a
  // mig camí, s'hi sumen els canvis que sí que s'han fet, perquè tornar a
  // desar no els reenviï (amb una data futura, no surten a la llista d'avui)
  const baseNoSubstituir = ref(null)
  // Data dels canvis del diàleg: avui per defecte; si és passada, avís
  const dataCanvisNoSubst = ref(new Date())
  const avuiIso = () => dataIso(new Date())
  const dataCanvisNoSubstPassada = computed(() =>
    !!dataCanvisNoSubst.value && dataIso(dataCanvisNoSubst.value) < avuiIso())
  // Les vigents avui que deixaran de ser-hi: {assignatura: 'dd/mm/aaaa'}
  const fiNoSubstituir = computed(() => Object.fromEntries(
    entradesNoSubstituir.value
      .filter(e => e.vigent_fins_a && noSubstituir.value.includes(e.assignatura))
      .map(e => [e.assignatura, dataAmbAny(e.vigent_fins_a)])))
  // Les que encara no valen: comencen en una data futura
  const futuresNoSubstituir = computed(() =>
    entradesNoSubstituir.value.filter(e => e.vigent_des_de && e.vigent_des_de > avuiIso()))

  // Prioritats
  const ordreCategories = ref([])  // Array de {categories: ["Reforç", "alliberat"], activa: true}
  const pesos = ref({})  // {assignatura: pes}
  const prioritiesSnapshot = ref('')
  const categoriaSeleccionada = ref(null)
  // La posició de la fila seleccionada a la llista; null si no n'hi ha cap (o
  // ja no hi és: després de desar, la llista es torna a llegir)
  const categoriaSeleccionadaIndex = computed(() => {
    const idx = ordreCategories.value.indexOf(categoriaSeleccionada.value)
    return idx === -1 ? null : idx
  })
  const mostrarDialogAfegirCategoria = ref(false)
  const novaCategoria = ref('')
  const desantPrioritats = ref(false)

  // Diàleg afegir assignatura a categoria
  const mostrarDialogAfegirAssignatura = ref(false)
  const categoriaAfegirAssignaturaIdx = ref(null)
  const assignaturesDisponibles = ref([])
  // Les activitats que tenen grup a l'horari vigent (per a l'avís de «No substituir»)
  const assignaturesAmbGrup = ref([])

  // Opcions dels desplegables: assignatures de l'XML + les sintètiques
  // (alliberat…) + les que ja estan configurades (encara que vinguin d'un altre
  // XML), perquè totes es mostrin marcades i no se'n perdi cap en canviar de data.
  const opcionsCategoria = computed(() => {
    const idx = categoriaAfegirAssignaturaIdx.value
    const existents = idx !== null ? (ordreCategories.value[idx]?.categories || []) : []
    return Array.from(new Set([
      ...assignaturesDisponibles.value,
      ...ASSIGNATURES_SINTETIQUES,
      ...existents,
    ])).sort()
  })
  // El «no substituir» pot incloure l'opció BUIDA (hores amb Subject buit), que
  // necessita etiqueta pròpia; per això les opcions són objectes {label, value}.
  const opcionsNoSubst = computed(() => {
    const vals = new Set([
      ...assignaturesDisponibles.value,
      ...ASSIGNATURES_SINTETIQUES,
      ...noSubstituir.value,
    ])
    if (teBuits.value || noSubstituir.value.includes('')) vals.add('')
    return Array.from(vals).sort().map(v => ({
      label: v === '' ? t('common.empty') : v,
      value: v,
    }))
  })
  const assignaturesSeleccionades = ref([])
  // Les que s'afegeixen a «No substituir» i tenen grup: avís informatiu
  const avisAmbGrup = computed(() =>
    novesAmbGrup(novesNoSubstituir.value, noSubstituir.value, assignaturesAmbGrup.value)
      .map(a => a === '' ? t('common.empty') : a)
  )

  // Activitats sense grup que es poden alliberar
  const activitatsAlliberables = ref([])
  const activitatsPerDefecte = ref([])
  const activitatsDisponibles = ref([])
  const desantAlliberables = ref(false)
  const filtreAlliberables = ref('')
  // Les marcades primer; la resta, per ordre alfabètic
  const activitatsFiltrades = computed(() => {
    const filtre = filtreAlliberables.value.trim().toLowerCase()
    return activitatsDisponibles.value
      .filter(a => !filtre || a.toLowerCase().includes(filtre))
      .sort((a, b) => (activitatsAlliberables.value.includes(b) - activitatsAlliberables.value.includes(a)) || a.localeCompare(b))
  })

  const carregarActivitatsAlliberables = async () => {
    try {
      const resposta = await apiPrioritats.activitatsAlliberables(ambDataTreball())
      activitatsAlliberables.value = resposta.activitats || []
      activitatsPerDefecte.value = resposta.per_defecte || []
      // Les configurades que ja no són a l'horari també s'han de poder treure
      activitatsDisponibles.value = [...new Set([...(resposta.disponibles || []), ...activitatsAlliberables.value])].sort()
    } catch (error) {
      avisaFallada(toast, t, error, t('config.errors.loadConfig'))
    }
  }

  const desarActivitatsAlliberables = async () => {
    desantAlliberables.value = true
    try {
      const resposta = await apiPrioritats.desaActivitatsAlliberables({
        activitats: activitatsAlliberables.value,
        per_defecte: activitatsPerDefecte.value.filter(a => activitatsAlliberables.value.includes(a))
      })
      activitatsAlliberables.value = resposta.activitats
      activitatsPerDefecte.value = resposta.per_defecte
      toast.add({ severity: 'success', summary: t('common.saved'), life: 2500 })
    } catch (error) {
      avisaError(error, () => toast.add({ severity: 'error', summary: t('common.error'), detail: detallDError(error) || '', life: 5000 }))
    } finally {
      desantAlliberables.value = false
    }
  }

  // Llista de disponibles (PDF)
  const generantPDFDisponibles = ref(false)
  const dataInicialPDF = ref('')

  // Estat collapsed dels Panels de prioritats (guardat a localStorage)
  const panelsPrioritatsCollapsed = ref({
    ordre: false,
    pesos: false,
    noSubst: false,
    alliberables: false,
    disponibles: true
  })

  // Carregar estat dels panels des de localStorage
  const carregarEstatPanels = () => {
    try {
      const saved = localStorage.getItem('prioritats_panels_collapsed')
      if (saved) {
        panelsPrioritatsCollapsed.value = JSON.parse(saved)
      }
    } catch (e) {
      console.error('Error carregant estat panels:', e)
    }
  }

  // Guardar estat dels panels a localStorage
  const guardarEstatPanels = () => {
    try {
      localStorage.setItem('prioritats_panels_collapsed', JSON.stringify(panelsPrioritatsCollapsed.value))
    } catch (e) {
      console.error('Error guardant estat panels:', e)
    }
  }

  const getPrioritatsSnapshot = () => JSON.stringify({
    ordreCategories: ordreCategories.value,
    pesos: pesos.value
  })

  const teCanvisPrioritats = computed(() => {
    if (!prioritiesSnapshot.value) return false
    return getPrioritatsSnapshot() !== prioritiesSnapshot.value
  })

  // ===== FUNCIONS PRIORITATS =====

  const moureCategoriaAmunt = () => {
    if (categoriaSeleccionadaIndex.value === null || categoriaSeleccionadaIndex.value === 0) return

    const idx = categoriaSeleccionadaIndex.value
    const temp = ordreCategories.value[idx]
    ordreCategories.value[idx] = ordreCategories.value[idx - 1]
    ordreCategories.value[idx - 1] = temp
  }

  const moureCategoriaAvall = () => {
    if (categoriaSeleccionadaIndex.value === null || categoriaSeleccionadaIndex.value >= ordreCategories.value.length - 1) return

    const idx = categoriaSeleccionadaIndex.value
    const temp = ordreCategories.value[idx]
    ordreCategories.value[idx] = ordreCategories.value[idx + 1]
    ordreCategories.value[idx + 1] = temp
  }

  const afegirCategoriaDialog = () => {
    if (!novaCategoria.value.trim()) return

    // Dividir per comes i netejar
    const categories = novaCategoria.value.split(',').map(c => c.trim()).filter(c => c)

    if (categories.length === 0) return

    ordreCategories.value.push({ categories, activa: true })  // Per defecte activa

    // Inicialitzar pesos a 1 per a cada assignatura nova
    categories.forEach(cat => {
      if (!pesos.value[cat]) {
        pesos.value[cat] = 1
      }
    })

    toast.add({
      severity: 'success',
      summary: t('common.added'),
      detail: t('config.priorities.categoryAdded', { count: categories.length }, categories.length),
      life: 3000
    })

    mostrarDialogAfegirCategoria.value = false  // en tancar-se, es buida (@hide)
  }

  const eliminarCategoria = () => {
    if (categoriaSeleccionadaIndex.value === null) return

    const idx = categoriaSeleccionadaIndex.value
    const categoria = ordreCategories.value[idx]

    confirmaEsborrar({
      message: t('config.priorities.deleteCategoryConfirm', {
        index: idx + 1,
        count: categoria.categories.length
      }, categoria.categories.length),
      header: t('common.confirmation'),
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: t('common.delete'),
      rejectLabel: t('common.cancel'),
      accept: () => {
        ordreCategories.value.splice(idx, 1)
        categoriaSeleccionada.value = null

        toast.add({
          severity: 'success',
          summary: t('common.deleted'),
          detail: t('config.priorities.categoryDeleted'),
          life: 3000
        })
      }
    })
  }

  const afegirAssignaturaCategoria = async (categoriaIdx) => {
    // Obrir diàleg amb les assignatures actuals ja marcades (desmarcar-les les treu)
    categoriaAfegirAssignaturaIdx.value = categoriaIdx
    assignaturesSeleccionades.value = [...(ordreCategories.value[categoriaIdx]?.categories || [])]
    mostrarDialogAfegirAssignatura.value = true
  }

  const desarAssignaturaCategoria = () => {
    const categoriaIdx = categoriaAfegirAssignaturaIdx.value
    const categoria = ordreCategories.value[categoriaIdx]
    const seleccio = assignaturesSeleccionades.value
    const previes = categoria.categories

    // Les que segueixen marcades (preservant l'ordre existent) + les noves al final.
    // Desmarcar-ne una equival a treure-la de la categoria.
    const mantingudes = previes.filter(a => seleccio.includes(a))
    const nous = seleccio.filter(a => !previes.includes(a))
    categoria.categories = [...mantingudes, ...nous]

    // Pes 1 per a les noves que no en tinguin (preserva els valors ja configurats)
    for (const assignatura of nous) {
      if (!pesos.value[assignatura]) {
        pesos.value[assignatura] = 1
      }
    }

    toast.add({
      severity: 'success',
      summary: t('common.updated'),
      detail: t('config.priorities.categoryUpdated', { index: categoriaIdx + 1 }),
      life: 3000
    })

    mostrarDialogAfegirAssignatura.value = false  // en tancar-se, es buida (@hide)
  }

  const eliminarAssignaturaCategoria = (assignatura, categoriaIdx) => {
    confirmaEsborrar({
      message: t('config.priorities.deleteSubjectConfirm', { subject: assignatura, index: categoriaIdx + 1 }),
      header: t('common.confirmation'),
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: t('common.delete'),
      rejectLabel: t('common.cancel'),
      accept: () => {
        const idx = ordreCategories.value[categoriaIdx].categories.indexOf(assignatura)
        if (idx !== -1) {
          ordreCategories.value[categoriaIdx].categories.splice(idx, 1)

          toast.add({
            severity: 'success',
            summary: t('common.deleted'),
            detail: t('config.priorities.subjectDeleted', { subject: assignatura }),
            life: 3000
          })
        }
      }
    })
  }

  const carregarAssignaturesXML = async () => {
    try {
      const resposta = await detectaAssignatures(ambDataTreball())
      assignaturesDisponibles.value = resposta.assignatures || []
      xmlDataInici.value = resposta.xml_data_inici || null
      teBuits.value = !!resposta.te_buits
      assignaturesAmbGrup.value = resposta.amb_grup || []
    } catch (error) {
      avisaFallada(toast, t, error, t('config.errors.loadConfig'))
    }
  }

  // Si canvia la data del calendari general, tornar a detectar sobre el nou XML
  watch(dataISO, () => { carregarAssignaturesXML(); carregarForaHorari() })

  const actualitzaNoSubstituir = (resposta) => {
    noSubstituir.value = resposta.assignatures
    entradesNoSubstituir.value = resposta.entrades || []
  }

  const carregarNoSubstituir = async () => {
    try {
      actualitzaNoSubstituir(await apiPrioritats.noSubstituir())
    } catch (error) {
      avisaFallada(toast, t, error, t('config.errors.loadConfig'))
    }
  }

  // Les activitats de Prioritats que no té cap professor de l'horari de la data (en gris)
  const foraHorari = ref(new Set())
  const actualitzaForaHorari = (assignatures) => {
    foraHorari.value = new Set(assignatures.filter(a => !a.a_l_horari).map(a => a.assignatura))
  }
  const carregarForaHorari = async () => {
    try {
      actualitzaForaHorari((await apiPrioritats.assignatures(dataISO.value)).assignatures)
    } catch (error) {
      avisaFallada(toast, t, error, t('config.errors.loadConfig'))
    }
  }

  const carregarPrioritats = async () => {
    try {
      const [assignaturesResp, categoriesResp] = await Promise.all([
        apiPrioritats.assignatures(dataISO.value),
        apiPrioritats.categories(),
        carregarAssignaturesXML()  // Carregar assignatures de l'XML
      ])

      // Les categories en l'ordre i amb l'estat que fa servir el motor
      // (prioritats/memoria.py: categoria.ordre i categoria.activa); a cada
      // una, les seves assignatures en el seu ordre
      for (const assig of assignaturesResp.assignatures) pesos.value[assig.assignatura] = assig.pes
      actualitzaForaHorari(assignaturesResp.assignatures)
      ordreCategories.value = [...categoriesResp.categories]
        .sort((a, b) => a.ordre - b.ordre || a.id - b.id)
        .map(cat => ({
          categories: assignaturesResp.assignatures
            .filter(a => a.categoria_id === cat.id)
            .sort((a, b) => a.ordre - b.ordre)
            .map(a => a.assignatura),
          activa: cat.activa
        }))
        .filter(cat => cat.categories.length)  // una categoria sense assignatures no es desa

      prioritiesSnapshot.value = getPrioritatsSnapshot()
    } catch (error) {
      avisaFallada(toast, t, error, t('config.errors.loadConfig'))
    }
  }

  const desarPrioritats = async () => {
    desantPrioritats.value = true

    try {
      // Preparar dades per enviar
      const ordreCategoriesArray = ordreCategories.value.map(cat => cat.categories)
      const categoriesActives = ordreCategories.value.map(cat => cat.activa !== false)  // Default true si no està definit

      await apiPrioritats.desaTot({
        ordre_categories: ordreCategoriesArray,
        pesos: pesos.value,
        categories_actives: categoriesActives
      })

      toast.add({
        severity: 'success',
        summary: t('common.saved'),
        life: 3000
      })

      // Recarregar prioritats per assegurar sincronització
      await carregarPrioritats()
    } catch (error) {
      console.error('Error desant prioritats:', error)
      avisaFallada(toast, t, error, detallDError(error) || t('config.errors.savePriorities'))
    } finally {
      desantPrioritats.value = false
    }
  }

  // Llista de disponibles - PDF de tots els dies
  const generarPDFDisponiblesTotsDies = async () => {
    generantPDFDisponibles.value = true

    try {
      const response = await apiPdf.creaDisponiblesTotsDies({ data_inici: dataInicialPDF.value || dataISO.value }, { responseType: 'blob' })

      const filename = response.headers['content-disposition']?.split('filename=')[1]?.replace(/"/g, '') ||
                       `disponibles_tots_dies_${dataIso(new Date())}.pdf`
      desaPdf(response.data, filename)

      toast.add({
        severity: 'success',
        summary: t('common.generated'),
        detail: t('config.priorities.pdfGenerated'),
        life: 3000
      })
    } catch (error) {
      console.error('Error generant PDF:', error)
      // Els errors de l'API ja els avisa l'interceptor, amb el missatge del backend
      avisaFallada(toast, t, error, detallDError(error) || t('config.errors.generatePDF'))
    } finally {
      generantPDFDisponibles.value = false
    }
  }

  // ===== FUNCIONS NO SUBSTITUIR =====

  const obrirDialogNoSubstituir = () => {
    // Obrir amb les assignatures actuals ja marcades (desmarcar-les les treu)
    novesNoSubstituir.value = [...noSubstituir.value]
    baseNoSubstituir.value = [...noSubstituir.value]
    dataCanvisNoSubst.value = new Date()
    mostrarDialogNoSubstituir.value = true
  }

  const desarNoSubstituir = async () => {
    const seleccio = novesNoSubstituir.value
    const previes = baseNoSubstituir.value ?? noSubstituir.value

    const afegir = seleccio.filter(a => !previes.includes(a))
    const treure = previes.filter(a => !seleccio.includes(a))
    // Els canvis valen des de la data triada (avui per defecte)
    const data = dataIso(dataCanvisNoSubst.value) || undefined
    const afegides = [], tretes = []

    try {
      for (const assignatura of afegir) {
        await apiPrioritats.afegeixNoSubstituir(assignatura, data)
        afegides.push(assignatura)
      }
      for (const assignatura of treure) {
        await apiPrioritats.esborraNoSubstituir(assignatura, data)
        tretes.push(assignatura)
      }

      // Recarregar no substituir
      actualitzaNoSubstituir(await apiPrioritats.noSubstituir())

      toast.add({
        severity: 'success',
        summary: t('common.updated'),
        detail: t('config.priorities.noSubstUpdated'),
        life: 3000
      })

      cancelarNoSubstituir()
    } catch (error) {
      console.error('Error desant no substituir:', error)
      avisaFallada(toast, t, error, detallDError(error) || t('config.errors.addNoSubst'))
      // El diàleg queda obert amb la selecció; el que ja s'ha desat passa a
      // la base i la llista de la pantalla es torna a llegir
      baseNoSubstituir.value = [...previes.filter(a => !tretes.includes(a)), ...afegides]
      await carregarNoSubstituir()
    }
  }

  // Treu una activitat des d'avui; amb `data`, des d'aquella data (p. ex. la
  // d'inici d'una que encara no ha començat: s'anul·la)
  const eliminarNoSubstituir = async (assignatura, data) => {
    try {
      await apiPrioritats.esborraNoSubstituir(assignatura, data)

      toast.add({
        severity: 'success',
        summary: t('common.deleted'),
        detail: t('config.priorities.noSubstDeleted'),
        life: 3000
      })

      // Recarregar no substituir
      actualitzaNoSubstituir(await apiPrioritats.noSubstituir())
    } catch (error) {
      console.error('Error eliminant no substituir:', error)
      avisaFallada(toast, t, error, detallDError(error) || t('config.errors.deleteNoSubst'))
    }
  }

  const cancelarNoSubstituir = () => {
    mostrarDialogNoSubstituir.value = false
    novesNoSubstituir.value = []
    baseNoSubstituir.value = null
  }

  // Fer que tot el header dels panels sigui clicable
  const handlePanelHeaderClick = (event) => {
    const header = event.target.closest('.p-panel-header')
    if (!header) return

    // Si ja s'ha clicat al botó toggle directament, no fer res
    if (event.target.closest('.p-panel-toggle-button')) return

    // Trobar el botó toggle i fer-hi clic
    const toggleBtn = header.querySelector('.p-panel-toggle-button')
    if (toggleBtn) {
      toggleBtn.click()
    }
  }

  onMounted(() => {
    carregarEstatPanels()
    carregarNoSubstituir()
    carregarActivitatsAlliberables()
    carregarPrioritats()
  })

  return {
    dataText,
    xmlDataInici,
    xmlVersioText,
    noSubstituir,
    entradesNoSubstituir,
    mostrarDialogNoSubstituir,
    novesNoSubstituir,
    dataCanvisNoSubst,
    dataCanvisNoSubstPassada,
    fiNoSubstituir,
    futuresNoSubstituir,
    ordreCategories,
    pesos,
    categoriaSeleccionada,
    categoriaSeleccionadaIndex,
    mostrarDialogAfegirCategoria,
    novaCategoria,
    desantPrioritats,
    mostrarDialogAfegirAssignatura,
    categoriaAfegirAssignaturaIdx,
    opcionsCategoria,
    opcionsNoSubst,
    assignaturesSeleccionades,
    avisAmbGrup,
    activitatsAlliberables,
    activitatsPerDefecte,
    desantAlliberables,
    filtreAlliberables,
    activitatsFiltrades,
    desarActivitatsAlliberables,
    generantPDFDisponibles,
    dataInicialPDF,
    panelsPrioritatsCollapsed,
    guardarEstatPanels,
    teCanvisPrioritats,
    moureCategoriaAmunt,
    moureCategoriaAvall,
    afegirCategoriaDialog,
    eliminarCategoria,
    afegirAssignaturaCategoria,
    desarAssignaturaCategoria,
    eliminarAssignaturaCategoria,
    carregarPrioritats,
    desarPrioritats,
    generarPDFDisponiblesTotsDies,
    obrirDialogNoSubstituir,
    desarNoSubstituir,
    eliminarNoSubstituir,
    foraHorari,
    cancelarNoSubstituir,
    handlePanelHeaderClick,
  }
}
