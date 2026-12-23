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
 const evidence=checkedProcess(s)
 if(evidence){
  for(const day of evidence.days)rows.push(['day',day.date,'records',day.records,'records'],['day',day.date,'failures',day.failures,'records'],['day',day.date,'failure rate',rate(day.failures,day.records)??'','%'])
  for(const pair of evidence.pairs){
   const label=pair.left+' / '+pair.right
   rows.push(['pair',label,'observations',pair.n,'records'],['pair',label,'Pearson',pair.r??'','r'])
  }
 }
 const scenario=budgetScenario(s)
 if(scenario)for(const r of scenario.rows)for(const key of ["reviews","found","missed","recall","precision"])
  rows.push(["budget simulation",r.name,key,r[key],["recall","precision"].includes(key)?"%":"records"])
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
 ${canReport45(s)?`<section class="card padded summary45"><div><h2>Manufacturing quality report</h2>
 <p>Full validation period · ${pct(rate(q.unique_reviews,q.records))} workload · ${pct(rate(models[2].hits,q.unique_reviews))} precision · ${d.flagged.length} flagged sensors</p></div>
 <button class="primary" data-act="quality45">Print summary / PDF</button></section>`:''}
 ${budgetPanel(s)}
 ${experimentPanel(s)}
 ${processPanel(s)}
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

function checkedProcess(s){
 const p=s.process
 if(!p||!Array.isArray(p.days)||!Array.isArray(p.pairs)||!Array.isArray(p.sensors))return null
 const count=x=>Number.isInteger(x)&&x>=0&&x<=s.q.records
 if(p.days.length!==10||!p.days.every((d,i)=>d&&d.date===new Date(Date.UTC(2008,8,26+i)).toISOString().slice(0,10)&&count(d.records)&&count(d.failures)&&d.failures<=d.records))return null
 if(p.days.reduce((a,d)=>a+d.records,0)!==s.q.records||p.days.reduce((a,d)=>a+d.failures,0)!==s.m.failures)return null
 const ids=p.sensors
 if(ids.length!==8||new Set(ids).size!==8||!ids.every(id=>typeof id==='string'&&/^sensor_[0-9]{3}$/.test(id)))return null
 if(p.pairs.length!==28||!p.pairs.every(x=>x&&ids.includes(x.left)&&ids.includes(x.right)&&ids.indexOf(x.left)>ids.indexOf(x.right)&&count(x.n)&&(x.r===null||(x.n>=20&&Number.isFinite(x.r)&&Math.abs(x.r)<=1))))return null
 return new Set(p.pairs.map(x=>x.left+x.right)).size===28?p:null
}

function schematic(s){
 const filter=s.wafer36||'All',found=s.m.failures-s.m.missed_by_both
 const groups=[['Found',found,'#c4fa51'],['Missed',s.m.missed_by_both,'#ff9566'],['Passed',s.q.records-s.m.failures,'#393d41']]
 let pos=0,rects=''
 for(const [y,n] of [7,11,13,15,15,15,17,17,17,17,17,15,15,15,13,11,5].entries()){
  for(let x=0;x<n;x++){
   const index=(pos++*89)%235
   const [name,,color]=groups[index<found?0:index<s.m.failures?1:2]
   rects+=`<rect x="${110+(x-(n-1)/2)*12-5}" y="${9+y*12}" width="10" height="10" rx="1.6" fill="${color}" opacity="${filter==='All'||filter===name?1:.14}"/>`
  }
 }
 return `<section class="card padded"><div class="axHead"><h2>Failure coverage</h2><button class="text" data-act="wafer36:All">Show all</button></div>
 <p>Simulated wafer layout · Historical counts</p><div class="w36">
 <svg viewBox="0 0 220 220" role="img" aria-label="Schematic of 235 records, ${found} failures selected and ${s.m.missed_by_both} missed"><circle cx="110" cy="110" r="109" fill="#0b0c0e" stroke="#62666a"/>${rects}</svg>
 <div>${groups.map(([name,n,color])=>`<button data-act="wafer36:${name}" aria-pressed="${filter===name}"><i style="background:${color}"></i>${name}<b>${n}</b></button>`).join('')}</div></div>
 <small>Found means selected by either model. Passed includes all passing records. Positions are illustrative. SECOM provides no die coordinates.</small></section>`
}

