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
   if(!response.ok||data.status!=='ok'){status.textContent=data.status==='not_configured'?'RPC not configured':data.message||data.error||(data.errors?'Invalid event filters':'Query rejected ('+response.status+')');return;}
   report=data;status.textContent=data.count+' matching events';range.textContent='Blocks '+data.from_block+'–'+data.to_block+' · Chain '+data.chain_id;
   for(const event of data.events){
    const row=document.createElement('article');row.className='event-result';
    const title=document.createElement('strong');title.textContent='Block '+event.block+' · log '+event.log_index;
    const amount=document.createElement('p');amount.textContent='Raw value: '+event.value_raw;
    const tx=document.createElement('code');tx.textContent=event.transaction;
    const id=document.createElement('code');id.textContent='Event ID: '+event.event_id;
    const copy=document.createElement('button');copy.className='button';copy.type='button';copy.textContent='Copy transaction';
    copy.addEventListener('click',async()=>{try{await navigator.clipboard.writeText(event.transaction);copy.textContent='Copied';}catch{copy.textContent='Select hash to copy';}});
    row.append(title,amount,tx,id,copy);
    const traceForm=document.querySelector('#trace-discovery');
    if(traceForm&&['signal','incoming','outgoing'].includes(data.kind)){
      const open=document.createElement('button');open.type='button';open.className='button primary';open.textContent='Trace this event ↗';
      open.addEventListener('click',()=>{
        if(traceForm.querySelector('[type=submit]').disabled)return;
        for(const [key,value] of Object.entries({kind:data.kind,origin:event.transaction,log_index:event.log_index,origin_contract:data.contract,wallet:data.wallet,minimum:data.minimum_raw}))traceForm.elements[key].value=value;
        for(const key of ['reaction_contract','destination_contract','reaction_end','destination_end'])traceForm.elements[key].value='';
        traceForm.dispatchEvent(new Event('input'));
        document.querySelector('.wb-tabs [data-wb-link="evidence"]').click();
        traceForm.elements.reaction_contract.focus();
      });row.append(open);
    }
    rows.append(row);
   }
   older.disabled=data.next_end_block===null;exp.disabled=false;
  }catch{if(current===revision)status.textContent='Network lookup unavailable';}finally{submit.disabled=false;}
 }
 form.addEventListener('submit',e=>{e.preventDefault();run();});
 older.addEventListener('click',()=>{if(report&&report.next_end_block!==null){form.elements.end_block.value=report.next_end_block;run();}});
 exp.addEventListener('click',()=>{if(!report)return;const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='reactiveproof-events.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
})();

