import {apiFetch} from './session.js'
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const stamp=x=>x.slice(0,19).replace('T',' ')
export function week(asOf,days){
 const end=Date.parse(asOf.slice(0,10)+'T00:00:00Z')
 return Array.from({length:7},(_,i)=>{
  const day=new Date(end-(6-i)*86400000).toISOString().slice(0,10)
  return days.find(d=>d.day===day)||{day,records:0,batches:0}
 })
}
export function size(bytes){
 if(bytes==null)return 'Unavailable'
 return bytes>=1048576?(bytes/1048576).toFixed(2)+' MiB':bytes>=1024?(bytes/1024).toFixed(1)+' KiB':bytes+' B'
}
export function adminPanel(el,user){
 const ctrl=new AbortController()
 let offset=0,serial=0,mode='records',snapshot,busy=false
 async function request(url,body){
  const r=await apiFetch(url,{signal:ctrl.signal,cache:'no-store',...(body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})})
  const v=await r.json().catch(()=>null)
  if(!r.ok||!v)throw Error(typeof v?.detail==='string'?v.detail:'Service unavailable (HTTP '+r.status+')')
  return v
 }
 const get=id=>el.querySelector('#'+id)
 el.innerHTML=`<div class="axHead"><div role="status" id="admStatus"></div><button class="outline" id="admRefresh">Refresh</button></div><div id="admContent"></div>`
 function chart(){
  const days=week(snapshot.as_of,snapshot.days),max=Math.max(1,...days.map(d=>d[mode]))
  get('admPlot').innerHTML=days.map(d=>`<div title="${d.day} · ${d.batches} batches · ${d.records} records"><strong>${d[mode]}</strong><div><i style="height:${100*d[mode]/max}%"></i></div><small>${d.day.slice(5)}</small></div>`).join('')
  for(const b of el.querySelectorAll('[data-chart]'))b.setAttribute('aria-pressed',String(b.dataset.chart===mode))
 }
 function paint(s,api,model){
  snapshot=s
  const t=s.totals,active=s.accounts.filter(a=>a.active).length
  const stats=[['Records scored',t?.records,'Includes repeat uploads'],['Saved batches',t?.batches,'Successful archived runs'],['Shortlist entries',t?.selected,'Distinct within each batch'],['Active accounts',active+' / '+s.accounts.length,s.sessions+' unexpired sessions']]
  const line=(a,b)=>`<div class="admLine"><span>${esc(a)}</span><strong>${esc(b)}</strong></div>`
  get('admContent').innerHTML=`<div class="admTiles">${stats.map(([label,n,hint])=>`<div class="card padded"><span>${label}</span><b>${n??'—'}</b><small>${hint}</small></div>`).join('')}</div>
  <div class="admSplit"><section class="card padded"><div class="axHead"><h2>Prediction activity</h2><div class="axTabs"><button data-chart="records">Records</button><button data-chart="batches">Batches</button></div></div>
  <p>Last seven days · UTC · Archived uploads only</p>${t?'<div id="admPlot"></div>':'<p>Archive unavailable in this environment.</p>'}</section>
  <section class="card padded"><h2>Service health</h2>${line('API /health',api?'Responding':'Unavailable')}${line('Model bundle',model?.ready?model.model_version:model?.reports_only?'Reports only':'Unavailable')}
  <h3>Database usage</h3>${['accounts','predictions','reviews'].map(k=>line(k,size(s.storage[k]))).join('')}
  <small>Local SQLite files including sidecars. 0 B can mean no database yet.</small></section></div>
  <section class="card padded"><div class="axHead"><h2>Team access</h2><button class="outline" data-act="users">Add or manage accounts</button></div>
  <p>Role changes sign the user out. Administrators can view every saved batch and manage the team.</p>
  <div class="axScroll"><table><thead><tr><th>Member</th><th>Status</th><th>Role</th><th>Action</th></tr></thead><tbody>
  ${s.accounts.map((a,i)=>`<tr><td>${esc(a.display)} · @${esc(a.username)}</td><td>${a.active?'Enabled':'Disabled'}</td>${a.username===user.username?'<td>admin</td><td>You</td>':`<td><select aria-label="Role for ${esc(a.username)}" id="admRole${i}">${['frontend','data','backend','admin'].map(k=>`<option ${k===a.role?'selected':''}>${k}</option>`).join('')}</select></td><td><button class="outline" data-role-index="${i}">Save role</button></td>`}</tr>`).join('')}</tbody></table></div></section>
  <section class="card padded"><h2>Account activity</h2><p>Successful sign-ins, sign-outs and account changes since Phase 24 · UTC</p><div class="axScroll"><table><thead><tr><th>Time</th><th>Actor</th><th>Event</th><th>Target</th></tr></thead><tbody>${s.events.map(e=>`<tr><td>${esc(stamp(e.stamp))}</td><td>${esc(e.actor)}</td><td>${esc(e.event)}</td><td>${esc(e.target||'—')}</td></tr>`).join('')||'<tr><td colspan="4">No events yet.</td></tr>'}</tbody></table></div>
  <div class="axHead"><button id="admPrev" class="outline" ${offset?'':'disabled'}>Newer</button><small>Page ${offset/25+1}</small><button id="admNext" class="outline" ${s.more?'':'disabled'}>Older</button></div></section>`
  if(t){
   chart()
   for(const b of el.querySelectorAll('[data-chart]'))b.onclick=()=>{mode=b.dataset.chart;chart()}
  }
  get('admPrev').onclick=()=>{offset=Math.max(0,offset-25);refresh()}
  get('admNext').onclick=()=>{offset+=25;refresh()}
  for(const b of el.querySelectorAll('[data-role-index]'))b.onclick=async()=>{
   if(busy)return
   const i=b.dataset.roleIndex,a=s.accounts[i],role=get('admRole'+i).value
   if(role===a.role)return
   if(!confirm('Change @'+a.username+' from '+a.role+' to '+role+' and end their sessions?'))return
   busy=true;b.disabled=true
   try{
    await request('/api/v1/admin/role/'+encodeURIComponent(a.username),{previous:a.role,role})
    offset=0;await refresh('Role updated. ')
   }catch(e){if(!ctrl.signal.aborted)window.alert(e.message)}
   finally{busy=false;b.disabled=false}
  }
 }
 async function refresh(msg=''){
  const token=++serial
  get('admStatus').textContent='Checking services…'
  try{
   const [s,api,model]=await Promise.all([request('/api/v1/admin/summary?offset='+offset),request('/health').catch(()=>null),request('/api/v1/model/status').catch(()=>null)])
   if(token!==serial||ctrl.signal.aborted)return
   paint(s,api,model)
   get('admStatus').textContent=msg+'Updated '+stamp(s.as_of)+' UTC'+(s.errors.length?' · Database check failed: '+s.errors.join(', '):'')
  }catch(e){if(!ctrl.signal.aborted&&token===serial){get('admContent').replaceChildren();get('admStatus').textContent=e.message}}
 }
 get('admRefresh').onclick=()=>{offset=0;refresh()}
 el.closest('.shell').parentElement.querySelector('#dialog').addEventListener('close',()=>refresh(),{signal:ctrl.signal})
 refresh()
 return ()=>ctrl.abort()
}
