// Refà les captures de l'ajuda i el PDF, amb un backend temporal i l'horari d'exemple:
//   npm run ajuda -- ca es        (sense idiomes, tots)
//   npm run ajuda -- --pdf ca     (només el PDF, amb les captures que hi ha)
// Les captures van a src/ajuda/captures/<idioma> i els PDF, a dist-ajuda/. El text és a
// src/ajuda/<idioma>.html. Calen Google Chrome, pdftoppm, pdftotext i el venv del backend.
import { chromium, request } from '@playwright/test'
import { execFileSync, spawn } from 'node:child_process'
import { mkdir, mkdtemp, readdir, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { setTimeout as espera } from 'node:timers/promises'
import { activitatDe, tradueix, USUARIS } from './exemple.mjs'

const ARREL = new URL('../', import.meta.url)
const BACKEND = 'http://127.0.0.1:8811'
const WEB = 'http://127.0.0.1:5211'
const DIA = '2026-11-17' // dimarts
const DIA_VIGILANCIES = '2026-11-24' // un altre dia: no han de sortir al PDF del primer
const CONTRASENYA = 'contrasenya-exclusiva-de-l-ajuda'
const LOCALES = { ca: 'ca-ES', es: 'es-ES', en: 'en-GB', it: 'it-IT' }
const PROFESSOR = 'Prof 28'
const DATES_EXAMEN = ['2026-11-30', '2026-12-01']
// Absències d'abans, perquè els recomptes i les estadístiques no siguin buits
const ABSENCIES_ANTERIORS = [
  ['2026-09-22', 'Prof 12'], ['2026-09-29', 'Prof 28'], ['2026-10-06', 'Prof 35'], ['2026-10-07', 'Prof 20'], ['2026-10-15', 'Prof 41'],
  ['2026-10-20', 'Prof 17'], ['2026-10-27', 'Prof 48'], ['2026-11-04', 'Prof 23'], ['2026-11-10', 'Prof 15'], ['2026-11-13', 'Prof 31']
]

// ------------------------------------------------------------ el centre d'exemple

// Hi entra el primer dels comptes d'exemple, que és administrador
const compte = (idioma) => ({ username: USUARIS[idioma][0][0], password: CONTRASENYA })

async function engega(idioma) {
  const dades = await mkdtemp(join(tmpdir(), `gestor-ajuda-${idioma}-`))
  const backend = new URL('../backend/', ARREL)
  const processos = [
    spawn(new URL('venv/bin/python', backend).pathname, ['-m', 'uvicorn', 'main:app', '--host', '127.0.0.1', '--port', '8811'], {
      cwd: backend,
      stdio: 'ignore',
      // Entorn propi, com el de les proves e2e: cap .env ni cap camí de dades heretat
      env: {
        PATH: process.env.PATH, LANG: 'C.UTF-8', PYTHON_DOTENV_DISABLED: '1', ENVIRONMENT: 'development', COOKIE_SECURE: 'false',
        DATA_DIR: dades, AUTH_DB_PATH: join(dades, 'auth.db'), ACCESS_LOG_PATH: join(dades, 'access.log'),
        APP_INSTITUCIO: 'exemple', SECRET_KEY: 'clau-publica-exclusiva-de-les-captures-de-l-ajuda',
        ADMIN_USERNAME: 'ajuda_inicial', ADMIN_PASSWORD: CONTRASENYA, ADMIN_INSTITUCIO: 'exemple',
        ADMIN_CENTRE1_USERNAME: compte(idioma).username, ADMIN_CENTRE1_PASSWORD: CONTRASENYA, ADMIN_CENTRE1_INSTITUCIO: 'exemple'
      }
    }),
    spawn(new URL('node_modules/.bin/vite', ARREL).pathname, ['--host', '127.0.0.1', '--port', '5211', '--strictPort'], {
      cwd: ARREL, stdio: 'ignore', env: { ...process.env, VITE_API_TARGET: BACKEND }
    })
  ]
  const atura = async () => {
    await Promise.all(processos.map((proces) => new Promise((fet) => { proces.once('exit', fet); proces.kill() })))
    await rm(dades, { recursive: true, force: true })
  }
  for (const url of [`${BACKEND}/api/health`, WEB]) {
    let intents = 120
    while (!(await fetch(url).then((r) => r.ok, () => false))) {
      if (!intents--) { await atura(); throw new Error(`No respon: ${url}`) }
      await espera(250)
    }
  }
  return atura
}

// La posada en marxa només surt en un centre sense horari: es fotografia en un d'a part
async function capturaAssistent(navegador, idioma) {
  const J = JSON.parse(await readFile(new URL(`src/locales/${idioma}.json`, ARREL), 'utf8')).assistent
  const context = await navegador.newContext({ locale: LOCALES[idioma], timezoneId: 'Europe/Madrid', viewport: { width: 1100, height: 1000 }, deviceScaleFactor: 1.5 })
  const p = await context.newPage()
  p.setDefaultTimeout(15000)
  await p.request.post(`${WEB}/api/login`, { data: compte(idioma) })
  await p.request.put(`${WEB}/api/settings`, { data: { idioma } })
  await p.goto(WEB)
  const dialeg = p.locator('.p-dialog')
  const seguent = dialeg.getByRole('button', { name: J.next, exact: true })
  await dialeg.locator('input[type=file]').setInputFiles({ name: 'teachers.xml', mimeType: 'application/xml', buffer: Buffer.from(await horariDExemple(idioma)) })
  await seguent.click()
  for (const [activitat, opcio] of [['Guàrdia', J.option1], ['Reforç', J.option2]]) {
    const nom = activitatDe(activitat, idioma)
    await dialeg.getByRole('combobox', { name: `${nom}: ${J.covers}`, exact: true }).click()
    await p.locator('.p-select-overlay').last().getByRole('option', { name: opcio, exact: true }).click()
  }
  await p.waitForTimeout(500) // les transicions
  const png = await dialeg.screenshot()
  await context.close()
  return ['assistent', png]
}

const horariDExemple = async (idioma) => tradueix(await readFile(new URL('../data/exemple/teachers.xml', ARREL), 'utf8'), idioma)

async function preparaCentre(idioma) {
  const api = await request.newContext({ baseURL: BACKEND })
  const demana = async (metode, ruta, opcions) => {
    const resposta = await api[metode](ruta, opcions)
    if (!resposta.ok()) throw new Error(`${metode} ${ruta}: ${await resposta.text()}`)
    return resposta.json()
  }
  const a = (nom) => activitatDe(nom, idioma)
  await demana('post', '/api/login', { data: compte(idioma) })
  await demana('put', '/api/settings', { data: { idioma } })
  await demana('post', '/api/files/upload-xml', { multipart: {
    data_inici: '2026-09-01', file: { name: 'teachers.xml', mimeType: 'application/xml', buffer: Buffer.from(await horariDExemple(idioma)) }
  } })
  await demana('post', '/api/cursos', { data: { nom: '2026-2027', data_inici: '2026-09-01' } })
  await demana('put', '/api/prioritats/desar-tot', { data: {
    ordre_categories: [['alliberat'], [a('Guàrdia')], [a('Reforç')], [a('ED')], [a('Reunió 1')]],
    pesos: { alliberat: 1, [a('Guàrdia')]: 1, [a('Reforç')]: 1, [a('ED')]: 1, [a('Reunió 1')]: 1 },
    categories_actives: [true, true, true, true, false]
  } })
  const { disponibles } = await demana('get', '/api/prioritats/activitats-alliberables', { params: { data: DIA } })
  for (const assignatura of disponibles) {
    await demana('post', '/api/prioritats/no-substituir', { data: { assignatura, data: '2026-09-01' } })
  }
  // Exàmens: nivells, grups, assignatures i titulars de Batxillerat, i un horari del planificador
  const nivells = ['1-BAT', '2-BAT']
  const { propostes } = await demana('get', '/api/config/importar-assignacions/preview')
  const examens = ['Anglès', 'Català', 'Filosofia', 'Història'].map(a)
  await demana('post', '/api/config/importar-assignacions', { data: {
    propostes: propostes.filter((p) => nivells.includes(p.nivell) && examens.includes(p.assignatura)), overwrite: true
  } })
  const hores = Object.fromEntries(['09:00', '11:30'].map((hora) => [hora, { a: true, i: true }]))
  await demana('put', '/api/scheduler/config', { data: {
    nivells_actius: nivells, durada_titular: 1, durada_examen: 1,
    alliberaments_per_nivell: Object.fromEntries(nivells.map((nivell) =>
      [nivell, { dates: DATES_EXAMEN, config: Object.fromEntries(DATES_EXAMEN.map((dia) => [dia, hores])) }]))
  } })
  await demana('post', '/api/scheduler/generate', { data: {
    data_inici: DATES_EXAMEN[0], data_final: DATES_EXAMEN[1], selected_dates: DATES_EXAMEN,
    dies_utilitzar: ['Dilluns', 'Dimarts'], motor: 'v2-backtrack', random_seed: 1
  } })
  await demana('put', `/api/grups/${DIA_VIGILANCIES}`, { data: { grups: { '10:00': ['2-BAT-A', '2-BAT-B'] } } })
  for (const [tipus, grups, aula] of [['Filosofia', '2-BAT-A', '2-BAT-A'], ['Català', '2-BAT-B', '2-BAT-B'], ['Català', '2-BAT-B', '1-BAT-A']]) {
    await demana('post', `/api/vigilancies/${DIA_VIGILANCIES}`, { data: { hora: '10:00', tipus: a(tipus), grups, aula, nivell: '2-BAT', vigilant: '' } })
  }
  for (const [dia, professor] of ABSENCIES_ANTERIORS) {
    await demana('put', `/api/substitucions/${dia}/absencies/${professor}`, { data: {
      hores_absencia: ['09:00', '10:00', '11:30', '12:30'], hores_servei: [], updated_at_map: {}
    } })
    await demana('post', `/api/substitucions/${dia}/generar?regenerar_tot=false`)
  }
  for (const [username, role] of USUARIS[idioma].slice(1)) {
    await demana('post', '/api/users', { data: { username, role, password: CONTRASENYA, institucio: 'exemple' } })
  }
  await api.dispose()
}

// ------------------------------------------------------------ les captures

async function fesCaptures(navegador, idioma, assistent) {
  const J = JSON.parse(await readFile(new URL(`src/locales/${idioma}.json`, ARREL), 'utf8'))
  const captures = new Map([assistent])
  const desa = (nom, png) => captures.set(nom, png)
  const obre = async (opcions) => {
    const context = await navegador.newContext({ locale: LOCALES[idioma], timezoneId: 'Europe/Madrid', acceptDownloads: true, ...opcions })
    await context.addInitScript(`localStorage.setItem('app_locale', '${idioma}')`)
    const pagina = await context.newPage()
    pagina.setDefaultTimeout(15000)
    return pagina
  }
  const p = await obre({ viewport: { width: 1100, height: 860 }, deviceScaleFactor: 1.5 })
  const ves = async (pagina, cami, dia = DIA) => {
    await pagina.clock.setFixedTime(new Date(`${dia}T10:00:00+01:00`))
    await pagina.goto(WEB + cami)
    await pagina.waitForLoadState('networkidle')
    await quiet(pagina)
  }
  const quiet = (pagina) => pagina.waitForTimeout(500) // les transicions
  const boto = (nom, dins = p) => dins.getByRole('button', { name: nom, exact: true }).first()
  const dialeg = () => p.locator('.p-dialog').last()
  const senseAvisos = (pagina) => pagina.addStyleTag({ content: '.p-toast { display: none !important }' })
  const foto = async (nom, element, pagina = p) => {
    await pagina.mouse.move(0, 0)
    await quiet(pagina)
    desa(nom, await element.screenshot())
  }
  // Des de dalt de `inici` fins a sota de `final`
  const tros = async (nom, inici, final, pagina = p) => {
    await pagina.mouse.move(0, 0)
    await inici.evaluate((e) => e.scrollIntoView({ block: 'start' }))
    await quiet(pagina)
    const [i, f] = [await inici.boundingBox(), await final.boundingBox()]
    desa(nom, await pagina.screenshot({ clip: { x: i.x - 8, y: Math.max(0, i.y - 8), width: i.width + 16, height: f.y + f.height - i.y + 16 } }))
  }
  const comprova = async (que, element, esperades) => {
    const trobades = await element.count()
    if (trobades !== esperades) throw new Error(`${que}: ${trobades}, i n'hi havia d'haver ${esperades}: ${(await element.allInnerTexts()).join(' | ')}`)
  }

  const entra = async (pagina, usuari) => {
    await pagina.goto(WEB)
    await pagina.locator('#login-user').fill(usuari)
    await pagina.locator('#login-pass').fill(CONTRASENYA)
    await pagina.keyboard.press('Enter')
    await pagina.locator('.substitucions-view').waitFor()
  }
  await entra(p, compte(idioma).username)
  const telefon = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, hasTouch: true, isMobile: true }
  const mobil = await obre({ ...telefon, storageState: await p.context().storageState() })

  // Falta algú avui
  const files = p.locator('tr.fila-substitucio')
  await ves(p, '/substitucions')
  await senseAvisos(p)
  await boto(J.common.new).click()
  const full = p.locator('.bs-sheet')
  await full.getByRole('combobox').first().click()
  await p.getByRole('option', { name: PROFESSOR, exact: true }).click()
  await p.locator('.bs-hour-btn--classe').first().waitFor()
  await p.locator('.bs-sel-all-btn').first().click()
  await foto('absencies', full)
  await p.locator('.bs-btn-primary').click()
  await files.first().waitFor()
  await p.locator('.bs-close-btn').click()
  await comprova('files de l\'absència', files, 4)
  await boto(J.substitutions.actions.generatePending).click()
  await p.locator('.fila-substitucio__estat--assignada').nth(3).waitFor()
  const barra = p.locator('.toolbar')
  const taula = p.locator('.taula-substitucions')
  await tros('taula', barra, taula)
  await ves(mobil, '/substitucions')
  await mobil.screenshot().then((png) => desa('mobil', png))
  await mobil.locator('.fila-substitucio__absent').first().tap()
  const taulaMobil = mobil.locator('.taula-substitucions')
  await tros('mobil-accions', taulaMobil, mobil.locator('tr.fila-substitucio').nth(2), mobil)
  await mobil.locator('.fila-substitucio__absent').first().tap()
  await taulaMobil.evaluate((e) => { e.scrollLeft = 270 })
  await tros('taula-mobil', taulaMobil, taulaMobil, mobil)
  // El menú de cada rol: el de l'usuari no té configuració, planificador ni estadístiques
  const usuari = await obre(telefon)
  await entra(usuari, USUARIS[idioma].find(([, rol]) => rol === 'user')[0])
  for (const [nom, pagina] of [['mobil-menu', usuari], ['mobil-menu-admin', mobil]]) {
    await boto(J.app.nav.menu, pagina).tap()
    await tros(nom, pagina.locator('.p-dialog'), boto(J.app.nav.logout, pagina), pagina)
  }

  // Canviar un substitut
  await files.first().locator('.selector-vigilant__nom').click()
  await p.locator('.selector-vigilant__opcio').first().waitFor()
  await p.locator('.p-select-overlay .p-virtualscroller, .p-select-overlay .p-select-list-container').first().evaluate((e) => { e.scrollTop = 0 })
  await p.addStyleTag({ content: 'footer { visibility: hidden }' })
  await tros('selector', taula, p.locator('.p-select-overlay'))
  await p.keyboard.press('Escape')

  // El PDF del dia i l'Ordre de guàrdies
  await boto(J.substitutions.actions.savePdf).click()
  await foto('pdf-opcions', dialeg())
  // El mateix full en els dos formats, retallat sota l'última taula
  const fullPdf = async (nom, alt) => {
    const [baixada] = await Promise.all([p.waitForEvent('download'), boto(J.substitutions.dialogs.pdf.generate, dialeg()).click()])
    desa(nom, execFileSync('pdftoppm', ['-png', '-r', '110', '-singlefile', '-x', '0', '-y', '0', '-W', '909', '-H', alt, await baixada.path()], { maxBuffer: 2 ** 26 }))
  }
  await fullPdf('pdf-hores', '566')
  await ves(p, '/substitucions')
  await boto(J.substitutions.actions.savePdf).click()
  await dialeg().getByText(J.pdfOptions.formatDay, { exact: true }).click()
  await fullPdf('pdf-taula', '332')
  await ves(p, '/substitucions')
  await boto(J.substitutions.actions.guardOrder).click()
  await dialeg().locator('.ordre-guardies__categoria').first().waitFor()
  await foto('ordre-guardies', dialeg())
  await dialeg().getByText('HTML', { exact: true }).click()
  const [quadre] = await Promise.all([p.waitForEvent('download'), boto(J.substitutions.guardOrder.export, dialeg()).click()])
  const full2 = await p.context().newPage()
  await full2.setContent(await readFile(await quadre.path(), 'utf8'))
  desa('ordre-guardies-full', await full2.screenshot({ clip: { x: 0, y: 0, width: 1100, height: 620 } }))
  await full2.close()

  // Un grup surt d'excursió
  await ves(p, '/grups')
  await p.locator('.grup-name', { hasText: /^4-ESO-B$/ }).getByRole('button').click()
  await boto(J.common.save).click()
  await quiet(p)
  await ves(p, '/substitucions')
  await comprova('files sense la classe del grup que és fora', files, 3)
  await ves(p, '/grups', DIA_VIGILANCIES)
  await p.locator('.grup-name', { hasText: /^1-ESO-B$/ }).getByRole('button').click()
  await tros('grups', p.locator('.toolbar'), p.locator('.grup-name', { hasText: /^1-ESO-C$/ }).locator('..'))

  // Vigilàncies
  await ves(p, '/vigilancies', DIA_VIGILANCIES)
  await p.setViewportSize({ width: 1280, height: 860 })
  await senseAvisos(p)
  await boto(J.vigilancies.actions.assignOwners).click()
  await p.waitForLoadState('networkidle')
  await boto(J.vigilancies.actions.assignPending).click()
  await p.locator('.p-confirmdialog-accept-button').click() // també els disponibles, per a la tercera aula
  await p.waitForLoadState('networkidle')
  await quiet(p)
  await tros('vigilancies', p.locator('.toolbar'), p.locator('.taula-dades'))
  await boto(J.vigilancies.actions.new).click()
  await foto('vigilancia-nova', dialeg())
  await ves(p, '/vigilancies', DIA_VIGILANCIES)
  await boto(J.vigilancies.actions.exportPdf).click()
  await foto('pdf-vigilancies', dialeg())

  await p.setViewportSize({ width: 1100, height: 860 })

  // Perfil
  await ves(p, '/substitucions')
  await boto(J.app.nav.profile).click()
  await foto('perfil', dialeg())

  // Configuració
  const configura = async (pestanya) => {
    await ves(p, '/substitucions')
    await boto(J.app.nav.settings).click()
    await dialeg().getByRole('tab').nth(pestanya).click()
    await p.waitForLoadState('networkidle')
    await quiet(p)
  }
  await configura(0)
  await dialeg().getByText(J.config.system.xmlLabel, { exact: true }).evaluate((e) => e.scrollIntoView({ block: 'start' }))
  await foto('horari', dialeg())
  await configura(2)
  await boto(J.common.add, dialeg()).click()
  await dialeg().getByRole('combobox').first().fill(PROFESSOR)
  await p.keyboard.press('Escape')
  await foto('absencia-coberta', dialeg())
  await configura(3)
  const panells = dialeg().locator('.p-panel')
  await panells.nth(0).evaluate((e) => e.scrollIntoView({ block: 'start' }))
  await foto('prioritats', panells.nth(0))
  await foto('no-substituir', panells.nth(2))
  await configura(6)
  await foto('usuaris', dialeg().locator('.p-datatable').last())

  // Estadístiques: els recomptes generals, sense la taula per professor
  await ves(p, '/substitucions')
  await boto(J.app.nav.stats).click()
  await p.waitForLoadState('networkidle')
  await dialeg().getByRole('tab').nth(1).click()
  await foto('estadistiques', dialeg())

  // Planificador
  await ves(p, '/scheduler')
  await foto('planificador-dates', p.locator('body'))
  await p.locator('.p-steps-item').nth(4).locator('a, button, [role=link], .p-steps-item-link').first().click()
  await p.waitForLoadState('networkidle')
  await foto('planificador-horari', p.locator('.horari-taula-container').first())

  // En WebP, una quarta part del PNG: les converteix el mateix Chrome
  const carpeta = new URL(`src/ajuda/captures/${idioma}/`, ARREL)
  await mkdir(carpeta, { recursive: true })
  for (const antiga of await readdir(carpeta)) if (!captures.has(antiga.replace('.webp', ''))) await rm(new URL(antiga, carpeta))
  await p.goto('about:blank')
  for (const [nom, png] of captures) {
    const webp = await p.evaluate(async (dades) => {
      const imatge = await createImageBitmap(await (await fetch(`data:image/png;base64,${dades}`)).blob())
      const llenc = Object.assign(document.createElement('canvas'), { width: imatge.width, height: imatge.height })
      llenc.getContext('2d').drawImage(imatge, 0, 0)
      return llenc.toDataURL('image/webp', 0.85).split(',')[1]
    }, Buffer.from(png).toString('base64'))
    await writeFile(new URL(`${nom}.webp`, carpeta), Buffer.from(webp, 'base64'))
  }
  console.log(idioma, `${captures.size} captures`)
}

