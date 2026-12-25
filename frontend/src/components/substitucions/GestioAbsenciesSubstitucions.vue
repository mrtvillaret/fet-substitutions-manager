<template>
    <!-- Bottom Sheet per gestionar absències -->
    <Teleport to="body">
      <Transition name="bs-overlay">
        <!-- El fons tanca amb el ratolí o el dit; amb el teclat, el botó «Tanca» del full -->
        <!-- eslint-disable-next-line vuejs-accessibility/click-events-have-key-events, vuejs-accessibility/no-static-element-interactions -->
        <div v-if="mostrarDialogGestio" class="bs-overlay" @click="tancarDialogGestio($event)"></div>
      </Transition>
      <!-- Amb el teclat, com un diàleg de PrimeVue: Esc el tanca i Tab no en surt;
           tancat (amagat a sota), inert: Tab no hi entra -->
      <!-- eslint-disable-next-line vuejs-accessibility/no-static-element-interactions -->
      <div ref="fullRef" class="bs-sheet" :class="{ 'bs-sheet--visible': mostrarDialogGestio }" role="dialog" aria-modal="true"
        :aria-labelledby="idTitol" :inert="!mostrarDialogGestio" @keydown="tecla">
        <div class="bs-drag-handle"></div>
        <div class="bs-header">
          <span :id="idTitol" class="p-dialog-title"><i class="pi pi-clipboard icona-text icona-titol" aria-hidden="true"></i>{{ $t('substitutions.dialogs.absences.title') }}</span>
          <button ref="closeBtnRef" class="bs-close-btn" @click="tancarDialogGestio($event)" :aria-label="$t('common.close')">
            <i class="pi pi-times"></i>
          </button>
        </div>

        <div class="bs-content">
          <!-- Professor selector -->
          <div class="bs-field">
            <label :for="prefixEtiquetes + '-camp-1'" class="bs-label">{{ $t('substitutions.dialogs.absences.absentTeacherLabel') }}</label>
            <Select :pt="{ pcFilter: { root: { 'aria-label': $t('common.filterOptions') } } }" :aria-label="$t('substitutions.dialogs.absences.absentTeacherLabel')" :labelId="prefixEtiquetes + '-camp-1'"
              v-model="dropdownProfValue"
              :options="professorsAmbInfo"
              optionLabel="nom"
              optionDisabled="coberta"
              :filter="true"
              :placeholder="$t('substitutions.dialogs.absences.selectTeacher')"
              @change="seleccionarProfessorDropdown($event)"

            >
              <template #value="{ value, placeholder }">
                {{ value ? value.nom : placeholder }}
              </template>
              <template #option="{ option }">
                <div class="bs-prof-option" :class="{ 'bs-prof-option--absencies': option.teAbsencies, 'bs-prof-option--coberta': option.coberta }">
                  <span>{{ option.nom }}<span v-if="option.coberta" class="bs-badge-coberta"> <i class="pi pi-sync icona-text" aria-hidden="true"></i>{{ option.finsA ? $t('substitutions.dialogs.absences.coveredUntil', { data: option.finsA }) : $t('substitutions.dialogs.absences.covered') }}</span></span>
                  <span v-if="option.teAbsencies" class="bs-badge-hores">{{ option.numHores }}h</span>
                </div>
              </template>
            </Select>
          </div>

          <!-- Rang de dates -->
          <div class="bs-field bs-field--rang" v-if="gestioAbsencies.professor">
            <div class="bs-rang-toggle">
              <button type="button"
                :class="['bs-rang-opt', !modeRang && 'bs-rang-opt--active']" :aria-pressed="!modeRang"
                @click="modeRang = false; dataFinalRang = ''">
                {{ $t('substitutions.range.onlyToday') }}
              </button>
              <button type="button"
                :class="['bs-rang-opt', modeRang && 'bs-rang-opt--active']" :aria-pressed="modeRang"
                @click="modeRang = true">
                {{ $t('substitutions.range.until') }}
              </button>
            </div>
            <div v-if="modeRang" class="bs-rang-dates">
              <span class="bs-rang-inici">{{ dataISOCurta }}</span>
              <span class="bs-rang-arrow">→</span>
              <input type="date" class="bs-input bs-rang-fi"
                :aria-label="$t('substitutions.range.until')" v-model="dataFinalRang" :min="dataISO"
                :aria-invalid="!!errorRang" :aria-describedby="errorRang ? prefixEtiquetes + '-rang-error' : undefined" />
            </div>
            <p v-if="errorRang" :id="prefixEtiquetes + '-rang-error'" class="bs-rang-error" role="alert">{{ $t(errorRang) }}</p>
            <div v-if="modeRang && datesDelRang.length > 1" class="bs-rang-resum">
              {{ $t('substitutions.range.summary', { count: datesDelRang.length }, datesDelRang.length) }}
            </div>
          </div>

          <!-- Hores d'absència Normal -->
          <div class="bs-field">
            <div class="bs-label-row">
              <label :id="prefixEtiquetes + '-hores-absencia'" class="bs-label">{{ $t('substitutions.dialogs.absences.normalHoursLabel') }} <span class="bs-type-badge bs-type-badge--normal">{{ $t('substitutions.dialogs.absences.normalBadge') }}</span></label>
              <button type="button" class="bs-sel-all-btn" @click="toggleTotesAbsencia($event)">{{ totesTriadesAbsencia ? $t('substitutions.dialogs.absences.selectNone') : $t('substitutions.dialogs.absences.selectAll') }}</button>
            </div>
            <div class="bs-hours-grid" role="group" :aria-labelledby="prefixEtiquetes + '-hores-absencia'">
              <button
                v-for="hora in horesDisponibles"
                :key="`abs-${hora}`"
                :aria-pressed="gestioAbsencies.horesAbsencia.includes(hora)"
                type="button"
                class="bs-hour-btn"
                :class="{ 'bs-hour-btn--selected': gestioAbsencies.horesAbsencia.includes(hora), ...classeDeLaHora(hora) }"
                :disabled="gestioAbsencies.horesServei.includes(hora)"
                :aria-label="estatDeLaHora(hora) ? `${hora}, ${$t(ETIQUETA_ESTAT[estatDeLaHora(hora)])}` : undefined"
                @click="toggleHoraAbsencia(hora)"
              >{{ hora }}</button>
            </div>
          </div>

          <!-- Hores de Servei -->
          <div class="bs-field">
            <div class="bs-label-row">
              <label :id="prefixEtiquetes + '-hores-servei'" class="bs-label">{{ $t('substitutions.dialogs.absences.serviceHoursLabel') }} <span class="bs-type-badge bs-type-badge--servei">{{ $t('substitutions.dialogs.absences.serviceBadge') }}</span></label>
              <button type="button" class="bs-sel-all-btn bs-sel-all-btn--servei" @click="toggleTotesServei($event)">{{ totesTriadesServei ? $t('substitutions.dialogs.absences.selectNone') : $t('substitutions.dialogs.absences.selectAll') }}</button>
            </div>
            <div class="bs-hours-grid" role="group" :aria-labelledby="prefixEtiquetes + '-hores-servei'">
              <button
                v-for="hora in horesDisponibles"
                :key="`serv-${hora}`"
                :aria-pressed="gestioAbsencies.horesServei.includes(hora)"
                type="button"
                class="bs-hour-btn bs-hour-btn--servei-base"
                :class="{ 'bs-hour-btn--servei-selected': gestioAbsencies.horesServei.includes(hora), ...classeDeLaHora(hora) }"
                :disabled="gestioAbsencies.horesAbsencia.includes(hora)"
                :aria-label="estatDeLaHora(hora) ? `${hora}, ${$t(ETIQUETA_ESTAT[estatDeLaHora(hora)])}` : undefined"
                @click="toggleHoraServei(hora)"
              >{{ hora }}</button>
            </div>
          </div>

          <!-- Llista absències del dia -->
          <div v-if="absenciesDelDiaAgrupades.length > 0" class="bs-absencies-section">
            <p class="bs-section-title">{{ $t('substitutions.dialogs.absences.todayAbsences') }}</p>
            <div
              v-for="grup in absenciesDelDiaAgrupades"
              :key="grup.professor"
              class="bs-card bs-card--clickable"
            >
              <!-- El nom és el botó i cobreix tota la fitxa (::after): s'hi pot tocar
                   a qualsevol lloc, com abans, i també s'hi arriba amb el teclat -->
              <button type="button" class="bs-card-prof" @click="editarAbsenciesProfessor({ professor_absent: grup.professor })">
                <span class="bs-card-nom">{{ grup.professor }}</span>
                <!-- Les hores que té posades aquell dia, en l'ordre de l'horari -->
                <span class="bs-card-hores">
                  <span v-if="grup.horesAbsencia.length">{{ enOrdre(grup.horesAbsencia).join(' · ') }}</span>
                  <span v-if="grup.horesServei.length" class="bs-card-hores-servei">{{ $t('substitutions.dialogs.absences.serviceBadge') }}: {{ enOrdre(grup.horesServei).join(' · ') }}</span>
                </span>
              </button>
              <button type="button" class="bs-card-del" @click="confirmarEliminarAbsenciesProf(grup.professor)"
                :disabled="loading" :aria-label="$t('common.delete')"><i class="pi pi-trash" aria-hidden="true"></i></button>
            </div>
          </div>
        </div>

        <div class="bs-footer">
          <button
            type="button"
            class="bs-btn-primary"
            :disabled="!gestioAbsencies.professor || (gestioAbsencies.horesAbsencia.length === 0 && gestioAbsencies.horesServei.length === 0) || loading"
            @click="afegirAbsenciaImmediata($event)"
          >
            <span v-if="loading" class="bs-spinner"></span>
            <span v-else>{{ editantExistent ? $t('substitutions.dialogs.absences.saveChanges') : $t('substitutions.dialogs.absences.addAbsence') }}</span>
          </button>
        </div>
      </div>
    </Teleport>
