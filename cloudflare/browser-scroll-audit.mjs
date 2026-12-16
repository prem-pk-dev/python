export async function inspectScrollRegions(page,{signal}={}){
 if(signal?.aborted)return {status:'INCOMPLETE',findings:[]};
 return page.evaluate(()=>{
  const original={x:scrollX,y:scrollY};
  const regions=Array.from(document.querySelectorAll('header,nav,aside,[role="banner"],[role="navigation"],[role="complementary"]')).slice(0,80).filter(el=>['fixed','sticky'].includes(getComputedStyle(el).position));
  const snapshot=el=>{const r=el.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height}};
  const before=regions.map(snapshot);
  try{
   window.scrollBy({top:Math.min(600,innerHeight),behavior:'instant'});
   const distance=scrollY-original.y;
   const findings=[];
   if(Math.abs(distance)>2)regions.forEach((el,i)=>{
    const after=snapshot(el),position=getComputedStyle(el).position;
    if(position==='fixed'&&Math.abs(after.y-before[i].y)>3) findings.push({kind:'fixed_region_moved',tag:el.tagName,before:before[i],after,status:'NEEDS_REVIEW'});
    if(after.bottom<0||after.y+after.height<0||after.x+after.width>innerWidth+2||after.x< -2)findings.push({kind:'region_outside_viewport',tag:el.tagName,before:before[i],after,status:'NEEDS_REVIEW'});
   });
   return {status:Math.abs(distance)>2?'OBSERVED':'NOT_TESTED',distance,regions:regions.length,findings,coverage:'Root document scroll; immediate geometry only'};
  }finally{window.scrollTo({left:original.x,top:original.y,behavior:'instant'})}
 });
}