function trendPanel(p,s){
 const mode=s.display36||'Rate',pick=s.window36||'All'
 const value=d=>mode==='Rate'?rate(d.failures,d.records):d.records?d.failures:null
 const peak=Math.max(1,...p.days.map(d=>value(d)??0))
 const chosen=p.days.find(d=>d.date===pick)||{records:s.q.records,failures:s.m.failures}
 return `<section class="card padded"><div class="axHead"><h2>Daily failures</h2>${tabs('display36',['Rate','Count'],mode)}</div>
 <p aria-live="polite">${safe(chosen.date||'Entire period')} · ${chosen.failures} failures in ${chosen.records} records · ${pct(rate(chosen.failures,chosen.records))}</p>
 <div class="trend36">${p.days.map(d=>{
  const val=value(d),label=mode==='Rate'?pct(val):val??'—'
  return `<button data-act="day36:${d.date}" aria-pressed="${pick===d.date}" aria-label="${d.date}, ${d.failures} failures in ${d.records} records"><b>${label}</b><span><i style="height:${100*(val??0)/peak}%"></i></span><small>${d.date.slice(5).replace('-','/')}</small></button>`
 }).join('')}</div><div class="axHead"><small>2008 · First and last days are partial. — means no records.</small><button class="text" data-act="day36:All">Reset date</button></div></section>`
}

function matrix(p,selected){
 const idx=selected??0,pair=p.pairs[idx]||p.pairs[0]
 const number=x=>x==null?'—':x.toFixed(2).replace(/^-0\.00$/,'0.00')
 const cells=p.sensors.map(a=>`<b>${a.slice(-3)}</b>`+p.sensors.map(b=>{
  if(a===b)return '<span>·</span>'
  const i=p.pairs.findIndex(x=>(x.left===a&&x.right===b)||(x.left===b&&x.right===a))
  const {r,n}=p.pairs[i]
  return `<button data-act="pair36:${i}" aria-label="${a} and ${b}, r ${number(r)}, n ${n}" aria-pressed="${idx===i}" style="background:rgba(${r<0?'242,134,89':'158,211,58'},${r==null?0:.08+.46*Math.abs(r)})">${number(r)}</button>`
 }).join('')).join('')
 return `<section class="card padded"><div class="axHead"><h2>Sensor correlations</h2><small>Full validation period · Pearson r</small></div>
 <p>Eight sensors from saved case evidence. Select a pair to inspect the shared readings.</p>
 <div class="mxWrap36"><div class="mx36"><span></span>${p.sensors.map(id=>`<b>${id.slice(-3)}</b>`).join('')}${cells}</div></div>
 <p class="pair36" aria-live="polite">${pair.left} × ${pair.right} · ${pair.r===null?'Unavailable':'r = '+pair.r.toFixed(4)} · ${pair.n} paired readings</p>
 <small>Orange indicates negative correlation and lime indicates positive correlation. Missing readings are excluded per pair. A dash means fewer than 20 paired readings or undefined correlation. Correlation alone cannot identify a cause.</small></section>`
}

export function processPanel(s){
 if(s.q.records!==235||s.m.failures!==17||s.preview)return ''
 const p=checkedProcess(s)
 const cases=(s.cases||[]).filter(c=>/^secom-[0-9]{6}$/.test(c.record_id))
 return `<div id="process36"><div class="split36">${schematic(s)}
 ${p?trendPanel(p,s):'<section class="card padded"><h2>Daily failures and correlations unavailable</h2><p>Check the original SECOM files on the server. Other saved reports remain available.</p></section>'}</div>
 ${cases.length?`<section class="card padded"><div class="axHead"><h2>Investigate selected failures</h2><small>Saved evidence · Human review</small></div>
 <p>Both models flagged ${s.m.shared??0} shared failure${s.m.shared===1?"":"s"}. Compare input effects and check the measurement history before assigning a cause.</p>
 <div class="cases36">${cases.map(c=>`<div><button class="text" data-act="case:${c.record_id}">${c.record_id} ↗</button><small>Ranks · Classifier ${safe(c.classifier_rank)} / Isolation ${safe(c.isolation_rank)}</small><button class="outline" data-act="ask:${c.record_id}">Ask IQ</button></div>`).join('')}</div></section>`:''}
 ${p?matrix(p,s.pair36):''}</div>`
}

