// Pure discovery helpers; no browser requests or persistence.
export function discoverNavigation(target,links,{limit=100}={}){
 if(!Number.isInteger(limit)||limit<1||limit>100)throw Error('Invalid page limit');
 const root=new URL(target);
 if(!['https:','http:'].includes(root.protocol)||root.username||root.password)throw Error('Invalid target');
 const seen=new Set([root.href.split('#')[0]]),pending=[];
 for(const value of links.slice(0,1000)){
  if(typeof value!=='string'||value.length>4096)continue;
  try{
   const u=new URL(value,root);u.hash='';
   if(u.origin!==root.origin||u.username||u.password||seen.has(u.href))continue;
   if(/(?:logout|signout|delete|remove|unsubscribe|checkout|purchase)/i.test(u.pathname+u.search))continue;
   seen.add(u.href);pending.push(u.href);
   if(pending.length>=limit)break;
  }catch{}
 }
 return pending;
}
export async function inspectNavigation(page,target,{networkPolicyVerified=false,signal}={}){
 if(networkPolicyVerified!==true||signal?.aborted)return {status:'BLOCKED',reason:'Network policy or cancellation'};
 const response=await page.goto(target,{waitUntil:'domcontentloaded',timeout:15000});
 if(signal?.aborted)return {status:'INCOMPLETE'};
 if(new URL(page.url()).origin!==new URL(target).origin)return {status:'BLOCKED',reason:'Unexpected navigation origin'};
 const links=await page.locator('a[href]').evaluateAll(nodes=>nodes.slice(0,1000).map(n=>n.href));
 return {status:'OBSERVED',httpStatus:response?.status()??null,url:page.url(),pending:discoverNavigation(page.url(),links),functionalStatus:'NOT_TESTED'};
}
