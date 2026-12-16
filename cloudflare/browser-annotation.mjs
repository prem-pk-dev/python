// Render overlays in the dashboard, never mutate the audited website.
export function buildAnnotations(findings,viewport){
 const w=viewport?.width,h=viewport?.height;
 if(!Number.isFinite(w)||!Number.isFinite(h)||w<=0||h<=0||!Array.isArray(findings))throw Error('Invalid annotation input');
 return findings.slice(0,100).flatMap((finding,index)=>{
  const b=finding?.bounds;
  if(!b||![b.x,b.y,b.width,b.height].every(Number.isFinite)||b.width<=0||b.height<=0)return [];
  const x=Math.max(0,b.x),y=Math.max(0,b.y),right=Math.min(w,b.x+b.width),bottom=Math.min(h,b.y+b.height);
  if(right<=x||bottom<=y)return [];
  return [{id:index+1,label:String(finding.kind??'layout_issue').slice(0,80),x:x/w,y:y/h,width:(right-x)/w,height:(bottom-y)/h,status:'NEEDS_REVIEW'}];
 });
}