const checkpoints37=[5,10,15,23,30,40,50,60,80,100,120,150,180,210,235]
export function budgetScenario({q,m,process,preview,budgetIndex=5}){
 const curve=process?.budgets
 if(preview||q.records!==235||m.failures!==17||!Array.isArray(curve)||
    curve.length!==checkpoints37.length||!Number.isInteger(budgetIndex)||!curve[budgetIndex])return null
 const fields=['classifier','isolation','merged']
 for(const [i,row] of curve.entries()){
  if(row?.reviews!==checkpoints37[i])return null
  const previous=curve[i-1]
  for(const key of fields){
   const hits=row[key],delta=hits-(previous?.[key]??0)
   if(!Number.isInteger(hits)||hits>17||delta<0||delta>row.reviews-(previous?.reviews??0)||
      17-hits>235-row.reviews)return null
  }
 }
 if(q.reviews_per_model!==23||q.unique_reviews!==40||curve[3].classifier!==m.classifier||
    curve[3].isolation!==m.isolation||curve[5].merged!==17-m.missed_by_both)return null
 const {reviews,classifier,isolation,merged}=curve[budgetIndex]
 const rows=[['Classifier',classifier],['Isolation Forest',isolation],['Merged ranks',merged],
  ['Random (expected)',reviews*17/235]].map(([name,found])=>({
   name,reviews,found,missed:17-found,recall:rate(found,17),precision:rate(found,reviews)
  }))
 return {reviews,rows}
}

export function budgetResults(s){
 const scenario=budgetScenario(s)
 if(!scenario)return ''
 const {reviews,rows}=scenario
 const gap=rows[2].found-rows[3].found
 const comparison=Math.abs(gap)<1e-9?'match the random average':
  'find '+Math.abs(gap).toFixed(2)+' '+(gap>0?'more':'fewer')+' failures than the random average'
 return `<p>At ${pct(rate(reviews,235))} workload, merged ranks ${comparison}.</p>
 <div class="scroll37"><table aria-label="Historical results at ${reviews} reviews">
 <thead><tr>${['Strategy','Found','Missed','Recall','Precision'].map(x=>`<th scope="col">${x}</th>`).join('')}</tr></thead>
 <tbody>${rows.map((r,i)=>`<tr><th scope="row">${r.name}</th>
 <td>${i===3?r.found.toFixed(2):r.found}</td><td>${i===3?r.missed.toFixed(2):r.missed}</td>
 <td>${pct(r.recall)}<span><i style="width:${r.recall}%"></i></span></td>
 <td>${pct(r.precision)}</td></tr>`).join('')}</tbody></table></div>`
}

function budgetPanel(s){
 const plan=budgetScenario(s)
 if(!plan)return '<section class="card padded"><h2>Review budget simulator</h2><p>Verified validation rankings unavailable.</p></section>'
 return `<section class="card padded sim37"><div class="axHead"><h2>Review budget simulator</h2>
 <strong id="capacity37">${plan.reviews} of 235</strong></div>
 <label for="budget37">Reviews per strategy</label>
 <input type="range" id="budget37" min="0" max="${checkpoints37.length-1}" step="1" value="${s.budgetIndex??5}" aria-valuetext="${plan.reviews} reviews">
 <div class="axHead"><small>5 reviews</small><small>15 budget options</small><small>235 reviews</small></div>
 <div id="results37" aria-live="polite">${budgetResults(s)}</div>
 <p>Merged ranks take the classifier first at each rank, then Isolation Forest, skipping duplicates. Random values are averages for uniform sampling without replacement.</p>
 <small>Full validation period · 17 known failures · Changing the budget leaves the review queue unchanged.</small></section>`
}

