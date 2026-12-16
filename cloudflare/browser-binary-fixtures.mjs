export function createBinaryFixture(kind){
 if(kind==='png'){
  const bytes=Uint8Array.from(atob('iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAAAY0lEQVR4nO3PQQ3AIADAQEAJUpCG9IngcVnSU9DOfe74s6UDXjWgNaA1oDWgNaA1oDWgNaA1oDWgNaA1oDWgNaA1oDWgNaA1oDWgNaA1oDWgNaA1oDWgNaA1oDWgNaA1oDWgNaA1oDWgNaA1oDWgfXlKAWDU1yHDAAAAAElFTkSuQmCC'),c=>c.charCodeAt(0));
  return {name:'audit-sample.png',mimeType:'image/png',bytes};
 }
 if(kind==='wav'){
  const rate=8000,samples=8000,bytes=new Uint8Array(44+samples*2),v=new DataView(bytes.buffer);
  const str=(offset,s)=>bytes.set(new TextEncoder().encode(s),offset);
  str(0,'RIFF');v.setUint32(4,bytes.length-8,true);str(8,'WAVE');str(12,'fmt ');
  v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,1,true);v.setUint32(24,rate,true);
  v.setUint32(28,rate*2,true);v.setUint16(32,2,true);v.setUint16(34,16,true);str(36,'data');v.setUint32(40,samples*2,true);
  for(let i=0;i<samples;i++)v.setInt16(44+i*2,Math.round(1000*Math.sin(2*Math.PI*440*i/rate)),true);
  return {name:'audit-sample.wav',mimeType:'audio/wav',bytes};
 }
 throw Error('Unsupported binary fixture');
}
