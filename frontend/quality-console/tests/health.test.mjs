import {test} from 'node:test'
import assert from 'node:assert/strict'
import {adminPanel} from '../src/admin.js'

test('System health displays readings, stale and empty states, and handles lost access',async()=>{
 const nodes=new Map()
 const node=selector=>{
  if(!nodes.has(selector))nodes.set(selector,{
   querySelector:node,querySelectorAll:all,replaceChildren(){this.innerHTML=''},
   setAttribute(k,v){this[k]=v},closest(){return {parentElement:this}},
   addEventListener(){}, dataset:{}
  })
  return nodes.get(selector)
 }
 const all=selector=>selector==='[data-view35]'?[node('accounts'),node('health')]:[node('cpu'),node('hours')]
 node('accounts').dataset.view35='accounts'
 node('health').dataset.view35='health'
 node('cpu').dataset.metric='cpu_pct'
 node('hours').dataset.hours='1'
 const data={now:1800000000,events:[],samples:[{ts:1799999900,backup:'ok',deployment:'ok',cpu_pct:3,health_ms:17,guest_ms:31,health_http:'200',guest_http:'401',free_gib:12,available_mib:540,disk_pct:15,alerts:[]}]}
 let ok=true
 const prior=globalThis.fetch
 globalThis.fetch=async url=>({ok,json:async()=>url.endsWith('system-health')?data:null})
 const stop=adminPanel(node('root'),{})
 try{
  node('health').onclick()
  await new Promise(r=>setImmediate(r))
  assert.match(node('#opsData').innerHTML,/No active alerts/)
  assert.match(node('output').textContent,/17 ms/)
  node('cpu').onclick()
  assert.match(node('output').textContent,/3 %/)
  data.now+=900
  await node('#opsRefresh').onclick()
  assert.match(node('#opsData').innerHTML,/Data delayed/)
  data.samples=[]
  await node('#opsRefresh').onclick()
  assert.match(node('#opsData').innerHTML,/No samples/)
  ok=false
  await node('#opsRefresh').onclick()
  assert.equal(node('#opsData').innerHTML,'')
  assert.match(node('#opsStamp').textContent,/unavailable/)
 }finally{stop();globalThis.fetch=prior}
})