</template>

<script setup>
import { useId } from 'vue'
import { computed, ref, watch, nextTick } from 'vue'
import Select from 'primevue/select'

const prefixEtiquetes = useId()

// L'estat i les accions del diàleg són els d'useAbsenciesSubstitucions (la vista
// el crea i el passa sencer); del dia, només el que el diàleg ensenya.
const props = defineProps({
  absencies: { type: Object, required: true },
  dataISOCurta: { type: String, required: true },
  dataISO: { type: String, required: true },
  horesDisponibles: { type: Array, required: true },
  loading: { type: Boolean, required: true }
})
const {
  mostrarDialogGestio, gestioAbsencies, professorsAmbInfo, datesDelRang, estatDeLaHora, totesTriadesAbsencia,
  totesTriadesServei, absenciesDelDiaAgrupades,
  dropdownProfValue, modeRang, dataFinalRang, errorRang,
  tancarDialogGestio, seleccionarProfessorDropdown, toggleTotesAbsencia, toggleHoraAbsencia, toggleTotesServei,
  toggleHoraServei, editarAbsenciesProfessor, confirmarEliminarAbsenciesProf, afegirAbsenciaImmediata
} = props.absencies

// L'estat de l'hora (els dos grups de botons, absència i servei, el marquen igual):
// l'estil i, per al lector de pantalla, el text darrere de l'hora
const classeDeLaHora = (hora) => (estatDeLaHora(hora) ? { [`bs-hour-btn--${estatDeLaHora(hora)}`]: true } : {})
const ETIQUETA_ESTAT = {
  classe: 'substitutions.dialogs.absences.hourWithClass',
  'al-centre': 'substitutions.dialogs.absences.hourAtSchool',
  fora: 'substitutions.dialogs.absences.outOfSchool'
}

