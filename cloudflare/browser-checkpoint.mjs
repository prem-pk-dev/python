// Pure client-side checkpoint codec. No network or automatic persistence.
const MAX_BYTES=1048576;
function publicHttp(value){
 const u=new URL(value);
 if(!["http:","https:"].includes(u.protocol)||u.username||u.password)throw Error("Invalid URL");
 return u;
}
export function createCheckpoint({target,pending=[],visited=[]}){
 const root=publicHttp(target);
 if(!Array.isArray(pending)||!Array.isArray(visited)||pending.length+visited.length>100)
  throw Error("Invalid checkpoint size");
 const clean=items=>[...new Set(items.map(value=>{
  const u=publicHttp(value);
  if(u.origin!==root.origin)throw Error("Cross-origin checkpoint URL");
  u.hash="";return u.href;
 }))];
 const done=clean(visited),doneSet=new Set(done);
 return {version:1,target:root.href,pending:clean(pending).filter(u=>!doneSet.has(u)),visited:done,createdAt:Date.now()};
}
export function exportCheckpoint(state){
 const raw=JSON.stringify(createCheckpoint(state));
 if(new TextEncoder().encode(raw).length>MAX_BYTES)throw Error("Checkpoint too large");
 return raw;
}
export function importCheckpoint(raw,{authorized=false}={}){
 if(!authorized)throw Error("Fresh authorization required");
 if(typeof raw!=="string"||new TextEncoder().encode(raw).length>MAX_BYTES)throw Error("Checkpoint too large");
 const state=JSON.parse(raw);
 if(!state||state.version!==1)throw Error("Unsupported checkpoint version");
 return createCheckpoint(state);
}
// Resume must independently revalidate public network destinations and authorization.
// Visited URLs are scheduling hints, never evidence of a passed test.
