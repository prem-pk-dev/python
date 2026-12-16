import {discoverInteractiveControls} from './browser-interactions.mjs';
export async function discoverDynamicControls(page,{signal,maxSteps=5}={}){
 if(!Number.isInteger(maxSteps)||maxSteps<1||maxSteps>10)throw Error('Invalid scroll limit');
 const original=await page.evaluate(()=>({x:scrollX,y:scrollY}));
 const snapshots=[];
 try{
  for(let step=0;step<maxSteps;step++){
   if(signal?.aborted)return {status:'INCOMPLETE',snapshots};
   const position=await page.evaluate(()=>({y:scrollY,height:innerHeight,total:document.documentElement.scrollHeight}));
   snapshots.push({scrollY:position.y,controls:await discoverInteractiveControls(page)});
   if(position.y+position.height>=position.total-2)break;
   await page.evaluate(()=>window.scrollBy({top:Math.max(1,Math.floor(innerHeight*.8)),behavior:'instant'}));
   const next=await page.evaluate(()=>scrollY);
   if(next===position.y)break;
  }
  return {status:'OBSERVED',snapshots,functionalStatus:'NOT_TESTED',coverage:'Bounded document scroll only'};
 }finally{await page.evaluate(({x,y})=>window.scrollTo({left:x,top:y,behavior:'instant'}),original)}
}
