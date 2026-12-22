import {apiFetch} from './session.js'
import { combine } from './charts.js'

async function request(path, signal, payload) {
  const options = { signal, cache: 'no-store' }
  if (payload) Object.assign(options, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
  const response = await apiFetch('/api/v1/' + path, options)
  const json = await response.json().catch(() => null)
  if (!response.ok || !json) {
    const reason = typeof json?.detail === 'string' ? json.detail : 'Check the shared API and saved reports.'
    throw Error(`${path} (${response.status}) · ${reason}`)
  }
  return json
}

const count = n => Number.isSafeInteger(n) && n >= 0
const recordId = s => /^secom-\d{6}$/.test(s)
const sensorId = s => /^sensor_\d{3}$/.test(s)
const check = (ok, item) => {
  if (!ok) throw Error('Check ' + item + '. The saved Phase 14 reports do not agree.')
}

export async function load(signal) {
  const [server, model, batch, monitoring, index] = await Promise.all([
    'team/status', 'model/status', 'team/validation', 'monitoring/validation', 'investigations'
  ].map(path => request(path, signal)))
  const { queues: q, metrics: m } = batch
  const { drift: d } = monitoring
  check(model.ready && model.sensor_count === 590 && model.sensor_order_sha256 &&
    server.sensor_order_sha256 === model.sensor_order_sha256 &&
    monitoring.sensor_order_sha256 === model.sensor_order_sha256 &&
    [server, q, monitoring].every(x => x.model_version === model.model_version) &&
    q.review_only && batch.scope === 'historical_validation', 'model and sensor versions')
  check(q.records === 235 && q.records === d.rows && d.sensors === 590 &&
    q.reviews_per_model === 23 && m.reviewed_each === 23 &&
    [m.classifier, m.isolation, m.shared, m.failures, m.missed_by_both,
      q.unique_reviews, q.shared_reviews, d.training_rows, d.measurable,
      d.shift_count, d.missing_count, d.distinct_flagged].every(count), 'batch totals')
  for (const list of [q.classifier, q.isolation_forest]) {
    check(list.length === q.reviews_per_model && new Set(list.map(r => r.record_id)).size === list.length &&
      list.every((r, i) => recordId(r.record_id) && r.rank === i + 1 &&
        typeof r.in_both === 'boolean' && Number.isFinite(r.failure_score) &&
        Number.isFinite(r.anomaly_score) && count(r.missing_sensors)), 'queue rows')
  }
  const rows = combine(q)
  check(rows.length === m.unique_reviews && rows.filter(r => r.in_both).length === q.shared_reviews &&
    m.classifier + m.isolation - m.shared === m.failures - m.missed_by_both, 'review overlap')
  check(d.flagged.length === d.distinct_flagged && d.flagged.every(r => sensorId(r.sensor) &&
    (Number.isFinite(r.shift_iqr) || r.shift_iqr === null) && Number.isFinite(r.missing_change_pp)),
    'sensor drift')
  check(index.scope === 'saved_validation_cases' && index.cases.length === m.failures - m.missed_by_both &&
    index.cases.every(k => {
      const row = rows.find(r => r.record_id === k.record_id)
      return row && (row.cRank ?? null) === (k.classifier_rank <= 23 ? k.classifier_rank : null) &&
        (row.iRank ?? null) === (k.isolation_rank <= 23 ? k.isolation_rank : null)
    }), 'saved cases')
  return { model, process: batch.process_insights, queues: q, metrics: m, drift: d, cases: index.cases,
    ai_configured: index.ai_configured === true, preview: false }
}

export async function investigate(record_id, use_ai = false, signal) {
  if (!recordId(record_id)) throw Error('Invalid record ID')
  const result = await request('investigations', signal, { record_id, use_ai })
  check(result.record_id === record_id && result.models.length === 2 && result.models.every(
    s => count(s.rank) && Number.isFinite(s.score) && Number.isFinite(s.background) &&
      s.effects.every(e => Number.isFinite(e.contribution))) && Array.isArray(result.checks),
    'case evidence')
  return result
}
export const client = { load, investigate }