(() => {
 const form=document.querySelector('#wf-form');if(!form)return;
 const fields=form.elements, status=document.querySelector('#wf-status'),result=document.querySelector('#wf-result'),trace=document.querySelector('#wf-trace'),save=document.querySelector('#wf-save'),exp=document.querySelector('#wf-export'),submit=form.querySelector('[type=submit]'),drafts=document.querySelector('#wf-drafts');
 const names={signal:'Origin signal',incoming:'Incoming ERC-20',outgoing:'Outgoing ERC-20'};
 let activeId='',report=null,revision=0,busy=false;
 const prepare=document.querySelector('#wf-prepare'),handoff=document.querySelector('#handoff-details'),handoffStatus=document.querySelector('#handoff-status'),handoffExport=document.querySelector('#handoff-export');
 let handoffStep='plan';
 function showHandoffStep(step,focus=false){handoffStep=step;for(const item of document.querySelectorAll('[data-deploy-step]')){if(item.dataset.deployStep===step)item.setAttribute('aria-current','step');else item.removeAttribute('aria-current');}if(focus){const section=document.querySelector('#handoff-stage-'+step);if(section){section.tabIndex=-1;section.focus({preventScroll:true});section.scrollIntoView({block:'start'});}}}
 function syncHandoff(){
  if(prepare)prepare.disabled=busy||!report;
  if(!handoff||!handoffExport||!handoffStatus)return;
  document.dispatchEvent(new CustomEvent('reactive:plan',{detail:!busy&&report?JSON.parse(JSON.stringify(report)):null}));
  handoffExport.disabled=busy||!report;
  handoff.hidden=!report;
  handoffStatus.textContent=report?'Validated plan available — not deployed':'Run a preview or save a valid workflow in the builder to prepare its local handoff.';
  if(!report){showHandoffStep('plan');document.querySelector('#handoff-download-status').textContent='';return;}
  const warning=document.querySelector('#handoff-example-warning');if(warning)warning.hidden=!(report.wallet==='0x'+'11'.repeat(20)||report.token==='0x'+'22'.repeat(20));
  for(const [id,value] of Object.entries({name:report.name,kind:names[report.kind],minimum:report.minimum,wallet:report.wallet,token:report.token||''})){
   document.querySelector('#handoff-'+id).textContent=value;
  }
  document.querySelector('#handoff-token-row').hidden=!report.token;
 }
 function downloadPlan(){
  if(!report||busy)return;
  const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));
  const a=document.createElement('a');a.href=url;a.download='reactiveproof-workflow.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
 }
 const boundaries=document.querySelector('#wf-boundaries'), boundaryRows=document.querySelector('#wf-boundary-rows'), cards=[...form.querySelectorAll('[data-template-id]')];
 function clearBoundaries(){if(boundaries)boundaries.hidden=true;if(boundaryRows)boundaryRows.replaceChildren();}
 function markTemplate(id){for(const card of cards)card.setAttribute('aria-pressed',String(card.dataset.templateId===id));}
 const guideNodes=['trigger','condition','action'];let selectedNode='trigger';
 function selectNode(node){
  selectedNode=node;const index=guideNodes.indexOf(node);const back=document.querySelector('#wf-step-back'),next=document.querySelector('#wf-step-next');if(back)back.disabled=index===0;if(next){next.textContent=['Next: condition →','Next: action →','Review & preview ↓'][index];}for(const step of form.querySelectorAll('[data-guide-step]')){if(step.dataset.guideStep===node)step.setAttribute('aria-current','step');else step.removeAttribute('aria-current');}
  for(const button of form.querySelectorAll('[data-node]')){const selected=button.dataset.node===node;button.classList.toggle('selected',selected);button.setAttribute('aria-pressed',String(selected));}
  for(const panel of form.querySelectorAll('[data-properties]'))panel.hidden=panel.dataset.properties!==node;
 }
 function updatePreflight(){
  const values={trigger:names[fields.kind.value],wallet:fields.wallet.value||'Required',token:fields.token.value||'Required',condition:'≥ '+fields.minimum.value+' raw units',sample:fields.sample.value+' raw units'};for(const [key,value] of Object.entries(values)){const el=document.querySelector('#wf-check-'+key);if(el)el.textContent=value;}document.querySelector('#wf-check-token-row').hidden=fields.kind.value==='signal';
  const invalid=['name','wallet','token','minimum','sample'].filter(key=>!fields[key].disabled&&!fields[key].checkValidity());document.querySelector('#wf-check-hint').textContent=invalid.length?'Complete required inputs: '+invalid.join(', ')+'.':'Inputs ready for server validation. No transaction will be sent.';
 }
 const ruleSummary=form.querySelector('#wf-rule-summary');
 const thresholdSimulator=form.querySelector('#wf-threshold-simulator');
 const thresholdSlider=form.querySelector('#wf-threshold-slider');
 const thresholdOutcome=form.querySelector('#wf-threshold-outcome');
 const maxAmount=(1n<<256n)-1n;

 function readAmount(value){
  if(!/^[0-9]{1,78}$/.test(value))return null;
  const amount=BigInt(value);
  return amount<=maxAmount?amount:null;
 }

 function updateSimulator(){
  const minimum=readAmount(fields.minimum.value);
  const sample=readAmount(fields.sample.value);
  const event={
   signal:'an origin signal is published',
   incoming:'the watched wallet receives the selected ERC-20',
   outgoing:'the watched wallet sends the selected ERC-20',
  }[fields.kind.value];
  ruleSummary.textContent=minimum===null
   ? 'Record an alert when '+event+'. Enter a valid minimum to finish this rule.'
   : 'Record an alert when '+event+' and the amount is at least '+minimum+' raw units.';

  thresholdSlider.disabled=minimum===null;
  if(minimum!==null){
   const lower=minimum<2n?-minimum:-2n;
   const remaining=maxAmount-minimum;
   const upper=remaining<2n?remaining:2n;
   const offset=sample===null?0n:sample-minimum;
   const position=offset<lower?lower:offset>upper?upper:offset;
   thresholdSlider.min=String(lower);
   thresholdSlider.max=String(upper);
   thresholdSlider.value=String(position);
   thresholdSlider.setAttribute('aria-valuetext',String(minimum+position)+' raw units');
  }
  const outcome=minimum===null||sample===null?'idle':sample>=minimum?'matched':'blocked';
  thresholdSimulator.dataset.outcome=outcome;
  const label={idle:'Enter valid amounts',matched:'Would trigger',blocked:'Below minimum'}[outcome];
  if(thresholdOutcome.textContent!==label)thresholdOutcome.textContent=label;
 }
 function update(){
  const token=fields.kind.value!=='signal';fields.token.disabled=!token;fields.token.required=token;document.querySelector('#wf-token-label').hidden=!token;
  if(!token)fields.token.value='';
  document.querySelector('#wf-trigger-title').textContent=names[fields.kind.value];
  document.querySelector('#wf-trigger-summary').textContent=fields.wallet.value||'Select watched wallet';
  document.querySelector('#wf-min-summary').textContent='≥ '+fields.minimum.value+' raw units';updatePreflight();updateSimulator();
 }
 function paintCanvas(state){
  const output=document.querySelector('#wf-output');if(output)output.dataset.state=state;const nextResult=document.querySelector('#wf-next-result');if(nextResult)nextResult.hidden=true;
  const review=document.querySelector('#wf-review-fields'),label=document.querySelector('#wf-review-label');if(review){review.replaceChildren();review.hidden=true;}if(label)label.textContent='PLAN / NOT DEPLOYED';
  const canvas=document.querySelector('#wf-canvas');if(!canvas)return;
  const states={idle:['idle','idle','idle'],pending:['pending','pending','pending'],matched:['assumed','matched','expected'],blocked:['assumed','blocked','skipped'],error:['idle','idle','idle']};
  const labels={idle:'Awaiting preview',pending:'Validating…',assumed:'Origin event assumed',matched:'Threshold matched',expected:'Expected: record alert',blocked:'Threshold not matched',skipped:'No callback expected'};
  const values=states[state]||states.idle;canvas.dataset.previewState=state;
  ['trigger','condition','action'].forEach((key,index)=>{const node=canvas.querySelector('[data-node="'+key+'"]');node.dataset.result=values[index];node.querySelector('[data-node-result]').textContent=labels[values[index]];});
  canvas.querySelector('[data-edge=origin]').dataset.result=state==='matched'||state==='blocked'?'assumed':'idle';
  canvas.querySelector('[data-edge=callback]').dataset.result=state==='matched'?'expected':state==='blocked'?'skipped':'idle';
 }
 function dirty(){document.querySelector('#wf-json-details').open=false;paintCanvas('idle');const inline=document.querySelector('#wf-inline-preview');if(inline){inline.dataset.state='idle';document.querySelector('#wf-inline-verdict').textContent='Awaiting preview';}const guide=document.querySelector('#wf-guided');if(guide&&!guide.hidden)guide.hidden=true;clearComparison();revision++;report=null;exp.disabled=true;result.textContent='';trace.replaceChildren();clearBoundaries();markTemplate('');status.textContent='Unsaved changes';update();syncHandoff();}
 function load(d){
  activeId=d?d.id:'';
  const p=d?d.plan:{name:'My automation',kind:'signal',wallet:'',token:'',minimum:'100',sample:'150'};
  for(const name of ['name','kind','wallet','token','minimum','sample'])fields[name].value=p[name];
  dirty();selectNode('trigger');status.textContent=d?'Draft loaded — run preview':'New workflow';
 }
 const importer=document.querySelector('#wf-import'), importFile=document.querySelector('#wf-import-file'), importStatus=document.querySelector('#wf-import-status');
 const baseline=document.querySelector('#wf-baseline'),compare=document.querySelector('#wf-compare'),compareStatus=document.querySelector('#wf-compare-status'),compareResults=document.querySelector('#wf-compare-results');
 let comparisonRevision=0;
 function clearComparison(){comparisonRevision++;compareStatus.textContent='';compareResults.replaceChildren();}
 function syncCompare(){compare.disabled=busy||!baseline.value;baseline.disabled=busy;}
 function setBusy(value){busy=value;form.setAttribute("aria-busy",String(value));status.dataset.busy=String(value);save.disabled=submit.disabled=value;if(importer)importer.disabled=value;const quick=document.querySelector('#wf-quick-preview');if(quick)quick.disabled=value;syncCompare();syncHandoff();}
 baseline.addEventListener('change',()=>{clearComparison();syncCompare();});
 compare.addEventListener('click',async()=>{
  if(busy||!baseline.value)return;
  update();clearComparison();const current=comparisonRevision;setBusy(true);compareStatus.textContent='Comparing configurations…';
  try{
   const data=new FormData(form);data.set('action','compare');data.set('id',baseline.value);
   const comparison=await request(data);if(current!==comparisonRevision)return;
   compareStatus.textContent=comparison.changes.length+' changed fields · simulation only';
   const verdict=document.createElement('p');verdict.textContent='At '+comparison.sample+' raw units: '+(comparison.before_matched?'would trigger':'would not trigger')+' → '+(comparison.after_matched?'would trigger':'would not trigger');compareResults.append(verdict);
   if(comparison.trigger_changed){const note=document.createElement('p');note.textContent='Trigger changed: different origin events may qualify. Threshold results assume a matching event for each plan.';compareResults.append(note);}
   for(const change of comparison.changes){const line=document.createElement('p');line.textContent=change.field+': '+(change.before||'—')+' → '+(change.after||'—');compareResults.append(line);}
  }catch(error){if(current===comparisonRevision)compareStatus.textContent=error.message;}finally{setBusy(false);}
 });
 async function request(data){
  const response=await fetch(form.dataset.url,{method:data?'POST':'GET',body:data||undefined,credentials:'same-origin',cache:'no-store'});
  const payload=await response.json();if(!response.ok)throw Error(payload.error||JSON.stringify(payload.errors||{}));return payload;
 }
 let refreshVersion=0;
 async function refresh(){
  const current=++refreshVersion;
  drafts.dataset.state='loading';
  let data;
  try{data=await request();}catch(error){if(current===refreshVersion)drafts.dataset.state='error';throw error;}
  if(current!==refreshVersion)return;
  drafts.replaceChildren();
  const selected=baseline.value;baseline.replaceChildren(new Option('Choose saved draft',''));
  for(const draft of data.drafts)baseline.add(new Option(draft.plan.name,draft.id));
  baseline.value=selected;clearComparison();syncCompare();
  for(const draft of data.drafts){
   const row=document.createElement('div');row.className='wf-draft';
   const open=document.createElement('button');open.type='button';open.className='library-item';open.textContent=draft.plan.name;open.addEventListener('click',()=>{if(!busy)load(draft);});
   const del=document.createElement('button');del.type='button';del.className='draft-delete';del.textContent='×';del.setAttribute('aria-label','Delete '+draft.plan.name);
   del.addEventListener('click',async()=>{if(busy||!window.confirm('Delete this session draft?'))return;setBusy(true);try{const data=new FormData();data.set('csrfmiddlewaretoken',fields.csrfmiddlewaretoken.value);data.set('action','delete');data.set('id',draft.id);await request(data);if(activeId===draft.id)load(null);await refresh();}catch(e){status.textContent=e.message;}finally{setBusy(false);}});
   row.append(open,del);drafts.append(row);
  }
  drafts.dataset.state='ready';const empty=document.querySelector('#wf-draft-empty');if(empty)empty.hidden=data.drafts.length!==0;
 }
 async function run(action){
  if(busy)return;
  update();
  for(const name of ['name','wallet','token','minimum','sample']){
   const field=fields[name];if(!field.disabled&&!field.checkValidity()){selectNode(name==='minimum'?'condition':'trigger');field.reportValidity();return;}
  }
  const current=++revision;report=null;exp.disabled=true;result.textContent='';trace.replaceChildren();document.querySelector('#wf-json-details').open=false;clearBoundaries();setBusy(true);paintCanvas('pending');const pendingInline=document.querySelector('#wf-inline-preview');if(pendingInline){pendingInline.dataset.state='pending';document.querySelector('#wf-inline-verdict').textContent='Validating…';}status.textContent='Validating workflow…';
  try{
   const data=new FormData(form);data.set('action',action);if(action==='save'&&activeId)data.set('id',activeId);
   const response=await request(data);
   if(current!==revision){if(action==='save')await refresh();return;}
   if(action==='save')activeId=response.id;
   report=action==='save'?response.plan:response;
   paintCanvas(report.preview.matched?'matched':'blocked');
   const review=document.querySelector('#wf-review-fields');if(review){for(const [key,value] of Object.entries({'Workflow':report.name,'Event':names[report.kind],'Minimum (raw units)':report.minimum,'Sample (raw units)':report.sample,'Expected callback':report.preview.matched?'Record alert':'None','Deployment':'Not deployed'})){const group=document.createElement('div'),term=document.createElement('dt'),desc=document.createElement('dd');term.textContent=key;desc.textContent=value;group.append(term,desc);review.append(group);}review.hidden=false;document.querySelector('#wf-review-label').textContent='VALIDATED PLAN / NOT DEPLOYED';}
   const nextResult=document.querySelector('#wf-next-result');document.querySelector('#wf-next-title').textContent=report.preview.matched?'Your rule would trigger':'Your rule would not trigger';document.querySelector('#wf-next-description').textContent=report.preview.matched?'Save or export this validated plan, or inspect the archived testnet execution.':'The sample is below the minimum. Adjust the condition or sample and preview again.';nextResult.hidden=false;
   status.textContent=(action==='save'?'Draft saved · ':'')+(report.preview.matched?'Condition matched':'Condition not matched');
   const inline=document.querySelector('#wf-inline-preview');if(inline){inline.dataset.state=report.preview.matched?'matched':'blocked';document.querySelector('#wf-inline-verdict').textContent=report.preview.matched?'Condition matched':'Condition not matched';}
   trace.replaceChildren();
   for(const message of ['Origin event assumed','Threshold '+(report.preview.matched?'matched':'not matched'),report.preview.matched?'Expected callback: record alert':'Expected callback: none']){
    const line=document.createElement('div');line.className='wf-trace-line';line.textContent=message;trace.append(line);
   }
   if(boundaries&&boundaryRows&&Array.isArray(report.preview.boundary_cases)){
    for(const entry of report.preview.boundary_cases){
     const card=document.createElement('article');card.className='boundary-card';
     const title=document.createElement('small');title.textContent=({below:'BELOW THRESHOLD',at:'AT THRESHOLD',above:'ABOVE THRESHOLD'})[entry.case];
     const value=document.createElement('strong');value.textContent=entry.value_raw===null?'Not representable':entry.value_raw;
     const verdict=document.createElement('span');verdict.textContent=entry.matched===null?'Outside uint256':entry.matched?'Would trigger':'Would not trigger';verdict.className=entry.matched===true?'boundary-match':'';
     card.append(title,value,verdict);boundaryRows.append(card);
    }
    boundaries.hidden=false;
   }
   result.textContent=JSON.stringify(report.deployment,null,2);exp.disabled=false;
   if(action==='preview'&&!guidedEntry){status.tabIndex=-1;status.focus({preventScroll:true});status.scrollIntoView({block:'nearest',behavior:'instant'});}
   if(action==='save')await refresh();
  }catch(error){if(current===revision){paintCanvas('error');const inline=document.querySelector('#wf-inline-preview');if(inline){inline.dataset.state='idle';document.querySelector('#wf-inline-verdict').textContent='Preview unavailable';}status.textContent=error.message;}}finally{setBusy(false);}
 }
 form.noValidate=true;
 document.querySelector('#wf-adjust-condition').addEventListener('click',()=>{selectNode('condition');fields.minimum.focus();fields.minimum.scrollIntoView({block:'nearest'});});
 document.querySelector('#wf-step-back')?.addEventListener('click',()=>{const i=guideNodes.indexOf(selectedNode);if(i>0){selectNode(guideNodes[i-1]);form.querySelector('[data-node="'+guideNodes[i-1]+'"]').focus();}});
 document.querySelector('#wf-step-next')?.addEventListener('click',()=>{const i=guideNodes.indexOf(selectedNode);if(i===2){for(const step of form.querySelectorAll('[data-guide-step]')){if(step.dataset.guideStep==='preview')step.setAttribute('aria-current','step');else step.removeAttribute('aria-current');}submit.focus();submit.scrollIntoView({block:'nearest'});return;}const fieldsToCheck=i===0?['wallet','token']:['minimum'];for(const key of fieldsToCheck){const field=fields[key];if(!field.disabled&&!field.checkValidity()){field.reportValidity();return;}}selectNode(guideNodes[i+1]);form.querySelector('[data-node="'+guideNodes[i+1]+'"]').focus();});
 for(const node of form.querySelectorAll('[data-node]'))node.addEventListener('click',()=>selectNode(node.dataset.node));
 for(const button of document.querySelectorAll('.library-item[data-kind]'))button.addEventListener('click',()=>{fields.kind.value=button.dataset.kind;dirty();selectNode('trigger');});
 thresholdSlider.addEventListener('input',()=>{
  const minimum=readAmount(fields.minimum.value);
  if(minimum!==null)fields.sample.value=String(minimum+BigInt(thresholdSlider.value));
 });
 form.addEventListener('input',dirty);form.addEventListener('submit',e=>{e.preventDefault();run('preview');});
 save.addEventListener('click',()=>run('save'));document.querySelector('#wf-new').addEventListener('click',()=>{if(!busy)load(null);});
 exp.addEventListener('click',downloadPlan);
 if(importer&&importFile&&importStatus){
  importer.addEventListener('click',()=>{if(!busy)importFile.click();});
  importFile.addEventListener('change',async()=>{
   const file=importFile.files[0];importFile.value='';
   if(!file||busy)return;
   if(file.size>32768){importStatus.textContent='Plan exceeds 32 KiB';return;}
   if((activeId||fields.wallet.value||fields.token.value)&&!window.confirm('Import as a new draft? Save any current changes first.'))return;
   const current=++revision;setBusy(true);importStatus.textContent='Validating imported plan…';
   try{
    const data=new FormData();data.set('csrfmiddlewaretoken',fields.csrfmiddlewaretoken.value);data.set('action','import');data.set('plan',await file.text());
    const plan=await request(data);
    if(current!==revision){importStatus.textContent='Import cancelled because inputs changed.';return;}
    load({id:'',plan});
    status.textContent='Imported workflow — run preview';
    importStatus.textContent='Validated parameters loaded. Save as a new draft or run preview. No transaction sent.';
   }catch(error){importStatus.textContent=error.message;}
   finally{setBusy(false);}
  });
 }
 if(handoffExport)handoffExport.addEventListener('click',()=>{if(!report||busy)return;downloadPlan();document.querySelector('#handoff-download-status').textContent='Download requested. Validate the downloaded file locally before signing.';});
 document.querySelector('#handoff-next')?.addEventListener('click',()=>{if(report&&!busy)showHandoffStep('export',true);});
 document.querySelector('#handoff-back')?.addEventListener('click',()=>showHandoffStep('plan',true));
 document.querySelector('#handoff-funding')?.addEventListener('click',()=>showHandoffStep('fund',true));
 document.querySelector('#handoff-fund-back')?.addEventListener('click',()=>{if(report)showHandoffStep('export',true);else {const tab=document.querySelector('.wb-tabs [data-wb-link="build"]');if(tab)tab.click();}});
 if(prepare)prepare.addEventListener('click',()=>{if(!report||busy)return;const tab=document.querySelector('.wb-tabs [data-wb-link="manage"]');if(tab)tab.click();const local=document.querySelector('#local-cli-deployment');if(local)local.open=report.kind!=='signal';showHandoffStep('plan');const heading=document.querySelector('#deployment-title');if(heading){heading.focus({preventScroll:true});heading.scrollIntoView({block:'start'});}});
 for(const card of cards)card.addEventListener('click',()=>{
  if(busy)return;
  if((activeId||fields.wallet.value||fields.token.value)&&!window.confirm('Start a new draft with this template? Save any current changes first.'))return;
  load(null);fields.name.value=card.dataset.name;fields.kind.value=card.dataset.kind;fields.minimum.value=card.dataset.minimum;fields.sample.value=card.dataset.sample;
  dirty();markTemplate(card.dataset.templateId);selectNode('trigger');status.textContent='Template loaded — enter your public addresses';fields.wallet.focus();
 });
 const quick=document.querySelector('#wf-quick-preview');
 const exampleDialog=document.querySelector('#wf-example-dialog');
 function runSignalExample(){
  load(null);
  fields.name.value='Example Signal simulation';
  fields.wallet.value='0x'+'11'.repeat(20);
  dirty();
  run('preview');
 }
 quick.addEventListener('click',()=>{
  if(busy)return;
  if(!activeId&&revision===0){runSignalExample();return;}
  exampleDialog.returnValue='cancel';
  exampleDialog.showModal();
 });
 exampleDialog.addEventListener('close',()=>{
  if(exampleDialog.returnValue==='run'&&!busy)runSignalExample();
 });
 const example=document.querySelector('#wf-example');if(example)example.addEventListener('click',()=>{if(busy)return;load(null);fields.name.value='Example wallet alert';fields.kind.value='incoming';fields.wallet.value='0x'+'11'.repeat(20);fields.token.value='0x'+'22'.repeat(20);fields.minimum.value='100';fields.sample.value='150';dirty();status.textContent='Fictional example loaded — run preview';});
 const proof=document.querySelector('#wf-proof-example');
 if(proof)proof.addEventListener('click',()=>{
  if(busy)return;
  const {wallet,minimum,sample}=proof.dataset;
  if(!/^0x[0-9a-f]{40}$/i.test(wallet)||!(/^(0|[1-9][0-9]{0,77})$/).test(minimum)||!(/^(0|[1-9][0-9]{0,77})$/).test(sample))return;
  if((activeId||revision>0)&&!window.confirm('Start a new unsaved simulation? Save any current changes first.'))return;
  load(null);
  fields.name.value='Published Signal example';fields.kind.value='signal';fields.wallet.value=wallet;fields.minimum.value=minimum;fields.sample.value=sample;
  dirty();selectNode('trigger');
  status.textContent='Archived rule loaded — simulation only';
  const tab=document.querySelector('.wb-tabs [data-wb-link="build"]');
  if(tab)tab.click();
  fields.name.focus();
 });
 const guided=document.querySelector('#wf-guided'),guidedResult=document.querySelector('#wf-guided-result');
 if(guidedResult)guidedResult.addEventListener('click',()=>{status.scrollIntoView({block:'center'});status.focus({preventScroll:true});});
 update();
 const params=new URLSearchParams(location.search);
 const bounded=value=>typeof value==='string'&&/^(0|[1-9][0-9]{0,2})$/.test(value)&&Number(value)<=300;
 const guidedEntry=guided&&params.get('demo')==='signal'&&params.getAll('demo').length===1&&params.getAll('sample').length===1&&params.getAll('minimum').length===1&&bounded(params.get('sample'))&&bounded(params.get('minimum'))&&(!location.hash||location.hash==='#build');
 if(guidedEntry){
  load(null);fields.name.value='Guided Signal simulation';fields.kind.value='signal';fields.wallet.value='0x'+'11'.repeat(20);fields.minimum.value=params.get('minimum');fields.sample.value=params.get('sample');dirty();selectNode('condition');
  guided.hidden=false;
  document.querySelector('#wf-guided-summary').textContent='Event '+fields.sample.value+' · threshold '+fields.minimum.value+' raw units. Fictional public address; edit the rule or inspect its preview.';
  status.tabIndex=-1;
  // Consume only the demo parameters, preventing accidental replay on refresh.
  const clean=new URL(location.href);for(const key of ['demo','sample','minimum'])clean.searchParams.delete(key);history.replaceState(null,'',clean);
 }
 refresh().catch(()=>{if(!guidedEntry)status.textContent='Session drafts unavailable';});
 if(guidedEntry)run('preview');
})();

