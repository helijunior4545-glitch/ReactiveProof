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
