export async function verifyProcessing(page,{trigger,completion,target,authorized=false,signal,timeoutMs=10000}={}){
 const blocked=reason=>({status:'BLOCKED',reason,downloadStatus:'NOT_TESTED'});
 if(!authorized||signal?.aborted)return blocked('Authorization required or cancelled');
 if(![trigger,completion].every(s=>typeof s==='string'&&s.trim()&&s.length<=500))return blocked('Invalid selectors');
 if(!Number.isFinite(timeoutMs)||timeoutMs<100||timeoutMs>15000)return blocked('Invalid timeout');
 const origin=new URL(target).origin;
 if(new URL(page.url()).origin!==origin)return blocked('Origin mismatch');
 const button=page.locator(trigger),result=page.locator(completion);
 try{
 if(await button.count()!==1||await result.count()>1)return blocked('Ambiguous controls');
 if(await result.isVisible())return blocked('Completion already visible');
 await button.click({trial:true,timeout:3000});
 if(signal?.aborted||new URL(page.url()).origin!==origin)return blocked('Cancelled or origin changed');
 await button.click({timeout:3000});
 await result.waitFor({state:'visible',timeout:timeoutMs});
 if(signal?.aborted||new URL(page.url()).origin!==origin||await result.count()!==1)return {status:'INCOMPLETE',downloadStatus:'NOT_TESTED'};
 return {status:'OBSERVED',completionStatus:'VISIBLE',outputValidity:'NOT_TESTED',downloadStatus:'NOT_TESTED'};
 }catch(e){return {status:'INCOMPLETE',reason:String(e?.name||'Processing error'),downloadStatus:'NOT_TESTED'}}
}