// Les hores en l'ordre de l'horari (com els botons d'hora del full)
const enOrdre = (hores) => [...hores].sort((a, b) => props.horesDisponibles.indexOf(a) - props.horesDisponibles.indexOf(b))

// Editant un professor que ja té absències aquell dia (no un rang de dates): el botó desa canvis
const editantExistent = computed(() => !modeRang.value &&
  absenciesDelDiaAgrupades.value.some((g) => g.professor === gestioAbsencies.value.professor))

const idTitol = useId()
const fullRef = ref(null)
const closeBtnRef = ref(null)

// En obrir-lo, el focus va al botó de tancar; en tancar-lo, torna on era
let focusAbans = null
watch(mostrarDialogGestio, (val) => {
  if (val) {
    focusAbans = document.activeElement
    nextTick(() => closeBtnRef.value?.focus())
  } else {
    focusAbans?.focus?.()
    focusAbans = null
  }
})

// En desar o esborrar, el botó premut es desactiva o desapareix i el focus surt del full:
// hi torna, perquè Esc i Tab hi continuïn funcionant
watch(() => props.loading, async (carregant) => {
  if (carregant || !mostrarDialogGestio.value) return
  await nextTick()
  // La confirmació d'esborrar ja es tanca; un altre diàleg que s'hagi obert (un conflicte) es queda el focus
  if (!document.activeElement?.closest('.bs-sheet, .p-dialog:not(.p-confirmdialog)')) closeBtnRef.value?.focus()
})

