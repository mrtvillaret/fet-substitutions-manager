<template>
  <Dialog
    v-model:visible="visible"
    :modal="true"
    :style="{ width: '680px' }"
    :breakpoints="{ '720px': '100vw' }"
    aria-labelledby="titol-ordre-guardies"
    @show="carrega"
    @hide="descartaCarrega"
  >
    <template #header>
      <span id="titol-ordre-guardies" class="p-dialog-title"><i class="pi pi-table icona-text icona-titol" aria-hidden="true"></i>{{ $t('substitutions.guardOrder.title') }}</span>
    </template>

    <p class="ordre-guardies__ajuda">{{ $t('substitutions.guardOrder.hint') }}</p>
    <div class="ordre-guardies__fila">
      <Checkbox v-model="ambFetes" inputId="ordre-guardies-fetes" :binary="true" />
      <label for="ordre-guardies-fetes">{{ $t('substitutions.guardOrder.showDone') }}</label>
    </div>
    <template v-if="esSuperAdmin">
      <div class="ordre-guardies__fila">
        <Checkbox v-model="ambTocava" inputId="ordre-guardies-tocava" :binary="true" />
        <label for="ordre-guardies-tocava">{{ $t('substitutions.guardOrder.showShare') }}</label>
      </div>
      <div class="ordre-guardies__fila">
        <Checkbox v-model="ambAnteriors" inputId="ordre-guardies-anteriors" :binary="true" />
        <label for="ordre-guardies-anteriors">{{ $t('substitutions.guardOrder.showFormer') }}</label>
      </div>
    </template>

    <div v-if="carregant" class="ordre-guardies__carrega"><i class="pi pi-spin pi-spinner" aria-hidden="true"></i></div>
    <template v-else-if="dades">
      <section class="ordre-guardies__seccio" aria-labelledby="ordre-guardies-activitats">
        <div class="ordre-guardies__capcalera">
          <h3 id="ordre-guardies-activitats">{{ $t('substitutions.guardOrder.activities') }}</h3>
          <Button :label="$t('substitutions.guardOrder.all')" text size="small" @click="marcaActivitats(true)" />
          <Button :label="$t('substitutions.guardOrder.none')" text size="small" @click="marcaActivitats(false)" />
        </div>
        <div v-for="categoria in dades.categories" :key="categoria.nom" class="ordre-guardies__categoria">
          <!-- Les fletxes, a cada categoria: només s'activen a la de l'activitat marcada -->
          <div class="ordre-guardies__capcalera">
            <h4 :class="{ 'ordre-guardies__inactiva': !categoria.activa }">
              {{ categoria.nom }}<span v-if="!categoria.activa"> · {{ $t('substitutions.guardOrder.inactive') }}</span>
            </h4>
            <Button
              icon="pi pi-arrow-up"
              text
              size="small"
              :disabled="marcada?.activitats !== categoria.activitats || marcada.i === 0"
              :aria-label="$t('substitutions.guardOrder.moveUp')"
              v-tooltip.top="$t('substitutions.guardOrder.moveUp')"
              @click="mou(-1)"
            />
            <Button
              icon="pi pi-arrow-down"
              text
              size="small"
              :disabled="marcada?.activitats !== categoria.activitats || marcada.i === categoria.activitats.length - 1"
              :aria-label="$t('substitutions.guardOrder.moveDown')"
              v-tooltip.top="$t('substitutions.guardOrder.moveDown')"
              @click="mou(1)"
            />
          </div>
          <div
            v-for="activitat in categoria.activitats"
            :key="activitat.nom"
            class="ordre-guardies__fila"
            :class="{ 'ordre-guardies__marcada': nomMarcat === activitat.nom }"
          >
            <Checkbox v-model="activitat.surt" :binary="true" :aria-label="activitat.nom" />
            <!-- Com l'«Ordre de categories» de Prioritats: es marca i es mou amb les fletxes de dalt -->
            <button
              type="button"
              class="ordre-guardies__nom"
              :class="{ 'ordre-guardies__inactiva': !categoria.activa }"
              :aria-pressed="nomMarcat === activitat.nom"
              @click="nomMarcat = activitat.nom"
            >
              {{ activitat.nom }} <span class="ordre-guardies__hores">({{ $t('substitutions.guardOrder.hours', { n: activitat.hores }) }})</span>
            </button>
            <InputText
              v-model="activitat.abreviatura"
              maxlength="12"
              size="small"
              class="ordre-guardies__abreviatura"
              :aria-label="$t('substitutions.guardOrder.abbreviationOf', { nom: activitat.nom })"
              :placeholder="activitat.proposada"
            />
          </div>
        </div>
        <p v-if="dades.amagades" class="ordre-guardies__amagades">
          {{ $t('substitutions.guardOrder.hiddenActivities', dades.amagades) }}
        </p>
      </section>

      <section class="ordre-guardies__seccio" aria-labelledby="ordre-guardies-professors">
        <div class="ordre-guardies__capcalera">
          <h3 id="ordre-guardies-professors">{{ $t('substitutions.guardOrder.teachers') }}</h3>
          <Button :label="$t('common.all')" text size="small" @click="marcaProfessors(true)" />
          <Button :label="$t('groups.none')" text size="small" @click="marcaProfessors(false)" />
        </div>
        <div class="ordre-guardies__professors">
          <div v-for="professor in dades.professors" :key="professor.nom" class="ordre-guardies__fila">
            <Checkbox v-model="professor.surt" :inputId="id('p', professor.nom)" :binary="true" />
            <label :for="id('p', professor.nom)">{{ professor.nom }}</label>
          </div>
        </div>
      </section>
    </template>

    <template #footer>
      <SelectButton
        v-model="format"
        :options="FORMATS"
        optionLabel="etiqueta"
        optionValue="valor"
        :allowEmpty="false"
        :aria-label="$t('substitutions.guardOrder.format')"
      />
      <Button
        v-if="esAdmin"
        :label="$t('substitutions.guardOrder.saveDefaults')"
        icon="pi pi-save"
        outlined
        :disabled="!dades"
        :loading="desant"
        @click="desa"
      />
      <Button
        :label="$t('substitutions.guardOrder.export')"
        icon="pi pi-download"
        :disabled="!dades"
        :loading="exportant"
        aria-haspopup="true"
        @click="format === 'html' ? exporta() : menuOrientacio.toggle($event)"
      />
      <Menu ref="menuOrientacio" :model="orientacions" :popup="true" />
    </template>
  </Dialog>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Menu from 'primevue/menu'
