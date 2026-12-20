const endpoint = '/api/v1/reviews'
const escapeText = value => String(value).replaceAll('&','&amp;').replaceAll('<','&lt;')
  .replaceAll('>','&gt;').replaceAll('"','&quot;')

async function request(path, signal, body) {
  const response = await fetch(endpoint + path, {
    signal, cache:'no-store',
    ...(body ? { method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body) } : {})
  })
  const result = await response.json().catch(()=>null)
  if (!response.ok || !result) {
    throw Error(typeof result?.detail === 'string' ? result.detail :
      'Review history unavailable. Check the Phase 17 server and refresh.')
  }
  return result
}

export async function readJournal(rows,signal) {
  const data = await request('',signal)
  const ids = new Set(data.records)
  if (ids.size !== rows.length || rows.some(r=>!ids.has(r.record_id))) {
    throw Error('The validation batch changed. Refresh the console.')
  }
  return {batch:data.batch, seen:new Set(data.items.filter(i=>i.reviewed).map(i=>i.record_id))}
}

export async function editor(id,batch,dialog,signal,reload) {
  const box=document.createElement('section')
  box.className='journal'
  box.textContent='Loading review history…'
  dialog.append(box)
  try {
    const data=await request('/'+encodeURIComponent(id),signal)
    if (!box.isConnected) return
    if(data.batch!==batch) throw Error('Queue changed. Refresh the console.')
    const previous=data.items[0]
    const revision=previous?.revision || 0
    let name=''
    try {name=localStorage.getItem('iq:reviewer')||''} catch {}
    box.innerHTML=`<form>
      <label>Reviewer name<input name="reviewer" required maxlength="60" placeholder="Your name" autocomplete="off" value="${escapeText(name)}"></label>
      <label>Review note<textarea name="note" rows="3" maxlength="1000" placeholder="What did you check?"></textarea></label>
      <label class="complete"><input type="checkbox" name="reviewed" ${previous?.reviewed?'checked':''}> Mark reviewed</label>
      <small>Clear the checkbox to leave this record pending. Notes are visible to everyone using this server.</small>
      <div class="actions"><button type="submit" class="primary">Save review</button><button type="button" data-act="refresh" class="text">Refresh queue</button></div>
      <p aria-live="polite"></p></form>
      <h3>History · ${data.items.length}</h3>
      ${data.items.length?data.items.map(item=>`<article>
       <strong>${escapeText(item.reviewer)}</strong> · ${item.reviewed?'Reviewed':'Pending'}
       <small>${escapeText(new Date(item.saved_at).toLocaleString())} · Revision ${item.revision}</small>
       <div>${escapeText(item.note)}</div></article>`).join(''):'<p>No saved reviews yet.</p>'}`
    const form=box.querySelector('form')
    const button=form.querySelector('[type=submit]')
    const status=form.querySelector('[aria-live]')
    form.onsubmit=async e=>{
      e.preventDefault()
      const fields=new FormData(form)
      const reviewer=fields.get('reviewer').trim()
      if(!reviewer){status.textContent='Enter your name.';return}
      if(button.disabled)return
      button.disabled=true
      status.textContent='Saving…'
      try {
        await request('/'+encodeURIComponent(id),signal,{
          batch,revision,reviewer,note:fields.get('note'),reviewed:fields.has('reviewed')
        })
        try {localStorage.setItem('iq:reviewer',reviewer)} catch {}
        if(box.isConnected&&dialog.open){dialog.close();reload()}
      }catch(err){status.textContent=err.message;button.disabled=false}
    }
  } catch(err) {box.textContent=err.message}
}