const ENFOCABLES = 'button:not([disabled]), input:not([disabled]), select:not([disabled]), [href], [tabindex]:not([tabindex="-1"])'

// Esc tanca el full (si cap control de dins no l'ha fet servir, p. ex. el
// desplegable obert); Tab i Maj+Tab fan la volta dins del full
const tecla = (event) => {
  if (!mostrarDialogGestio.value) return
  if (event.key === 'Escape') {
    if (event.defaultPrevented) return
    event.preventDefault()
    tancarDialogGestio(event)
  } else if (event.key === 'Tab') {
    const enfocables = [...fullRef.value.querySelectorAll(ENFOCABLES)].filter((el) => el.offsetParent !== null)
    if (!enfocables.length) return
    const primer = enfocables[0]
    const darrer = enfocables[enfocables.length - 1]
    if (event.shiftKey && document.activeElement === primer) {
      event.preventDefault()
      darrer.focus()
    } else if (!event.shiftKey && document.activeElement === darrer) {
      event.preventDefault()
      primer.focus()
    }
  }
}
</script>

<style scoped src="./desplegablesSubstitucions.css"></style>

<style scoped>

/* ================================================================
   BOTTOM SHEET — Gestionar absències
   Mobile: slide up from bottom. Desktop: centered modal.
   ================================================================ */

.bs-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.48);
  z-index: 1050;
}

.bs-overlay-enter-active,
.bs-overlay-leave-active {
  transition: opacity 0.25s ease;
}
.bs-overlay-enter-from,
.bs-overlay-leave-to {
  opacity: 0;
}

.bs-sheet {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  background: var(--blanc);
  border-radius: var(--radi-panell) var(--radi-panell) 0 0;
  z-index: 1051;
  height: 100dvh;
  display: flex;
  flex-direction: column;
  transform: translateY(100%);
  transition: transform 0.32s cubic-bezier(0.32, 0.72, 0, 1);
  box-shadow: 0 -4px 32px rgba(0, 0, 0, 0.18);
  pointer-events: none;
  overflow: hidden;
  padding: 0;
}

.bs-sheet--visible {
  transform: translateY(0);
  pointer-events: auto;
}

/* Desktop: centered modal — mateix breakpoint que PrimeVue (720px) */
@media (min-width: 720px) {
  .bs-sheet {
    bottom: auto;
    left: 50%;
    right: auto;
    top: 50%;
    width: 480px;
    height: min(82vh, 640px);
    border-radius: var(--radi-control);
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.3);
    transform: translate(-50%, -44%) scale(0.97);
    opacity: 0;
    transition: transform 0.22s ease, opacity 0.22s ease;
    pointer-events: none;
  }
  .bs-sheet--visible {
    transform: translate(-50%, -50%) scale(1);
    opacity: 1;
    pointer-events: auto;
  }
}

.bs-drag-handle {
  display: none;
}

/* Header — mateix estil que p-dialog-header de PrimeVue (lara-light-blue) */
.bs-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 0 none;
  background: var(--blanc);
  color: var(--text-fort);
  flex-shrink: 0;
  /* Al mòbil, a pantalla sencera, 1rem (a l'escriptori, a baix de tot) */
  padding: var(--espai-4);
}

/* Títol — rèplica de p-dialog-title */
.bs-header .p-dialog-title {
  font-weight: 700;
  font-size: var(--lletra-gran);
  color: var(--text-fort);
}