import SelectButton from 'primevue/selectbutton'
import * as apiOrdreGuardies from '../../api/ordreGuardies.js'
import { avisaFallada, missatgeDError } from '../../api/errors.js'
import { desaFitxer } from '../../desaPdf.js'

const props = defineProps({
  data: { type: String, required: true },
  esAdmin: { type: Boolean, default: false },
  esSuperAdmin: { type: Boolean, default: false }
})
const visible = defineModel('visible', { type: Boolean, default: false })

const { t } = useI18n()
const toast = useToast()

const FORMATS = [
  { valor: 'odt', etiqueta: 'ODT' },
  { valor: 'docx', etiqueta: 'DOCX' },
  { valor: 'html', etiqueta: 'HTML' }
]
// L'orientació de l'ODT i el DOCX es tria en exportar-los (no es desa)
const menuOrientacio = ref(null)
const orientacions = computed(() => [
  { label: t('substitutions.guardOrder.landscape'), command: () => exporta('horitzontal') },
  { label: t('substitutions.guardOrder.portrait'), command: () => exporta('vertical') }
])
const TIPUS = {
  odt: 'application/vnd.oasis.opendocument.text',
  docx: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  html: 'text/html'
}

const dades = ref(null)
const carregant = ref(false)
const desant = ref(false)
const exportant = ref(false)
const format = ref('odt')
// El «(n/total)» de les substitucions fetes al costat de cada nom: només per exportar, no es desa
const ambFetes = ref(false)
// Només el superadmin (el backend ho comprova): el que tocava a cada nom a la franja (fetes / part de la quota)
// i els candidats del curs que ja no hi surten. Tampoc no es desen
const ambTocava = ref(false)
const ambAnteriors = ref(false)
// L'activitat marcada (pel nom) que mouen les fletxes
const nomMarcat = ref(null)

// Ids de les caselles: el nom pot portar espais i accents. Sense tocar el
// resultat: canviar «%» per «_» feia que «A B» i «A_20B» tinguessin el mateix
const id = (tipus, nom) => `ordre-guardies-${tipus}-${encodeURIComponent(nom)}`