// Fixed historical aggregates. Phase 38 uses the Windows rerun, not the Linux refit.
// Columns: label, hits at 10/23/40, average precision, Phase 40 Jaccard at 23.
export const experiments41=[
 ['40 · ThreeWay',[0,2,5],.0968,.834],
 ['40 · RRF10',[1,1,4],.1030,.857],
 ['40 · RRF60',[1,2,4],.1062,.841],
 ['40 · DriftScreen',[0,3,5],.0992,.616],
 ['40 · Classifier',[1,2,3],.1010,null],
 ['40 · Isolation Forest',[1,3,4],.0949,null],
 ['39 · Raw',[0,2,4],.0792,null],
 ['39 · Missing indicators',[0,1,2],.0738,null],
 ['39 · Sensor products',[1,1,3],.0828,null],
 ['39 · DriftScreen',[0,3,5],.0992,null],
 ['39 · Combined features',[0,1,3],.0723,null],
 ['38 · XGBoost',[0,1,2],.0793,null],
 ['38 · LightGBM',[0,2,2],.0782,null],
 ['38 · Rank blend',[0,1,2],.0786,null],
 ['38 · Weighted XGBoost',[0,1,3],.0763,null],
 ['38 · Weighted LightGBM',[0,2,4],.0792,null],
 ['38 · Weighted blend',[0,1,3],.0774,null]
]
const base41=['Merged',[0,2,4],.0951,null], points41=[10,23,40]
function experimentPanel(s){
 if(s.preview||s.q.records!==235||s.m.failures!==17||s.version!=='secom-review-v1')return ''
 const select=(id,label,items,index)=>`<label>${label}<select id="${id}">${items.map((x,i)=>
  `<option ${i===index?'selected':''}>${x}</option>`).join('')}</select></label>`
 return `<section class="card padded lab41"><small>OFFLINE EXPERIMENTS · PHASES 38–40</small>
 <h2>Model comparison lab</h2>
 <p>Historical SECOM snapshot · 235 records · 17 failures. Compare against the Phase 37 merged queue. These controls leave production predictions unchanged.</p>
 <div class="controls41">${select('strategy41','Phase and strategy',experiments41.map(r=>r[0]),s.experiment41??0)}
 ${select('point41','Reviews',points41,s.point41??2)}</div>
 <div id="results41" aria-live="polite">${experimentResults(s)}</div>
 <details><summary>How to read these results</summary>
 <p>Phase 38 uses the Windows rerun. Phases 39 and 40 use seed 42. Training folds selected weighted XGBoost, Missing indicators and ThreeWay respectively. AP summarizes the full ranking. Phase 40 breaks ties by source ID. Earlier AP calculations group tied scores.</p>
 <p>Phase 40 stability measures average overlap of the first 23 records across five DriftScreen seeds using intersection divided by union. Fixed rankings are excluded. All runs reuse historical validation data. Fresh labeled batches are needed to confirm any gain.</p></details></section>`
}
export function experimentResults({experiment41=0,point41=2}={}){
 const row=experiments41[experiment41], k=points41[point41]
 if(!row||!k)return ''
 const diff=row[1][point41]-base41[1][point41]
 const line=(r,color,dash)=>`<polyline points="${r[1].map((n,i)=>`${20+(points41[i]-10)*10},${116-n*18}`).join(' ')}" fill="none" stroke="${color}" stroke-width="3" stroke-dasharray="${dash}"/>`
 const values=(r,color)=>`<div><b style="color:${color}">${r[0]}</b>
 <p>${r[1][point41]} found · ${17-r[1][point41]} missed</p>
 ${[['Precision',r[1][point41]/k],['Recall',r[1][point41]/17],['AP',r[2]]].map(([label,value])=>
 `<div class="metric41">${label}<strong>${label==='AP'?value.toFixed(4):pct(value*100)}</strong></div><meter min="0" max="1" value="${value}" aria-label="${r[0]} ${label}" style="--ink41:${color}"></meter>`).join('')}</div>`
 return `<h3>${diff===0?'Same number of failures found':Math.abs(diff)+(diff>0?' more':' fewer')+' failure'+(Math.abs(diff)===1?'':'s')+' found'} at ${k} reviews</h3>
 <div class="split41">${values(row,'var(--link)')}${values(base41,'var(--fg)')}</div>
 <h3>Failures found by review budget</h3>
 <svg viewBox="0 0 340 144" role="img" aria-label="Failures found at 10, 23 and 40 reviews. Selected strategy ${row[1].join(', ')}. Merged ${base41[1].join(', ')}.">
 ${[0,2,4,6].map(n=>`<path d="M20 ${116-n*18}h300" stroke="currentColor" opacity=".15"/><text x="3" y="${120-n*18}">${n}</text>`).join('')}
 ${line(row,'var(--link)','none')}${line(base41,'currentColor','5 5')}
 ${points41.map((n,i)=>`<text x="${20+(n-10)*10}" y="137" text-anchor="middle" font-weight="${n===k?700:400}">${n}</text>`).join('')}</svg>
 <small>Solid · selected ${row[1].join(' / ')} &nbsp; Dashed · merged 0 / 2 / 4. Lines connect measured budgets only.</small>
 ${row[3]==null?'':`<p>Queue stability at 23 reviews · ${pct(row[3]*100)} mean overlap</p><meter aria-label="Mean Jaccard overlap" value="${row[3]}"></meter>`}`
}

