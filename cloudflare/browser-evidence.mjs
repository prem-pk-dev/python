export const VIEWPORTS=Object.freeze({Desktop:Object.freeze({width:1440,height:900}),Tablet:Object.freeze({width:768,height:1024}),Mobile:Object.freeze({width:390,height:844})});
export async function captureResponsiveEvidence(page,{devices=['Desktop','Tablet','Mobile'],mode='viewport',emit,signal}={}){
 if(!Array.isArray(devices)||!devices.length||devices.length>3||devices.some(d=>!Object.hasOwn(VIEWPORTS,d))||!['viewport','full_page','both'].includes(mode)||typeof emit!=='function')throw Error('Invalid evidence options');
 const original=page.viewportSize();const results=[];
 try{
  for(const device of new Set(devices)){
   if(signal?.aborted)break;
   await page.setViewportSize(VIEWPORTS[device]);
   const layout=await page.evaluate(()=>({width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,documentHeight:document.documentElement.scrollHeight}));
   for(const capture of mode==='both'?['viewport','full_page']:[mode]){
    if(signal?.aborted)break;
    if(capture==='full_page'&&(layout.documentHeight>12000||layout.documentWidth>3000)){results.push({device,capture,status:'SKIPPED',reason:'Page dimensions exceed evidence limit'});continue}
    try{
     const bytes=await page.screenshot({type:'jpeg',quality:55,fullPage:capture==='full_page',timeout:10000});
     if(bytes.byteLength>2000000){results.push({device,capture,status:'SKIPPED',reason:'Evidence size limit'});continue}
     await emit({type:'screenshot_evidence',device,capture,url:page.url(),layout,bytes});
     results.push({device,capture,status:'CAPTURED',layout});
    }catch{results.push({device,capture,status:'INCOMPLETE',reason:'Capture or delivery failed'})}
   }
  }
 }finally{if(original)await page.setViewportSize(original)}
 return {status:signal?.aborted||results.some(r=>r.status!=='CAPTURED')?'INCOMPLETE':'OBSERVED',results,functionalStatus:'NOT_TESTED'};
}