(() => {
 const root=document.querySelector('#workbench');if(!root)return;
 const panels=[...root.querySelectorAll('[data-wb-panel]')],links=[...root.querySelectorAll('.wb-tabs [data-wb-link]')];
 const hashes={build:'build',events:'events',evidence:'verify',manage:'manage'};
 let activePanel=null;
 function show(reposition=false){
  const key=Object.keys(hashes).find(k=>hashes[k]===location.hash.slice(1))||'build';
  for(const p of panels)p.hidden=p.dataset.wbPanel!==key;
  for(const l of links){if(l.dataset.wbLink===key)l.setAttribute('aria-current','page');else l.removeAttribute('aria-current');}
  const changed=activePanel!==key;activePanel=key;if(reposition&&changed){const panel=panels.find(p=>p.dataset.wbPanel===key);panel.tabIndex=-1;panel.focus({preventScroll:true});root.scrollIntoView({block:'start',behavior:'instant'});}
 }
 root.addEventListener('click',e=>{const a=e.target.closest('[data-wb-link]');if(!a)return;const key=a.dataset.wbLink;if(!hashes[key])return;e.preventDefault();if(location.hash!=='#'+hashes[key])history.pushState(null,'','#'+hashes[key]);show(true);});
 window.addEventListener('hashchange',()=>show(true));window.addEventListener('popstate',()=>show(true));show();
})();