// Phase 42. Only the largest saved effects are available for each case.
const num42=(x,places=5)=>{
 if(!Number.isFinite(x))return 'Unavailable'
 if(x===0)return '0'
 const value=Math.abs(x)
 return (x<0?'−':'+')+(value<10**-places?value.toExponential(2):value.toFixed(places))
}
function evidence42(e,other,scale){
 const sensor=/^sensor_[0-9]{3}$/.test(e.input)
 const peer=sensor?other.effects.find(x=>x.input===e.input):null
 const drift=sensor&&e.drift?.sensor===e.input?e.drift:null
 const value=e.contribution
 const flags=[peer?'Both models':'',sensor&&e.imputed===true?'Imputed':'',drift?'Drift flag':''].filter(Boolean)
 const status=!sensor?'Derived feature':e.imputed===true?'Missing reading replaced during preprocessing':
  e.imputed===false?'Observed reading':'Reading status unavailable'
 const se=Number.isFinite(e.standard_error)&&e.standard_error>=0?e.standard_error:null
 const hint=!sensor?'Inspect the underlying measurements and missing data.':
  e.imputed===true?'Verify collection logs before interpreting this feature.':
  drift?'Compare collection coverage and calibration records across periods.':
  'Compare this measurement with nearby records and equipment logs.'
 return `<details class="input42"><summary>
 <span class="line42"><b>${safe(e.input)}</b><strong>${num42(value)}</strong></span>
 <span class="axis42" aria-hidden="true"><i class="${value<0?'down42':'up42'}" style="width:${Math.abs(value)/scale*50}%"></i></span>
 <span class="tags42">${value>0?'Raises score':value<0?'Lowers score':'Zero effect'}${flags.map(x=>' · '+x).join('')}</span></summary>
 <div class="context42"><b>${status}</b>
 <p>SHAP sampling standard error · ${se===null?'Unavailable':se===0?'0':se.toPrecision(3)}</p>
 ${peer?`<p>${safe(other.model)} also lists this sensor · ${num42(peer.contribution)} on its own score scale.</p>`:''}
 ${drift?`<p>Validation vs training · population drift</p>
 <div>Median shift · ${num42(drift.shift_iqr,2)}${Number.isFinite(drift.shift_iqr)?' IQR':''}</div>
 <div>Missing rate change · ${num42(drift.missing_change_pp,2)}${Number.isFinite(drift.missing_change_pp)?' percentage points':''}</div>`:''}
 <p>${hint}</p></div></details>`
}

