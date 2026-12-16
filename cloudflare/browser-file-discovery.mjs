export async function discoverFileControls(page,{signal}={}){
 if(signal?.aborted)return {status:'INCOMPLETE',inputs:[]};
 const inputs=await page.locator('input[type="file"]').evaluateAll(nodes=>nodes.slice(0,50).map((el,index)=>({
 index,accept:(el.getAttribute('accept')||'').slice(0,500),
 multiple:el.multiple,disabled:el.disabled,
 label:(el.getAttribute('aria-label')||Array.from(el.labels||[]).map(l=>l.textContent).join(' ')||'').trim().slice(0,160),
 status:'NOT_TESTED'
 })));
 return {status:signal?.aborted?'INCOMPLETE':'OBSERVED',inputs,coverage:'First 50 file inputs in main document',uploadStatus:'NOT_TESTED',processingStatus:'NOT_TESTED',downloadStatus:'NOT_TESTED'};
}
export function createTextFixture(kind){
 if(kind==='txt')return {name:'audit-sample.txt',mimeType:'text/plain',bytes:new TextEncoder().encode('Synthetic audit sample\n')};
 if(kind==='csv')return {name:'audit-sample.csv',mimeType:'text/csv',bytes:new TextEncoder().encode('id,value\n1,42\n2,84\n')};
 throw Error('Unsupported fixture format');
}
