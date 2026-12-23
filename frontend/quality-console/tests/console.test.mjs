import test from 'node:test'
import assert from 'node:assert/strict'
import { combine, wafer } from '../src/charts.js'
import { client } from '../src/client.js'

// Synthetic lists with six shared records. No raw process data or models.
function sample(t) {
  const version = { model_version: 'fixture', sensor_order_sha256: 'fixture-order' }
  const list = start => Array.from({ length: 23 }, (_, i) => ({
    record_id: 'secom-' + String(start + i).padStart(6, '0'),
    rank: i + 1, in_both: start + i >= 18 && start + i <= 23,
    failure_score: 0.01, anomaly_score: 0.4, missing_sensors: 1
  }))
  const cases = [[18,18,1],[1,1,50],[24,60,7],[25,90,8]].map(([n,classifier_rank,isolation_rank]) =>
    ({ record_id: 'secom-' + String(n).padStart(6,'0'), classifier_rank, isolation_rank }))
  const q = { ...version, records:235, reviews_per_model:23, unique_reviews:40,
    shared_reviews:6, review_only:true, classifier:list(1), isolation_forest:list(18) }
  const responses = {
    'team/status': version,
    'model/status': { ...version, ready:true, sensor_count:590 },
    'team/validation': { scope:'historical_validation', queues:q, metrics:{
      classifier:2, isolation:3, shared:1, failures:17, missed_by_both:13, reviewed_each:23, unique_reviews:40
    } },
    'monitoring/validation': { ...version, drift: { training_rows:1096, rows:235, sensors:590,
      measurable:460, shift_count:0, missing_count:0, distinct_flagged:0, flagged:[] } },
    investigations: { cases, scope:'saved_validation_cases' }
  }
  t.mock.method(globalThis, 'fetch', async path => {
    const body = responses[path.slice('/api/v1/'.length)]
    return body ? Response.json(body) : Response.json({detail:'Report unavailable'}, {status:503})
  })
  return responses
}

test('Union keeps the two distinct ranks and all 235 schematic cells', async t => {
  sample(t)
  const {queues} = await client.load()
  const rows = combine(queues)
  assert.equal(rows.length, 40)
  assert.equal(rows.filter(r => r.in_both).length, 6)
  assert.deepEqual([rows[17].cRank, rows[17].iRank], [18,1])
  assert.equal(wafer(rows,235).match(/<rect /g).length, 235)
})
test('Reject an outdated model', async t => {
  sample(t)['model/status'].model_version = 'old'
  await assert.rejects(client.load(), /versions/)
})
test('Reject inconsistent ranks', async t => {
  sample(t).investigations.cases[0].classifier_rank = 12
  await assert.rejects(client.load(), /saved cases/)
})
test('Reject incorrect queue membership', async t => {
  sample(t)['team/validation'].queues.isolation_forest[0].in_both = false
  await assert.rejects(client.load(), /review lists/)
})
test('Missing reports show a server error without sample rows', async t => {
  delete sample(t)['team/validation']
  await assert.rejects(client.load(), /Report unavailable/)
})
test('AI prioritization requires explicit opt-in', async t => {
  t.mock.method(globalThis,'fetch',async (path, init) => {
    assert.equal(path,'/api/v1/investigations')
    assert.equal(init.method,'POST')
    const body = JSON.parse(init.body)
    assert.equal(body.use_ai,false)
    return Response.json({...body,models:[1,2].map(rank=>({rank,score:0.1,background:0.2,effects:[]})),checks:[]})
  })
  const report = await client.investigate('secom-001304')
  assert.equal(report.models.length,2)
})

import {caseActions,toggleEvidence} from '../src/console.js'
test('Case actions use the current loaded record only',()=>{
 const id='secom-001152'
 assert.match(caseActions(id,{record_id:id}),/data-act="ask:secom-001152"/)
 assert.match(caseActions(id,{record_id:id}),/Print case/)
 assert.equal(caseActions(id,null),'')
 assert.equal(caseActions(id,{record_id:'secom-001304'}),'')
 assert.equal(caseActions('bad',{record_id:'bad'}),'')
})
test('Mixed evidence expands together and fully open evidence collapses',()=>{
 const rows=[{open:true},{open:false}]
 toggleEvidence(rows)
 assert.ok(rows.every(r=>r.open))
 toggleEvidence(rows)
 assert.ok(rows.every(r=>!r.open))
})
