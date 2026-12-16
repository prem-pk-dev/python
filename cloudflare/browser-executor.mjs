// Provider-neutral lifecycle. No persistence, logging, paid fallback or network dispatch.
export async function executeBrowserAudit({provider, audit, signal, authorized=false, budgetMs=45000,budget=null}){
 if(!authorized)return {status:"BLOCKED",reason:"Authorization required"};
 if(!provider || provider.privacyVerified!==true || provider.freeOnly!==true)
  return {status:"BLOCKED",reason:"Provider privacy and free-only policy not verified"};
 if(typeof provider.acquire!=="function" || typeof audit!=="function")
  return {status:"BLOCKED",reason:"Invalid execution adapter"};
 if(!Number.isFinite(budgetMs)||budgetMs<1000||budgetMs>60000)
  return {status:"BLOCKED",reason:"Invalid time budget"};
 const controller=new AbortController();
 const cancel=()=>controller.abort();
 if(signal?.aborted)return {status:"BLOCKED",reason:"Cancelled"};
 const reservation=budget?budget.reserve():null;
 if(budget&&!reservation)return {status:"BLOCKED",reason:"Session budget unavailable"};
 if(reservation)budgetMs=Math.min(budgetMs,reservation.budgetMs);
 signal?.addEventListener("abort",cancel,{once:true});
 const timer=setTimeout(cancel,budgetMs);
 let session,result,cleanupFailed=false,quotaRejected=false;
 try{
  session=await provider.acquire({signal:controller.signal,recording:false});
  if(controller.signal.aborted)result={status:"INCOMPLETE",reason:"Cancelled or time budget reached"};
  else result=await audit(session,{signal:controller.signal});
  if(controller.signal.aborted)result={status:"INCOMPLETE",reason:"Cancelled or time budget reached"};
 }catch(e){
  quotaRejected=e?.status===429;
  result={status:"INCOMPLETE",reason:controller.signal.aborted?"Cancelled or time budget reached":e?.status===429?"Free quota unavailable":"Execution failed"};
 }finally{
  clearTimeout(timer);
  signal?.removeEventListener("abort",cancel);
  if(session){try{await session.close()}catch{cleanupFailed=true}}
  if(reservation)budget.settle(reservation,{cleanupConfirmed:!!session&&!cleanupFailed,quotaRejected});
 }
 return cleanupFailed?{status:"INCOMPLETE",reason:"Browser cleanup not confirmed"}:result;
}
