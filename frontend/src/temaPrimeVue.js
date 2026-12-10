import { definePreset } from '@primeuix/themes'
import Lara from '@primeuix/themes/lara'

// Tema: Lara (com el lara-light-blue de PrimeVue 3), amb el blau com a color
// principal dels components, sense mode fosc i a la capa `primevue` (capes.css):
// el CSS de l'aplicació, fora de cap capa, hi guanya sempre.
const escala = (color) => Object.fromEntries([50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950].map((n) => [n, `{${color}.${n}}`]))
const Tema = definePreset(Lara, {
  semantic: {
    primary: escala('blue'),
    // Els grisos de la v3 (i de paleta.css): gray, no slate
    surface: { 0: '#ffffff', ...escala('gray') },
    formField: { paddingX: '0.75rem', paddingY: '0.75rem', color: '{surface.600}' },
    // El text dels components com a la v3 (gray-600; la v4 fa servir el 700)
    text: { color: '{surface.600}', hoverColor: '{surface.700}' }
  },
  components: {
    button: {
      root: {
        paddingX: '1.25rem', paddingY: '0.75rem', iconOnlyWidth: '3rem',
        // Botó primari un to més fosc que el principal: el text blanc hi té 5,2 de contrast (amb el 500, 3,7)
        primary: {
          background: '{primary.600}', hoverBackground: '{primary.700}', activeBackground: '{primary.800}',
          borderColor: '{primary.600}', hoverBorderColor: '{primary.700}', activeBorderColor: '{primary.800}'
        }
      },
      outlined: Object.fromEntries(Object.entries({ primary: 'primary', success: 'green', info: 'sky', warn: 'orange', help: 'purple', danger: 'red' })
        .map(([severitat, color]) => [severitat, { borderColor: color === 'primary' ? '{primary.500}' : `{${color}.500}` }]))
    },
    datepicker: {
      dropdown: {
        background: '{primary.color}', hoverBackground: '{primary.hover.color}', activeBackground: '{primary.active.color}',
        color: '{primary.contrast.color}', hoverColor: '{primary.contrast.color}', activeColor: '{primary.contrast.color}',
        borderColor: '{primary.color}', hoverBorderColor: '{primary.hover.color}', activeBorderColor: '{primary.active.color}'
      }
    }
  }
})

// Opcions del tema per a app.use(PrimeVue): sense mode fosc i a la capa `primevue`
export const opcionsTema = { preset: Tema, options: { darkModeSelector: false, cssLayer: { name: 'primevue', order: 'reset, primevue' } } }
