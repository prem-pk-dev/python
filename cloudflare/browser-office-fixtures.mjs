const enc=new TextEncoder();
function zip(entries){
 const parts=[],central=[];let offset=0;
 const crc=b=>{let c=-1;for(const x of b){c^=x;for(let i=0;i<8;i++)c=(c>>>1)^((c&1)?0xedb88320:0)}return (c^-1)>>>0};
 for(const [path,value] of Object.entries(entries)){
  const n=enc.encode(path),d=enc.encode(value),sum=crc(d);
  const a=new Uint8Array(30+n.length+d.length),v=new DataView(a.buffer);
  v.setUint32(0,0x04034b50,true);v.setUint16(4,20,true);v.setUint16(12,33,true);v.setUint32(14,sum,true);v.setUint32(18,d.length,true);v.setUint32(22,d.length,true);v.setUint16(26,n.length,true);a.set(n,30);a.set(d,30+n.length);
  const b=new Uint8Array(46+n.length),w=new DataView(b.buffer);
  w.setUint32(0,0x02014b50,true);w.setUint16(4,20,true);w.setUint16(6,20,true);w.setUint16(14,33,true);w.setUint32(16,sum,true);w.setUint32(20,d.length,true);w.setUint32(24,d.length,true);w.setUint16(28,n.length,true);w.setUint32(42,offset,true);b.set(n,46);
  parts.push(a);central.push(b);offset+=a.length;
 }
 const size=central.reduce((n,b)=>n+b.length,0),end=new Uint8Array(22),v=new DataView(end.buffer);
 v.setUint32(0,0x06054b50,true);v.setUint16(8,parts.length,true);v.setUint16(10,parts.length,true);v.setUint32(12,size,true);v.setUint32(16,offset,true);
 const out=new Uint8Array(offset+size+22);let p=0;for(const b of [...parts,...central,end]){out.set(b,p);p+=b.length}return out;
}
const rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships';
const relationships=body=>'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+body+'</Relationships>';
export function createOfficeFixture(kind){
 if(!['docx','xlsx'].includes(kind))throw Error('Unsupported office format');
 const word=kind==='docx',main=word?'word/document.xml':'xl/workbook.xml',type=word?'wordprocessingml.document':'spreadsheetml.sheet';
 const entries={
 '[Content_Types].xml':'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/'+main+'" ContentType="application/vnd.openxmlformats-officedocument.'+type+'.main+xml"/>'+ (word?'':'<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>')+'</Types>',
 '_rels/.rels':relationships('<Relationship Id="rId1" Type="'+rel+'/officeDocument" Target="'+main+'"/>')
 };
 if(word)entries[main]='<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Synthetic audit sample</w:t></w:r></w:p></w:body></w:document>';
 else{
 entries[main]='<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="'+rel+'"><sheets><sheet name="Sample" sheetId="1" r:id="rId1"/></sheets></workbook>';
 entries['xl/_rels/workbook.xml.rels']=relationships('<Relationship Id="rId1" Type="'+rel+'/worksheet" Target="worksheets/sheet1.xml"/>');
 entries['xl/worksheets/sheet1.xml']='<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="n"><v>42</v></c></row></sheetData></worksheet>';
 }
 return {name:'audit-sample.'+kind,mimeType:'application/vnd.openxmlformats-officedocument.'+type,bytes:zip(entries)};
}
