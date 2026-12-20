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