/* Botó tancar — rèplica de p-dialog-header-icon */
.bs-close-btn {
  width: 2rem;
  height: 2rem;
  color: var(--text-color-secondary);
  border: 0 none;
  background: transparent;
  border-radius: 50%;
  transition: background-color 0.2s, color 0.2s, box-shadow 0.2s;
  outline-color: transparent;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--lletra-sm);
  padding: 0;
  flex-shrink: 0;
}
.bs-close-btn:hover {
  color: var(--text-fort);
  background: var(--fons-gris);
}
/* Només amb teclat: en obrir el full amb el dit, el focus programàtic no hi pinta l'anell */
.bs-close-btn:focus-visible {
  outline: 0 none;
  box-shadow: 0 0 0 0.2rem var(--principal-200);
}

/* Scrollable content */
.bs-content {
  flex: 1;
  overflow-y: auto;
  overflow-x: hidden;
  padding: var(--espai-4);
  display: flex;
  flex-direction: column;
  gap: var(--espai-4);
}

/* Field */
.bs-field {
  display: flex;
  flex-direction: column;
  gap: var(--espai-2);
}
.bs-label {
  font-size: var(--lletra-sm);
  font-weight: 600;
  color: var(--text-fort);
}
.bs-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.bs-sel-all-btn {
  font-size: var(--lletra-xs);
  font-weight: 500;
  color: var(--info-700);
  background: none;
  border: none;
  cursor: pointer;
  padding: 0;
  text-decoration: underline;
  text-underline-offset: 2px;
}
.bs-sel-all-btn--servei { color: var(--servei-600); }
.bs-sel-all-btn:hover { opacity: 0.7; }

/* date input per al rang */
.bs-input {
  width: 100%;
  height: 48px;
  padding: 0 var(--espai-4);
  border: 1.5px solid var(--vora-forta);
  border-radius: var(--radi-panell);
  font-size: var(--lletra-base);
  color: var(--text-color-primary);
  outline: none;
  transition: border-color 0.15s;
  box-sizing: border-box;
}
.bs-input:focus {
  border-color: var(--principal-500);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--principal-500) 12%, transparent);
}

/* Opció professor al Dropdown */
.bs-prof-option {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
  gap: var(--espai-2);
}
.bs-prof-option--absencies {
  background: var(--avis-50);
  border-left: 3px solid var(--avis-500);
  margin-left: -0.75rem;
  padding-left: calc(0.75rem - 3px);
  margin-right: -0.75rem;
  padding-right: var(--espai-3);
}

.bs-prof-option--coberta {
  opacity: 0.6;
}

.bs-badge-coberta {
  font-size: var(--lletra-xs);
  font-weight: 600;
  color: var(--text-color-secondary);
}

.bs-badge-hores {
  font-size: var(--lletra-xs);
  font-weight: 600;
  color: var(--avis-800);
  background: var(--avis-100);
  padding: 0.15rem var(--espai-2);
  border-radius: var(--radi-capsula);
  flex-shrink: 0;
}

/* Badges de tipus al label */
.bs-type-badge {
  display: inline-block;
  font-size: var(--lletra-mini);
  font-weight: 600;
  padding: 0.1rem var(--espai-2);
  border-radius: var(--radi-capsula);
  vertical-align: middle;
  margin-left: 0.3rem;
}
.bs-type-badge--normal {
  background: var(--indigo-100);
  color: var(--principal-600);
}
.bs-type-badge--servei {
  background: var(--servei-100);
  color: var(--servei-700);
}

/* Hours grid */
.bs-hours-grid {
  display: flex;
  flex-wrap: wrap;
  gap: var(--espai-2);
}
.bs-hour-btn {
  min-height: 36px;
  min-width: 68px;
  padding: 0 0.9rem;
  border: 1.5px solid var(--vora-forta);
  border-radius: var(--radi-targeta);
  background: var(--fons-suau);
  color: var(--text-fort);
  font-size: var(--lletra-cos);
  font-weight: 500;
  cursor: pointer;
  transition: all 0.12s;
  white-space: nowrap;
}
.bs-hour-btn:disabled {
  opacity: 0.28;
  cursor: not-allowed;
}

/* Botons Servei */
.bs-hour-btn--servei-base {
  border-color: var(--servei-200);
  background: var(--servei-50);
  color: var(--servei-900);
}

