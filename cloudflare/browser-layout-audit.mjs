export async function inspectViewportLayout(page){
 return page.evaluate(()=>{
  const findings=[],limit=100,w=innerWidth,h=innerHeight;
  const add=(kind,el,r)=>{if(findings.length<limit)findings.push({kind,tag:el.tagName.toLowerCase(),bounds:{x:Math.round(r.x),y:Math.round(r.y),width:Math.round(r.width),height:Math.round(r.height)},status:'NEEDS_REVIEW'})};
  const nodes=Array.from(document.querySelectorAll('body *')).slice(0,3000);
  for(const el of nodes){
   const r=el.getBoundingClientRect(),s=getComputedStyle(el);
   if(!r.width||!r.height||s.visibility==='hidden'||s.display==='none'||r.bottom<0||r.top>h)continue;
   if(r.right>w+2||r.left< -2)add('horizontal_overflow',el,r);
   if(['hidden','clip'].includes(s.overflowX)&&el.scrollWidth>el.clientWidth+2&&el.textContent?.trim())add('possible_text_clipping',el,r);
   if(el.matches('button,a[href],input,select,[role="button"]')&&(r.width<24||r.height<24))add('small_interactive_target',el,r);
   if(['fixed','sticky'].includes(s.position)&&(r.height>h*.6||r.right>w+2||r.left< -2))add('fixed_or_sticky_region',el,r);
   if(findings.length>=limit)break;
  }
  return {status:'OBSERVED',viewport:{width:w,height:h},documentOverflow:document.documentElement.scrollWidth>w+2,findings,scannedLimit:3000,findingsLimit:limit,functionalStatus:'NOT_TESTED'};
 });
}
