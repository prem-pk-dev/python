export async function recoverDiscovery(operation,{signal,attempts=2}={}){
 if(typeof operation!=='function'||!Number.isInteger(attempts)||attempts<1||attempts>3)throw Error('Invalid discovery recovery configuration');
 for(let attempt=1;attempt<=attempts;attempt++){
  if(signal?.aborted)return {status:'INCOMPLETE',attempts:attempt-1,reason:'Cancelled'};
  try{
   const value=await operation();
   if(signal?.aborted)return {status:'INCOMPLETE',attempts:attempt,reason:'Cancelled'};
   return {status:'OBSERVED',attempts:attempt,value};
  }catch(error){
   if(error?.name!=='TimeoutError'||attempt===attempts)return {status:'INCOMPLETE',attempts:attempt,reason:'Discovery failed'};
  }
 }
}
