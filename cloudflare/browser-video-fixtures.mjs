export async function createMp4Fixture(context){
 const page=await context.newPage();
 try{
  const result=await page.evaluate(async()=>{
   const mime='video/mp4';
   if(typeof MediaRecorder==='undefined'||!MediaRecorder.isTypeSupported(mime))return null;
   const canvas=document.createElement('canvas');canvas.width=64;canvas.height=64;
   const ctx=canvas.getContext('2d');if(!ctx||!canvas.captureStream)return null;
   const stream=canvas.captureStream(10);
   let timer,deadline;
   try{
    const recorder=new MediaRecorder(stream,{mimeType:mime,videoBitsPerSecond:64000});
    const chunks=[];
    const done=new Promise((resolve,reject)=>{
     recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};
     recorder.onstop=()=>resolve(new Blob(chunks,{type:recorder.mimeType}));
     recorder.onerror=()=>reject(Error('Recording failed'));
     deadline=setTimeout(()=>reject(Error('Recording timeout')),5000);
    });
    ctx.fillStyle='blue';ctx.fillRect(0,0,64,64);
    recorder.start();
    timer=setTimeout(()=>{ctx.fillStyle='orange';ctx.fillRect(0,0,64,64);if(recorder.state==='recording')recorder.stop()},1000);
    const blob=await done;
    if(!blob.type.startsWith('video/mp4')||blob.size<12||blob.size>1000000)return null;
    return Array.from(new Uint8Array(await blob.arrayBuffer()));
   }finally{clearTimeout(timer);clearTimeout(deadline);stream.getTracks().forEach(t=>t.stop())}
  });
  if(!result)return {status:'BLOCKED',reason:'MP4 encoder unavailable'};
  const bytes=Uint8Array.from(result);
  if(String.fromCharCode(...bytes.slice(4,8))!=='ftyp')return {status:'BLOCKED',reason:'Unexpected container'};
  return {status:'GENERATED',name:'audit-sample.mp4',mimeType:'video/mp4',bytes};
 }finally{await page.close()}
}