/* Colors d'horari (amb classe / al centre / fora) — després de servei-base per sobreescriure'l */
.bs-hour-btn--classe {
  font-weight: 700;
}
.bs-hour-btn--al-centre {
  background: var(--blanc);
  border-color: var(--taronja-200);
  color: var(--taronja-700);
}
.bs-hour-btn--fora {
  background: transparent;
  border-style: dashed;
  border-color: var(--border-color);
  color: var(--text-color-secondary); /* 4,8:1; el tenue donava 2,31:1 */
  font-weight: 400;
}

/* Seleccionats — han d'anar AL FINAL per guanyar sempre */
.bs-hour-btn--selected {
  background: var(--principal-600);
  border-color: var(--principal-600);
  color: white;
  font-weight: 600;
}
.bs-hour-btn--servei-selected {
  background: var(--servei-600);
  border-color: var(--servei-600);
  color: white;
  font-weight: 600;
}

/* Una hora de fora del centre marcada: més clara que una amb classe */
.bs-hour-btn--fora.bs-hour-btn--selected {
  background: var(--principal-100);
  border-color: var(--principal-600);
  color: var(--principal-700);
}
.bs-hour-btn--fora.bs-hour-btn--servei-selected {
  background: var(--servei-100);
  border-color: var(--servei-600);
  color: var(--servei-800);
}

/* Una hora al centre sense classe marcada: el color fort amb la lletra taronja pàl·lida
   (4,51:1 sobre principal-600 i 4,97:1 sobre servei-600; amb el ratolí, 5,85:1 i 6,2:1 sobre el 700) */
.bs-hour-btn--al-centre.bs-hour-btn--selected,
.bs-hour-btn--al-centre.bs-hour-btn--servei-selected {
  color: var(--taronja-100);
}

/* En passar el ratolí (només on n'hi ha: al mòbil, l'efecte es quedava enganxat després de tocar
   una hora). Sense marcar, l'hora conserva els colors i només s'enfosqueix la vora; marcada,
   s'enfosqueix el fons (i la vora, si no és de fora del centre). */
@media (hover: hover) {
  .bs-hour-btn:not(:disabled, .bs-hour-btn--selected, .bs-hour-btn--servei-selected):hover {
    border-color: var(--principal-600);
    box-shadow: inset 0 0 0 1px var(--principal-600);
  }
  .bs-hour-btn--servei-base:not(:disabled, .bs-hour-btn--servei-selected):hover {
    border-color: var(--servei-600);
    box-shadow: inset 0 0 0 1px var(--servei-600);
  }
  .bs-hour-btn--selected:not(:disabled, .bs-hour-btn--fora):hover {
    background: var(--principal-700);
    border-color: var(--principal-700);
  }
  .bs-hour-btn--servei-selected:not(:disabled, .bs-hour-btn--fora):hover {
    background: var(--servei-700);
    border-color: var(--servei-700);
  }
  .bs-hour-btn--fora.bs-hour-btn--selected:not(:disabled):hover {
    background: var(--principal-200);
  }
  .bs-hour-btn--fora.bs-hour-btn--servei-selected:not(:disabled):hover {
    background: var(--servei-200);
  }
}

/* Absències del dia */
.bs-absencies-section {
  display: flex;
  flex-direction: column;
  gap: var(--espai-2);
}
.bs-section-title {
  font-size: var(--lletra-sm);
  font-weight: 600;
  color: var(--text-fort);
  margin: 0;
}
.bs-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: var(--fons-suau);
  border: 1px solid var(--border-color);
  border-radius: var(--radi-panell);
  padding: 0.65rem 0.9rem;
  gap: var(--espai-3);
}
.bs-card--clickable {
  position: relative;
  cursor: pointer;
  transition: background 0.12s, border-color 0.12s;
}
.bs-card--clickable:hover { background: var(--info-50); border-color: var(--info-200); }
.bs-card-prof {
  font-weight: 600;
  font-size: var(--lletra-sm);
  color: var(--text-color-primary);
  background: none;
  border: 0;
  padding: 0;
  text-align: start;
  cursor: pointer;
}
.bs-card-prof {
  display: flex;
  flex-direction: column;
  gap: 0.1rem;
  min-width: 0;
}
.bs-card-hores {
  display: flex;
  flex-wrap: wrap;
  gap: 0 var(--espai-3);
  font-weight: 400;
  font-size: var(--lletra-xs);
  color: var(--text-color-secondary);
}
.bs-card-hores-servei { color: var(--servei-600); }
.bs-card-prof::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: inherit;
}
.bs-card--clickable:focus-within { border-color: var(--principal-400); }
.bs-card-del {
  position: relative;
  z-index: 1;
  width: 34px;
  height: 34px;
  border: 1px solid var(--perill-100);
  background: var(--perill-50);
  border-radius: var(--radi-targeta);
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--lletra-sm);
  color: var(--perill-500);
  transition: all 0.12s;
  flex-shrink: 0;
}
.bs-card-del:hover { background: var(--perill-100); border-color: var(--perill-300); }
.bs-card-del:disabled { opacity: 0.45; cursor: not-allowed; }

