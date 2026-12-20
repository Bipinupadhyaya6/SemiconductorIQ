import {test} from 'node:test'
import assert from 'node:assert/strict'
import {metrics,rows,csv} from '../src/history.js'
const r={record_id:'secom-000001',rank:1,failure_score:.1,anomaly_score:.4,missing_sensors:2}
const b={records:20,missing:118,shared:1,selected:3,result:{reviews_per_model:2,classifier:[r,{...r,rank:2,record_id:'secom-000002'}],isolation_forest:[{...r,record_id:'secom-000003'},{...r,rank:2}]}}
test('deduplicate and keep distinct ranks',()=>{
 const list=rows(b)
 assert.equal(list.length,3)
 assert.equal(list[0].isolation_forest,2)
 assert.equal(list[0].classifier,1)
})
test('workload and missing rate',()=>assert.deepEqual(metrics(b),[20,118,'1.00%',2,1,3,'15.00%']))
test('export ranks',()=>{
 assert.equal(csv(b).length,4)
 assert.equal(csv(b)[2][8],'')
 assert.equal(csv(b)[1].at(-1),true)
})
