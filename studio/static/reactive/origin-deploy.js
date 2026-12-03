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
 let activation=null;
 if(j.activation!=null){const a=j.activation;if(j.uncertain||stageFor(records)!==null||!a||!['unknown','submitted','confirmed'].includes(a.state)||!a.tx||!eq(a.tx.from,j.locked.account)||!eq(a.tx.to,records.reactor.address)||a.tx.value!=='0x0'||!/^0x[a-f0-9]{72}$/.test(a.tx.data)||!eq(a.tx.data.slice(-64),'0'.repeat(24)+records.destination.address.slice(2))||(a.state==='unknown'?a.id!==null:!hash(a.id)))throw Error('Invalid activation journal');activation={state:a.state,id:a.id,tx:{from:a.tx.from,to:a.tx.to,value:a.tx.value,data:a.tx.data}};}
 let signal=null;
 if(j.signal!=null){const s=j.signal;if(activation?.state!=='confirmed'||!['unknown','submitted','confirmed'].includes(s.state)||!s.tx||!eq(s.tx.from,j.locked.account)||!eq(s.tx.to,records.origin.address)||s.tx.value!=='0x0'||!/^0x[a-f0-9]{72}$/.test(s.tx.data)||(s.state==='unknown'?s.id!==null:!hash(s.id)))throw Error('Invalid Signal journal');signal={state:s.state,id:s.id,tx:{from:s.tx.from,to:s.tx.to,value:s.tx.value,data:s.tx.data}};}
 return {schema:1,locked:{key:j.locked.key,account:j.locked.account},commit:j.commit,uncertain:j.uncertain,records,pending,activation,signal};
}
const ZERO='0x'+'00'.repeat(20),SYSTEM='0x'+'88'.repeat(20),PROXY='0x775c9b990ade401060b78d0e98684eef8d2466c1';
function wiringExpected(plan,records,stage,activated=false){
 if(!key(plan)||stageFor(records)!==null)throw Error('All creation receipts required');
 if(stage==='origin')return {};
 if(stage==='reactor')return {'owner()':plan.wallet,'origin()':records.origin.address,'watchedUser()':plan.wallet,'threshold()':plan.minimum,'originChain()':'84532','destinationChain()':'1301','recipient()':activated?records.destination.address:ZERO,'systemAddress()':SYSTEM};
 if(stage==='destination')return {'reactor()':records.reactor.address,'proxy()':PROXY};
 throw Error('Invalid wiring stage');
}
async function verifyWiring(provider,bundle,plan,records,stage,activated=false){
 const expected=wiringExpected(plan,records,stage,activated),chain=CHAINS[stage],record=records[stage];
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
function activationTx(bundle,plan,records){
 if(!key(plan)||stageFor(records)!==null)throw Error('All creation receipts required');
 const selector=bundle.actions?.activate;
 if(typeof selector!=='string'||!/^0x[a-f0-9]{8}$/.test(selector)||!addr(records.reactor.address)||!addr(records.destination.address))throw Error('Invalid activation inputs');
 return {from:plan.wallet.toLowerCase(),to:records.reactor.address.toLowerCase(),value:'0x0',data:selector+records.destination.address.slice(2).toLowerCase().padStart(64,'0')};
}
async function activationReceipt(provider,bundle,plan,records,tx,id){
 const expected=activationTx(bundle,plan,records);
 if(!hash(id)||!Object.keys(expected).every(k=>eq(expected[k],tx[k])))throw Error('Invalid activation transaction');
 await context(provider,tx.from,CHAINS.reactor);
 const rec=await provider.request({method:'eth_getTransactionReceipt',params:[id]});if(rec===null)return false;
 if(!eq(rec.transactionHash,id)||!eq(rec.from,tx.from)||!eq(rec.to,tx.to)||qty(rec.status)!==1n||!hash(rec.blockHash))throw Error('Activation receipt mismatch');
 const actual=await provider.request({method:'eth_getTransactionByHash',params:[id]});
 if(!actual||!eq(actual.hash,id)||!eq(actual.from,tx.from)||!eq(actual.to,tx.to)||!eq(actual.input,tx.data)||qty(actual.value)!==0n||!eq(actual.blockHash,rec.blockHash))throw Error('Activation transaction mismatch');
 await verifyWiring(provider,bundle,plan,records,'reactor',true);
 return true;
}
function signalTx(bundle,plan,records,value){
 if(!key(plan)||stageFor(records)!==null||!addr(records.origin.address))throw Error('All creation receipts required');
 if(typeof value!=='string'||! /^(0|[1-9][0-9]{0,77})$/.test(value)||BigInt(value)>=2n**256n||BigInt(value)<BigInt(plan.minimum))throw Error('Enter qualifying uint256 Signal value');
 const selector=bundle.actions?.publish;if(typeof selector!=='string'||!/^0x[a-f0-9]{8}$/.test(selector))throw Error('Missing publish selector');
 return {from:plan.wallet.toLowerCase(),to:records.origin.address.toLowerCase(),value:'0x0',data:selector+BigInt(value).toString(16).padStart(64,'0')};
}
async function signalReceipt(provider,bundle,plan,records,tx,id){
 const amount=qty('0x'+tx.data.slice(-64)).toString(),expected=signalTx(bundle,plan,records,amount);
 if(!hash(id)||!Object.keys(expected).every(k=>eq(expected[k],tx[k])))throw Error('Invalid Signal transaction');
 await context(provider,tx.from,CHAINS.origin);
 const rec=await provider.request({method:'eth_getTransactionReceipt',params:[id]});if(rec===null)return null;
 if(!eq(rec.transactionHash,id)||!eq(rec.from,tx.from)||!eq(rec.to,tx.to)||qty(rec.status)!==1n||!hash(rec.blockHash))throw Error('Signal receipt mismatch');
 const actual=await provider.request({method:'eth_getTransactionByHash',params:[id]});
 if(!actual||!eq(actual.hash,id)||!eq(actual.from,tx.from)||!eq(actual.to,tx.to)||!eq(actual.input,tx.data)||qty(actual.value)!==0n||!eq(actual.blockHash,rec.blockHash))throw Error('Signal transaction mismatch');
 const topic=bundle.events?.signal;if(!hash(topic)||!Array.isArray(rec.logs))throw Error('Missing Signal event definition');
 const logs=rec.logs.filter(l=>eq(l.address,tx.to)&&Array.isArray(l.topics)&&l.topics.length===3&&eq(l.topics[0],topic)&&eq(l.topics[1],'0x'+'0'.repeat(24)+tx.from.slice(2))&&hash(l.topics[2])&&qty(l.topics[2])>0n&&eq(l.data,'0x'+tx.data.slice(-64))&&eq(l.transactionHash,id)&&eq(l.blockHash,rec.blockHash)&&l.removed!==true);
 if(logs.length!==1)throw Error('Missing or ambiguous Signal event');
 await context(provider,tx.from,CHAINS.origin);
 return {kind:'signal',origin:id,log_index:qty(logs[0].logIndex).toString(),origin_contract:records.origin.address,wallet:plan.wallet,minimum:plan.minimum,reaction_contract:records.reactor.address,destination_contract:records.destination.address,value:amount};
}
function mount(win){
 const doc=win.document,el=doc.querySelector('#origin-deploy');if(!el)return;
 const get=id=>doc.querySelector('#origin-'+id),review=get('review'),send=get('send'),check=get('receipt'),status=get('status'),data=get('review-data'),reactorFund=get('reactor-fund'),destinationFund=get('destination-fund');
 let plan=null,wallet={},prepared=null,busy=false,uncertain=false,version=0,locked=null,bundle=null,commit=null,pending=null,storageFault=false,storedRaw=null;
 const records=Object.create(null),savedAddresses=Object.create(null),wired=new Set();
 const wire=get('wire'),wireStatus=get('wire-status'),activateReview=get('activate-review'),activateSend=get('activate-send'),activateCheck=get('activate-check'),activateHash=get('activate-hash'),activateStatus=get('activate-status');
 let activation=null,activationPrepared=null,activationVerified=false,signal=null,signalPrepared=null,signalEvidence=null;
 let activationWaitingForWallet=false;
 const signalReview=get('signal-review'),signalSend=get('signal-send'),signalCheck=get('signal-check'),signalHash=get('signal-hash'),signalValue=get('signal-value'),signalStatus=get('signal-status'),signalExport=get('signal-export'),signalTrace=get('signal-trace');
 const recover=get('recover'),recoverHash=get('recover-hash'),exportJournal=get('journal-export'),journalStatus=get('journal-status');
 function failStorage(){storageFault=true;journalStatus.textContent='Deployment storage unavailable or changed. Sending is blocked; preserve wallet activity and hashes.';}
 function persist(){
  if(storageFault)throw Error('Deployment storage blocked');
  try{
   if(win.localStorage.getItem(STORAGE)!==storedRaw)throw Error('Journal changed in another tab');
   const saved={schema:1,locked,commit,uncertain,records:Object.fromEntries(STAGES.filter(k=>records[k]).map(k=>[k,{...records[k],address:records[k].address||savedAddresses[k]||null}])),pending,activation,signal};
   const raw=JSON.stringify(saved);decodeJournal(raw);win.localStorage.setItem(STORAGE,raw);if(win.localStorage.getItem(STORAGE)!==raw)throw Error('Write verification failed');storedRaw=raw;journalStatus.textContent='Public deployment journal saved on this browser.';
  }catch(e){failStorage();throw Error('Could not save deployment journal');}
 }
 try{storedRaw=win.localStorage.getItem(STORAGE);if(storedRaw!==null){const saved=decodeJournal(storedRaw);locked=saved.locked;commit=saved.commit;uncertain=saved.uncertain;pending=saved.pending;activation=saved.activation;signal=saved.signal;for(const stage of STAGES){const item=saved.records[stage];if(item){savedAddresses[stage]=item.address;records[stage]={...item,address:null};}}journalStatus.textContent='Saved deployment found. Reconnect original wallet, preview the same rule and recheck receipts in order.';}}
 catch(e){failStorage();}
 win.addEventListener('storage',e=>{if(e.key===STORAGE||e.key===null){failStorage();invalidate();}});
 exportJournal.addEventListener('click',()=>{if(!storedRaw)return;const url=win.URL.createObjectURL(new Blob([storedRaw],{type:'application/json'}));const a=doc.createElement('a');a.href=url;a.download='reactiveproof-deployment-journal.json';a.click();win.setTimeout(()=>win.URL.revokeObjectURL(url),1000);});
 const currentStage=()=>stageFor(records);
 const compatible=()=>key(plan)&&(!locked||key(plan)===locked.key)&&eq(plan.wallet,wallet.account)&&(!locked||eq(locked.account,wallet.account));
 const eligible=()=>!storageFault&&currentStage()&&compatible()&&wallet.chain===CHAINS[currentStage()]&&!wallet.busy&&wallet.provider;
 const canActivate=()=>!storageFault&&!uncertain&&!currentStage()&&compatible()&&wallet.chain===CHAINS.reactor&&!wallet.busy&&wallet.provider;
 const canSignal=()=>!storageFault&&!uncertain&&!currentStage()&&compatible()&&wallet.chain===CHAINS.origin&&!wallet.busy&&wallet.provider&&activationVerified&&activation?.state==='confirmed';
 const funds=()=>({reactor:reactorFund.value,destination:destinationFund.value});
 function paint(){
  const stage=currentStage(),record=stage&&records[stage];
  review.disabled=busy||!!record||uncertain||!eligible();
  send.disabled=busy||!prepared||!!record||uncertain||!eligible();
  check.disabled=busy||!record||storageFault||!eq(wallet.account,record.tx.from)||wallet.chain!==CHAINS[stage]||wallet.busy;
  recover.disabled=busy||storageFault||!uncertain||!pending||!compatible()||currentStage()!==pending.stage||wallet.chain!==CHAINS[pending.stage]||wallet.busy;
  recoverHash.disabled=recover.disabled;exportJournal.disabled=!storedRaw;
  const wireStage=STAGES.find(k=>CHAINS[k]===wallet.chain);
  wire.disabled=busy||storageFault||uncertain||!!activation||!!stage||!compatible()||!wireStage||wallet.busy;
  activateReview.disabled=busy||!canActivate()||!!activation||wired.size!==3;
  activateSend.disabled=activateReview.disabled||!activationPrepared;
  activateCheck.disabled=busy||!canActivate()||!activation;
  activateHash.disabled=activateCheck.disabled||activation?.state!=='unknown';
  activateSend.textContent=activationWaitingForWallet?'Confirm in wallet…':activationVerified?'Activation verified':activation?.state==='submitted'?'Awaiting receipt verification':'Sign activation on Lasna';
  activateStatus.dataset.state=activationVerified?'confirmed':activationWaitingForWallet||activation?.state==='submitted'?'pending':activation?.state==='unknown'?'recovery':'idle';
  const activationMessage=activationWaitingForWallet?'Open your wallet to review the request.':activationVerified?'Activation receipt and recipient verified. Check execution evidence for callback delivery.':activation?(activation.state==='unknown'?'Unknown submission: recover with wallet transaction hash.':'Activation hash: '+activation.id+' · verify the receipt on Lasna.'):'Activation requires three wiring checks on the original plan.';
  if(activateStatus.textContent!==activationMessage)activateStatus.textContent=activationMessage;
  signalReview.disabled=busy||!canSignal()||!!signal;
  signalSend.disabled=signalReview.disabled||!signalPrepared;
  signalCheck.disabled=busy||!canSignal()||!signal;
  signalHash.disabled=signalCheck.disabled||signal?.state!=='unknown';
  signalValue.disabled=busy||!!signal;
  signalExport.disabled=!signalEvidence||storageFault;
  signalTrace.disabled=signalExport.disabled||!doc.querySelector('#trace-discovery');
  signalStatus.textContent=signalEvidence?'Origin event verified · reaction and callback not yet verified.':signal?(signal.state==='unknown'?'Unknown Signal submission. Recover with wallet hash.':'Signal hash: '+signal.id+' · verify origin receipt'):'Requires verified activation and Base Sepolia.';
  if(storageFault)status.textContent='Storage safety lock: do not resend.';
  wireStatus.textContent=wired.size===3?'3/3 pre-activation wiring checks passed through wallet provider.':wired.size+'/3 networks checked. Select each testnet and verify wiring.';
  send.textContent=stage?'Sign '+stage[0].toUpperCase()+stage.slice(1)+' deployment':'Contracts deployed';
  get('stage').textContent=stage?('Step '+(STAGES.indexOf(stage)+1)+' of 3 · '+NAMES[stage]):'3/3 contracts confirmed · activation pending';
  reactorFund.disabled=busy||!!records.reactor||uncertain;destinationFund.disabled=busy||!!records.destination||uncertain;
  for(const name of STAGES){const item=records[name];get(name+'-result').textContent=item?(item.address?'Confirmed: '+item.address:'Submitted; receipt pending / recheck required')+' · Transaction: '+item.id:'Not deployed';}
 }
 function invalidate(){version++;prepared=null;activationPrepared=null;signalPrepared=null;data.hidden=true;if(!storageFault&&!busy&&!uncertain&&!records[currentStage()])status.textContent=!currentStage()?'All three contracts confirmed by wallet provider. Not activated.':!compatible()?'Awaiting matching validated Signal plan and wallet.':'Select '+NAMES[currentStage()]+' and review deployment costs.';paint();}
 doc.addEventListener('reactive:plan',e=>{if(key(plan)!==key(e.detail)){wired.clear();activationVerified=false;signalEvidence=null;}plan=e.detail;invalidate();});
 doc.addEventListener('reactive:wallet',e=>{if(wallet.account!==e.detail.account||wallet.provider!==e.detail.provider){wired.clear();activationVerified=false;signalEvidence=null;}wallet=e.detail;invalidate();});
 signalValue.addEventListener('input',invalidate);reactorFund.addEventListener('input',invalidate);destinationFund.addEventListener('input',invalidate);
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
   wired.add(stage);status.textContent='Wiring checked on '+NAMES[stage]+'. Activation requires separate approval.';
  }catch(e){status.textContent=e.message||'Wiring verification failed';}finally{busy=false;paint();}
 });
 async function loadActivationBundle(){
  if(bundle)return bundle;
  const url=new URL(el.dataset.artifacts,win.location.href);if(url.origin!==win.location.origin)throw Error('Invalid artifact origin');
  const response=await win.fetch(url,{credentials:'same-origin',cache:'no-store',redirect:'error'});if(!response.ok)throw Error('Compiled artifacts unavailable');
  const candidate=await response.json();await win.ReactiveDeployment.verifyBundle(candidate);if(candidate.commit!==commit)throw Error('Source version changed; use original release');bundle=candidate;return bundle;
 }
 activateReview.addEventListener('click',async()=>{
  if(activateReview.disabled)return;const current=version,p=wallet.provider,snapshot=structuredClone(plan);busy=true;activationPrepared=null;paint();
  try{const b=await loadActivationBundle(),tx=activationTx(b,snapshot,records);await verifyWiring(p,b,snapshot,records,'reactor');const fees=await estimate(p,tx,CHAINS.reactor);if(current!==version||!canActivate()||wired.size!==3)throw Error('Context changed');activationPrepared={tx,fees,current,p,snapshot};data.textContent=JSON.stringify({action:'activate(address)',chainId:CHAINS.reactor,destination:records.destination.address,...tx,...fees},null,2);data.hidden=false;status.textContent='Review activation transaction and explicitly approve in wallet.';}
  catch(e){status.textContent=e.message||'Activation review failed';}finally{busy=false;paint();}
 });
 activateSend.addEventListener('click',async()=>{
  if(activateSend.disabled)return;const item=activationPrepared;busy=true;paint();let requested=false;
  try{await verifyWiring(item.p,bundle,item.snapshot,records,'reactor');const fees=await estimate(item.p,item.tx,CHAINS.reactor);if(fees.gas!==item.fees.gas||fees.gasPrice!==item.fees.gasPrice)throw Error('Fee changed; review again');await context(item.p,item.tx.from,CHAINS.reactor);if(item.current!==version||!canActivate()||wired.size!==3||wallet.provider!==item.p)throw Error('Context changed');
   activation={state:'unknown',id:null,tx:item.tx};persist();requested=true;activationWaitingForWallet=true;paint();
   const id=await item.p.request({method:'eth_sendTransaction',params:[{...item.tx,chainId:'0x'+CHAINS.reactor.toString(16)}]});
   if(!hash(id))throw Error('Unknown activation hash');activation={state:'submitted',id,tx:item.tx};persist();status.textContent='Activation submitted; verify receipt.';
  }catch(e){if(requested&&Number(e?.code)===4001){activation=null;try{persist();status.textContent='Activation rejected by wallet.';}catch(error){failStorage();}}else status.textContent=requested?'Activation outcome uncertain; do not resend.':e.message||'Activation blocked';}
  finally{activationWaitingForWallet=false;activationPrepared=null;data.hidden=true;busy=false;paint();}
 });
 activateCheck.addEventListener('click',async()=>{
  if(activateCheck.disabled)return;const item=activation,id=item.id||activateHash.value.trim(),p=wallet.provider,snapshot=structuredClone(plan),current=version;
  if(!hash(id)){status.textContent='Enter public activation transaction hash.';return;}busy=true;activationVerified=false;paint();
  try{const b=await loadActivationBundle();if(!await activationReceipt(p,b,snapshot,records,item.tx,id)){status.textContent='Activation receipt pending.';return;}if(current!==version||storageFault)throw Error('Context changed');activation={state:'confirmed',id,tx:item.tx};persist();activationVerified=true;status.textContent='Activation receipt and recipient confirmed. Real callback still required.';}
  catch(e){status.textContent=e.message||'Activation not verified';}finally{busy=false;paint();}
 });
 signalReview.addEventListener('click',async()=>{
  if(signalReview.disabled)return;const current=version,p=wallet.provider,snapshot=structuredClone(plan),value=signalValue.value;busy=true;signalPrepared=null;paint();
  try{const b=await loadActivationBundle(),tx=signalTx(b,snapshot,records,value);await verifyWiring(p,b,snapshot,records,'origin');const fees=await estimate(p,tx,CHAINS.origin);if(current!==version||!canSignal())throw Error('Context changed');signalPrepared={tx,fees,current,p,snapshot};data.textContent=JSON.stringify({action:'publish(uint256)',chainId:CHAINS.origin,signalValue:value,...tx,...fees},null,2);data.hidden=false;status.textContent='Review Signal transaction before wallet approval.';}
  catch(e){status.textContent=e.message||'Signal review failed';}finally{busy=false;paint();}
 });
 signalSend.addEventListener('click',async()=>{
  if(signalSend.disabled)return;const item=signalPrepared;busy=true;paint();let requested=false;
  try{await verifyWiring(item.p,bundle,item.snapshot,records,'origin');const fees=await estimate(item.p,item.tx,CHAINS.origin);if(fees.gas!==item.fees.gas||fees.gasPrice!==item.fees.gasPrice)throw Error('Fee changed; review again');await context(item.p,item.tx.from,CHAINS.origin);if(item.current!==version||!canSignal()||wallet.provider!==item.p)throw Error('Context changed');
   signal={state:'unknown',id:null,tx:item.tx};persist();requested=true;
   const id=await item.p.request({method:'eth_sendTransaction',params:[{...item.tx,chainId:'0x'+CHAINS.origin.toString(16)}]});
   if(!hash(id))throw Error('Unknown Signal hash');signal={state:'submitted',id,tx:item.tx};persist();status.textContent='Signal submitted; verify origin receipt.';
  }catch(e){if(requested&&Number(e?.code)===4001){signal=null;try{persist();status.textContent='Signal rejected by wallet.';}catch(error){failStorage();}}else status.textContent=requested?'Signal outcome uncertain; do not resend.':e.message||'Signal blocked';}
  finally{signalPrepared=null;data.hidden=true;busy=false;paint();}
 });
 signalCheck.addEventListener('click',async()=>{
  if(signalCheck.disabled)return;const item=signal,id=item.id||signalHash.value.trim(),p=wallet.provider,snapshot=structuredClone(plan),current=version;
  if(!hash(id)){status.textContent='Enter public Signal hash.';return;}busy=true;signalEvidence=null;paint();
  try{const b=await loadActivationBundle(),evidence=await signalReceipt(p,b,snapshot,records,item.tx,id);if(!evidence){status.textContent='Signal receipt pending.';return;}if(current!==version||storageFault)throw Error('Context changed');signal={state:'confirmed',id,tx:item.tx};persist();signalEvidence=evidence;status.textContent='Origin event verified. Discover the reaction and callback separately.';}
  catch(e){status.textContent=e.message||'Signal not verified';}finally{busy=false;paint();}
 });
 signalExport.addEventListener('click',()=>{if(signalExport.disabled)return;const url=win.URL.createObjectURL(new Blob([JSON.stringify({schema:'reactiveproof.origin-handoff.v1',origin_verified:true,callback_verified:false,...signalEvidence},null,2)],{type:'application/json'}));const a=doc.createElement('a');a.href=url;a.download='reactiveproof-origin-handoff.json';a.click();win.setTimeout(()=>win.URL.revokeObjectURL(url),1000);});
 signalTrace.addEventListener('click',()=>{if(signalTrace.disabled)return;const form=doc.querySelector('#trace-discovery');if(!form||form.querySelector('[type=submit]').disabled)return;for(const [k,v] of Object.entries(signalEvidence)){if(form.elements[k])form.elements[k].value=v;}for(const k of ['reaction_end','destination_end'])form.elements[k].value='';form.dispatchEvent(new Event('input'));doc.querySelector('.wb-tabs [data-wb-link="evidence"]').click();});
 paint();
}
return Object.freeze({context,estimate,receipt,stageFor,nextContext,key,decodeJournal,wiringExpected,verifyWiring,activationTx,activationReceipt,signalTx,signalReceipt,mount});
});