/* Footer sticky */
.bs-footer {
  padding: var(--espai-3) var(--espai-4);
  padding-bottom: max(var(--espai-3), env(safe-area-inset-bottom));
  border-top: 1px solid var(--fons-gris);
  flex-shrink: 0;
  background: white;
  border-radius: 0;
}
@media (min-width: 720px) {
  .bs-footer { border-radius: 0 0 var(--radi-panell) var(--radi-panell); }
}

.bs-btn-primary {
  width: 100%;
  height: 52px;
  background: var(--exit-600);
  color: white;
  border: none;
  border-radius: var(--radi-panell);
  font-size: var(--lletra-base);
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--espai-2);
}
.bs-btn-primary:hover:not(:disabled) { background: var(--exit-700); }
.bs-btn-primary:disabled {
  background: var(--vora-forta);
  color: var(--text-tenue);
  cursor: not-allowed;
}

/* Spinner al botó */
.bs-spinner {
  width: 18px;
  height: 18px;
  border: 2px solid rgba(255,255,255,0.35);
  border-top-color: white;
  border-radius: 50%;
  animation: bs-spin 0.6s linear infinite;
}
@keyframes bs-spin {
  to { transform: rotate(360deg); }
}

/* Rang de dates */
.bs-field--rang { gap: var(--espai-2); }
.bs-rang-toggle {
  display: flex;
  gap: 3px;
  background: var(--fons-gris);
  border-radius: var(--radi-targeta);
  padding: 3px;
}
.bs-rang-opt {
  flex: 1; padding: 0.4rem var(--espai-3);
  border: none; border-radius: var(--radi-control);
  font-size: var(--lletra-sm); cursor: pointer;
  background: transparent; color: var(--text-color-secondary);
  transition: all 0.15s;
}
.bs-rang-opt--active {
  background: white; color: var(--principal-500);
  font-weight: 600; box-shadow: 0 1px 3px rgba(0,0,0,0.1);
}
.bs-rang-dates {
  display: flex; align-items: center;
  gap: var(--espai-2); margin-top: var(--espai-1);
}
.bs-rang-inici { font-size: var(--lletra-sm); color: var(--text-color-secondary); font-weight: 500; }
.bs-rang-arrow { color: var(--text-tenue); }
.bs-rang-fi { flex: 1; height: 36px; font-size: var(--lletra-sm); }
.bs-rang-error {
  margin: 0; font-size: var(--lletra-petita); color: var(--perill-700); text-align: center;
}
.bs-rang-resum {
  font-size: var(--lletra-petita); color: var(--principal-500);
  font-weight: 600; text-align: center;
}

/* Escriptori, com els altres diàlegs (app.css): capçalera 1rem 1.25rem i contingut alineat
   amb el títol. Al final: ha de passar per davant de les regles generals de dalt. */
@media (min-width: 720px) {
  .bs-header {
    padding: var(--espai-4) var(--espai-5);
  }
  .bs-content {
    padding: 0 var(--espai-5) var(--espai-5);
  }
}

/* Pantalla tàctil o estreta: botons d'hora i paperera de 40px (mida tàctil) */
@media (hover: none), (max-width: 720px) {
  .bs-hour-btn { min-height: 40px; }
  .bs-card-del { width: 40px; height: 40px; }
}
</style>