export function explanationPanel(report,preview=false){
 const models=report?.models
 if(!Array.isArray(models)||models.length!==2||!models.every(m=>m&&Number.isFinite(m.score)&&
  Number.isFinite(m.background)&&Number.isInteger(m.rank)&&m.rank>0&&Array.isArray(m.effects)&&
  m.effects.length&&m.effects.every(e=>typeof e?.input==='string'&&Number.isFinite(e.contribution))))
  return '<p class="notice">Complete model effects unavailable for this case.</p>'
 return `<section class="explain42"><div class="card padded">
 <small>${preview?'ILLUSTRATIVE PREVIEW':'SAVED SHAP ESTIMATES'} · ${safe(report.record_id??'')}</small>
 <h2>What moved each score?</h2>
 <p>Open an input to inspect its evidence. Bars show the largest saved effects, scaled separately for each model. Left lowers the score and right raises it.</p>
 <small>Drift describes the validation population. It cannot establish a cause for this record.</small></div>
 <div class="panels42">${models.map((m,i)=>{
  const sorted=[...m.effects].sort((a,b)=>Math.abs(b.contribution)-Math.abs(a.contribution))
  const scale=Math.abs(sorted[0].contribution)||1
  const net=m.score-m.background
  const rest=net-sorted.reduce((sum,e)=>sum+e.contribution,0)
  return `<article class="card padded"><div class="line42"><h2>${safe(m.model)}</h2><b>Rank ${m.rank}</b></div>
  <div class="stats42"><div>Background<b>${m.background.toFixed(5)}</b></div>
  <div>Net change<b>${num42(net)}</b></div><div>Score<b>${m.score.toFixed(5)}</b></div></div>
  ${sorted.map(e=>evidence42(e,models[1-i],scale)).join('')}
  <p>Other effects · ${num42(Math.abs(rest)<1e-12?0:rest)}</p>
  <small>Calculated balance after subtracting the displayed effects from the net change. Includes rounding.</small></article>`
 }).join('')}</div></section>`
}

// Build print-only content independently of the open/closed state of each input.
export function casePrintout(report,id,version,preview=false){
 if(!report||!id||report.record_id!==id)return ''
 const heading=`<div class="stamp43">SemiconductorIQ / ${preview?'Illustrative preview':'Historical SECOM validation'} / Human review</div>
 <h2>Investigation · ${safe(id)}</h2><p>Model bundle · ${safe(version||'Unavailable')} · Sep 26 – Oct 5, 2008</p>`
 const models=report.models
 const valid=Array.isArray(models)&&models.length===2&&models.every(m=>m&&Number.isFinite(m.score)&&
  Number.isFinite(m.background)&&Number.isInteger(m.rank)&&m.rank>0&&Array.isArray(m.effects)&&
  m.effects.length&&m.effects.every(e=>typeof e?.input==='string'&&Number.isFinite(e.contribution)))
 if(!valid)return `<article class="paper43">${heading}<p>Incomplete evidence. Reload this case before saving.</p></article>`
 const pages=models.map((m,i)=>{
  const rows=[...m.effects].sort((a,b)=>Math.abs(b.contribution)-Math.abs(a.contribution))
  const net=m.score-m.background, rest=net-rows.reduce((sum,e)=>sum+e.contribution,0)
  return `<section>${heading}<h3>${safe(m.model)} · Rank ${m.rank}</h3>
  <div class="scores43">Background ${m.background.toFixed(5)} · Net change ${num42(net)} · Score ${m.score.toFixed(5)}</div>
  <p>Largest saved SHAP estimates. Positive values raise this score. SE is sampling standard error.</p>
  ${rows.map(e=>{
   const sensor=/^sensor_[0-9]{3}$/.test(e.input)
   const peer=sensor&&models[1-i].effects.find(x=>x.input===e.input)
   const flag=sensor&&e.drift?.sensor===e.input?e.drift:null
   const label=!sensor?'Derived feature':e.imputed===true?'Imputed':e.imputed===false?'Observed':'Reading status unavailable'
   const se=Number.isFinite(e.standard_error)&&e.standard_error>=0?e.standard_error.toPrecision(3):'Unavailable'
   return `<div class="row43"><strong>${safe(e.input)} · ${num42(e.contribution)}</strong>
   <div>${label} · SE ${se}${peer?' · Also listed by '+safe(models[1-i].model):''}</div>
   ${flag?`<div>Population drift · Median shift (IQR) ${num42(flag.shift_iqr,2)} · Missing change (pp) ${num42(flag.missing_change_pp,2)}</div>`:''}</div>`
  }).join('')}
  <p>Other effects, including rounding · ${num42(Math.abs(rest)<1e-12?0:rest)}</p>
  <p>Score scales differ by model. Population drift describes a period. Neither establishes a physical cause.</p></section>`
 }).join('')
 const checks=Array.isArray(report.checks)?report.checks:[]
 return `<article class="paper43">${pages}<section>${heading}<h3>Investigation checklist</h3>
 <p>${safe(report.message??'')}</p>
 ${checks.length?checks.map((c,i)=>`<div class="row43"><strong>${i+1}. ${safe(c.action??'')}</strong><div>${safe(c.evidence??'')}</div></div>`).join(''):'<p>No saved checks available.</p>'}
 <p>Cause unconfirmed. Verify measurements and equipment records independently before taking action.</p></section></article>`
}