// Només compta l'última càrrega (com a Substitucions): en tancar i reobrir amb una resposta
// lenta, la primera arribava després i desfeia el que s'havia editat
let idCarrega = 0
const descartaCarrega = () => { idCarrega++ }
const carrega = async () => {
  const id = ++idCarrega
  carregant.value = true
  dades.value = null
  try {
    const resposta = await apiOrdreGuardies.dialeg(props.data)
    if (id === idCarrega) dades.value = resposta
  } catch (error) {
    if (id !== idCarrega) return
    avisaFallada(toast, t, error, await missatgeDError(error, t))
    visible.value = false
  } finally {
    if (id === idCarrega) carregant.value = false
  }
}

const marcaActivitats = (surt) => {
  for (const categoria of dades.value.categories) {
    for (const activitat of categoria.activitats) activitat.surt = surt
  }
}
// Les fletxes mouen la marcada dins de la seva categoria: l'ordre de les categories és el de Prioritats
const marcada = computed(() => {
  for (const { activitats } of dades.value?.categories || []) {
    const i = activitats.findIndex(a => a.nom === nomMarcat.value)
    if (i >= 0) return { activitats, i }
  }
  return null
})
const mou = (pas) => {
  const { activitats, i } = marcada.value
  activitats.splice(i + pas, 0, ...activitats.splice(i, 1))
}
const marcaProfessors = (surt) => {
  for (const professor of dades.value.professors) professor.surt = surt
}

const tria = () => ({
  activitats: dades.value.categories.flatMap(c => c.activitats.map(({ nom, abreviatura, surt }) => ({ nom, abreviatura, surt }))),
  professors: dades.value.professors.map(({ nom, surt }) => ({ nom, surt }))
})

const desa = async () => {
  desant.value = true
  try {
    await apiOrdreGuardies.desaPerDefecte(props.data, tria())
    toast.add({ severity: 'success', summary: t('common.saved'), detail: t('substitutions.guardOrder.defaultsSaved'), life: 3000 })
  } catch (error) {
    avisaFallada(toast, t, error, await missatgeDError(error, t))
  } finally {
    desant.value = false
  }
}

const exporta = async (orientacio) => {
  exportant.value = true
  try {
    const resposta = await apiOrdreGuardies.exporta(props.data, format.value, tria(), orientacio, {
      fetes: ambFetes.value,
      // Sense superadmin no s'envien: el backend les rebutjaria
      tocava: props.esSuperAdmin ? ambTocava.value : false,
      anteriors: props.esSuperAdmin ? ambAnteriors.value : false
    })
    desaFitxer(resposta.data, `ordre_guardies_${props.data}.${format.value}`, TIPUS[format.value])
  } catch (error) {
    avisaFallada(toast, t, error, await missatgeDError(error, t))
  } finally {
    exportant.value = false
  }
}
</script>

<style scoped>
.ordre-guardies__ajuda {
  margin: 0 0 var(--espai-3);
  color: var(--text-color-secondary);
}
.ordre-guardies__carrega {
  text-align: center;
  padding: var(--espai-4);
}
.ordre-guardies__seccio + .ordre-guardies__seccio {
  margin-top: var(--espai-4);
}
.ordre-guardies__capcalera {
  display: flex;
  align-items: center;
  gap: var(--espai-1);
}
.ordre-guardies__capcalera h3 {
  margin: 0 auto 0 0;
  font-size: var(--lletra-base);
}
.ordre-guardies__categoria h4 {
  margin: 0.5rem auto 0.25rem 0;
  font-size: var(--lletra-petita);
}
.ordre-guardies__fila {
  display: flex;
  align-items: center;
  gap: var(--espai-2);
  min-height: 2.25rem;
}
.ordre-guardies__fila label,
.ordre-guardies__nom {
  flex: 1;
}
/* El nom de l'activitat la marca; marcada, amb el color de la fila triada de Prioritats */
.ordre-guardies__nom {
  padding: var(--espai-1);
  border: 0;
  border-radius: var(--radi-control);
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}
.ordre-guardies__marcada {
  background: var(--p-highlight-background);
  color: var(--p-highlight-color);
}
.ordre-guardies__abreviatura {
  width: 6rem;
}
.ordre-guardies__hores {
  color: var(--text-color-secondary);
}
.ordre-guardies__amagades {
  margin: var(--espai-2) 0 0;
  font-size: var(--lletra-petita);
  color: var(--text-color-secondary);
}
.ordre-guardies__inactiva {
  font-style: italic;
  color: var(--text-color-secondary);
}
.ordre-guardies__professors {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(12rem, 1fr));
}
</style>
