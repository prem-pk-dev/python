import test from 'node:test';
import assert from 'node:assert/strict';
import {recoverDiscovery} from './browser-recovery.mjs';
test('timeout retries once',async()=>{let n=0;const r=await recoverDiscovery(async()=>{if(++n===1)throw Object.assign(Error(),{name:'TimeoutError'});return ['control']});assert.equal(n,2);assert.equal(r.status,'OBSERVED')});
test('other errors are not retried',async()=>{let n=0;const r=await recoverDiscovery(async()=>{n++;throw Error()});assert.equal(n,1);assert.equal(r.status,'INCOMPLETE')});
test('cancelled operation never runs',async()=>{const c=new AbortController();c.abort();const r=await recoverDiscovery(()=>assert.fail(),{signal:c.signal});assert.equal(r.attempts,0)});
test('retry limit enforced',async()=>{const r=await recoverDiscovery(async()=>{throw Object.assign(Error(),{name:'TimeoutError'})});assert.equal(r.attempts,2);assert.equal(r.status,'INCOMPLETE')});
