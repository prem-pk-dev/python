export async function discoverInteractiveControls(page){
 return page.locator('button,a[href],input,select,textarea,[role="button"],[role="tab"],[role="switch"]').evaluateAll(nodes=>nodes.slice(0,300).flatMap((el,index)=>{
 const r=el.getBoundingClientRect(),s=getComputedStyle(el);
 if(!r.width||!r.height||s.visibility==='hidden'||s.display==='none')return [];
 const label=(el.getAttribute('aria-label')||el.innerText||el.getAttribute('title')||el.getAttribute('placeholder')||'').trim().slice(0,160);
 const disabled=el.matches(':disabled')||el.getAttribute('aria-disabled')==='true';
 return [{index,tag:el.tagName.toLowerCase(),role:el.getAttribute('role'),label,disabled,expanded:el.getAttribute('aria-expanded'),bounds:{x:r.x,y:r.y,width:r.width,height:r.height},status:disabled?'SKIPPED':'NOT_TESTED'}];
 }));
}
