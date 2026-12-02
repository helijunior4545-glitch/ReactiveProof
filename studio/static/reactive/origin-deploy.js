/* Experimental sequential Signal deployment; no automatic broadcast or retry. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports){module.exports=api;return;}api.mount(root);})(globalThis,function(){
'use strict';
const CHAIN=84532, STAGES=Object.freeze(['origin','reactor','destination']), CHAINS=Object.freeze({origin:84532,reactor:5318007,destination:1301}), NAMES=Object.freeze({origin:'Base Sepolia',reactor:'Reactive Lasna',destination:'Unichain Sepolia'}),hex=v=>typeof v==='string'&&/^0x[0-9a-f]+$/i.test(v)&&v.length<=66,addr=v=>typeof v==='string'&&/^0x[0-9a-f]{40}$/i.test(v)&&!/^0x0{40}$/i.test(v),hash=v=>typeof v==='string'&&/^0x[0-9a-f]{64}$/i.test(v),eq=(a,b)=>typeof a==='string'&&typeof b==='string'&&a.toLowerCase()===b.toLowerCase();
function qty(v){if(!hex(v))throw Error('Invalid RPC quantity');return BigInt(v);}
async function context(provider,account,chain=CHAIN){if(!Object.values(CHAINS).includes(chain))throw Error('Unsupported chain');const accounts=await provider.request({method:'eth_accounts'});if(!addr(account)||!Array.isArray(accounts)||!eq(accounts[0],account)||qty(await provider.request({method:'eth_chainId'}))!==BigInt(chain))throw Error('Select the reviewed account and testnet');}
async function estimate(provider,tx,chain=CHAIN){await context(provider,tx.from,chain);const balance=qty(await provider.request({method:'eth_getBalance',params:[tx.from,'latest']}));if(balance===0n||balance<qty(tx.value))throw Error('Insufficient testnet balance');const gas=qty(await provider.request({method:'eth_estimateGas',params:[tx]})),price=qty(await provider.request({method:'eth_gasPrice'}));if(gas===0n||price===0n)throw Error('Invalid gas estimate');const cost=gas*price;if(balance<cost+qty(tx.value))throw Error('Insufficient testnet balance');await context(provider,tx.from,chain);return {gas:gas.toString(),gasPrice:price.toString(),estimatedFeeWei:cost.toString(),balanceWei:balance.toString()};}
async function receipt(provider,tx,id,chain=CHAIN){if(!hash(id))throw Error('Invalid transaction hash');await context(provider,tx.from,chain);const rec=await provider.request({method:'eth_getTransactionReceipt',params:[id]});if(rec===null)return null;if(!eq(rec.transactionHash,id)||!eq(rec.from,tx.from)||rec.to!==null||qty(rec.status)!==1n||!addr(rec.contractAddress))throw Error('Receipt failed or does not match deployment');const actual=await provider.request({method:'eth_getTransactionByHash',params:[id]});if(!actual||!eq(actual.hash,id)||!eq(actual.from,tx.from)||actual.to!==null||!eq(actual.input,tx.data)||qty(actual.value)!==qty(tx.value)||!hash(rec.blockHash)||!eq(actual.blockHash,rec.blockHash))throw Error('Transaction does not match reviewed creation');const code=await provider.request({method:'eth_getCode',params:[rec.contractAddress,'latest']});if(typeof code!=='string'||!/^0x(?:[a-f0-9]{2})+$/i.test(code)||/^0x(?:00)+$/i.test(code))throw Error('No deployed runtime code');await context(provider,tx.from,chain);return rec.contractAddress;}

function key(plan){return plan&&plan.schema==='reactiveproof.workflow.v1'&&plan.kind==='signal'&&addr(plan.wallet)&&!plan.token?JSON.stringify([plan.kind,plan.wallet.toLowerCase(),plan.minimum]):null;}
function stageFor(records){for(const stage of STAGES)if(!records[stage]?.address)return stage;return null;}
function nextContext(records,funds){return {origin:records.origin?.address,reactor:records.reactor?.address,reactorFund:funds.reactor,destinationFund:funds.destination};}
const STORAGE='reactiveproof.signal-deployment.v1';
function decodeJournal(raw){
 if(typeof raw!=='string'||raw.length>400000)throw Error('Invalid deployment journal');
 const j=JSON.parse(raw);
 if(!j||j.schema!==1||!j.locked||!addr(j.locked.account)||! /^[a-f0-9]{40}$/.test(j.commit)||typeof j.uncertain!=='boolean'||!j.records||typeof j.records!=='object'||Array.isArray(j.records))throw Error('Invalid deployment journal');
 const tuple=JSON.parse(j.locked.key);
 if(!Array.isArray(tuple)||tuple.length!==3||tuple[0]!=='signal'||!eq(tuple[1],j.locked.account)||typeof tuple[2]!=='string'||! /^(0|[1-9][0-9]{0,77})$/.test(tuple[2])||BigInt(tuple[2])>=2n**256n)throw Error('Invalid saved plan');
 const records=Object.create(null);let gap=false;
 for(const stage of STAGES){const item=j.records[stage];if(!item){gap=true;continue;}if(gap||!item.tx||!eq(item.tx.from,j.locked.account)||typeof item.tx.data!=='string'||!/^0x(?:[a-f0-9]{2})+$/i.test(item.tx.data)||item.tx.data.length>98306||!hex(item.tx.value)||!hash(item.id)||(item.address!==null&&!addr(item.address)))throw Error('Invalid saved transaction');records[stage]={tx:{from:item.tx.from,data:item.tx.data,value:item.tx.value},id:item.id,address:item.address};if(!item.address)gap=true;}
 if(Object.keys(j.records).some(k=>!STAGES.includes(k)))throw Error('Invalid saved stage');
 let pending=null;
 if(j.uncertain){const q=j.pending;if(!q||q.stage!==stageFor(records)||records[q.stage]||!q.tx||!eq(q.tx.from,j.locked.account)||typeof q.tx.data!=='string'||!/^0x(?:[a-f0-9]{2})+$/i.test(q.tx.data)||q.tx.data.length>98306||!hex(q.tx.value))throw Error('Invalid pending submission');pending={stage:q.stage,tx:{from:q.tx.from,data:q.tx.data,value:q.tx.value}};}
 else if(j.pending!==null)throw Error('Unexpected pending submission');
 return {schema:1,locked:{key:j.locked.key,account:j.locked.account},commit:j.commit,uncertain:j.uncertain,records,pending};
}
const ZERO='0x'+'00'.repeat(20),SYSTEM='0x'+'88'.repeat(20),PROXY='0x775c9b990ade401060b78d0e98684eef8d2466c1';
function wiringExpected(plan,records,stage){
 if(!key(plan)||stageFor(records)!==null)throw Error('All creation receipts required');
 if(stage==='origin')return {};
 if(stage==='reactor')return {'owner()':plan.wallet,'origin()':records.origin.address,'watchedUser()':plan.wallet,'threshold()':plan.minimum,'originChain()':'84532','destinationChain()':'1301','recipient()':ZERO,'systemAddress()':SYSTEM};
 if(stage==='destination')return {'reactor()':records.reactor.address,'proxy()':PROXY};
 throw Error('Invalid wiring stage');
}
async function verifyWiring(provider,bundle,plan,records,stage){
 const expected=wiringExpected(plan,records,stage),chain=CHAINS[stage],record=records[stage];
 if(!eq(await receipt(provider,record.tx,record.id,chain),record.address))throw Error('Creation receipt no longer matches');
 const name=stage==='reactor'?'Reactor':'Destination';
 for(const [signature,value] of Object.entries(expected)){
  const selector=bundle.getters?.[name]?.[signature];
  if(typeof selector!=='string'||!/^0x[a-f0-9]{8}$/.test(selector))throw Error('Missing getter selector');
  const actual=await provider.request({method:'eth_call',params:[{to:record.address,data:selector},'latest']});
  const word='0x'+(value.startsWith('0x')?value.slice(2).toLowerCase():BigInt(value).toString(16)).padStart(64,'0');
  if(!eq(actual,word))throw Error('Wiring mismatch: '+signature);
 }
 await context(provider,plan.wallet,chain);
 return true;
}
function mount(win){
 const doc=win.document,el=doc.querySelector('#origin-deploy');if(!el)return;
 const get=id=>doc.querySelector('#origin-'+id),review=get('review'),send=get('send'),check=get('receipt'),status=get('status'),data=get('review-data'),reactorFund=get('reactor-fund'),destinationFund=get('destination-fund');
 let plan=null,wallet={},prepared=null,busy=false,uncertain=false,version=0,locked=null,bundle=null,commit=null,pending=null,storageFault=false,storedRaw=null;
 const records=Object.create(null),savedAddresses=Object.create(null),wired=new Set();
 const wire=get('wire'),wireStatus=get('wire-status');
 const recover=get('recover'),recoverHash=get('recover-hash'),exportJournal=get('journal-export'),journalStatus=get('journal-status');
 function failStorage(){storageFault=true;journalStatus.textContent='Deployment storage unavailable or changed. Sending is blocked; preserve wallet activity and hashes.';}
 function persist(){
  if(storageFault)throw Error('Deployment storage blocked');
  try{
   if(win.localStorage.getItem(STORAGE)!==storedRaw)throw Error('Journal changed in another tab');
   const saved={schema:1,locked,commit,uncertain,records:Object.fromEntries(STAGES.filter(k=>records[k]).map(k=>[k,{...records[k],address:records[k].address||savedAddresses[k]||null}])),pending};
   const raw=JSON.stringify(saved);decodeJournal(raw);win.localStorage.setItem(STORAGE,raw);if(win.localStorage.getItem(STORAGE)!==raw)throw Error('Write verification failed');storedRaw=raw;journalStatus.textContent='Public deployment journal saved on this browser.';
  }catch(e){failStorage();throw Error('Could not save deployment journal');}
 }
 try{storedRaw=win.localStorage.getItem(STORAGE);if(storedRaw!==null){const saved=decodeJournal(storedRaw);locked=saved.locked;commit=saved.commit;uncertain=saved.uncertain;pending=saved.pending;for(const stage of STAGES){const item=saved.records[stage];if(item){savedAddresses[stage]=item.address;records[stage]={...item,address:null};}}journalStatus.textContent='Saved deployment found. Reconnect original wallet, preview the same rule and recheck receipts in order.';}}
 catch(e){failStorage();}
 win.addEventListener('storage',e=>{if(e.key===STORAGE||e.key===null){failStorage();invalidate();}});
 exportJournal.addEventListener('click',()=>{if(!storedRaw)return;const url=win.URL.createObjectURL(new Blob([storedRaw],{type:'application/json'}));const a=doc.createElement('a');a.href=url;a.download='reactiveproof-deployment-journal.json';a.click();win.setTimeout(()=>win.URL.revokeObjectURL(url),1000);});
 const currentStage=()=>stageFor(records);
 const compatible=()=>key(plan)&&(!locked||key(plan)===locked.key)&&eq(plan.wallet,wallet.account)&&(!locked||eq(locked.account,wallet.account));
 const eligible=()=>!storageFault&&currentStage()&&compatible()&&wallet.chain===CHAINS[currentStage()]&&!wallet.busy&&wallet.provider;
 const funds=()=>({reactor:reactorFund.value,destination:destinationFund.value});
 function paint(){
  const stage=currentStage(),record=stage&&records[stage];
  review.disabled=busy||!!record||uncertain||!eligible();
  send.disabled=busy||!prepared||!!record||uncertain||!eligible();
  check.disabled=busy||!record||storageFault||!eq(wallet.account,record.tx.from)||wallet.chain!==CHAINS[stage]||wallet.busy;
  recover.disabled=busy||storageFault||!uncertain||!pending||!compatible()||currentStage()!==pending.stage||wallet.chain!==CHAINS[pending.stage]||wallet.busy;
  recoverHash.disabled=recover.disabled;exportJournal.disabled=!storedRaw;
  const wireStage=STAGES.find(k=>CHAINS[k]===wallet.chain);
  wire.disabled=busy||storageFault||uncertain||!!stage||!compatible()||!wireStage||wallet.busy;
  if(storageFault)status.textContent='Storage safety lock: do not resend.';
  wireStatus.textContent=wired.size===3?'3/3 wiring checks passed through wallet provider. Not activated.':wired.size+'/3 networks checked. Select each testnet and verify wiring.';
  send.textContent=stage?'Sign '+stage[0].toUpperCase()+stage.slice(1)+' deployment':'Contracts deployed';
  get('stage').textContent=stage?('Step '+(STAGES.indexOf(stage)+1)+' of 3 · '+NAMES[stage]):'3/3 contracts confirmed · activation pending';
  reactorFund.disabled=busy||!!records.reactor||uncertain;destinationFund.disabled=busy||!!records.destination||uncertain;
  for(const name of STAGES){const item=records[name];get(name+'-result').textContent=item?(item.address?'Confirmed: '+item.address:'Submitted; receipt pending / recheck required')+' · Transaction: '+item.id:'Not deployed';}
 }
 function invalidate(){version++;prepared=null;data.hidden=true;if(!storageFault&&!busy&&!uncertain&&!records[currentStage()])status.textContent=!currentStage()?'All three contracts confirmed by wallet provider. Not activated.':!compatible()?'Awaiting matching validated Signal plan and wallet.':'Select '+NAMES[currentStage()]+' and review deployment costs.';paint();}
 doc.addEventListener('reactive:plan',e=>{if(key(plan)!==key(e.detail))wired.clear();plan=e.detail;invalidate();});
 doc.addEventListener('reactive:wallet',e=>{if(wallet.account!==e.detail.account||wallet.provider!==e.detail.provider)wired.clear();wallet=e.detail;invalidate();});
 reactorFund.addEventListener('input',invalidate);destinationFund.addEventListener('input',invalidate);
 review.addEventListener('click',async()=>{
  if(!eligible()||busy||records[currentStage()]||uncertain)return;
  const stage=currentStage(),chain=CHAINS[stage],current=version,p=wallet.provider,signer=wallet.account,snapshot=structuredClone(plan),budget=funds();
  busy=true;prepared=null;data.hidden=true;paint();
  try{
   if(!bundle){const url=new URL(el.dataset.artifacts,win.location.href);if(url.origin!==win.location.origin)throw Error('Invalid artifact origin');const response=await win.fetch(url,{credentials:'same-origin',cache:'no-store',redirect:'error'});if(!response.ok)throw Error('Compiled artifacts unavailable');const candidate=await response.json();await win.ReactiveDeployment.verifyBundle(candidate);if(commit&&candidate.commit!==commit)throw Error('Source version changed; use original release to continue');bundle=candidate;}
   const result=win.ReactiveDeployment.prepare(bundle,snapshot,stage,signer,nextContext(records,budget)),tx=result.transaction;
   if(result.chainId!==chain)throw Error('Unexpected chain');
   const fees=await estimate(p,tx,chain);
   if(current!==version||!eligible())throw Error('Plan or wallet changed; review again');
   prepared={tx,fees,stage,chain,provider:p,version:current,planKey:key(snapshot)};
   data.textContent=JSON.stringify({network:NAMES[stage],chainId:chain,contract:result.contract,from:tx.from,valueWei:qty(tx.value).toString(),sourceCommit:bundle.commit,watchedWallet:snapshot.wallet,threshold:snapshot.minimum,...nextContext(records,budget),...fees},null,2);data.hidden=false;
   status.textContent='Review the estimate and explicitly sign in your wallet.';
  }catch(e){status.textContent=e.message||'Review failed';}finally{busy=false;paint();}
 });
 send.addEventListener('click',async()=>{
  if(!prepared||!eligible()||busy||records[currentStage()]||uncertain)return;
  const item=prepared;busy=true;paint();let requested=false;
  try{
   const fees=await estimate(item.provider,item.tx,item.chain);
   if(item.version!==version||!eligible()||wallet.provider!==item.provider||item.stage!==currentStage())throw Error('Plan or wallet changed; review again');
   if(fees.gas!==item.fees.gas||fees.gasPrice!==item.fees.gasPrice)throw Error('Fee changed; review again');
   await context(item.provider,item.tx.from,item.chain);
   if(item.version!==version||!eligible())throw Error('Plan or wallet changed; review again');
   locked=locked||{key:item.planKey,account:item.tx.from};commit=bundle.commit;pending={stage:item.stage,tx:item.tx};uncertain=true;
   persist(); // Write-ahead marker: reload during approval must never allow a duplicate send.
   requested=true;status.textContent='Awaiting wallet approval…';
   const id=await item.provider.request({method:'eth_sendTransaction',params:[{...item.tx,chainId:'0x'+item.chain.toString(16)}]});
   if(!hash(id))throw Error('Unknown transaction hash');
   records[item.stage]={tx:item.tx,id,address:null};pending=null;uncertain=false;persist();
   status.textContent='Submitted — check receipt before proceeding.';
  }catch(e){if(requested&&Number(e?.code)!==4001){uncertain=true;status.textContent='Submission outcome unknown. Check wallet activity; do not retry.';}else if(requested&&Number(e?.code)===4001){pending=null;uncertain=false;try{persist();status.textContent='Signature rejected. Review again before retrying.';}catch(error){failStorage();}}else status.textContent=e.message||'Review again.';}finally{prepared=null;data.hidden=true;busy=false;paint();}
 });
 check.addEventListener('click',async()=>{
  const stage=currentStage(),record=stage&&records[stage];if(!record||busy||check.disabled)return;
  const p=wallet.provider;busy=true;paint();
  try{const address=await receipt(p,record.tx,record.id,CHAINS[stage]);if(address){if(savedAddresses[stage]&&!eq(savedAddresses[stage],address))throw Error('Saved address differs from receipt');record.address=address;persist();const next=currentStage();status.textContent=next?'Contract confirmed. Select '+NAMES[next]+' for the next review.':'All three creation receipts confirmed by wallet provider. Wiring and activation pending.';}else status.textContent='Transaction pending. Check receipt again.';}catch(e){status.textContent='Receipt not verified: '+(e.message||'RPC failure')+'. Do not resend.';}finally{busy=false;paint();}
 });
 recover.addEventListener('click',async()=>{
  if(recover.disabled)return;const id=recoverHash.value.trim(),item=pending,p=wallet.provider;
  if(!hash(id)){status.textContent='Enter the public transaction hash from wallet activity.';return;}
  busy=true;paint();try{
   const address=await receipt(p,item.tx,id,CHAINS[item.stage]);if(!address){status.textContent='Receipt pending; recovery remains locked.';return;}
   records[item.stage]={tx:item.tx,id,address};pending=null;uncertain=false;persist();status.textContent='Recovered matching creation receipt. Review the next stage.';
  }catch(e){status.textContent='Recovery not verified. Do not resend.';}finally{busy=false;paint();}
 });
 wire.addEventListener('click',async()=>{
  if(wire.disabled)return;const stage=STAGES.find(k=>CHAINS[k]===wallet.chain),current=version,p=wallet.provider,snapshot=structuredClone(plan);
  busy=true;wired.delete(stage);paint();
  try{
   if(!bundle){const url=new URL(el.dataset.artifacts,win.location.href);if(url.origin!==win.location.origin)throw Error('Invalid artifact origin');const response=await win.fetch(url,{credentials:'same-origin',cache:'no-store',redirect:'error'});if(!response.ok)throw Error('Compiled artifacts unavailable');const candidate=await response.json();await win.ReactiveDeployment.verifyBundle(candidate);if(candidate.commit!==commit)throw Error('Source version changed; use original release');bundle=candidate;}
   const budget={reactor:qty(records.reactor.tx.value).toString(),destination:qty(records.destination.tx.value).toString()};
   for(const name of STAGES){const expected=win.ReactiveDeployment.prepare(bundle,snapshot,name,snapshot.wallet,nextContext(records,budget)).transaction;const actual=records[name].tx;if(!eq(expected.from,actual.from)||!eq(expected.data,actual.data)||qty(expected.value)!==qty(actual.value))throw Error('Saved creation differs from compiled plan');}
   await verifyWiring(p,bundle,snapshot,records,stage);
   if(current!==version||storageFault)throw Error('Wallet or plan changed; verify again');
   wired.add(stage);status.textContent='Wiring checked on '+NAMES[stage]+'. Activation remains disabled.';
  }catch(e){status.textContent=e.message||'Wiring verification failed';}finally{busy=false;paint();}
 });paint();
}
return Object.freeze({context,estimate,receipt,stageFor,nextContext,key,decodeJournal,wiringExpected,verifyWiring,mount});
});
