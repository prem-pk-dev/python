import test from 'node:test';
import assert from 'node:assert/strict';
import {createBrowserRunProvider} from './browser-run-provider.mjs';
function fixture(){
 const calls=[];const binding={};
 const context={async close(){calls.push('context.close')}};
 const browser={async newContext(options){calls.push(options);return context},async close(){calls.push('browser.close')}};
 const launch=async b=>{assert.equal(b,binding);calls.push('launch');return browser};
 return {calls,binding,launch,browser,policy:{privacyVerified:true,freeOnly:true}};
}
test('unverified policy and recording reject launch',async()=>{
 const f=fixture();
 await assert.rejects(createBrowserRunProvider({...f,policy:{}}).acquire({recording:false}));
 await assert.rejects(createBrowserRunProvider(f).acquire({recording:true}));
 assert.deepEqual(f.calls,[]);
});
test('isolated context and cleanup',async()=>{
 const f=fixture();const s=await createBrowserRunProvider(f).acquire({recording:false});
 await s.close();assert.deepEqual(f.calls,['launch',{serviceWorkers:'block',acceptDownloads:false},'context.close','browser.close']);
});
test('context failure closes browser',async()=>{
 const f=fixture();f.browser.newContext=async()=>{throw Error('context failure')};
 await assert.rejects(createBrowserRunProvider(f).acquire({recording:false}));
 assert.deepEqual(f.calls,['launch','browser.close']);
});
test('cancelled request never launches',async()=>{
 const f=fixture();const c=new AbortController();c.abort();
 await assert.rejects(createBrowserRunProvider(f).acquire({recording:false,signal:c.signal}));
 assert.deepEqual(f.calls,[]);
});
