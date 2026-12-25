import { test } from 'node:test'
import assert from 'node:assert/strict'
import { ref, computed, reactive } from 'vue'
import { carregaBlocVista } from './support/carregaBlocVista.js'
import { dataAmbAny } from '../src/dates.js'
function prepara(api={}){
 const peticions=[],avisos=[],dependents={t:x=>x,locale:ref('ca'),toast:{add:x=>avisos.push(x)}}
 const resposta={hores:['8h','9h'],grups_disponibles:['G1','G2'],grups_seleccionats_per_hora:{'8h':['G1']},professors_per_grup_hora:{'8h':{G1:['Prof 1']}},professors_alliberats_per_hora:{},activitats_per_hora:{Guardia:{'8h':['Prof 2']}},reforcs_per_hora:{}}
 const apiGrups={llista:async d=>{peticions.push(['llista',d]);return resposta},desa:async(...args)=>{peticions.push(['desa',...args]);return{message:'fet'}},reforc:async()=>({dies:['Dilluns'],hores:['8h'],professors:{'Prof 3':[{dia:'Dilluns',hora:'8h',amb_alumnes:true}]}}),desaPeriode:async body=>{peticions.push(['periode',body]);return{}}}
 const dataTreball=ref(new Date('2026-04-20T12:00:00'))
 const p=carregaBlocVista('useGrups', {...dependents,dependents,ref,computed,reactive,watch(){},onMounted(){},onBeforeUnmount(){},apiGrups:{...apiGrups,...api},dataTreball,senseHorari:ref(false),dataIso:d=>d.toLocaleDateString('sv-SE'),dataAmbAny,avisaSubstitutsTrets(){}})
 return{...p,peticions,avisos,dataTreball}
}
test('Grups: càrrega, marca per grup i recomptes mantenen l’estat original',async()=>{const p=prepara();await p.carregarConfiguracio();assert.equal(p.teCanvis.value,false);p.toggleGrupComplet('G1');assert.deepEqual(p.checkboxes.G1,{'8h':true,'9h':true});assert.equal(p.teCanvis.value,true);p.toggleGrupComplet('G1');assert.deepEqual(p.checkboxes.G1,{'8h':false,'9h':false});p.marcarTots();assert.equal(p.totalGrupsSeleccionats.value,2);assert.equal(p.totalHoresSeleccionades.value,2);p.desmarcarTots();assert.equal(p.totalGrupsSeleccionats.value,0)})
test('Grups: desa sobre el dia carregat, amb professors, activitats i ocupats',async()=>{const p=prepara();await p.carregarConfiguracio();p.dataTreball.value=new Date('2026-04-21');p.marcaProfessor('Prof 1','9h',true);p.marcaOcupat('Prof 3','8h',true);p.activitatsMarcades.Guardia['8h']=true;assert.equal(await p.desarGrups(),true);assert.deepEqual(p.peticions.at(-1),['desa','2026-04-20',{grups:{'8h':['G1']},professors:{'9h':['Prof 1']},activitats:{'8h':['Guardia']},ocupats:{'8h':['Prof 3']}}]);assert.equal(p.teCanvis.value,false);assert.deepEqual(p.resumProfessors.value,[{professor:'Prof 1',hores:['9h']}])})
test('Grups: cancel·lar, descartar i desar conserven la decisió de sortida',async()=>{const p=prepara();await p.carregarConfiguracio();p.marcarTots();for(const [resposta,esperat]of[['cancela',false],['descarta',true],['desa',true]]){const resultat=p.potSortir();assert.equal(p.avis.visible,true);p.respon(resposta);assert.equal(await resultat,esperat);assert.equal(p.avis.visible,false)}})
test('Grups: un canvi de reforç inverteix l’estat i recarrega reforç i dia',async()=>{const p=prepara();await p.carregarConfiguracio();await p.obrirReforc('Reforc');p.reforc.professor='Prof 3';await p.canviaFranjaReforc('Dilluns','8h');assert.deepEqual(p.peticions.at(-2),['periode',{tipus:'professor',clau:'Prof 3',hores:['8h'],data:'2026-04-20',dia_setmana:'Dilluns',alliberat:true}]);assert.deepEqual(p.peticions.at(-1),['llista','2026-04-20']);assert.equal(p.reforc.desant,false)})

test('Grups: el clic a l’hora marca tots els grups d’aquella hora, i si ja hi eren tots, els desmarca (sense tocar les activitats)', async () => {
  const p = prepara()
  await p.carregarConfiguracio()
  // A les 8h només hi ha G1: la meitat → es marquen tots
  p.toggleHoraCompleta('8h')
  assert.deepEqual([p.checkboxes.G1['8h'], p.checkboxes.G2['8h']], [true, true])
  assert.deepEqual([p.checkboxes.G1['9h'], p.checkboxes.G2['9h']], [false, false])
  // Ja hi eren tots → es desmarquen
  p.toggleHoraCompleta('8h')
  assert.deepEqual([p.checkboxes.G1['8h'], p.checkboxes.G2['8h']], [false, false])
  assert.deepEqual(p.activitatsMarcades.Guardia, { '8h': false })
})


test('Grups: el que es marca mentre es desa continua pendent (Codex, revisió 6, F1)', async () => {
  let acaba
  const p = prepara({ desa: () => new Promise(resol => { acaba = () => resol({}) }) })
  await p.carregarConfiguracio()
  p.checkboxes.G1['9h'] = true
  const desant = p.desarGrups()
  p.checkboxes.G2['8h'] = true // mentre el PUT és pendent
  acaba()
  assert.equal(await desant, true)
  assert.equal(p.teCanvis.value, true)
  p.checkboxes.G2['8h'] = false
  assert.equal(p.teCanvis.value, false)
})

test('Grups: una resposta antiga no substitueix el dia que es mostra (Codex, revisió 6, F2)', async () => {
  const pendents = {}
  const p = prepara({ llista: d => new Promise(resol => { pendents[d] = resol }) })
  const resposta = (grups) => ({ hores: ['8h'], grups_disponibles: grups, grups_seleccionats_per_hora: {} })
  const primera = p.carregarConfiguracio(new Date('2026-04-16T12:00:00'))
  const segona = p.carregarConfiguracio(new Date('2026-04-17T12:00:00'))
  pendents['2026-04-17'](resposta(['G17']))
  await segona
  pendents['2026-04-16'](resposta(['G16']))
  await primera
  assert.deepEqual(Object.keys(p.checkboxes), ['G17'])
})

test('Grups: l’avís de sense horari es queda mentre es carrega i marxa quan la càrrega va bé', async () => {
  const p = prepara()
  p.senseXml.value = true
  const carrega = p.carregarConfiguracio()
  assert.equal(p.senseXml.value, true)
  await carrega
  assert.equal(p.senseXml.value, false)
})
