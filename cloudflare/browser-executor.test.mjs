import test from 'node:test';
import assert from 'node:assert/strict';
import {executeBrowserAudit} from './browser-executor.mjs';
function fixture(){let closed=0,acquired=0;return {provider:{privacyVerified:true,freeOnly:true,async acquire(options){assert.equal(options.recording,false);acquired++;return {async close(){closed++}}}},counts:()=>[acquired,closed]}}
test('authorization and privacy gates prevent acquisition',async()=>{const f=fixture();assert.equal((await executeBrowserAudit({...f,audit:async()=>({status:'PASS'})})).status,'BLOCKED');f.provider.privacyVerified=false;assert.equal((await executeBrowserAudit({...f,authorized:true,audit:async()=>({status:'PASS'})})).status,'BLOCKED');assert.deepEqual(f.counts(),[0,0])});
test('successful audit closes session',async()=>{const f=fixture();assert.equal((await executeBrowserAudit({...f,authorized:true,audit:async()=>({status:'PASS'})})).status,'PASS');assert.deepEqual(f.counts(),[1,1])});
test('failed audit closes session',async()=>{const f=fixture();assert.equal((await executeBrowserAudit({...f,authorized:true,audit:async()=>{throw Error('failure')}})).status,'INCOMPLETE');assert.deepEqual(f.counts(),[1,1])});
test('cancellation is incomplete and closes session',async()=>{const f=fixture(),c=new AbortController();const r=await executeBrowserAudit({...f,authorized:true,signal:c.signal,audit:async()=>{c.abort();return {status:'PASS'}}});assert.equal(r.status,'INCOMPLETE');assert.deepEqual(f.counts(),[1,1])});
test('cleanup failure cannot report success',async()=>{const f=fixture();f.provider.acquire=async()=>({close:async()=>{throw Error('cleanup')}});assert.equal((await executeBrowserAudit({...f,authorized:true,audit:async()=>({status:'PASS'})})).status,'INCOMPLETE')});
