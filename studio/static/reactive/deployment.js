/* V9.2: pure, offline transaction construction. No provider or signing calls. */
(function(root,factory){
 const api=factory();
 if(typeof module==='object'&&module.exports)module.exports=api;
 else Object.defineProperty(root,'ReactiveDeployment',{value:api,writable:false,configurable:false});
})(typeof globalThis!=='undefined'?globalThis:this,function(){
 'use strict';
 const CHAINS=Object.freeze({origin:84532,reactor:5318007,destination:1301});
 const PROXY='0x775c9b990ade401060b78d0e98684eef8d2466c1';
 const TYPES=Object.freeze({Origin:[],Reactor:['uint256','address','uint256','address','uint256'],TransferReactor:['uint256','address','uint256','address','uint256','bool'],Destination:['address','address']});
 const MAX=2n**256n-1n;
 function address(v){if(typeof v!=='string'||!/^0x[0-9a-fA-F]{40}$/.test(v)||/^0x0{40}$/i.test(v))throw Error('Invalid nonzero address');return v.toLowerCase();}
 function amount(v){if(typeof v!=='string'||! /^(0|[1-9][0-9]{0,77})$/.test(v)||BigInt(v)>MAX)throw Error('Invalid uint256');return BigInt(v);}
 function word(type,v){if(type==='address')return address(v).slice(2).padStart(64,'0');if(type==='uint256')return amount(v).toString(16).padStart(64,'0');if(type==='bool'&&typeof v==='boolean')return (v?'1':'0').padStart(64,'0');throw Error('Invalid ABI argument');}
 function planFields(plan){if(!plan||plan.schema!=='reactiveproof.workflow.v1'||!['signal','incoming','outgoing'].includes(plan.kind))throw Error('Unsupported plan');const wallet=address(plan.wallet);if(wallet==='0x'+'11'.repeat(20))throw Error('Replace example wallet');const token=plan.kind==='signal'?'':address(plan.token);if(token==='0x'+'22'.repeat(20))throw Error('Replace example token');if(plan.kind==='signal'&&plan.token)throw Error('Unexpected token');amount(plan.minimum);return {kind:plan.kind,wallet,token,minimum:plan.minimum};}
 function artifact(bundle,name){if(!bundle||bundle.schema!=='reactiveproof.browser-contracts.v1'||bundle.compiler!=='0.8.29'||! /^[a-f0-9]{40}$/.test(bundle.commit))throw Error('Invalid contract bundle');const entry=bundle.contracts?.[name];if(!entry||JSON.stringify(entry.constructor)!==JSON.stringify(TYPES[name])||!/^0x(?:[a-f0-9]{2})+$/.test(entry.bytecode)||entry.bytecode.length>98306||! /^[a-f0-9]{64}$/.test(entry.sha256))throw Error('Invalid contract artifact');return entry;}
 async function verifyBundle(bundle){if(!globalThis.crypto?.subtle)throw Error('Secure context required');for(const name of Object.keys(TYPES)){const entry=artifact(bundle,name);const bytes=Uint8Array.from(entry.bytecode.slice(2).match(/../g),x=>parseInt(x,16));const digest=Array.from(new Uint8Array(await globalThis.crypto.subtle.digest('SHA-256',bytes)),x=>x.toString(16).padStart(2,'0')).join('');if(digest!==entry.sha256)throw Error('Artifact checksum mismatch');}return true;}
 function create(bundle,name,args,chainId,from,value){const entry=artifact(bundle,name);if(args.length!==TYPES[name].length)throw Error('Invalid constructor arguments');const data=entry.bytecode+args.map((v,i)=>word(TYPES[name][i],v)).join('');if(data.length>98306)throw Error('Initcode exceeds limit');return Object.freeze({chainId,contract:name,transaction:Object.freeze({from:address(from),data,value:'0x'+amount(value).toString(16)})});}
 function prepare(bundle,plan,stage,signer,context={}){
  const p=planFields(plan),from=address(signer);
  if(stage==='origin'){if(p.kind!=='signal')throw Error('ERC-20 uses existing token');return create(bundle,'Origin',[],CHAINS.origin,from,'0');}
  if(stage==='reactor'){const origin=p.kind==='signal'?address(context.origin):p.token;const args=[String(CHAINS.origin),origin,String(CHAINS.destination),p.wallet,p.minimum];if(amount(context.reactorFund)===0n)throw Error('Positive reactor funding required');return create(bundle,p.kind==='signal'?'Reactor':'TransferReactor',p.kind==='signal'?args:[...args,p.kind==='incoming'],CHAINS.reactor,from,context.reactorFund);}
  if(stage==='destination'){if(amount(context.destinationFund)===0n)throw Error('Positive destination funding required');return create(bundle,'Destination',[PROXY,address(context.reactor)],CHAINS.destination,from,context.destinationFund);}
  throw Error('Unsupported deployment stage');
 }
 return Object.freeze({CHAINS,PROXY,verifyBundle,prepare});
});
