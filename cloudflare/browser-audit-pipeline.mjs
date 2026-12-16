import {recoverDiscovery} from './browser-recovery.mjs';
import {verifyWithEvidence} from './browser-functional-evidence.mjs';
import {runWorkerBrowserAudit} from './browser-run-execution.mjs';
import {explorePages} from './browser-explorer.mjs';
import {captureResponsiveEvidence} from './browser-evidence.mjs';
import {discoverInteractiveControls} from './browser-interactions.mjs';

export async function runAuditPipeline(env,{target,authorized=false,signal,budget,maxPages=10,devices=['Desktop'],mode='viewport',emit,uiContracts=[],authorizeUiTests=false}={}){
 if(!Array.isArray(uiContracts)||uiContracts.length>30)throw Error('Invalid UI contracts');
 if(typeof emit!=='function')throw Error('Evidence sink required');
 return runWorkerBrowserAudit(env,{target,authorized,signal,budget,audit:async(session,{signal:activeSignal})=>{
  const page=await session.context.newPage();
  let evidenceIncomplete=false;
  try{
   const exploration=await explorePages({page,target,maxPages,signal:activeSignal,networkPolicyVerified:true,emit:async event=>{
    await emit(event);
    if(event.status!=='OBSERVED'||activeSignal.aborted)return;
    try{
     const discovery=await recoverDiscovery(()=>discoverInteractiveControls(page),{signal:activeSignal});
     if(discovery.status!=='OBSERVED')evidenceIncomplete=true;
     const controls=discovery.value??[];
     await emit({type:'discovery_recovery',url:page.url(),status:discovery.status,attempts:discovery.attempts});
     await emit({type:'control_inventory',url:page.url(),controls,functionalStatus:'NOT_TESTED'});
     if(authorizeUiTests===true){
      const currentUrl=page.url();
      for(const contract of uiContracts.filter(c=>c?.url===currentUrl)){
       if(activeSignal.aborted||page.url()!==currentUrl){evidenceIncomplete=true;break}
       const result=await verifyWithEvidence(page,contract,{authorized:true,signal:activeSignal,emit});
       await emit({type:'functional_result',url:currentUrl,selector:contract.selector,...result});
       if(result.status==='INCOMPLETE'||result.status==='BLOCKED')evidenceIncomplete=true;
       if(result.status!=='PASS')break;
      }
     }
     const evidence=await captureResponsiveEvidence(page,{devices,mode,signal:activeSignal,emit});
     if(evidence.status!=='OBSERVED')evidenceIncomplete=true;
     await emit({type:'responsive_observation',url:page.url(),...evidence});
    }catch{evidenceIncomplete=true;await emit({type:'evidence_error',status:'INCOMPLETE',url:page.url()})}
   }});
   return {...exploration,status:evidenceIncomplete?'INCOMPLETE':exploration.status,functionalStatus:'NOT_TESTED'};
  }finally{await page.close()}
 }});
}
