// Per-client/session advisory budget only. Provider must enforce account-wide free quota.
export function createBrowserBudget({limitMs=480000,maxUnitMs=45000,now=()=>performance.now()}={}){
 if(!Number.isSafeInteger(limitMs)||limitMs<1000||limitMs>600000||!Number.isSafeInteger(maxUnitMs)||maxUnitMs<1000||maxUnitMs>60000)throw Error("Invalid budget");
 let spent=0,active=null,blocked=false;
 return {
  remaining(){return Math.max(0,limitMs-spent-(active?active.reserved:0))},
  reserve(){
   if(blocked||active||limitMs-spent<1000)return null;
   const token=Object.freeze({budgetMs:Math.min(maxUnitMs,limitMs-spent)});
   active={token,reserved:token.budgetMs,start:now()};return token;
  },
  settle(token,{cleanupConfirmed=false,quotaRejected=false}={}){
   if(!active||active.token!==token)throw Error("Invalid reservation");
   const elapsed=Math.max(0,Math.ceil(now()-active.start));
   spent+=cleanupConfirmed?elapsed:Math.max(elapsed,active.reserved);
   active=null;
   if(!cleanupConfirmed||quotaRejected)blocked=true;
   return {remainingMs:Math.max(0,limitMs-spent),blocked};
  }
 };
}
