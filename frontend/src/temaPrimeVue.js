import { definePreset } from '@primeuix/themes'
import Lara from '@primeuix/themes/lara'

// Tema: Lara (com el lara-light-blue de PrimeVue 3), amb el blau com a color
// principal dels components, sense mode fosc i a la capa `primevue` (capes.css):
// el CSS de l'aplicació, fora de cap capa, hi guanya sempre.
const escala = (color) => Object.fromEntries([50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950].map((n) => [n, `{${color}.${n}}`]))
// Les mides són un punt més petites que les de Lara: hi cap més feina a la pantalla
const FILA = '0.5rem 0.875rem'
const CELLA = '0.625rem 0.875rem'
const Tema = definePreset(Lara, {
  semantic: {
    primary: escala('blue'),
    iconSize: '0.875rem',
    formField: {
      paddingX: '0.75rem', paddingY: '0.75rem',
      sm: { fontSize: '0.75rem', paddingX: '0.5rem', paddingY: '0.375rem' },
      lg: { fontSize: '1rem', paddingX: '0.75rem', paddingY: '0.625rem' }
    },
    list: { header: { padding: '0.5rem 0.875rem 0 0.875rem' }, option: { padding: FILA }, optionGroup: { padding: FILA } },
    navigation: { item: { padding: FILA }, submenuLabel: { padding: FILA }, submenuIcon: { size: '0.75rem' } },
    overlay: { popover: { padding: '0.875rem' }, modal: { padding: '1.25rem' } },
    colorScheme: {
      light: {
        // Els grisos de la v3 (i de paleta.css): gray, no slate
        surface: { 0: '#ffffff', ...escala('gray') },
        // El text dels components com a la v3 (gray-600; la v4 fa servir el 700)
        text: { color: '{surface.600}', hoverColor: '{surface.700}' },
        formField: { color: '{surface.600}' }
      }
    }
  },
  components: {
    accordion: { header: { padding: '1rem' }, content: { padding: '1rem' } },
    badge: { root: { fontSize: '0.625rem', minWidth: '1.25rem', height: '1.25rem' } },
    button: {
      root: {
        paddingX: '1.25rem', paddingY: '0.75rem', iconOnlyWidth: '3rem',
        sm: { fontSize: '0.75rem', paddingX: '0.5rem', paddingY: '0.375rem', iconOnlyWidth: '2rem' },
        lg: { fontSize: '1rem', paddingX: '0.75rem', paddingY: '0.625rem', iconOnlyWidth: '2.875rem' }
      },
      colorScheme: {
        light: {
          root: {
            // Botó primari un to més fosc que el principal: el text blanc hi té 5,2 de contrast (amb el 500, 3,7)
            primary: {
              background: '{primary.600}', hoverBackground: '{primary.700}', activeBackground: '{primary.800}',
              borderColor: '{primary.600}', hoverBorderColor: '{primary.700}', activeBorderColor: '{primary.800}'
            }
          },
          outlined: Object.fromEntries(Object.entries({ primary: 'primary', success: 'green', info: 'sky', warn: 'orange', help: 'purple', danger: 'red' })
            .map(([severitat, color]) => [severitat, { borderColor: `{${color}.500}` }]))
        }
      }
    },
    checkbox: { root: { width: '1.25rem', height: '1.25rem' }, icon: { size: '0.875rem' } },
    chip: { root: { paddingX: '0.75rem', paddingY: '0.5rem' } },
    datatable: {
      headerCell: { padding: CELLA, selectedBackground: '{datatable.header.cell.background}', selectedColor: '{datatable.header.cell.color}' },
      bodyCell: { padding: CELLA },
      sortIcon: { size: '0.75rem' }
    },
    datepicker: {
      panel: { padding: '0.875rem' },
      header: { padding: '0 0 0.625rem 0' },
      selectMonth: { padding: '0.375rem 0.5rem' },
      selectYear: { padding: '0.375rem 0.5rem' },
      dropdown: { width: '2.25rem' },
      date: { width: '2.25rem', height: '2.25rem' },
      dayView: { margin: '0.625rem 0 0 0' },
      colorScheme: {
        light: {
          dropdown: {
            background: '{primary.color}', hoverBackground: '{primary.hover.color}', activeBackground: '{primary.active.color}',
            color: '{primary.contrast.color}', hoverColor: '{primary.contrast.color}', activeColor: '{primary.contrast.color}',
            borderColor: '{primary.color}', hoverBorderColor: '{primary.hover.color}', activeBorderColor: '{primary.active.color}'
          }
        }
      }
    },
    confirmdialog: { icon: { size: '1.75rem' }, content: { gap: '0.875rem' } },
    dialog: { title: { fontSize: '1.125rem' } },
    inputgroup: { addon: { padding: '0.5rem 0.5rem', minWidth: '2.375rem' } },
    message: {
      content: { padding: '0.625rem 0.875rem', sm: { padding: '0.5rem 0.5rem' } },
      text: { fontSize: '0.875rem', sm: { fontSize: '0.75rem' } }, icon: { size: '1.125rem', sm: { size: '0.875rem' } },
      closeButton: { width: '1.75rem', height: '1.75rem' }, closeIcon: { size: '0.875rem' }
    },
    paginator: { root: { padding: FILA }, navButton: { width: '2.25rem', height: '2.25rem' } },
    panel: { header: { padding: '1rem' }, toggleableHeader: { padding: '0.25rem 1rem' }, content: { padding: '1rem' } },
    radiobutton: { root: { width: '1.25rem', height: '1.25rem' }, icon: { size: '0.875rem' } },
    select: { dropdown: { width: '2.25rem' } },
    multiselect: { dropdown: { width: '2.25rem' } },
    steps: { itemNumber: { size: '2rem', fontSize: '1rem' } },
    tabs: { tab: { padding: '0.875rem 1.125rem' }, tabpanel: { padding: '0.75rem 1rem 1rem 1rem' } },
    tag: { root: { fontSize: '0.75rem' }, icon: { size: '0.625rem' } },
    toast: {
      root: { width: '21.875rem' }, content: { padding: '0.875rem' }, icon: { size: '1.125rem' },
      summary: { fontSize: '0.875rem' }, detail: { fontSize: '0.75rem' },
      closeButton: { width: '1.75rem', height: '1.75rem' }, closeIcon: { size: '0.875rem' }
    },
    togglebutton: { root: { padding: '0.5rem 0.875rem', sm: { fontSize: '0.75rem', padding: '0.5rem 0.625rem' } } },
    tooltip: { root: { maxWidth: '10.9375rem', padding: '0.5rem 0.625rem' } }
  }
})

// Opcions del tema per a app.use(PrimeVue): sense mode fosc i a la capa `primevue`
export const opcionsTema = { preset: Tema, options: { darkModeSelector: false, cssLayer: { name: 'primevue', order: 'reset, primevue' } } }