function canReport45({q,m,d,version,preview}){
 const count=x=>Number.isSafeInteger(x)&&x>=0
 return !preview&&version==='secom-review-v1'&&q.records===235&&q.reviews_per_model===23&&
  m.failures===17&&m.classifier===2&&m.isolation===3&&m.shared===1&&m.missed_by_both===13&&
  q.unique_reviews===40&&d.sensors===590&&Array.isArray(d.flagged)&&d.flagged.length===d.distinct_flagged&&
  count(d.shift_count)&&count(d.missing_count)&&Math.max(d.shift_count,d.missing_count)<=d.flagged.length&&
  d.flagged.length<=d.shift_count+d.missing_count&&d.flagged.length<=d.sensors
}

export function qualityReport(s){
 if(!canReport45(s))return ''
 const {q,m,d}=s
 const {models}=measures({q,m})
 const union=models[2], overlap=d.shift_count+d.missing_count-d.flagged.length
 return `<article class="paper43 quality45"><section>
 <div class="stamp43">SemiconductorIQ / Quality engineering / Historical validation</div>
 <h2>Manufacturing quality report</h2>
 <p>SECOM · 26 Sep – 5 Oct 2008 · ${safe(s.version)} · Full period</p>
 <h3>${union.hits} of ${m.failures} failures found in ${union.n} reviews</h3>
 <p>Of ${q.records} records, ${pct(rate(m.failures,q.records))} had a known failure. The merged list selected ${pct(union.Workload)} of records and missed ${m.missed_by_both} failures. The other ${union.n-union.hits} selections were passes.</p>
 <h3>Review performance</h3>
 <div class="grid45"><b>Strategy</b><b>Reviews</b><b>Found</b><b>Recall</b><b>Precision</b></div>
 ${models.map(r=>`<div class="grid45"><strong>${r.name}</strong><span>${r.n}</span><span>${r.hits}</span><span>${pct(r.Recall)}</span><span>${pct(r.Precision)}</span></div>`).join('')}
 <p>Both lists included ${2*q.reviews_per_model-union.n} of the same records, including ${m.shared} failure. Combining them required ${union.n-q.reviews_per_model} additional reviews to find ${union.hits-m.isolation} more failure than Isolation Forest alone.</p>
 <h3>Sensor drift · ${d.flagged.length} of ${d.sensors} flagged</h3>
 <p>${d.shift_count} sensors had a median shift above one training interquartile range in magnitude. Missing rates changed by more than ten percentage points for ${d.missing_count} sensors. ${overlap} met both criteria.</p>
 <h3>Recommended checks</h3>
 <p>Review the ${m.missed_by_both} missed failures against measurement logs. Check sensor collection coverage and calibration before assigning causes.</p>
 <div class="row43"><strong>Human review only</strong>Historical rankings do not establish physical causes or future performance. Validate any new review policy on fresh labeled batches before adoption. Simulator choices and experimental rankings are excluded.</div>
 </section></article>`
}
