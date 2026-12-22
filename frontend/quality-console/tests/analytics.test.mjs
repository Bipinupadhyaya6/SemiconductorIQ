import test from 'node:test'
import assert from 'node:assert/strict'
import {analysis,measures,reportRows} from '../src/analytics.js'
const s={q:{records:235,unique_reviews:40,reviews_per_model:23},m:{failures:17,classifier:2,isolation:3,missed_by_both:13},
 d:{flagged:[{sensor:'sensor_109',shift_iqr:null,missing_change_pp:-54.246}]},version:'v1',metric:'Recall',layer:'Median',
 journal:{seen:new Set(['a']),items:[true,false].map(reviewed=>({reviewer:'=x<script>',reviewed,saved_at:'2026-12-21T12:00:00Z',note:'hidden'}))}}
test('different budgets',()=>{
 const {models}=measures(s)
 assert.deepEqual(models.map(r=>r.n),[23,23,40])
 assert.equal(models[2].Precision,10)
 assert.equal(models[2].Recall,400/17)
 assert.equal(models[1].Workload,2300/235)
})
test('activity and sensor detail',()=>{
 const html=analysis(s)
 assert.match(html,/39 pending, including 38/)
 assert.match(html,/N.A/)
 assert.ok(!html.includes('<script>'))
 assert.equal(measures(s).people[0].pending,1)
 assert.match(analysis({...s,layer:'Missing'}),/-54.25/)
})
test('CSV excludes notes and escapes reviewer formulas',()=>{
 const rows=reportRows(s)
 assert.ok(rows.every(r=>r.length===5&&!r.includes('hidden')))
 assert.ok(rows.some(r=>r[1]==="'=x<script>"))
})
test('offline history',()=>assert.match(analysis({...s,journal:null}),/History unavailable/))

function historical(){
 const sensors=['000','021','059','163','341','473','523','541'].map(id=>'sensor_'+id)
 const pairs=sensors.flatMap((left,i)=>sensors.slice(0,i).map(right=>({left,right,n:200,r:-0.43})))
 const days=Array.from({length:10},(_,i)=>({date:new Date(Date.UTC(2008,8,26+i)).toISOString().slice(0,10),records:i?0:235,failures:i?0:17}))
 return {...s,process:{sensors,pairs,days}}
}
test('Validation is aggregated and exported without synthetic locations',()=>{
 const state=historical()
 const html=analysis(state)
 assert.match(html,/Simulated wafer layout/)
 assert.equal(html.match(/<rect /g).length,235)
 assert.match(html,/200 paired readings/)
 assert.match(html,/7.2%/)
 const rows=reportRows(state)
 assert.equal(rows.filter(r=>r[0]==='day').length,30)
 assert.equal(rows.filter(r=>r[0]==='pair').length,56)
 assert.ok(rows.every(r=>r.length===5))
 assert.ok(!JSON.stringify(rows).includes('wafer'))
})
test('No evidence or inconsistent totals never produce a chart',()=>{
 const a=historical()
 a.process.days[0].records=234
 assert.match(analysis(a),/correlations unavailable/)
 assert.ok(!analysis(a).includes('class="mx36"'))
 assert.ok(!reportRows(a).some(r=>r[0]==='day'))
 const b=historical()
 b.process.pairs[2].n=2
 assert.match(analysis(b),/correlations unavailable/)
})
test('Missing pairs, empty days and manual case actions',()=>{
 const a=historical()
 a.process.pairs[0].r=null
 a.window36='2008-09-27'
 a.cases=[{record_id:'secom-001304',classifier_rank:8,isolation_rank:12}]
 const html=analysis(a)
 assert.match(html,/0 failures in 0 records · —/)
 assert.match(html,/Unavailable · 200 paired/)
 assert.match(html,/ask:secom-001304/)
 assert.match(html,/case:secom-001304/)
})
test('Daily bars scale in both modes and rounded correlations avoid negative zero',()=>{
 const a=historical()
 a.process.days[0].records=200
 a.process.days[0].failures=10
 a.process.days[1].records=35
 a.process.days[1].failures=7
 a.process.pairs[0].r=-0.002
 const rate=analysis(a)
 assert.match(rate,/5\.0%<\/b><span><i style="height:25%"/)
 assert.match(rate,/20\.0%<\/b><span><i style="height:100%"/)
 assert.match(analysis({...a,display36:'Count'}),/7<\/b><span><i style="height:70%"/)
 assert.ok(!rate.includes('>-0.00<'))
 assert.ok(rate.includes('r = -0.0020'))
})

import {budgetScenario,budgetResults} from '../src/analytics.js'
const budgets=[5,10,15,23,30,40,50,60,80,100,120,150,180,210,235].map(reviews=>{
 const n=Math.ceil(reviews*17/235)
 return {reviews,classifier:n,isolation:Math.min(17,n+1),merged:Math.min(17,n+1)}
})
const scenario={...s,process:{budgets}}
test('Same workload, deduplicated baseline, random expectation and CSV',()=>{
 const {rows}=budgetScenario(scenario)
 assert.deepEqual(rows.map(r=>r.reviews),[40,40,40,40])
 assert.equal(rows[2].found,4)
 assert.equal(rows[2].precision,10)
 assert.equal(rows[2].missed,13)
 assert.equal(rows[3].found,40*17/235)
 assert.match(analysis(scenario),/40 of 235/)
 assert.match(budgetResults(scenario),/1.11 more/)
 const csv=reportRows({...scenario,budgetIndex:3}).filter(r=>r[0]==='budget simulation')
 assert.equal(csv.length,20)
 assert.deepEqual(csv.filter(r=>r[2]==='reviews').map(r=>r[3]),[23,23,23,23])
})
test('All checkpoints including complete review use the same denominators',()=>{
 budgets.forEach(({reviews},budgetIndex)=>{
  for(const r of budgetScenario({...scenario,budgetIndex}).rows){
   assert.equal(r.reviews,reviews)
   assert.equal(r.recall,100*r.found/17)
   assert.equal(r.precision,100*r.found/reviews)
   if(reviews===235)assert.equal(r.missed,0)
  }
 })
})
test('Reject unavailable, inconsistent, preview and nonmonotonic results',()=>{
 for(const patch of [{preview:true},{budgetIndex:-1},{process:null},{process:{budgets:[]}},
  ...[[0,{reviews:2}],[0,{merged:6}],[3,{classifier:3}],[6,{merged:1}],[14,{merged:16}]].map(
    ([index,change])=>({process:{budgets:budgets.map((b,i)=>i===index?{...b,...change}:b)}}))]){
  assert.equal(budgetScenario({...scenario,...patch}),null)
 }
})
