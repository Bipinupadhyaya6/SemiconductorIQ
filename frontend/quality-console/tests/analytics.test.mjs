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

import {experiments41,experimentResults} from '../src/analytics.js'
test('Lab is scoped to the historical model and shows the measured baseline',()=>{
 const state={...s,version:'secom-review-v1'}
 assert.match(analysis(state),/1 more failure found at 40 reviews/)
 assert.doesNotMatch(analysis({...state,preview:true}),/Model comparison lab/)
 assert.doesNotMatch(analysis(s),/Model comparison lab/)
 assert.match(experimentResults({point41:1}),/Same number of failures found at 23/)
 assert.match(experimentResults(),/83.4% mean overlap/)
 assert.doesNotMatch(experimentResults({experiment41:6}),/mean overlap/)
})
test('All historical strategies use the correct review and failure denominators',()=>{
 assert.equal(experiments41.length,17)
 experiments41.forEach(([label,hits,ap],experiment41)=>{
  assert.ok(hits[0]<=hits[1]&&hits[1]<=hits[2]&&hits[2]<=17)
  ;[10,23,40].forEach((k,point41)=>{
   const html=experimentResults({experiment41,point41})
   assert.ok(html.includes(label))
   assert.ok(html.includes(hits[point41]+' found · '+(17-hits[point41])+' missed'))
   assert.ok(html.includes((100*hits[point41]/k).toFixed(1)+'%'))
   assert.ok(html.includes((100*hits[point41]/17).toFixed(1)+'%'))
   assert.ok(html.includes(ap.toFixed(4)))
  })
 })
})

import {explanationPanel} from '../src/analytics.js'
const case42={record_id:'secom-001304',models:[
 {model:'Classifier',rank:8,score:.24,background:.1,effects:[
  {input:'mean_abs_z',contribution:-.02,imputed:null},
  {input:'sensor_059',contribution:.12,standard_error:.001,imputed:true,
   drift:{sensor:'sensor_059',shift_iqr:null,missing_change_pp:-12.5}}]},
 {model:'Isolation Forest',rank:12,score:.4,background:.4,effects:[
  {input:'sensor_059',contribution:0,standard_error:0,imputed:false}]}]}
test('Case effects have separate scales, signed balance and shared evidence',()=>{
 const html=explanationPanel(case42)
 assert.match(html,/Other effects · \+0.04000/)
 assert.match(html,/Both models · Imputed · Drift flag/)
 assert.match(html,/Median shift · Unavailable/)
 assert.match(html,/−12.50 percentage points/)
 assert.match(html,/Derived feature/)
 assert.match(html,/Zero effect/)
 assert.match(html,/width:50%/)
 assert.doesNotMatch(html,/NaN|Infinity/)
 assert.equal(case42.models[0].effects[0].input,'mean_abs_z')
})
test('Case explanations fail closed on missing and invalid effects',()=>{
 const report=structuredClone(case42)
 report.models[0].effects[0].contribution=NaN
 assert.match(explanationPanel(report),/unavailable/)
 assert.match(explanationPanel(null),/unavailable/)
})
test('Illustrative evidence is labelled and unsafe names escaped',()=>{
 const report=structuredClone(case42)
 report.models[0].effects[0].input='<script>'
 const html=explanationPanel(report,true)
 assert.match(html,/ILLUSTRATIVE PREVIEW/)
 assert.doesNotMatch(html,/<script>/)
})

import {casePrintout} from '../src/analytics.js'
test('Case print includes all saved effects, drift and checklist without unrelated fields',()=>{
 const r={...case42,notes:'private-note',username:'secret-name',checks:[{action:'Verify',evidence:'<script>alert()</script>'}]}
 const html=casePrintout(r,r.record_id,'v1')
 assert.equal(html.match(/<section>/g).length,3)
 assert.equal(html.match(/sensor_059/g).length,2)
 for(const text of ['mean_abs_z','Imputed','Observed','−12.50','Verify','&lt;script&gt;','Cause unconfirmed','Other effects'])assert.ok(html.includes(text))
 assert.doesNotMatch(html,/private-note|secret-name|<script>|<details/)
})
test('Print rejects stale IDs, labels previews and warns on incomplete data',()=>{
 assert.equal(casePrintout(case42,'secom-001145','v1'),'')
 assert.equal(casePrintout(null,'secom-001145','v1'),'')
 assert.equal(casePrintout(case42,case42.record_id,'v1',true).match(/Illustrative preview/g).length,3)
 assert.match(casePrintout({...case42,models:[]},case42.record_id,'v1'),/Incomplete evidence/)
})

import {qualityReport} from '../src/analytics.js'
const full45={...s,version:'secom-review-v1',m:{...s.m,shared:1},
 d:{...s.d,sensors:590,shift_count:0,missing_count:1,distinct_flagged:1}}
test('Full-period summary ignores simulator and reviewer details',()=>{
 const html=qualityReport(full45)
 assert.match(analysis(full45),/Print summary/)
 assert.match(html,/4 of 17 failures found in 40 reviews/)
 for(const value of ['23.5%','10.0%','17.0%','36 selections','13 missed'])assert.ok(html.includes(value))
 assert.equal(html,qualityReport({...full45,budgetIndex:14,experiment41:2,window36:'2008-10-05'}))
 assert.doesNotMatch(html,/script|hidden|sensor_109|ThreeWay/)
})
test('Do not publish preview, stale or inconsistent reports',()=>{
 for(const patch of [{preview:true},{version:'unknown'},{m:{...full45.m,shared:0}},
  {d:{...full45.d,distinct_flagged:10}}])assert.equal(qualityReport({...full45,...patch}),'')
})