// ------------------------------------------------------------ el PDF

// El mateix text i els mateixos estils que el diàleg, amb tots els temes: primer els de tothom i
// després els d'administració, que porten una marca (com les frases que només veu un administrador)
const PARTS = {
  ca: ['Per a tothom', 'Només per a administradors'], es: ['Para todos', 'Solo para administradores'],
  en: ['For everyone', 'Administrators only'], it: ['Per tutti', 'Solo per amministratori']
}
async function fesPdf(navegador, idioma) {
  const context = await navegador.newContext({ locale: LOCALES[idioma] })
  await context.addInitScript(`localStorage.setItem('app_locale', '${idioma}')`)
  const p = await context.newPage()
  await p.goto(WEB, { waitUntil: 'networkidle' })
  await p.emulateMedia({ media: 'screen' })
  await p.evaluate(async ([llengua, [perATothom, nomesAdmin], ...moduls]) => {
    const [{ carregaAjuda }, { default: i18n }] = await Promise.all(moduls.map((modul) => import(modul)))
    const { t } = i18n.global
    const grups = await carregaAjuda(llengua, t, true)
    const cap = `<header><img src="/favicon.png" alt=""><strong>${t('app.title')}</strong></header>`
    const marca = `<span class="marca">${nomesAdmin}</span>`
    const index = [false, true].map((admin) => `<div class="part"><h2>${admin ? nomesAdmin : perATothom}</h2>${grups.filter((g) => g.nomesAdmin === admin).map((g) =>
      `<h3>${g.titol}</h3><ul>${g.temes.map((x) => `<li><a href="#pdf-${x.id}">${x.titol}</a><span class="pagina"></span></li>`).join('')}</ul>`).join('')}</div>`).join('')
    const temes = grups.flatMap((g) => g.temes.map((x) =>
      `<section id="pdf-${x.id}"><p class="grup">${g.titol}${g.nomesAdmin ? marca : ''}</p><h2>${x.titol}</h2><div class="ajuda-text">${x.html}</div></section>`))
    document.body.innerHTML = `<div class="ajuda-pdf">${cap}<h1>${t('help.title')}</h1><nav>${index}</nav>${temes.join('')}</div>`
    document.title = t('help.title')
    document.head.insertAdjacentHTML('beforeend', `<style>
      html, body { background: #fff; height: auto; overflow: visible; }
      .ajuda-pdf header { display: flex; align-items: center; gap: 10px; color: var(--principal-700); border-bottom: 2px solid var(--principal-600); padding-bottom: 8px; }
      .ajuda-pdf header img { height: 32px; }
      .ajuda-pdf h1 { font-size: 26px; margin: 20px 0; }
      .ajuda-pdf nav { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; }
      .ajuda-pdf nav h2 { font-size: 17px; color: var(--principal-700); border-bottom: 1px solid var(--vora-forta); padding-bottom: 6px; }
      .ajuda-pdf .marca, .ajuda-pdf .ajuda-text [data-nomes]:not(figure)::before {
        display: inline-block; margin-right: 6px; padding: 0 8px; border-radius: 4px; background: var(--principal-50); color: var(--principal-700); font-size: 11px; font-weight: 600;
      }
      .ajuda-pdf .grup .marca { margin-left: 8px; }
      .ajuda-pdf .ajuda-text [data-nomes]:not(figure)::before { content: '${t('common.roles.admin')}'; }
      .ajuda-pdf nav h3 { margin: 16px 0 4px; }
      .ajuda-pdf nav ul { list-style: none; margin: 0; padding: 0; line-height: 1.8; }
      .ajuda-pdf nav li { display: flex; justify-content: space-between; gap: 12px; }
      .ajuda-pdf nav a { color: var(--principal-700); text-decoration: none; }
      .ajuda-pdf section { break-before: page; }
      .ajuda-pdf .grup { margin: 0; color: var(--text-color-secondary); }
      .ajuda-pdf h2 { font-size: 22px; margin: 4px 0 14px; }
      .ajuda-pdf h4 { break-after: avoid; }
      .ajuda-pdf .ajuda-text { color: var(--pissarra); }
      .ajuda-pdf .ajuda-text ol > li { break-inside: avoid; }
      .ajuda-pdf .ajuda-text img { max-height: 88mm; }
      .ajuda-pdf p, .ajuda-pdf li { orphans: 3; widows: 3; }
    </style>`)
    // La pàgina impresa és estreta: sense això, Chrome hi podria posar les captures del mòbil
    document.querySelectorAll('picture source').forEach((variant) => variant.remove())
    await Promise.all([...document.images].map((imatge) => imatge.decode()))
  }, [idioma, PARTS[idioma], '/src/ajuda/contingut.js', '/src/i18n.js'])
  await mkdir(new URL('dist-ajuda/', ARREL), { recursive: true })
  const cami = new URL(`dist-ajuda/ajuda-${idioma}.pdf`, ARREL).pathname
  const desa = () => p.pdf({
    path: cami, format: 'A4', printBackground: true, tagged: true, outline: true,
    margin: { top: '16mm', bottom: '18mm', left: '18mm', right: '18mm' }, displayHeaderFooter: true, headerTemplate: '<span></span>',
    footerTemplate: '<div style="width:100%;text-align:center;font-size:12px;color:#333"><span class="pageNumber"></span> / <span class="totalPages"></span></div>'
  })
  await desa()
  // Chrome no sap posar el número de pàgina a l'índex: es busca on comença cada tema i es torna a desar
  const pagines = execFileSync('pdftotext', ['-layout', cami, '-'], { encoding: 'utf8' }).split('\f')
    .map((pagina) => pagina.split('\n').map((linia) => linia.trim()).filter(Boolean).slice(0, 2))
  const titols = await p.locator('.ajuda-pdf nav a').allInnerTexts()
  const numeros = titols.map((titol) => pagines.findIndex((linies) => linies[1] === titol) + 1)
  if (numeros.includes(0)) throw new Error(`Sense pàgina a l'índex: ${titols[numeros.indexOf(0)]}`)
  await p.locator('.ajuda-pdf nav .pagina').evaluateAll((llocs, valors) => llocs.forEach((lloc, i) => { lloc.textContent = valors[i] }), numeros)
  await desa()
  console.log(idioma, 'PDF fet')
}

const demanats = process.argv.slice(2).filter((argument) => argument in LOCALES)
const idiomes = demanats.length ? demanats : Object.keys(LOCALES)
const nomesPdf = process.argv.includes('--pdf')
const navegador = await chromium.launch({ channel: 'chrome' })
try {
  for (const idioma of idiomes) {
    let atura = await engega(idioma)
    try {
      if (!nomesPdf) {
        const assistent = await capturaAssistent(navegador, idioma)
        await atura()
        atura = await engega(idioma)
        await preparaCentre(idioma)
        await fesCaptures(navegador, idioma, assistent)
      }
      await fesPdf(navegador, idioma)
    } finally {
      await atura()
    }
  }
} finally {
  await navegador.close()
}
