import {verifyUiContract} from './browser-functional.mjs';
export async function verifyWithEvidence(page,contract,{authorized=false,signal,emit}={}){
 if(!authorized||signal?.aborted||typeof emit!=='function')return {status:'BLOCKED'};
 const errors={console:0,page:0,http:0};
 const onConsole=m=>{if(m.type()==='error')errors.console++};
 const onPage=()=>errors.page++;
 const onResponse=r=>{if(r.status()>=400)errors.http++};
 const evidence={before:false,after:false};
 async function capture(stage){
  if(signal?.aborted)return;
  try{
   const bytes=await page.screenshot({type:'jpeg',quality:50,timeout:5000});
   if(bytes.byteLength>2000000)return;
   await emit({type:'interaction_evidence',stage,url:page.url(),bytes});
   evidence[stage]=true;
  }catch{}
 }
 page.on('console',onConsole);page.on('pageerror',onPage);page.on('response',onResponse);
 try{
  await capture('before');
  const result=await verifyUiContract(page,contract,{authorized,signal});
  await capture('after');
  return {...result,evidence,observedErrors:{...errors},errorAttribution:'Temporal only',status:result.status==='PASS'&&(!evidence.before||!evidence.after)?'INCOMPLETE':result.status};
 }finally{
  page.off('console',onConsole);page.off('pageerror',onPage);page.off('response',onResponse);
 }
}
