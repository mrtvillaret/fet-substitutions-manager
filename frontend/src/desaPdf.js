// Desa al navegador un fitxer rebut de l'API (`responseType: 'blob'`) amb el nom donat.
export const desaFitxer = (dades, nom, tipus) => {
  const url = URL.createObjectURL(new Blob([dades], { type: tipus }))
  const enllac = document.createElement('a')
  enllac.href = url
  enllac.download = nom
  document.body.appendChild(enllac)
  enllac.click()
  document.body.removeChild(enllac)
  URL.revokeObjectURL(url)
}

export const desaPdf = (dades, nom) => desaFitxer(dades, nom, 'application/pdf')
