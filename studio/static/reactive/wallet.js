/* V9.1: explicitly authorized EIP-1193 read-only wallet readiness. */
(() => {
 'use strict';
 const root=document.querySelector('#wallet-readiness');if(!root)return;
 const connect=root.querySelector('#wallet-connect'),clear=root.querySelector('#wallet-disconnect'),status=root.querySelector('#wallet-status'),accountEl=root.querySelector('#wallet-account'),chainEl=root.querySelector('#wallet-chain');
 const networks=Object.freeze({
  84532:{name:'Base Sepolia',currency:'ETH',rpc:'https://sepolia.base.org'},
  5318007:{name:'Reactive Lasna',currency:'REACT',rpc:'https://lasna-rpc.rnk.dev/'},
  1301:{name:'Unichain Sepolia',currency:'ETH',rpc:'https://sepolia.unichain.org'}
 });
 // Use only chain IDs derived from the fixed numeric allowlist.
 const cards=[...root.querySelectorAll('[data-wallet-network]')];
 let provider=null,account=null,chain=null,busy=false,revision=0;
 const checked=new Map();
 const address=value=>typeof value==='string'&&/^0x[0-9a-fA-F]{40}$/.test(value)&&!/^0x0{40}$/i.test(value);
 const quantity=value=>typeof value==='string'&&/^0x[0-9a-fA-F]{1,64}$/.test(value);
 const first=values=>Array.isArray(values)&&address(values[0])?values[0].toLowerCase():null;
 function chainNumber(value){if(!quantity(value))return null;const n=BigInt(value);return n<=BigInt(Number.MAX_SAFE_INTEGER)?Number(n):null;}
 function balanceText(value,currency){const n=BigInt(value),unit=10n**18n;const fractional=(n%unit).toString().padStart(18,'0').replace(/0+$/,'');return (n/unit).toString()+(fractional?'.'+fractional:'')+' '+currency;}
 function paint(){
  document.dispatchEvent(new CustomEvent('reactive:wallet',{detail:{account,chain,busy,provider}}));
  accountEl.textContent=account||'Not connected';
  chainEl.textContent=chain===null?'Not checked':networks[chain]?.name||'Unsupported network ('+chain+')';
  connect.disabled=busy||!!account;clear.disabled=busy||!account;
  for(const card of cards){const id=Number(card.dataset.walletNetwork);card.querySelector('[data-wallet-check]').disabled=busy||!account;card.querySelector('[data-wallet-balance]').textContent=checked.get(id)||'Not checked';}
 }
 function reset(message){revision++;account=null;chain=null;checked.clear();status.textContent=message;paint();}
 function onAccounts(values){if(!account)return;const next=first(values);if(next!==account){reset('Wallet account changed. Connect again to review balances.');}}
 function onChain(value){if(!account)return;chain=chainNumber(value);if(!busy){revision++;checked.clear();status.textContent='Network changed. Check balances again.';}paint();}
 function onDisconnect(){reset('Wallet provider disconnected. Connect again.');}
 function detach(){if(provider?.removeListener){provider.removeListener('accountsChanged',onAccounts);provider.removeListener('chainChanged',onChain);provider.removeListener('disconnect',onDisconnect);}}
 function attach(next){detach();provider=next;provider.on?.('accountsChanged',onAccounts);provider.on?.('chainChanged',onChain);provider.on?.('disconnect',onDisconnect);}
 function errorText(error){return Number(error?.code)===4001?'Wallet request rejected. No transaction was sent.':'Wallet request failed. Check your wallet and try again.';}
 connect.addEventListener('click',async()=>{
  if(busy||account)return;
  const next=window.ethereum;if(!next||typeof next.request!=='function'){status.textContent='No injected EVM wallet detected. Open this page in a browser with an EIP-1193 wallet.';return;}
  busy=true;paint();const current=++revision;
  try{attach(next);const selected=first(await provider.request({method:'eth_requestAccounts'}));if(!selected)throw Error('account');const selectedChain=chainNumber(await provider.request({method:'eth_chainId'}));if(selectedChain===null)throw Error('chain');if(current!==revision)return;const actual=first(await provider.request({method:'eth_accounts'}));if(current!==revision||actual!==selected)throw Error('account changed');account=selected;chain=selectedChain;checked.clear();status.textContent='Wallet connected. Select a testnet to check its balance.';}
  catch(error){if(current===revision)reset(errorText(error));}
  finally{busy=false;paint();}
 });
 clear.addEventListener('click',()=>{if(busy)return;detach();provider=null;reset('Connection cleared from this page. Wallet permissions may remain.');});
 for(const card of cards)card.querySelector('[data-wallet-check]').addEventListener('click',async()=>{
  if(busy||!account||!provider)return;const id=Number(card.dataset.walletNetwork),network=networks[id];if(!network)return;
  const chainId='0x'+id.toString(16),expected=account,current=++revision;busy=true;checked.delete(id);paint();status.textContent='Checking '+network.name+'…';
  try{
   const selected=chainNumber(await provider.request({method:'eth_chainId'}));
   if(selected!==id){
    try{await provider.request({method:'wallet_switchEthereumChain',params:[{chainId}]});}
    catch(error){if(Number(error?.code)!==4902)throw error;await provider.request({method:'wallet_addEthereumChain',params:[{chainId,chainName:network.name,nativeCurrency:{name:network.currency,symbol:network.currency,decimals:18},rpcUrls:[network.rpc]}]});if(chainNumber(await provider.request({method:'eth_chainId'}))!==id)await provider.request({method:'wallet_switchEthereumChain',params:[{chainId}]});}
   }
   if(current!==revision||first(await provider.request({method:'eth_accounts'}))!==expected||chainNumber(await provider.request({method:'eth_chainId'}))!==id)throw Error('context changed');
   const balance=await provider.request({method:'eth_getBalance',params:[expected,'latest']});
   if(current!==revision||first(await provider.request({method:'eth_accounts'}))!==expected||chainNumber(await provider.request({method:'eth_chainId'}))!==id||!quantity(balance))throw Error('invalid result');
   chain=id;checked.set(id,balanceText(balance,network.currency));status.textContent='Balance read on '+network.name+'. Funding sufficiency is not confirmed.';
  }catch(error){if(current===revision){checked.delete(id);status.textContent=errorText(error);}}
  finally{busy=false;paint();}
 });
 paint();
})();