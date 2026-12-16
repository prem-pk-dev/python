import {inspectNavigation} from './browser-navigation.mjs';
export async function explorePages({page,target,emit,signal,maxPages=10,networkPolicyVerified=false}){
 if(networkPolicyVerified!==true)return {status:'BLOCKED',reason:'Network policy unverified'};
 if(!Number.isInteger(maxPages)||maxPages<1||maxPages>100||typeof emit!=='function')throw Error('Invalid exploration options');
 const root=new URL(target);root.hash='';
 const pending=[root.href],seen=new Set(pending),visited=[];
 let incomplete=false;
 while(pending.length&&visited.length<maxPages&&!signal?.aborted){
  const url=pending.shift();visited.push(url);
  let result;
  try{result=await inspectNavigation(page,url,{signal,networkPolicyVerified})}
  catch{result={status:'INCOMPLETE',reason:'Navigation failed',functionalStatus:'NOT_TESTED'}}
  if(result.status!=='OBSERVED')incomplete=true;
  await emit({type:'page_observation',requestedUrl:url,...result});
  if(result.status==='BLOCKED')break;
  for(const next of result.pending??[]){
   if(seen.size>=100||seen.has(next)||new URL(next).origin!==root.origin)continue;
   seen.add(next);pending.push(next);
  }
 }
 return {status:signal?.aborted||incomplete||pending.length?'INCOMPLETE':'OBSERVED',visited,pending,functionalStatus:'NOT_TESTED'};
}
