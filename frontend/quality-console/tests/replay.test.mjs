import {test} from 'node:test'
import assert from 'node:assert/strict'
import {replay,classify,plot} from '../src/replay.js'
const sample=(v,m)=>({sensor:'sensor_109',missing_change_pp:v,shift_iqr:m})
test('threshold boundaries and signs',()=>{
 for(const [v,m,status] of [[10,-1,'Normal'],[-10.01,0,'Warning'],[0,1.3,'Warning'],[20,0,'Critical'],[0,-2,'Critical'],[0,null,'Partial'],[-25,null,'Critical']])
 assert.equal(classify(sample(v,m),10,1),status)
})
test('chart supports empty, null and zero',()=>{
 for(const a of [[],[sample(0,null)],[sample(0,0)]])assert.doesNotMatch(plot(a,'shift_iqr',1),/NaN|Infinity/)
})
test('replay, acknowledgement isolation and cleanup',()=>{
 const store=new Map(),nodes={}
 globalThis.localStorage={getItem:k=>store.get(k),setItem:(k,v)=>store.set(k,v)}
 const el={querySelector:k=>nodes[k]??={dataset:{}}}
 const start=u=>replay(el,[sample(-54,1.15),{...sample(0,-1.2),sensor:'sensor_116'}],u,'v1',false)
 let stop=start('b')
 nodes['#rpRun'].onclick()
 assert.match(nodes.tbody.innerHTML,/Critical/)
 nodes.tbody.onclick({target:{dataset:{ack:'sensor_109:10:1'}}})
 stop()
 stop=start('b')
 assert.match(nodes.tbody.innerHTML,/Acknowledged/)
 el.querySelector('#rpPP').valueAsNumber=60
 el.querySelector('#rpIQR').valueAsNumber=2
 nodes.form.onsubmit({preventDefault(){}})
 assert.match(nodes.tbody.innerHTML,/Normal/)
 nodes['#rpReset'].onclick()
 assert.equal(nodes['#rpProgress'].value,0)
 nodes['#rpRun'].onclick()
 stop()
 stop=start('g')
 assert.equal(nodes['#rpProgress'].value,0)
 nodes['#rpStep'].onclick()
 assert.match(nodes.tbody.innerHTML,/data-ack/)
 nodes['#rpStep'].onclick()
 assert.equal(nodes['#rpStep'].disabled,true)
 stop()
})
