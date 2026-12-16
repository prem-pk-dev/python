// Application-level guard only. A verified provider egress policy is also required
// to prevent DNS rebinding and traffic outside intercepted HTTP requests.
export async function installNetworkGuard(context,target,{egressVerified=false}={}){
 if(egressVerified!==true)throw Error('Provider egress policy unverified');
 const root=new URL(target);
 if(root.protocol!=='https:'||root.username||root.password)throw Error('HTTPS target required');
 await context.route('**/*',async route=>{
  let allowed=false;
  try{
   const req=route.request(),u=new URL(req.url());
   allowed=u.origin===root.origin&&!u.username&&!u.password&&['GET','HEAD'].includes(req.method())&&!/(?:logout|signout|delete|remove|unsubscribe|checkout|purchase)/i.test(u.pathname+u.search);
  }catch{}
  if(allowed)await route.continue();else await route.abort('blockedbyclient');
 });
 return {origin:root.origin,mode:'read-only',providerEgressRequired:true};
}
