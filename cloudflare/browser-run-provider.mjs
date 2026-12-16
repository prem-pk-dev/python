// Inject the Cloudflare Playwright launch function at the Worker composition boundary.
// Policy must be established server-side, never from request parameters.
export function createBrowserRunProvider({binding,launch,policy}={}){
 const privacyVerified=policy?.privacyVerified===true;
 const freeOnly=policy?.freeOnly===true;
 return Object.freeze({privacyVerified,freeOnly,async acquire({signal,recording}={}){
  if(!privacyVerified||!freeOnly||recording!==false||!binding||typeof launch!=='function')throw Error('Browser provider disabled');
  if(signal?.aborted)throw Error('Cancelled');
  const browser=await launch(binding);
  try{
   if(signal?.aborted)throw Error('Cancelled');
   const context=await browser.newContext({serviceWorkers:'block',acceptDownloads:false});
   if(signal?.aborted)throw Error('Cancelled');
   return {context,async close(){try{await context.close()}finally{await browser.close()}}};
  }catch(e){await browser.close();throw e}
 }});
}
