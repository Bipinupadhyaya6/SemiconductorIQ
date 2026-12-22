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
function accountsPanel(el,user){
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

export function adminPanel(el,user){
 el.innerHTML=`<div class="axTabs opsSwitch"><button data-view35="accounts">Accounts & activity</button><button data-view35="health">System health</button></div><div class="opsBody"></div>`
 let stop
 const buttons=el.querySelectorAll('[data-view35]'), body=el.querySelector('.opsBody')
 function open(view){
  stop?.()
  for(const button of buttons)button.setAttribute('aria-pressed',String(button.dataset.view35===view))
  body.replaceChildren()
  stop=view==='health'?healthPanel(body):accountsPanel(body,user)
 }
 for(const button of buttons)button.onclick=()=>open(button.dataset.view35)
 open('accounts')
 return ()=>stop?.()
}

function healthPanel(el){
 const ctrl=new AbortController()
 let state, key='health_ms', hours=6, loading=false
 const fields=[
  ['health_ms','API latency','ms'],['cpu_pct','CPU','%'],
  ['available_mib','Available RAM','MiB'],['disk_pct','Disk used','%']
 ]
 const time=(ts,day=false)=>new Date(ts*1000).toISOString().slice(day?5:11,16).replace('T',' ')
 const q=s=>el.querySelector(s)
 const item=(a,b,c)=>`<div class="opsItem"><span>${a}</span><b>${b}</b><small>${c}</small></div>`
 el.innerHTML=`<div class="opsBar"><div><h2>System health</h2><p id="opsStamp" role="status">Reading VM samples…</p></div><button class="outline" id="opsRefresh">Refresh</button></div><div id="opsData"></div>`
 function paint(){
  const {now,samples,events}=state,last=samples.at(-1),stale=!last||now-last.ts>720
  const bad=last&&(last.alerts.length||last.health_http!=='200'||last.guest_http!=='401'||['failed','stalled'].includes(last.deployment)||!['ok','writing'].includes(last.backup))
  const status=!last?'No samples':stale?'Data delayed':bad?'Check alerts':'No active alerts'
  q('#opsStamp').textContent=last?'Last sample '+time(last.ts,true)+' UTC · Sampled about every 5 min':'No usable samples in the last 24 hours. Check the monitoring timer.'
  const plot=last?`<div class="opsKpi">${fields.map(([id,name,unit])=>`<button data-metric="${id}" aria-pressed="${key===id}"><span>${name}</span><strong>${last[id]} <small>${unit}</small></strong></button>`).join('')}</div>
   <div class="opsBar"><h2 id="opsTitle"></h2><div class="axTabs">${[1,6,24].map(n=>`<button data-hours="${n}" aria-pressed="${n===hours}">${n}h</button>`).join('')}</div></div>
   <div id="opsGraph"></div><div class="opsFacts">${item('Daily backup',esc(last.backup),'Snapshot check')}${item('Deployment',esc(last.deployment),'Last recorded status')}${item('Guest access',esc(last.guest_http),last.guest_ms+' ms · Expected 401')}${item('Disk free',last.free_gib+' GiB','Home volume')}</div>`:''
  const changes=[]
  let prev=''
  for(const row of samples){
   const text=row.alerts.join(' · ')
   if(text!==prev)changes.unshift(item(time(row.ts,true),esc(text||'Recovered'),text?'Alert':'Clear'))
   prev=text
  }
  q('#opsData').innerHTML=`<section class="card padded opsHero"><div class="opsBar"><span class="opsTag">AZURE VM  /  PRODUCTION</span><b class="opsPill ${stale||bad?'opsWarn':''}">${status}</b></div>${plot}</section>
  <div class="opsLists"><section class="card padded"><h2>Release timeline <small>UTC</small></h2>${events.map(e=>item(time(e.ts,true),esc(e.commit),esc(e.mode+' · '+e.status))).join('')||'<p>No release history available.</p>'}</section>
  <section class="card padded"><h2>Alert history <small>24h · UTC</small></h2>${changes.slice(0,12).join('')||`<p>${last?'No recorded alerts in available samples.':'Awaiting monitoring data.'}</p>`}</section></div>`
  if(!last)return
  for(const b of el.querySelectorAll('[data-metric],[data-hours]')) b.onclick=()=>{
   if(b.dataset.metric)key=b.dataset.metric
   else hours=Number(b.dataset.hours)
   graph()
  }
  graph()
 }
 function graph(){
  for(const b of el.querySelectorAll('[data-metric],[data-hours]'))b.setAttribute('aria-pressed',String(b.dataset.metric===key||Number(b.dataset.hours)===hours))
  const [,name,unit]=fields.find(f=>f[0]===key)
  const end=state.now,start=end-hours*3600,rows=state.samples.filter(r=>r.ts>=start && (key!=='health_ms'||r.health_http==='200'))
  const g=q('#opsGraph')
  q('#opsTitle').textContent=name+(key==='health_ms'?' · /health':'')
  if(!rows.length){g.textContent='No readings for this period.';return}
  const top=unit==='%'?100:Math.max(1,Math.ceil(Math.max(...rows.map(r=>r[key]))*1.15))
  const x=r=>Math.min(1000,1000*(r.ts-start)/(end-start)), y=r=>178-166*r[key]/top
  const groups=[]
  rows.forEach((r,i)=>{if(!i||r.ts-rows[i-1].ts>700)groups.push([]);groups.at(-1).push(r)})
  g.innerHTML=`<div class="opsBar"><small>0 – ${top} ${unit} · ${rows.length} samples</small><output></output></div>
  <svg viewBox="0 0 1000 190" preserveAspectRatio="none" role="img" aria-label="${name} over ${hours} hours">
   <defs><linearGradient id="opsFade" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".28"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>
   ${[12,54,95,136,178].map(h=>`<path d="M0 ${h}H1000" stroke="var(--edge)"/>`).join('')}
   ${groups.map(group=>{
    const d='M'+group.map(r=>x(r)+','+y(r)).join(' L')
    return `<path fill="url(#opsFade)" d="${d} L${x(group.at(-1))},178 L${x(group[0])},178Z"/><path d="${d}" fill="none" stroke="currentColor" stroke-width="2.5" vector-effect="non-scaling-stroke"/>`
   }).join('')}
   ${rows.map(r=>`<circle cx="${x(r)}" cy="${y(r)}" r="2.5" fill="currentColor"/>`).join('')}
   <line y1="0" y2="184" stroke="currentColor" stroke-dasharray="4 4"/><circle id="opsDot" r="6" fill="currentColor"/>
  </svg><div class="opsBar"><small>${time(start)}</small><small>UTC</small><small>${time(end)}</small></div>
  <input type="range" min="0" max="${rows.length-1}" value="${rows.length-1}" aria-label="Inspect sample">`
  const rail=g.querySelector('input'),svg=g.querySelector('svg'),line=svg.querySelector('line')
  function show(i){
   const r=rows[i], label=time(r.ts,true)+' UTC · '+r[key]+' '+unit
   rail.value=i;rail.setAttribute('aria-valuetext',label)
   g.querySelector('output').textContent=label
   for(const attr of ['x1','x2'])line.setAttribute(attr,x(r))
   q('#opsDot').setAttribute('cx',x(r));q('#opsDot').setAttribute('cy',y(r))
  }
  rail.oninput=()=>show(+rail.value)
  svg.onpointermove=e=>{
   const bounds=svg.getBoundingClientRect(),px=1000*(e.clientX-bounds.left)/bounds.width
   show(rows.reduce((i,r,j)=>Math.abs(x(r)-px)<Math.abs(x(rows[i])-px)?j:i,0))
  }
  show(rows.length-1)
 }
 async function refresh(){
  if(loading||ctrl.signal.aborted)return
  loading=true
  q('#opsRefresh').disabled=true
  try{
   const r=await apiFetch('/api/v1/admin/system-health',{cache:'no-store',signal:ctrl.signal})
   if(!r.ok)throw Error()
   state=await r.json()
   if(!ctrl.signal.aborted)paint()
  }catch{
   if(!ctrl.signal.aborted){
    q('#opsData').replaceChildren()
    q('#opsStamp').textContent='Monitoring unavailable. Check your access or retry.'
   }
  }finally{loading=false;if(!ctrl.signal.aborted)q('#opsRefresh').disabled=false}
 }
 q('#opsRefresh').onclick=refresh
 const timer=setInterval(()=>{if(!document.hidden)refresh()},60000)
 refresh()
 return ()=>{clearInterval(timer);ctrl.abort()}
}
