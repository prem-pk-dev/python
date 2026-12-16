import {createTextFixture} from './browser-file-discovery.mjs';
import {createBinaryFixture} from './browser-binary-fixtures.mjs';
import {createPdfFixture,createZipFixture} from './browser-document-fixtures.mjs';
import {createOfficeFixture} from './browser-office-fixtures.mjs';
import {createImageFixture} from './browser-image-fixtures.mjs';
import {createMp4Fixture} from './browser-video-fixtures.mjs';
export async function createAuditFixture(kind,{context}={}){
 kind=String(kind).toLowerCase();
 if(kind==='jpg')kind='jpeg';
 let f;
 switch(kind){
 case 'txt':case 'csv':f=createTextFixture(kind);break;
 case 'png':case 'wav':f=createBinaryFixture(kind);break;
 case 'pdf':f=createPdfFixture();break;
 case 'zip':f=createZipFixture();break;
 case 'docx':case 'xlsx':f=createOfficeFixture(kind);break;
 case 'jpeg':case 'webp':if(!context)return {status:'BLOCKED',reason:'Browser context required'};f=await createImageFixture(context,kind);break;
 case 'mp4':if(!context)return {status:'BLOCKED',reason:'Browser context required'};f=await createMp4Fixture(context);break;
 case 'mp3':return {status:'BLOCKED',reason:'Verified MP3 encoder not available'};
 default:return {status:'BLOCKED',reason:'Unsupported format'};
 }
 if(f.status==='BLOCKED')return f;
 if(!(f.bytes instanceof Uint8Array)||!f.bytes.length||f.bytes.length>1000000)return {status:'BLOCKED',reason:'Invalid fixture size'};
 return {...f,status:'GENERATED',validationStatus:'NOT_TESTED'};
}
