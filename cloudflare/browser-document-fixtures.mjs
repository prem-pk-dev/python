const enc=new TextEncoder();
export function createPdfFixture(){
 let pdf='%PDF-1.4\n',offsets=[0];
 const stream='BT /F1 12 Tf 20 50 Td (Synthetic audit sample) Tj ET\n';
 const objects=['<< /Type /Catalog /Pages 2 0 R >>','<< /Type /Pages /Kids [3 0 R] /Count 1 >>','<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 100] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>','<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>','<< /Length '+stream.length+' >>\nstream\n'+stream+'endstream'];
 objects.forEach((obj,i)=>{offsets.push(pdf.length);pdf+=(i+1)+' 0 obj\n'+obj+'\nendobj\n'});
 const xref=pdf.length;
 pdf+='xref\n0 6\n0000000000 65535 f \n'+offsets.slice(1).map(n=>String(n).padStart(10,'0')+' 00000 n \n').join('')+'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n'+xref+'\n%%EOF\n';
 return {name:'audit-sample.pdf',mimeType:'application/pdf',bytes:enc.encode(pdf)};
}
function crc32(bytes){let c=0xffffffff;for(const b of bytes){c^=b;for(let i=0;i<8;i++)c=(c>>>1)^((c&1)?0xedb88320:0)}return (c^0xffffffff)>>>0}
export function createZipFixture(){
 const name=enc.encode('sample.txt'),data=enc.encode('Synthetic audit sample\n'),crc=crc32(data);
 const central=30+name.length+data.length,end=central+46+name.length;
 const bytes=new Uint8Array(end+22),v=new DataView(bytes.buffer);
 const u16=(o,n)=>v.setUint16(o,n,true),u32=(o,n)=>v.setUint32(o,n,true);
 u32(0,0x04034b50);u16(4,20);u16(12,33);u32(14,crc);u32(18,data.length);u32(22,data.length);u16(26,name.length);
 bytes.set(name,30);bytes.set(data,30+name.length);
 u32(central,0x02014b50);u16(central+4,20);u16(central+6,20);u16(central+14,33);u32(central+16,crc);u32(central+20,data.length);u32(central+24,data.length);u16(central+28,name.length);bytes.set(name,central+46);
 u32(end,0x06054b50);u16(end+8,1);u16(end+10,1);u32(end+12,end-central);u32(end+16,central);
 return {name:'audit-sample.zip',mimeType:'application/zip',bytes};
}
