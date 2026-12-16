import test from 'node:test';
import assert from 'node:assert/strict';
import {installNetworkGuard} from './browser-network-guard.mjs';
test('unverified egress refuses installation',async()=>{await assert.rejects(installNetworkGuard({},'https://example.com'))});
test('non HTTPS target refused',async()=>{await assert.rejects(installNetworkGuard({},'http://example.com',{egressVerified:true}))});
test('read-only same-origin policy',async()=>{
 let handler;
 await installNetworkGuard({async route(pattern,fn){assert.equal(pattern,'**/*');handler=fn}},'https://example.com',{egressVerified:true});
 for(const [url,method,expected] of [
 ['https://example.com/about','GET','allow'],
 ['https://example.com/about','HEAD','allow'],
 ['https://example.com/about','POST','deny'],
 ['https://other.example/about','GET','deny'],
 ['https://example.com/logout','GET','deny'],
 ['https://example.com.evil.test/','GET','deny'],
 ['https://user@example.com/','GET','deny']
 ]){
 let result;
 await handler({request:()=>({url:()=>url,method:()=>method}),continue:async()=>{result='allow'},abort:async()=>{result='deny'}});
 assert.equal(result,expected,url+' '+method);
 }
});
