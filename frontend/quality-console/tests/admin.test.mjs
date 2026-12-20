import {test} from 'node:test'
import assert from 'node:assert/strict'
import {week,size} from '../src/admin.js'
test('UTC week includes today and zero days across year boundary',()=>{
 const d=week('2027-01-02T00:01:00+00:00',[{day:'2026-12-31',records:20,batches:1}])
 assert.equal(d.length,7)
 assert.equal(d[0].day,'2026-12-27')
 assert.equal(d[4].records,20)
 assert.equal(d[6].records,0)
})
test('database sizes',()=>{
 assert.equal(size(0),'0 B')
 assert.equal(size(1024),'1.0 KiB')
 assert.equal(size(1048576),'1.00 MiB')
 assert.equal(size(undefined),'Unavailable')
})
