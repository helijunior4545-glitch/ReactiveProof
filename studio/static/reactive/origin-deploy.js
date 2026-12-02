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
function mount(win){
 const doc=win.document,el=doc.querySelector('#origin-deploy');if(!el)return;
 const get=id=>doc.querySelector('#origin-'+id),review=get('review'),send=get('send'),check=get('receipt'),status=get('status'),data=get('review-data'),reactorFund=get('reactor-fund'),destinationFund=get('destination-fund');
 let plan=null,wallet={},prepared=null,busy=false,uncertain=false,version=0,locked=null,bundle=null;
 const records=Object.create(null);
 const currentStage=()=>stageFor(records);
 const compatible=()=>key(plan)&&(!locked||key(plan)===locked.key)&&eq(plan.wallet,wallet.account)&&(!locked||eq(locked.account,wallet.account));
 const eligible=()=>currentStage()&&compatible()&&wallet.chain===CHAINS[currentStage()]&&!wallet.busy&&wallet.provider;
 const funds=()=>({reactor:reactorFund.value,destination:destinationFund.value});
 function paint(){
  const stage=currentStage(),record=stage&&records[stage];
  review.disabled=busy||!!record||uncertain||!eligible();
  send.disabled=busy||!prepared||!!record||uncertain||!eligible();
  check.disabled=busy||!record||uncertain||!eq(wallet.account,record.tx.from)||wallet.chain!==CHAINS[stage]||wallet.busy;
  send.textContent=stage?'Sign '+stage[0].toUpperCase()+stage.slice(1)+' deployment':'Contracts deployed';
  get('stage').textContent=stage?('Step '+(STAGES.indexOf(stage)+1)+' of 3 · '+NAMES[stage]):'3/3 contracts confirmed · activation pending';
  reactorFund.disabled=busy||!!records.reactor||uncertain;destinationFund.disabled=busy||!!records.destination||uncertain;
  for(const name of STAGES){const item=records[name];get(name+'-result').textContent=item?(item.address?'Confirmed: '+item.address:'Submitted; receipt pending')+' · Transaction: '+item.id:'Not deployed';}
 }
 function invalidate(){version++;prepared=null;data.hidden=true;if(!busy&&!uncertain&&!records[currentStage()])status.textContent=!currentStage()?'All three contracts confirmed by wallet provider. Not activated.':!compatible()?'Awaiting matching validated Signal plan and wallet.':'Select '+NAMES[currentStage()]+' and review deployment costs.';paint();}
 doc.addEventListener('reactive:plan',e=>{plan=e.detail;invalidate();});
 doc.addEventListener('reactive:wallet',e=>{wallet=e.detail;invalidate();});
 reactorFund.addEventListener('input',invalidate);destinationFund.addEventListener('input',invalidate);
 review.addEventListener('click',async()=>{
  if(!eligible()||busy||records[currentStage()]||uncertain)return;
  const stage=currentStage(),chain=CHAINS[stage],current=version,p=wallet.provider,signer=wallet.account,snapshot=structuredClone(plan),budget=funds();
  busy=true;prepared=null;data.hidden=true;paint();
  try{
   if(!bundle){const url=new URL(el.dataset.artifacts,win.location.href);if(url.origin!==win.location.origin)throw Error('Invalid artifact origin');const response=await win.fetch(url,{credentials:'same-origin',cache:'no-store',redirect:'error'});if(!response.ok)throw Error('Compiled artifacts unavailable');const candidate=await response.json();await win.ReactiveDeployment.verifyBundle(candidate);bundle=candidate;}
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
   requested=true;status.textContent='Awaiting wallet approval…';
   const id=await item.provider.request({method:'eth_sendTransaction',params:[{...item.tx,chainId:'0x'+item.chain.toString(16)}]});
   if(!hash(id))throw Error('Unknown transaction hash');
   locked=locked||{key:item.planKey,account:item.tx.from};
   records[item.stage]={tx:item.tx,id,address:null};
   status.textContent='Submitted — check receipt before proceeding.';
  }catch(e){if(requested&&Number(e?.code)!==4001){uncertain=true;status.textContent='Submission outcome unknown. Check wallet activity; do not retry.';}else status.textContent=Number(e?.code)===4001?'Signature rejected. Review again before retrying.':e.message||'Review again.';}finally{prepared=null;data.hidden=true;busy=false;paint();}
 });
 check.addEventListener('click',async()=>{
  const stage=currentStage(),record=stage&&records[stage];if(!record||busy||uncertain||check.disabled)return;
  const p=wallet.provider;busy=true;paint();
  try{const address=await receipt(p,record.tx,record.id,CHAINS[stage]);if(address){record.address=address;const next=currentStage();status.textContent=next?'Contract confirmed. Select '+NAMES[next]+' for the next review.':'All three creation receipts confirmed by wallet provider. Wiring and activation pending.';}else status.textContent='Transaction pending. Check receipt again.';}catch(e){status.textContent='Receipt not verified: '+(e.message||'RPC failure')+'. Do not resend.';}finally{busy=false;paint();}
 });paint();
}
return Object.freeze({context,estimate,receipt,stageFor,nextContext,key,mount});
});
