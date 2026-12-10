import { readFileSync } from 'node:fs'
import * as vue from 'vue'
import { parse, compileScript } from '@vue/compiler-sfc'

// Executa el <script setup> real d'un component (src/<cami>) sense navegador: els
// imports es resolen amb `dependencies` (pel nom importat; un import per defecte,
// com un component de PrimeVue, és un objecte buit). Retorna les variables del
// setup i el que el component exposa (defineExpose).
export function carregaComponent(cami, dependencies, props) {
  const { descriptor } = parse(readFileSync(new URL(`../../src/${cami}`, import.meta.url), 'utf8'))
  const codi = compileScript(descriptor, { id: 'prova' }).content
    .replace(/import\s+\*\s+as\s+(\w+)\s+from\s+['"][^'"]+['"];?/g, (_tot, nom) => `const ${nom} = dependencies.${nom};`)
    .replace(/import\s+\{([^}]*)\}\s+from\s+['"][^'"]+['"];?/g, (_tot, noms) => `const {${noms.replace(/\bas\b/g, ':')}} = dependencies;`)
    .replace(/import\s+(\w+)\s+from\s+['"]([^'"]+)['"];?/g, (_tot, nom, de) => `const ${nom} = { name: ${JSON.stringify(de)} };`)
    .replace('export default', 'return')
  const component = new Function('dependencies', codi)({ ...vue, ...dependencies })
  let exposat = {}
  const variables = component.setup(vue.reactive(props), { expose: (e) => { exposat = e }, emit() {} })
  return { ...variables, exposat }
}
