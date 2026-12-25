import { avisaError, avisaFallada, detallDError } from '../api/errors.js'
import { ref, computed } from 'vue'
import * as apiVigilancies from '../api/vigilancies.js'

// «Assigna titulars», «Assigna pendents», «Neteja» i «Ordena» de Vigilàncies.
export function useAssignacioVigilancies({ dataISO, vigilancies, toast, t, confirm, confirmaEsborrar, carregarVigilancies, recarregaLlistat, siJaNoExisteix }) {
  const titularsHoraLliure = ref([])

  const vigilanciesSenseTitular = ref([])

  const posantTitular = ref(null)

  const assignantTitulars = ref(false)

  const assignantPendents = ref(false)

  const ordenant = ref(false)

  // El text de l'avís d'una assignació, amb els números del backend (cada frase, amb el seu plural)
  const detallAssignacio = (resposta, clau, clauPendents) => resposta.sense_vigilancies
    ? t('vigilancies.messages.noVigilancies', { data: dataISO.value })
    : `${t(clau, { count: resposta.assigned_count }, resposta.assigned_count)} ${t(clauPendents, { count: resposta.remaining_count }, resposta.remaining_count)}`

  const idsTitularsHoraLliure = computed(() => new Set(titularsHoraLliure.value.map(item => String(item.vigilancia_id))))

  const posaTitularHoraLliure = async (item) => {
    const vigilancia = vigilancies.value.find(v => String(v.id) === String(item.vigilancia_id))
    posantTitular.value = item.vigilancia_id
    const treuAvis = () => { titularsHoraLliure.value = titularsHoraLliure.value.filter(x => x.vigilancia_id !== item.vigilancia_id) }
    try {
      await apiVigilancies.edita(dataISO.value, item.vigilancia_id, {
        vigilant: item.titular,
        updated_at: vigilancia?.updated_at
      })
      treuAvis()
      toast.add({ severity: 'success', summary: t('vigilancies.freeHourOwners.assigned'), detail: `${item.titular} · ${item.hora} · ${item.grups}`, life: 3000 })
      await carregarVigilancies()
    } catch (err) {
      console.error('Error posant el titular:', err)
      // La fila l'ha esborrada un altre dispositiu: com a l'edició, i l'avís ja no hi té res a fer
      if (await siJaNoExisteix(err)) return treuAvis()
      avisaError(err, () => toast.add({
        severity: 'error',
        summary: t('common.error'),
        detail: err.response?.status === 409 ? t('vigilancies.freeHourOwners.conflict') : (detallDError(err) || t('vigilancies.errors.assignOwners')),
        life: 5000
      }))
      await carregarVigilancies()
    } finally {
      posantTitular.value = null
    }
  }

  const assignarTitulars = async () => {
    assignantTitulars.value = true

    try {
      const resposta = await apiVigilancies.assignaTitulars(dataISO.value)
      titularsHoraLliure.value = resposta.titulars_hora_lliure || []
      vigilanciesSenseTitular.value = resposta.vigilancies_sense_titular || []

      toast.add({
        severity: 'success',
        summary: t('vigilancies.messages.assignOwnersTitle'),
        detail: detallAssignacio(resposta, 'vigilancies.messages.assignOwnersDetail', 'vigilancies.messages.assignOwnersPending'),
        life: 5000
      })

      // Recarregar vigilàncies
      await carregarVigilancies()
    } catch (err) {
      console.error('Error assignant titulars:', err)
      avisaError(err, () => toast.add({
        severity: 'error',
        summary: t('common.error'),
        detail: detallDError(err) || t('vigilancies.errors.assignOwners'),
        life: 5000
      }))
    } finally {
      assignantTitulars.value = false
    }
  }

  const assignarPendents = async () => {
    // FASE 1: Assignar només alliberats
    assignantPendents.value = true

    try {
      const resposta1 = await apiVigilancies.assignaPendents(dataISO.value, false)

      await carregarVigilancies()

      const assignats = resposta1.assigned_count
      const pendents = resposta1.remaining_count

      // Si s'han assignat alliberats, mostrar missatge
      if (assignats > 0) {
        toast.add({
          severity: 'success',
          summary: t('vigilancies.messages.assignedFreeTitle'),
          detail: t('vigilancies.messages.assignedFreeDetail', { count: assignats }, assignats),
          life: 4000
        })
      }

      // Si encara queden pendents, preguntar si vol disponibles
      if (pendents > 0) {
        assignantPendents.value = false

        confirm.require({
          message: t('vigilancies.confirm.assignAvailableMessage', { assigned: assignats, pending: pendents }),
          header: t('vigilancies.confirm.assignAvailableTitle'),
          icon: 'pi pi-question-circle',
          acceptLabel: t('vigilancies.confirm.assignAvailableAccept', { count: pendents }, pendents),
          rejectLabel: t('vigilancies.confirm.assignAvailableReject'),
          acceptIcon: 'pi pi-check',
          rejectIcon: 'pi pi-times',
          accept: async () => {
            // FASE 2: Assignar disponibles
            assignantPendents.value = true
            try {
              const resposta2 = await apiVigilancies.assignaPendents(dataISO.value, true)

              await carregarVigilancies()

              toast.add({
                severity: 'success',
                summary: t('vigilancies.messages.availableAssignedTitle'),
                detail: detallAssignacio(resposta2, 'vigilancies.messages.availableAssignedDetail', 'vigilancies.messages.availablePending'),
                life: 5000
              })
            } catch (err) {
              console.error('Error assignant disponibles:', err)
              avisaError(err, () => toast.add({
                severity: 'error',
                summary: t('common.error'),
                detail: detallDError(err) || t('vigilancies.errors.assignAvailable'),
                life: 5000
              }))
            } finally {
              assignantPendents.value = false
            }
          }
        })
      } else {
        // No queden pendents
        toast.add({
          severity: 'info',
          summary: t('vigilancies.messages.allAssignedTitle'),
          detail: t('vigilancies.messages.allAssignedDetail'),
          life: 3000
        })
        assignantPendents.value = false
      }

    } catch (err) {
      console.error('Error assignant alliberats:', err)
      avisaError(err, () => toast.add({
        severity: 'error',
        summary: t('common.error'),
        detail: detallDError(err) || t('vigilancies.errors.assignFree'),
        life: 5000
      }))
      assignantPendents.value = false
    }
  }

  const confirmarNetejar = () => {
    confirmaEsborrar({
      message: t('vigilancies.confirm.clearMessage'),
      header: t('vigilancies.confirm.clearTitle'),
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: t('vigilancies.confirm.clearAccept'),
      rejectLabel: t('common.cancel'),
      accept: async () => {
        try {
          const resposta = await apiVigilancies.neteja(dataISO.value)

          toast.add({
            severity: 'success',
            summary: t('vigilancies.messages.clearedTitle'),
            detail: t('vigilancies.messages.clearedDetail', { count: resposta.cleared_count }, resposta.cleared_count),
            life: 3000
          })

          await carregarVigilancies()
        } catch (err) {
          console.error('Error netejant assignacions:', err)
          avisaFallada(toast, t, err, t('vigilancies.errors.clear'))
        }
      }
    })
  }

  const ordenarPerHora = async () => {
    let manual = false
    try {
      manual = await apiVigilancies.teOrdreManual(dataISO.value)
    } catch (err) {
      console.error('Error consultant l\'ordre:', err)
    }
    if (!manual) return ordena()
    confirm.require({
      header: t('vigilancies.confirm.sortManualTitle'),
      message: t('vigilancies.confirm.sortManualMessage'),
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: t('vigilancies.actions.sort'),
      rejectLabel: t('common.cancel'),
      accept: ordena
    })
  }

  const ordena = async () => {
    ordenant.value = true

    try {
      await apiVigilancies.ordena(dataISO.value)

      toast.add({
        severity: 'success',
        summary: t('vigilancies.messages.sortedTitle'),
        detail: t('vigilancies.messages.sortedDetail'),
        life: 3000
      })

      // Ordenar no canvia qui està disponible ni les substitucions: només cal
      // el llistat (amb l'ordre i els updated_at nous), si encara és el dia de la pantalla
      await recarregaLlistat()
    } catch (err) {
      console.error('Error ordenant vigilàncies:', err)
      avisaFallada(toast, t, err, t('vigilancies.errors.sort'))
    } finally {
      ordenant.value = false
    }
  }

  return { titularsHoraLliure, vigilanciesSenseTitular, posantTitular, assignantTitulars, assignantPendents, ordenant, posaTitularHoraLliure, assignarTitulars, assignarPendents, confirmarNetejar, ordenarPerHora, idsTitularsHoraLliure }
}
