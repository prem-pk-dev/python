import {createAuditFixture} from './browser-fixtures.mjs';
export async function uploadAuditFixture(page,{selector,kind,target,authorized=false,signal}={}){
 if(!authorized||signal?.aborted)return {status:'BLOCKED',reason:'Authorization required or cancelled'};
 if(typeof selector!=='string'||!selector.trim()||selector.length>500)return {status:'BLOCKED',reason:'Invalid selector'};
 const origin=new URL(target).origin;
 if(new URL(page.url()).origin!==origin)return {status:'BLOCKED',reason:'Origin mismatch'};
 const input=page.locator(selector);
 if(await input.count()!==1)return {status:'BLOCKED',reason:'Input must be unique'};
 const eligible=await input.evaluate(el=>el.tagName==='INPUT'&&el.type==='file'&&!el.disabled);
 if(!eligible)return {status:'BLOCKED',reason:'Not an enabled file input'};
 const fixture=await createAuditFixture(kind,{context:page.context()});
 if(fixture.status!=='GENERATED')return fixture;
 if(signal?.aborted||new URL(page.url()).origin!==origin)return {status:'BLOCKED',reason:'Cancelled or origin changed'};
 try{
 await input.setInputFiles({name:fixture.name,mimeType:fixture.mimeType,buffer:Buffer.from(fixture.bytes)},{timeout:5000});
 const files=await input.evaluate(el=>Array.from(el.files||[],f=>({name:f.name,size:f.size})));
 const matched=files.length===1&&files[0].name===fixture.name&&files[0].size===fixture.bytes.length;
 return {status:matched?'OBSERVED':'INCOMPLETE',files,processingStatus:'NOT_TESTED',downloadStatus:'NOT_TESTED'};
 }catch(e){return {status:'INCOMPLETE',reason:String(e?.name||'Upload error'),processingStatus:'NOT_TESTED'}}
}
