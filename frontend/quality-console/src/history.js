import {apiFetch} from './session.js'
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const date=x=>x.created.slice(0,19).replace('T',' ')
export function rows(b){
 const merged=new Map()
 for(const key of ['classifier','isolation_forest']){
  for(const r of b.result[key]){
   merged.set(r.record_id,{...(merged.get(r.record_id)||r),[key]:r.rank})
  }
 }
 return [...merged.values()]
}
export function metrics(b){
 const rate=(v,n)=>(v*100/n).toFixed(2)+'%'
 return [b.records,b.missing,rate(b.missing,b.records*590),b.result.reviews_per_model,b.shared,b.selected,rate(b.selected,b.records)]
}
const labels=['Records','Missing readings','Missing rate','Per model','On both lists','Distinct reviews','Review workload']
export function csv(b){
 return [['batch_id','created_utc','username','model_version','records','missing_readings','record_id','classifier_rank','isolation_rank','failure_score','anomaly_score','missing_sensors','review_only'],
 ...rows(b).map(r=>[b.id,b.created,b.owner,b.model,b.records,b.missing,r.record_id,r.classifier||'',r.isolation_forest||'',r.failure_score,r.anomaly_score,r.missing_sensors,true])]
}
export function archive(el,download){
 const controller=new AbortController(),picked=new Set()
 let page=0,query='',day='',token=0,opened=[]
 el.innerHTML=`<section class="card padded"><form class="histFilters"><label>Find a batch<input type="search" maxlength="80" placeholder="ID, uploader or model"></label><label>Upload date · UTC<input type="date"></label><button class="outline">Search</button><button type="reset" class="text">Reset</button></form>
 <div class="axHead"><h2>Prediction runs</h2><div class="actions"><button class="text" id="unpick">Clear selection</button><button id="compare" class="primary" disabled>Compare (0/2)</button></div></div>
 <p role="status"></p><div class="axScroll" id="runs"></div>
 <div class="axHead"><button class="outline" id="prev">Previous</button><small></small><button class="outline" id="next">Next</button></div></section>
 <section id="savedDetail" class="card padded" hidden></section>`
 const get=s=>el.querySelector(s),detail=get('#savedDetail')
 const message=t=>get('[role=status]').textContent=t
 async function read(path){
  const res=await apiFetch('/api/v1/batches'+path,{signal:controller.signal,cache:'no-store'})
  if(!res.ok)throw Error('Unable to open history. HTTP '+res.status+'. Check your access and server.')
  return res.json()
 }
 function sync(){
  get('#compare').disabled=picked.size!==2
  get('#compare').textContent=`Compare (${picked.size}/2)`
  for(const box of el.querySelectorAll('[data-pick]')){
   box.checked=picked.has(box.dataset.pick)
   box.disabled=!box.checked&&picked.size===2
  }
 }
 async function list(){
  const t=++token
  detail.hidden=true;get('#runs').replaceChildren();message('Loading batches…')
  get('#prev').disabled=get('#next').disabled=true
  try{
   const res=await read('?'+new URLSearchParams({q:query,day,offset:page*20}))
   if(token!==t)return
   message(res.items.length?'Choose two runs to compare, or open one to export its shortlist.':'No matching batches. Run a prediction to create a new entry.')
   get('small').textContent='Page '+(page+1)
   get('#prev').disabled=page===0;get('#next').disabled=!res.more
   if(res.items.length)get('#runs').innerHTML=`<table><thead><tr><th>Select</th><th>Batch / UTC</th><th>Uploader</th><th>Records</th><th>Shortlist</th><th>Model</th><th>Details</th></tr></thead><tbody>${res.items.map(b=>`<tr><td><input type="checkbox" aria-label="Select ${esc(b.id)}" data-pick="${esc(b.id)}"></td><td><b>${esc(b.id.slice(0,10))}</b><br>${date(b)}</td><td>${esc(b.display)}<br>@${esc(b.owner)}</td><td>${b.records}</td><td>${b.selected}</td><td>${esc(b.model)}</td><td><button class="outline" data-open="${esc(b.id)}">Open</button></td></tr>`).join('')}</tbody></table>`
   sync()
  }catch(e){if(t===token)message(e.message)}
 }
 async function open(ids){
  const t=++token
  detail.hidden=true;message('Opening saved results…')
  try{
   const batches=await Promise.all(ids.map(id=>read('/'+encodeURIComponent(id))))
   if(t!==token)return
   opened=batches;message('Saved results loaded below.')
   const a=batches[0],pair=batches.length===2
   detail.innerHTML=`<h2>${pair?'Batch comparison':'Saved shortlist'}</h2>
   <div class="histCards">${batches.map((b,i)=>`<div><b>${i?'B':'A'} · ${esc(b.model)}</b><p>${esc(b.id)}<br>${date(b)} UTC · @${esc(b.owner)}</p><button class="outline" data-save="${i}">Export ${i?'B':'A'} CSV ↓</button></div>`).join('')}</div>
   ${pair&&a.model!==batches[1].model?'<p>Different model versions. Interpret selection differences cautiously.</p>':''}
   <div class="axScroll"><table><thead><tr><th>Measure</th><th>A</th>${pair?'<th>B</th>':''}</tr></thead><tbody>${labels.map((l,i)=>`<tr><td>${l}</td>${batches.map(b=>`<td>${metrics(b)[i]}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
   <p>Shortlists are for human review. Uploaded batches have no verified labels. Selection rates cannot measure accuracy.</p>
   ${pair?'':`<div class="axScroll"><table><thead><tr><th>Record</th><th>Classifier rank</th><th>Forest rank</th><th>Failure score</th><th>Anomaly score</th><th>Missing</th></tr></thead><tbody>${rows(a).map(r=>`<tr><td>${esc(r.record_id)}</td><td>${r.classifier||'—'}</td><td>${r.isolation_forest||'—'}</td><td>${r.failure_score.toFixed(5)}</td><td>${r.anomaly_score.toFixed(5)}</td><td>${r.missing_sensors}</td></tr>`).join('')}</tbody></table></div>`}`
   detail.hidden=false;detail.scrollIntoView({block:'start'})
  }catch(e){if(t===token)message(e.message)}
 }
 get('form').onsubmit=e=>{e.preventDefault();query=get('[type=search]').value;day=get('[type=date]').value;page=0;list()}
 get('form').onreset=()=>{query=day='';page=0;list()}
 get('#prev').onclick=()=>{page--;list()}
 get('#next').onclick=()=>{page++;list()}
 get('#compare').onclick=()=>open([...picked])
 get('#unpick').onclick=()=>{picked.clear();sync()}
 get('#runs').onchange=e=>{const id=e.target.dataset.pick;if(id){if(e.target.checked)picked.add(id);else picked.delete(id);sync()}}
 get('#runs').onclick=e=>{if(e.target.dataset.open)open([e.target.dataset.open])}
 detail.onclick=e=>{const b=opened[e.target.dataset.save];if(b)download('secom-'+b.id,csv(b))}
 list()
 return ()=>controller.abort()
}
