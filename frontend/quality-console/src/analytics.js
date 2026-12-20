const safe = x => String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const rate = (n,total) => total ? 100*n/total : null
const pct = x => x==null?'—':x.toFixed(1)+'%'
const tabs = (action,choices,value) => `<div class="axTabs">${choices.map(x=>`<button data-act="${action}:${x}" aria-pressed="${value===x}">${x}</button>`).join('')}</div>`
export function measures({q,m,journal}){
 const models=[['Classifier',m.classifier,q.reviews_per_model],['Isolation Forest',m.isolation,q.reviews_per_model],['Combined lists',m.failures-m.missed_by_both,q.unique_reviews]].map(([name,hits,n])=>({
 name,hits,n,Recall:rate(hits,m.failures),Precision:rate(hits,n),Workload:rate(n,q.records)}))
 const people=new Map()
 for(const item of journal?.items||[]){
  const row=people.get(item.reviewer)||{name:item.reviewer,done:0,pending:0,last:''}
  row[item.reviewed?'done':'pending']++
  if(item.saved_at>row.last)row.last=item.saved_at
  people.set(item.reviewer,row)
 }
 return {models,people:[...people.values()].sort((a,b)=>b.done-a.done || b.last.localeCompare(a.last))}
}
const cell=x=>/^[\s]*[=+@-]/.test(x)?"'"+x:x
export function reportRows(s){
 const {models,people}=measures(s)
 const rows=[['section','item','metric','value','unit'],
 ['scope',s.preview?'Preview':'Historical validation','model',cell(s.version),'version'],
 ['scope','Validation','records',s.q.records,'records'],['scope','Validation','failures',s.m.failures,'records'],
 ['scope','Both missed','failures',s.m.missed_by_both,'records'],
 ['scope','Journal','reviewed',s.journal?s.journal.seen.size:'unavailable','records']]
 for(const r of models)for(const k of ['hits','n','Recall','Precision','Workload'])
 rows.push(['model',r.name,k==='n'?'selected':k,r[k]??'',k==='hits'||k==='n'?'records':'%'])
 for(const r of s.d.flagged)rows.push(['sensor',r.sensor,'median shift',r.shift_iqr??'','IQR'],['sensor',r.sensor,'missing change',r.missing_change_pp,'percentage points'])
 for(const r of people)for(const k of ['done','pending','last'])rows.push(['latest review',cell(r.name),k,r[k],k==='last'?'UTC':'records'])
 return rows
}
export function analysis(s){
 const {q,m,d,journal,metric,layer}=s
 const {models,people}=measures(s)
 const missing=layer==='Missing',unit=missing?' pp':' IQR'
 const tiles=d.flagged.map(r=>({id:r.sensor,v:missing?r.missing_change_pp:r.shift_iqr})).sort((a,b)=>a.id.localeCompare(b.id))
 const peak=Math.max(0,...tiles.map(t=>Math.abs(t.v??0)))||1
 const done=journal?.seen.size
 return `<div class="ax">
 <section class="card padded axHero"><div><small>SECOM / ${safe(s.version)}</small><h2>${models[2].hits} <span>of ${m.failures} failures found</span></h2>
 Both lists selected ${q.unique_reviews} distinct records. ${m.missed_by_both} failures went undetected.</div>
 <div class="axDial" style="--fill:${rate(models[2].hits,m.failures)||0}%"><b>${pct(models[2].Recall)}</b></div></section>
 <section class="card padded"><div class="axHead"><h2>Model comparison</h2>${tabs('measure',['Recall','Precision','Workload'],metric)}</div>
 <p>${metric} · ${{Recall:'Share of known failures selected',Precision:'Share of selected records that failed',Workload:'Share of all validation records selected'}[metric]}</p>
 ${models.map((r,i)=>`<div class="axBar"><div>${r.name}<small>${r.hits} failures in ${r.n} selections</small></div><div><i style="width:${r[metric]||0}%;background:${['#a5cb46','#65bfbe','#ad91f5'][i]}"></i></div><strong>${pct(r[metric])}</strong></div>`).join('')}
 <p>Combining the lists requires ${q.unique_reviews-q.reviews_per_model} additional reviews. <button class="text" data-act="go:models">View model details →</button></p></section>
 <section class="card padded"><div class="axHead"><h2>Sensor heatmap</h2>${tabs('layer',['Missing','Median'],layer)}</div>
 <p>${tiles.length} flagged sensors · ${missing?'Change in missing readings in percentage points':'Median shift in training IQRs'} · Validation vs training</p>
 <div class="axGrid">${tiles.map(({id,v})=>{
 const val=v==null?'N/A':(v>0?'+':'')+v.toFixed(2)
 return `<button data-act="sensor:${safe(id)}" title="${safe(id)} · ${val}${unit}" style="--heat:${v<0?'245,141,92':'183,237,78'};--int:${v==null?0:.06+.36*Math.sqrt(Math.abs(v)/peak)}"><small>${safe(id.slice(-3))}</small>${val}</button>`}).join('')}</div>
 <p>Orange decreases · Lime increases · Darker backgrounds indicate smaller changes in dark mode. Select a sensor for details. N/A means unavailable.</p></section>
 <section class="card padded"><div class="axHead"><h2>Reviewer activity</h2><strong>${journal?done+' / '+q.unique_reviews+' reviewed':'History unavailable'}</strong></div>
 ${journal?`<p>${q.unique_reviews-done} pending, including ${q.unique_reviews-journal.items.length} without a saved decision. Only the latest revision of each record counts. Earlier names may be self-entered.</p>`:''}
 ${people.length?`<div class="axScroll"><table><thead><tr><th>Reviewer</th><th>Reviewed</th><th>Marked pending</th><th>Last saved (UTC)</th></tr></thead><tbody>${people.map(p=>`<tr><td>${safe(p.name)}</td><td>${p.done}</td><td>${p.pending}</td><td>${safe(p.last.slice(0,16).replace('T',' '))}</td></tr>`).join('')}</tbody></table></div>`:journal?'<p>No saved decisions for this batch yet.</p>':'<p>Use the full server to see team activity.</p>'}</section></div>`
}
