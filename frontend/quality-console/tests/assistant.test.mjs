import {test} from 'node:test'
import assert from 'node:assert/strict'
import {answer} from '../src/assistant.js'
const data={queues:{reviews_per_model:23,unique_reviews:40},metrics:{classifier:2,isolation:3,missed_by_both:13,failures:17},cases:[{record_id:'secom-001304'}],drift:{distinct_flagged:1,sensors:590,shift_count:1,missing_count:1,flagged:[{sensor:'sensor_109',shift_flag:true,missing_flag:true,shift_iqr:1.153,missing_change_pp:-54.246}]}}
test('drift and follow-up',async()=>{
 const a=await answer('Why is sensor_109 flagged?',{data})
 assert.match(a.text,/-54.246/)
 assert.match(a.text,/1.153/)
 assert.equal((await answer('what next?',{data},a.topic)).link,'sensor:sensor_109')
})
test('combined performance respects workload',async()=>{
 const a=await answer('compare models',{data})
 assert.match(a.text,/4 found in 40/)
 assert.match(a.text,/23.5% recall/)
 assert.match(a.text,/10.0% precision/)
})
test('unknown identifiers',async()=>{
 assert.match((await answer('sensor 999',{data})).text,/cannot infer/)
 assert.match((await answer('case 1212',{data})).text,/No saved/)
})
test('case checks default to saved order and require explicit AI opt-in',async()=>{
 const calls=[]
 const api={investigate:async(record_id,ai)=>{calls.push(ai);return {record_id,models:[],checks:[{action:'Verify readings'}],message:'Default order'}}}
 for(const [enabled,opt] of [[false,true],[true,false],[true,true]]){
 const a=await answer('secom-001304',{data:{...data,ai_configured:enabled},api},'',opt)
 assert.match(a.text,/Verify readings/)
 assert.equal(a.link,'case:secom-001304')
 }
 assert.deepEqual(calls,[false,false,true])
})
test('out of scope question shows available cases',async()=>assert.match((await answer('hello',{data})).text,/secom-001304/))
