import test from 'node:test';
import assert from 'node:assert/strict';
import {readReview} from './client.mjs';

function fake(t, change = {}) {
  const data = {
    'team/status':{shared:true, sensor_order_sha256:"test"},
    'model/status':{ready:true,model_version:"test",sensor_count:590,sensor_order_sha256:"test"},
    'team/validation':{source:"validation CSV", scope:"historical_validation", queues:{
      records:235, unique_reviews:40, model_version:"test", review_only:true},metrics:{unique_reviews:40}},
    'monitoring/validation':{model_version:"test",drift:{rows:235}}, ...change
  };
  t.mock.method(globalThis, 'fetch', async path => {
    const body = data[path.slice('/api/v1/'.length)];
    return new Response(JSON.stringify(body ?? {detail:"No saved report"}), {status:body ? 200 : 503});
  });
}
test('accept matching sensor layout, review budget and model version', async t=>{
  fake(t);
  const result=await readReview();
  assert.equal(result.source,'validation CSV');
  assert.equal(result.queues.unique_reviews,40);
});
test('reject inconsistent model and monitoring versions', async t=>{
  fake(t,{'monitoring/validation':{model_version:"old",drift:{rows:235}}});
  await assert.rejects(readReview(), /differ/);
});
test('show a missing handoff result',async t=>{
  fake(t,{'team/validation':null});
  await assert.rejects(readReview(), /No saved report/);
});
