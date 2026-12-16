import test from 'node:test';
import assert from 'node:assert/strict';
import {executeBrowserAudit} from './browser-executor.mjs';
function fixture(){let closed=0,acquired=0;return {provider:{privacyVerified:true,freeOnly:true,async acquire(options){assert.equal(options.recording,false);acquired++;return {async close(){closed++}}}},counts:()=>[acquired,closed]}}
test('authorization and privacy gates prevent acquisition',async()=>{const f=fixture();assert.equal((await executeBrowserAudit({...f,audit:async()=>({status:'PASS'})})).status,'BLOCKED');f.provider.privacyVerified=false;assert.equal((await executeBrowserAudit({...f,authorized:true,audit:async()=>({status:'PASS'})})).status,'BLOCKED');assert.deepEqual(f.counts(),[0,0])});
test('successful audit closes session',async()=>{const f=fixture();assert.equal((await executeBrowserAudit({...f,authorized:true,audit:async()=>({status:'PASS'})})).status,'PASS');assert.deepEqual(f.counts(),[1,1])});
test('failed audit closes session',async()=>{const f=fixture();assert.equal((await executeBrowserAudit({...f,authorized:true,audit:async()=>{throw Error('failure')}})).status,'INCOMPLETE');assert.deepEqual(f.counts(),[1,1])});
test('cancellation is incomplete and closes session',async()=>{const f=fixture(),c=new AbortController();const r=await executeBrowserAudit({...f,authorized:true,signal:c.signal,audit:async()=>{c.abort();return {status:'PASS'}}});assert.equal(r.status,'INCOMPLETE');assert.deepEqual(f.counts(),[1,1])});
test('cleanup failure cannot report success',async()=>{const f=fixture();f.provider.acquire=async()=>({close:async()=>{throw Error('cleanup')}});assert.equal((await executeBrowserAudit({...f,authorized:true,audit:async()=>({status:'PASS'})})).status,'INCOMPLETE')});

import {createBrowserBudget} from './browser-budget.mjs';
test('exhausted budget prevents provider acquisition',async()=>{
 let t=0;const budget=createBrowserBudget({limitMs:1000,now:()=>t});
 const token=budget.reserve();t=1000;budget.settle(token,{cleanupConfirmed:true});
 const f=fixture();const result=await executeBrowserAudit({...f,budget,authorized:true,audit:async()=>({status:'PASS'})});
 assert.equal(result.status,'BLOCKED');assert.deepEqual(f.counts(),[0,0]);
});
test('execution charges budget after cleanup',async()=>{
 let t=0;const budget=createBrowserBudget({now:()=>t});const f=fixture();
 const result=await executeBrowserAudit({...f,budget,authorized:true,audit:async()=>{t=2000;return {status:'PASS'}}});
 assert.equal(result.status,'PASS');assert.equal(budget.remaining(),478000);assert.deepEqual(f.counts(),[1,1]);
});
test('provider quota rejection blocks subsequent reservation',async()=>{
 const budget=createBrowserBudget();const provider={privacyVerified:true,freeOnly:true,async acquire(){throw Object.assign(Error('quota'),{status:429})}};
 const result=await executeBrowserAudit({provider,budget,authorized:true,audit:async()=>({status:'PASS'})});
 assert.equal(result.status,'INCOMPLETE');assert.equal(budget.reserve(),null);
});
