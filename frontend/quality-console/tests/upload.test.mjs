import {test} from 'node:test'
import assert from 'node:assert/strict'
import {parseCSV,shortlist,sensors} from '../src/upload.js'
const values=sensors.map((_,i)=>i)
const csv=(cols=sensors,row=values,n=10)=>[cols,...Array(n).fill(row)].map(r=>r.join(',')).join('\r\n')
test('BOM, reorder, quotes and missing',()=>{
 const row=[...values];row.splice(0,5,'','NA','NaN','null','"1.3e-2"')
 const b=parseCSV('\uFEFF'+csv([...sensors].reverse(),row.reverse()))
 assert.equal(b.blanks,40)
 assert.equal(b.records[9].record_id,'secom-000010')
 assert.equal(b.records[0].features[4],.013)
})
test('sensor schema',()=>{
 for(const cols of [sensors.slice(1),sensors.concat('label'),sensors.concat('sensor_001')])assert.throws(()=>parseCSV(csv(cols)))
})
test('limits',()=>{
 for(const n of [9,501])assert.throws(()=>parseCSV(csv(sensors,values,n)))
 assert.equal(parseCSV(csv(sensors,values,500)).records.length,500)
})
test('bad numbers, empty and short rows',()=>{
 for(const row of [values.slice(1),values.map(()=>''),...['Infinity','3.5e38','0xff','=5'].map(x=>[x,...values.slice(1)])])assert.throws(()=>parseCSV(csv(sensors,row)))
})
test('reject duplicate or invalid IDs',()=>{
 for(const id of ['secom-000001','secom-000000','abc'])assert.throws(()=>parseCSV(csv(['record_id',...sensors],[id,...values])))
})
test('union preserves both ranks and rejects inconsistent results',()=>{
 const {records}=parseCSV(csv())
 const r={rank:1,record_id:records[0].record_id,missing_sensors:0,failure_score:.1,anomaly_score:.42}
 const result={model_version:'v1',review_only:true,records:10,reviews_per_model:1,shared_reviews:1,unique_reviews:1,classifier:[r],isolation_forest:[r]}
 assert.equal(shortlist(result,records,'v1')[0].isolation_forest,1)
 assert.throws(()=>shortlist(result,records,'v2'))
 assert.throws(()=>shortlist({...result,review_only:false},records,'v1'))
})
