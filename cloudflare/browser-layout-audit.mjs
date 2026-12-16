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
  // Screen only adjacent visible siblings in non-wrapping flex layouts.
  for(const parent of nodes.slice(0,1000)){
   if(findings.length>=limit)break;
   const style=getComputedStyle(parent);
   if(!['flex','inline-flex'].includes(style.display)||style.flexWrap!=='nowrap')continue;
   const children=Array.from(parent.children).slice(0,50).filter(el=>{const r=el.getBoundingClientRect(),s=getComputedStyle(el);return r.width>0&&r.height>0&&r.bottom>0&&r.top<h&&s.visibility!=='hidden'&&s.position!=='absolute'&&s.position!=='fixed'});
   const horizontal=style.flexDirection.startsWith('row');
   const rects=children.map(el=>({el,r:el.getBoundingClientRect()})).sort((a,b)=>horizontal?a.r.left-b.r.left:a.r.top-b.r.top);
   const gaps=[];
   for(let i=1;i<rects.length;i++){
    const a=rects[i-1].r,b=rects[i].r;
    const ix=Math.min(a.right,b.right)-Math.max(a.left,b.left),iy=Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top);
    if(ix>2&&iy>2)add('possible_sibling_overlap',rects[i].el,b);
    gaps.push(horizontal?b.left-a.right:b.top-a.bottom);
   }
   if(gaps.length>=3&&Math.min(...gaps)>=0&&Math.max(...gaps)-Math.min(...gaps)>16)add('variable_sibling_spacing',parent,parent.getBoundingClientRect());
  }
  return {status:'OBSERVED',viewport:{width:w,height:h},documentOverflow:document.documentElement.scrollWidth>w+2,findings,scannedLimit:3000,findingsLimit:limit,functionalStatus:'NOT_TESTED'};
 });
}
