// Configuració d'ESLint del frontend.
//   npm run lint
import js from '@eslint/js'
import pluginVue from 'eslint-plugin-vue'
import pluginA11y from 'eslint-plugin-vuejs-accessibility'
import globals from 'globals'
import errorUnic from './eslint-rules/errors-unics.js'

export default [
  { ignores: ['dist/**', 'dist-e2e/**', 'dist-ajuda/**', '.vite/**', 'test-results/**', 'playwright-report/**'] },
  js.configs.recommended,
  // Regles bàsiques ara; strongly-recommended i recommended, més endavant.
  ...pluginVue.configs['flat/essential'],
  {
    files: ['**/*.{js,vue}'],
    languageOptions: {
      ecmaVersion: 'latest',
      sourceType: 'module',
      globals: { ...globals.browser },
    },
  },
  {
    // Fitxers de configuració: s'executen amb Node, no al navegador.
    files: ['*.config.js', 'e2e/**/*.js'],
    languageOptions: { globals: { ...globals.node } },
  },
  {
    // Node, amb funcions que Playwright executa dins de la pàgina
    files: ['ajuda/*.mjs'],
    languageOptions: { globals: { ...globals.node, ...globals.browser } },
  },
  {
    rules: {
      // `_nom`: paràmetre que es rep però no es fa servir; i el patró
      // `({ a, b, ...rest }) => rest` per treure camps d'un objecte.
      'no-unused-vars': ['error', { argsIgnorePattern: '^_', ignoreRestSiblings: true }],
      // Simplificacions, com les de ruff al backend: const si no es reassigna, plantilles
      // en lloc de concatenar, { a } en lloc de { a: a }, === (llevat de == null)...
      'prefer-const': 'error',
      'no-var': 'error',
      eqeqeq: ['error', 'smart'],
      'object-shorthand': 'error',
      'prefer-template': 'error',
      'prefer-arrow-callback': 'error',
      'no-else-return': 'error',
      'no-lonely-if': 'error',
      'no-useless-return': 'error',
      'no-useless-rename': 'error',
      'no-useless-concat': 'error',
      'no-unneeded-ternary': 'error',
      // A la plantilla, cap nom que n'amagui un altre; propietats en camelCase
      'vue/no-template-shadow': 'error',
      'vue/prop-name-casing': 'error',
    },
  },
  {
    // Accessibilitat dels elements HTML: un clic també amb el teclat, i cap
    // element no interactiu (<i>, <span>, <div>) amb @click. Els <Button> de
    // PrimeVue no els veu: els vigila tests/botonsAccessibles.test.js.
    files: ['src/**/*.vue'],
    plugins: { 'vuejs-accessibility': pluginA11y },
    rules: {
      'vuejs-accessibility/click-events-have-key-events': 'error',
      'vuejs-accessibility/no-static-element-interactions': 'error',
      'vuejs-accessibility/interactive-supports-focus': 'error',
    },
  },
  {
    files: ['src/**/*.{js,vue}'],
    plugins: { avisos: { rules: { 'error-unic': errorUnic } } },
    rules: { 'avisos/error-unic': 'error' },
  },
  {
    // El botó d'acceptar de les confirmacions d'esborrar, sempre vermell i
    // des d'un sol lloc: useConfirmaEsborrar (composables/useConfirmaEsborrar.js).
    files: ['src/**/*.{js,vue}'],
    ignores: ['src/composables/useConfirmaEsborrar.js'],
    rules: {
      'no-restricted-syntax': [
        'error',
        {
          selector: "Property[key.name='acceptClass']",
          message: "Les confirmacions d'esborrar, amb useConfirmaEsborrar: el botó ja hi surt vermell.",
        },
        {
          selector: "CallExpression[callee.property.name='require'] Property[key.name='acceptLabel'] Literal[value='common.delete']",
          message: "Una confirmació amb «Elimina» s'ha de fer amb useConfirmaEsborrar, perquè el botó surti vermell.",
        },
      ],
    },
  },
]
