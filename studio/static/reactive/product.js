(() => { const form=document.querySelector('#builder'); if(!form)return; let report=null; const exp=document.querySelector('#export'); form.addEventListener('input',()=>{report=null;exp.disabled=true;document.querySelector('#verdict').textContent='Inputs changed';document.querySelector('#trace').textContent='Run another preview.';}); form.addEventListener('submit',event=>{event.preventDefault();if(!form.reportValidity())return;const data=new FormData(form);const value=Number(data.get('value')),threshold=Number(data.get('threshold'));if(!Number.isSafeInteger(value)||!Number.isSafeInteger(threshold)||value<0||threshold<0)return;const matched=value>=threshold;report={schema:'reactiveproof.preview.v1',mode:'simulation',value,threshold,matched,expectedAction:matched?'record_alert':'none',transactions:[]};document.querySelector('#verdict').textContent=matched?'Condition matched':'Condition not matched';document.querySelector('#trace').textContent=matched?'Expected action: record alert. No callback was submitted.':'Expected action: none. No callback was submitted.';exp.disabled=false;});exp.addEventListener('click',()=>{if(!report)return;const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='reactiveproof-simulation.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});})();
(() => {
  const form = document.querySelector('#builder');
  if (!form) return;
  const preset = document.querySelector('#preset');
  const status = document.querySelector('#draft-status');
  const save = document.querySelector('#save-draft');
  const list = document.querySelector('#draft-list');
  const presets = new Map();
  async function json(url, options) {
    const response = await fetch(url, options);
    if (!response.ok) throw new Error('Request failed (' + response.status + ')');
    return response.json();
  }
  async function refresh() {
    const data = await json(form.dataset.rulesUrl);
    list.replaceChildren();
    for (const rule of data.rules) {
      const item = document.createElement('li');
      item.textContent = rule.name + ' — threshold ' + rule.threshold + ' — draft';
      list.append(item);
    }
  }
  json(form.dataset.templatesUrl).then(data => {
    for (const entry of data.templates) {
      presets.set(entry.id, entry);
      const option = document.createElement('option');
      option.value = entry.id;
      option.textContent = entry.name;
      preset.append(option);
    }
  }).catch(() => { status.textContent = 'Templates unavailable. Custom rules remain available.'; });
  preset.addEventListener('change', () => {
    const entry = presets.get(preset.value);
    if (!entry) return;
    form.elements.name.value = entry.name;
    form.elements.threshold.value = entry.threshold;
    form.dispatchEvent(new Event('input'));
  });
  save.addEventListener('click', async () => {
    if (!form.reportValidity()) return;
    save.disabled = true;
    try {
      const data = new FormData(form);
      await json(form.dataset.rulesUrl, {method:'POST', body:data, credentials:'same-origin'});
      status.textContent = 'Draft saved. No blockchain deployment requested.';
      try { await refresh(); } catch { status.textContent = 'Draft saved; list refresh failed.'; }
    } catch (error) {
      status.textContent = 'Draft could not be saved. ' + error.message;
    } finally { save.disabled = false; }
  });
  refresh().catch(() => { status.textContent = 'Saved drafts could not be loaded.'; });
})();

(() => {
  const root = document.querySelector('#account-rules');
  if (!root) return;
  const builder = document.querySelector('#builder');
  const status = document.querySelector('#account-status');
  const csrf = builder.querySelector('[name=csrfmiddlewaretoken]').value;
  const save = document.querySelector('#save-account');
  let busy = false;
  async function request(url, method='GET', body) {
    const response = await fetch(url, {method, body, credentials:'same-origin', headers:{'X-CSRFToken':csrf}});
    if (!response.ok) throw new Error('Request failed (' + response.status + ')');
    return response.json();
  }
  async function refresh() {
    const data = await request(root.dataset.url);
    root.replaceChildren();
    for (const rule of data.rules) {
      const row = document.createElement('article');
      const title = document.createElement('h3');
      title.textContent = rule.name + ' — ' + rule.status;
      row.append(title);
      const detail = root.dataset.url + encodeURIComponent(rule.id) + '/';
      const name = document.createElement('input');
      name.value = rule.name; name.maxLength = 80; name.setAttribute('aria-label','Rule name');
      const threshold = document.createElement('input');
      threshold.type='number'; threshold.min='0'; threshold.max='1000000000'; threshold.step='1'; threshold.value=rule.threshold; threshold.setAttribute('aria-label','Threshold');
      name.disabled = threshold.disabled = rule.status !== 'draft';
      row.append(name,threshold);
      function button(label, action) {
        const b = document.createElement('button'); b.type='button'; b.className='button'; b.textContent=label;
        b.addEventListener('click',()=>perform(action)); row.append(b);
      }
      if(rule.status==='draft') {
        button('Save changes',()=>request(detail,'POST',new URLSearchParams({name:name.value,threshold:threshold.value})));
        button('Request deployment',()=>request(detail,'POST',new URLSearchParams({action:'request_deployment'})));
        button('Delete draft',()=>{if(window.confirm('Delete this draft?')) return request(detail,'DELETE');});
      } else if(rule.status==='pending_deployment') {
        button('Cancel request',()=>request(detail,'POST',new URLSearchParams({action:'cancel'})));
      } else if(rule.status==='cancelled') {
        button('Reopen draft',()=>request(detail,'POST',new URLSearchParams({action:'reopen'})));
      }
      root.append(row);
    }
  }
  async function perform(action) {
    if(busy) return;
    busy=true; save.disabled=true;
    try { await action(); await refresh(); status.textContent='Account list refreshed. No blockchain transaction submitted.'; }
    catch(error) { status.textContent=error.message; }
    finally {busy=false; save.disabled=false;}
  }
  save.addEventListener('click',()=>{if(builder.reportValidity()) perform(()=>request(root.dataset.url,'POST',new FormData(builder)));});
  refresh().catch(error=>{status.textContent=error.message;});
})();

(() => {
  const form=document.querySelector('#transfer-plan'); if(!form)return;
  const result=document.querySelector('#transfer-result'), output=document.querySelector('#transfer-json'), exp=document.querySelector('#transfer-export');
  let report=null, revision=0;
  form.addEventListener('input',()=>{revision++;report=null;exp.disabled=true;output.textContent='';result.textContent='Configuration changed';});
  form.addEventListener('submit',async event=>{
    event.preventDefault(); const current=++revision; report=null;exp.disabled=true;output.textContent='';result.textContent='Validating…';
    try {
      const response=await fetch(form.dataset.url,{method:'POST',body:new FormData(form),credentials:'same-origin'});
      const data=await response.json();if(current!==revision)return;
      if(!response.ok){result.textContent='Invalid configuration';output.textContent=JSON.stringify(data.errors||{},null,2);return;}
      report=data;result.textContent=data.matched?'Condition matched — simulated alert':'Condition not matched';output.textContent=JSON.stringify(data,null,2);exp.disabled=false;
    } catch {if(current===revision)result.textContent='Validation service unavailable';}
  });
  exp.addEventListener('click',()=>{if(!report)return;const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='reactiveproof-transfer-plan.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
})();

(() => {
  const form=document.querySelector('#receipt-inspector');if(!form)return;
  const status=document.querySelector('#receipt-status'),rows=document.querySelector('#receipt-rows'),exp=document.querySelector('#receipt-export'),submit=form.querySelector('[type=submit]');
  let report=null,revision=0;
  form.addEventListener('input',()=>{revision++;report=null;rows.replaceChildren();exp.disabled=true;status.textContent='Hashes changed';});
  form.addEventListener('submit',async event=>{
    event.preventDefault();if(submit.disabled)return;const current=++revision;report=null;exp.disabled=true;submit.disabled=true;rows.replaceChildren();status.textContent='Querying networks…';
    try{
      const response=await fetch(form.dataset.url,{method:'POST',body:new FormData(form),credentials:'same-origin'});
      const data=await response.json();if(current!==revision)return;
      if(!response.ok)throw Error('Lookup rejected');
      report=data;status.textContent=data.correlation_verified?'Events matched — receipt correlation only':'Receipt lookup — '+data.correlation_status;
      if(data.correlation){
        const evidence=document.createElement('article');evidence.className='receipt-row';
        const heading=document.createElement('strong');heading.textContent='Correlated event';
        const info=document.createElement('code');info.textContent=data.correlation.event_id;
        const value=document.createElement('p');value.textContent='Raw amount '+data.correlation.value_raw+' · '+data.correlation.wallet;
        evidence.append(heading,info,value);rows.append(evidence);
      }
      for(const receipt of data.receipts){
        const item=document.createElement('article');item.className='receipt-row';
        const head=document.createElement('strong');head.textContent=receipt.stage+' / '+receipt.status;
        const hash=document.createElement('code');hash.textContent=receipt.transaction;
        const details=document.createElement('p');details.textContent='Chain '+receipt.chain_id+(receipt.block?' · Block '+receipt.block+' · '+receipt.log_count+' logs':'');
        item.append(head,hash,details);rows.append(item);
      }
      exp.disabled=false;
    }catch{if(current===revision)status.textContent='Lookup failed';}finally{submit.disabled=false;}
  });
  exp.addEventListener('click',()=>{if(!report)return;const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='reactiveproof-receipt-lookup.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
})();

(() => {
 const form=document.querySelector('#event-query');if(!form)return;
 const status=document.querySelector('#event-status'),range=document.querySelector('#event-range'),rows=document.querySelector('#event-results'),older=document.querySelector('#event-older'),exp=document.querySelector('#event-export'),submit=form.querySelector('[type=submit]');
 let report=null,revision=0;
 function clear(){report=null;older.disabled=exp.disabled=true;rows.replaceChildren();range.textContent='';}
 form.addEventListener('input',()=>{revision++;clear();status.textContent='Filters changed';});
 async function run(){
  if(submit.disabled)return;const current=++revision;clear();submit.disabled=true;status.textContent='Scanning configured RPC…';
  try{
   const response=await fetch(form.dataset.url,{method:'POST',body:new FormData(form),credentials:'same-origin'});
   const data=await response.json();if(current!==revision)return;
   if(!response.ok||data.status!=='ok'){status.textContent=data.status==='not_configured'?'RPC not configured':data.message||'Query rejected';return;}
   report=data;status.textContent=data.count+' matching events';range.textContent='Blocks '+data.from_block+'–'+data.to_block+' · Chain '+data.chain_id;
   for(const event of data.events){
    const row=document.createElement('article');row.className='event-result';
    const title=document.createElement('strong');title.textContent='Block '+event.block+' · log '+event.log_index;
    const amount=document.createElement('p');amount.textContent='Raw value: '+event.value_raw;
    const tx=document.createElement('code');tx.textContent=event.transaction;
    const id=document.createElement('code');id.textContent='Event ID: '+event.event_id;
    const copy=document.createElement('button');copy.className='button';copy.type='button';copy.textContent='Copy transaction';
    copy.addEventListener('click',async()=>{try{await navigator.clipboard.writeText(event.transaction);copy.textContent='Copied';}catch{copy.textContent='Select hash to copy';}});
    row.append(title,amount,tx,id,copy);rows.append(row);
   }
   older.disabled=data.next_end_block===null;exp.disabled=false;
  }catch{if(current===revision)status.textContent='Network lookup unavailable';}finally{submit.disabled=false;}
 }
 form.addEventListener('submit',e=>{e.preventDefault();run();});
 older.addEventListener('click',()=>{if(report&&report.next_end_block!==null){form.elements.end_block.value=report.next_end_block;run();}});
 exp.addEventListener('click',()=>{if(!report)return;const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='reactiveproof-events.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
})();
