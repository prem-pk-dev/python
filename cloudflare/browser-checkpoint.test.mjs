import test from 'node:test';
import assert from 'node:assert/strict';
import {createCheckpoint,exportCheckpoint,importCheckpoint} from './browser-checkpoint.mjs';
const target='https://example.com/';
test('deduplicates and removes visited URLs from pending',()=>{
 const s=createCheckpoint({target,pending:[target+'a',target+'a#x',target+'b'],visited:[target+'a']});
 assert.deepEqual(s.pending,[target+'b']);
 assert.deepEqual(s.visited,[target+'a']);
});
test('rejects cross-origin URLs',()=>assert.throws(()=>createCheckpoint({target,pending:['https://other.example/']})));
test('rejects non-http and credentials',()=>{
 for(const url of ['file:///tmp/a','https://user:pass@example.com/'])assert.throws(()=>createCheckpoint({target:url}));
});
test('requires fresh authorization',()=>assert.throws(()=>importCheckpoint(exportCheckpoint({target}))));
test('authorized round trip',()=>assert.equal(importCheckpoint(exportCheckpoint({target}),{authorized:true}).target,target));
test('rejects unsupported versions and oversized inputs',()=>{
 assert.throws(()=>importCheckpoint('{"version":2}',{authorized:true}));
 assert.throws(()=>importCheckpoint('x'.repeat(1048577),{authorized:true}));
 assert.throws(()=>createCheckpoint({target,pending:Array(101).fill(target)}));
});
