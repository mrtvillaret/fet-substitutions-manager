# Frontend Vue 3 - Gestor Substitucions

## Instal·lació i execució

```bash
# Des de frontend/ (Node.js 24, o 22 a partir de la 22.13)
npm ci
npm run dev      # http://localhost:5173; /api va al backend de http://localhost:8000 (proxy de Vite)
npm run build    # dist/ (VITE_BASE_PATH per publicar-lo sota una subruta)
```

## Proves

```bash
npm run lint     # ESLint (amb accessibilitat) i knip
npm test         # tests de node (tests/*.test.js)
npm run e2e      # fluxos de navegador amb Playwright (e2e/); vegeu ARQUITECTURA.md
```

## Stack

- **Vue 3** i **Vite**
- **PrimeVue 4** amb el tema Lara de `@primeuix/themes` i **primeicons**
- **vue-i18n** (català, castellà, anglès i italià)
- **axios** per a les crides a l'API; **vuedraggable** per arrossegar al planificador

## Estructura de `src/`

- `main.js` i `App.vue`: arrencada, barra, pestanyes i diàlegs globals. `adreca.js`: adreça de cada pantalla i
  diàleg (sense vue-router).
- `api/`: totes les crides a l'API (les URL només hi són aquí); `versioApp.js` consulta `version.json` per avisar de
  versions noves.
- `views/`: les quatre pantalles (Substitucions, Vigilàncies, Grups i professors alliberats i el planificador, a
  `views/scheduler/`).
- `components/`: diàlegs i peces de cada pantalla.
- `composables/`: estat i lògica compartits.
- `locales/` i `i18n.js`: textos; `primevueCa.js`: textos dels components de PrimeVue.
- Estils (`temaPrimeVue.js` i els `.css` de l'arrel de `src/`): vegeu «Estils del frontend» a
  `../ARQUITECTURA.md`.

La resta del mapa del codi, a `../ARQUITECTURA.md`.