(() => {
 const form=document.querySelector('#trace-discovery');if(!form)return;
 const status=document.querySelector('#trace-discovery-status'),rows=document.querySelector('#trace-discovery-results'),exp=document.querySelector('#trace-discovery-export'),submit=form.querySelector('[type=submit]');
 const recovery=document.querySelector('#trace-recovery'),summary=document.querySelector('#trace-recovery-summary'),previous=document.querySelector('#trace-previous'),note=document.querySelector('#trace-previous-note');
 let report=null,revision=0;
 function clear(){report=null;exp.disabled=true;rows.replaceChildren();if(recovery)recovery.hidden=true;if(previous)previous.disabled=true;if(note)note.hidden=true;}
 if(previous)previous.addEventListener('click',()=>{
  const cursors=report?.recovery?.previous_windows;
  if(!cursors||submit.disabled)return;
  for(const name of ['reaction_end','destination_end'])if(typeof cursors[name]!=='string'||!/^\d{1,20}$/.test(cursors[name]))return;
  for(const name of ['reaction_end','destination_end'])form.elements[name].value=cursors[name];
  form.dispatchEvent(new Event('input'));
  status.textContent='Earlier windows prepared — run trace again';
  if(recovery)recovery.hidden=false;if(summary)summary.textContent='Review the earlier search boundaries. The prior result has been cleared.';
  if(note)note.hidden=false;
  form.elements.reaction_end.focus();
 });
 form.addEventListener('input',()=>{revision++;clear();status.textContent='Trace inputs changed';});
 form.addEventListener('submit',async e=>{
  e.preventDefault();if(submit.disabled)return;const current=++revision;clear();submit.disabled=true;status.textContent='Searching configured networks…';
  try{
   const response=await fetch(form.dataset.url,{method:'POST',body:new FormData(form),credentials:'same-origin'});
   const data=await response.json();if(current!==revision)return;
   if(!response.ok){status.textContent='Invalid trace parameters';return;}
   report=data;status.textContent=({matched:'Events matched — receipt correlation only',below_threshold:'Origin amount below threshold',mismatch:'Receipt mismatch',incomplete:'Trace incomplete'})[data.status]||data.status;
   for(const name of ['origin','reaction','destination']){
    const stage=data.stages.find(s=>s.stage===name)||{stage:name,status:'not_checked'};
    const item=document.createElement('article');item.className='trace-stage';item.dataset.status=stage.status;
    const head=document.createElement('strong');head.textContent=({origin:'01 / Origin',reaction:'02 / Reactive Omni',destination:'03 / Callback'})[name];
    const label=document.createElement('span');label.textContent=stage.status.replaceAll('_',' ');
    item.append(head,label);
    if(stage.transaction){const hash=document.createElement('code');hash.textContent=stage.transaction;item.append(hash);}
    if(stage.from_block!==undefined){const range=document.createElement('small');range.textContent='Blocks '+stage.from_block+'–'+stage.to_block;item.append(range);}
    const advice=data.recovery?.stages?.find(s=>s.stage===name);
    if(advice){const hint=document.createElement('p');hint.className='trace-advice';hint.textContent=advice.message;item.append(hint);}
    rows.append(item);
   }
   if(recovery&&summary&&previous&&data.recovery){recovery.hidden=false;summary.textContent=data.recovery.summary;previous.disabled=!data.recovery.previous_windows;}
   if(data.event_id){const id=document.createElement('code');id.className='trace-id';id.textContent='Event ID: '+data.event_id;rows.append(id);}
   const manual=document.querySelector('#receipt-inspector');
   if(manual&&data.correlation_verified&&!manual.querySelector('[type=submit]').disabled){
    for(const s of data.stages)if(s.transaction)manual.elements[s.stage].value=s.transaction;
    for(const key of ['kind','origin_contract','reaction_contract','destination_contract','wallet','minimum','log_index'])manual.elements[key].value=form.elements[key].value;
    manual.dispatchEvent(new Event('input'));
   }
   exp.disabled=false;
  }catch{if(current===revision)status.textContent='Trace lookup unavailable';}finally{submit.disabled=false;}
 });
 exp.addEventListener('click',()=>{if(!report)return;const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='reactiveproof-trace.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
})();

(() => {
 const form=document.querySelector('#readiness-form');if(!form)return;
 const status=document.querySelector('#readiness-status'),rows=document.querySelector('#readiness-results'),submit=form.querySelector('[type=submit]');
 let revision=0;
 form.addEventListener('input',()=>{revision++;rows.replaceChildren();status.textContent='Inputs changed';});
 form.addEventListener('submit',async e=>{
  e.preventDefault();if(submit.disabled)return;const current=++revision;rows.replaceChildren();submit.disabled=true;status.textContent='Checking networks…';
  try{
   const response=await fetch(form.dataset.url,{method:'POST',body:new FormData(form),credentials:'same-origin'});
   const data=await response.json();if(current!==revision)return;
   if(!response.ok){status.textContent='Invalid readiness parameters';return;}
   status.textContent=data.configured_budget_met?'Configured budgets met — not deployed':'Deployment readiness incomplete';
   for(const stage of data.stages){
    const item=document.createElement('article');const title=document.createElement('strong');title.textContent=stage.stage+' / '+stage.chain_id;
    const state=document.createElement('p');state.textContent=stage.status.replaceAll('_',' ');
    const balance=document.createElement('code');balance.textContent='Balance: '+(stage.balance_wei??'unknown')+' wei';
    const budget=document.createElement('code');budget.textContent='Budget: '+stage.budget_wei+' wei';
    item.append(title,state,balance,budget);rows.append(item);
   }
  }catch{if(current===revision)status.textContent='Readiness lookup unavailable';}finally{submit.disabled=false;}
 });
})();

// V7.1: bounded, local-only illustrative simulation; no RPC or persistence.
(() => {
 const root=document.querySelector('#try');if(!root)return;
 const sample=root.querySelector('#demo-sample'),threshold=root.querySelector('#demo-threshold');
 const set=(id,value)=>{root.querySelector(id).textContent=value;};
 function render(){
  const value=Number(sample.value),minimum=Number(threshold.value),matched=value>=minimum,state=matched?'matched':'blocked';
  set('#demo-sample-value',value);set('#demo-threshold-value',minimum);set('#demo-origin',value+' raw units');
  set('#demo-condition',matched?'Condition matched':'Condition not matched');set('#demo-expression',value+(matched?' ≥ ':' < ')+minimum);
  set('#demo-action',matched?'Record alert':'No callback');set('#demo-verdict',matched?'Automation would trigger.':'Automation would not trigger.');
  for(const id of ['#demo-reaction','#demo-destination','#demo-verdict'])root.querySelector(id).dataset.state=state;
  const next=root.querySelector('#demo-continue');if(next){const url=new URL(next.href);url.searchParams.set('sample',String(value));url.searchParams.set('minimum',String(minimum));next.href=url.href;}
 }
 sample.addEventListener('input',render);threshold.addEventListener('input',render);
 root.querySelector('#demo-reset').addEventListener('click',()=>{sample.value='150';threshold.value='100';render();});render();
})();

// V7.9: optional clipboard enhancement; native receipt disclosure works without it.
(() => {
 const root=document.querySelector('.public-execution'), status=document.querySelector('#proof-copy-status');
 if(!root||!status||!navigator.clipboard||typeof navigator.clipboard.writeText!=='function')return;
 for(const button of root.querySelectorAll('[data-copy-value]')){
  button.hidden=false;
  button.addEventListener('click',async()=>{
   try{await navigator.clipboard.writeText(button.dataset.copyValue);status.textContent='Copied '+(button.dataset.copyValue===root.querySelector('.trace-id')?.textContent?'event ID':'transaction hash')+' to clipboard.';}
   catch{status.textContent='Clipboard unavailable. Select and copy the identifier manually.';}
  });
 }
})();
