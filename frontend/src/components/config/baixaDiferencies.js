// Baixa totes les diferències d'una versió de l'XML amb la que substitueix, en
// un CSV (backend: GET /api/settings/xml-versions/{id}/diferencies.csv).
import { avisaFallada } from '../../api/errors.js'
import * as apiConfiguracio from '../../api/configuracio'
import { desaFitxer } from '../../desaPdf.js'
import { nomCsvDiferencies } from '../../diferenciesHorari.js'

export const baixaDiferencies = async (versioId, dataInici, { toast, t }) => {
  try {
    desaFitxer(await apiConfiguracio.diferenciesVersioXml(versioId), nomCsvDiferencies(dataInici), 'text/csv')
  } catch (error) {
    avisaFallada(toast, t, error, t('config.errors.downloadDifferences'))
  }
}
