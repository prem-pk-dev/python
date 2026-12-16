// Only approved UI contracts; arbitrary discovered controls are not safe to click.
export async function verifyUiContract(page,contract,{authorized=false,signal}={}){
 if(!authorized||signal?.aborted)return {status:'BLOCKED'};
 const {selector,expectedSelector,expectedState}=contract??{};
 if(typeof selector!=='string'||selector.length>500||typeof expectedSelector!=='string'||expectedSelector.length>500||!['visible','hidden'].includes(expectedState))return {status:'BLOCKED',reason:'Invalid contract'};
 try{
  const control=page.locator(selector),expected=page.locator(expectedSelector);
  if(await control.count()!==1||await expected.count()!==1)return {status:'BLOCKED',reason:'Ambiguous control or assertion'};
  const before=await expected.isVisible();
  if(before===(expectedState==='visible'))return {status:'NOT_TESTED',reason:'Expected state already present'};
  await control.click({trial:true,timeout:2000});
  if(signal?.aborted)return {status:'INCOMPLETE'};
  await control.click({timeout:2000});
  if(signal?.aborted)return {status:'INCOMPLETE'};
  try{await expected.waitFor({state:expectedState,timeout:3000})}
  catch(e){return {status:e?.name==='TimeoutError'?'FAIL':'INCOMPLETE',reason:'Expected UI transition not observed'}}
  return {status:'PASS',scope:'Configured UI transition only',businessStatus:'NOT_TESTED'};
 }catch{return {status:'INCOMPLETE',reason:'Interaction could not be verified'}}
}
