export async function createImageFixture(context,kind){
 if(!['jpeg','webp'].includes(kind))throw Error('Unsupported image format');
 const mimeType='image/'+kind;
 const page=await context.newPage();
 try{
  const encoded=await page.evaluate(type=>{
   const canvas=document.createElement('canvas');canvas.width=64;canvas.height=64;
   const ctx=canvas.getContext('2d');if(!ctx)throw Error('Canvas unavailable');
   ctx.fillStyle='#204080';ctx.fillRect(0,0,64,64);ctx.fillStyle='#f0c040';ctx.fillRect(16,16,32,32);
   const url=canvas.toDataURL(type,.85);
   if(!url.startsWith('data:'+type+';base64,'))throw Error('Requested encoder unavailable');
   return url.split(',')[1];
  },mimeType);
  if(encoded.length>100000)throw Error('Fixture exceeds limit');
  return {name:'audit-sample.'+kind,mimeType,bytes:Uint8Array.from(atob(encoded),c=>c.charCodeAt(0))};
 }finally{await page.close()}
}
