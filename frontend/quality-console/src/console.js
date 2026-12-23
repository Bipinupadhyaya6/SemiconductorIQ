import {adminPanel} from './admin.js'
import {archive} from './history.js'
import {upload} from './upload.js'
import {chat} from './assistant.js'
import {replay} from './replay.js'
import {analysis,reportRows,processPanel,budgetResults,experimentResults,explanationPanel,casePrintout,qualityReport} from './analytics.js'
import {access,team} from './session.js'
import {readJournal, editor} from './journal.js'
import {motion} from './motion.js'
import {icon as ic} from './icons.js'
import {combine,group,names,fmt,lines,wafer} from './charts.js'
const chip=new URL('./chip.svg',import.meta.url).href
const pages={archive:'Batch history',upload:'Batch prediction',replay:'Alert center',overview:'Overview',queue:'Review queue',cases:'Investigations',drift:'Sensor drift',analytics:'Analytics',models:'Model performance',data:'Dataset',guide:'Help & guide'}
const titles={...pages,overview:'Quality overview',cases:'Case investigations',data:'SECOM dataset'}
const esc=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const pct=(n,d)=>d?fmt(100*n/d,1)+'%':'—'
const signed=(n,p=3)=>n==null?'—':(n>0?'+':'')+fmt(n,p)
const btn=(act,name,icon='',cls='outline')=>`<button class="${cls}" data-act="${act}">${icon?ic(icon,17):''}${name}</button>`
const tool=(act,name,icon)=>`<button class="icon" aria-label="${name}" title="${name}" data-act="${act}">${ic(icon)}</button>`
const badge=g=>`<span class="badge ${g}"><i class="dot ${g}"></i>${names[g]}</span>`
const bar=(n,m,key)=>`<span class="bar"><i class="${key}" style="width:${Math.min(100,Math.max(0,n/m*100))}%"></i></span>`
const empty=t=>`<p class="empty">${t}</p>`
export function caseActions(id,report){
 if(!/^secom-[0-9]{6}$/.test(id)||report?.record_id!==id)return ''
 return btn('ask:'+id,'✦ Ask IQ about case')+btn('print','Print case / PDF','','primary')
}
export function toggleEvidence(rows){
 const expand=rows.some(row=>!row.open)
 for(const row of rows)row.open=expand
}
function storage(key,v){try{if(v!==undefined)localStorage.setItem(key,v);return localStorage.getItem(key)}catch{return null}}
function download(name,rows){
 const csv=rows.map(row=>row.map(x=>'"'+String(x??'').replaceAll('"','""')+'"').join(',')).join('\r\n')
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}))
 a.download=name+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
export function mount(root,api){return access(root,user=>workspace(root,api,user))}
function workspace(root,api,user){
 const ctrl=new AbortController()
 const on=(el,event,fn)=>el.addEventListener(event,fn,{signal:ctrl.signal})
 let journal=null,data,q,m,d,rows,seen=new Set(),key,version=0,caseVersion=0
 let page='overview',tab='c',filter='',query='',mode='',hidden='',limit=0,pos=0,caseId='',report,caseError='',dark=storage('iq:obsidian')!=='light'
 let mobile=false,loading=false,error='',previousFocus
 const by=id=>root.querySelector('#'+id)
 const matches=(value,needle)=>value.toLowerCase().includes(needle.trim().toLowerCase())
 const find=id=>rows.find(r=>r.record_id===id)
 const choices=()=>rows.slice(-limit)
 const list=()=>rows.filter(r=>(
   (!filter||filter===group(r))&&(!tab||!!r[tab+'Rank'])&&matches(r.record_id,query)
   &&(!mode||(mode==='done')===seen.has(r.record_id))
 )).sort((a,b)=>tab?a[tab+'Rank']-b[tab+'Rank']:Math.min(a.cRank||999,a.iRank||999)-Math.min(b.cRank||999,b.iRank||999))
 function nav(k){
  const label=k==='models'?'Models':pages[k]
  return `<button class="nav" data-act="go:${k}" ${page===k?'aria-current="page"':''}>${label}</button>`
 }
 function top(){
  return `<header><div class="mast">
  <button class="brand" data-act="go:overview" aria-label="SemiconductorIQ home"><img alt="" src="${chip}"><span>Semiconductor<em>IQ</em></span></button>
  <nav aria-label="Workspace">${['overview','queue','cases','drift','analytics'].map(nav).join('')}</nav>
  <div class="utilities">${tool('search','Search console','search')}${tool('theme',dark?'Light mode':'Dark mode',dark?'sun':'moon')}${tool('alerts','Open notifications','bell')}
  <span class="separator"></span><button class="avatar" data-act="profile" aria-label="Workspace details">${esc(user.initials)}</button>
  ${tool('menu','Toggle navigation',mobile?'close':'queue')}</div>
  </div></header>
  ${mobile?'<button class="shade" aria-label="Close navigation" data-act="menu"></button>':''}`
 }
 function hero(){
  return `<section class="hero" aria-label="Quality overview">
    <div class="media"></div>
    <div class="intro">
      <div class="eyebrow"><i></i>SECOM <span>/</span> Historical validation</div>
      <h1>Quality<br>intelligence<em>.</em></h1>
      <div class="actions">${btn('go:queue','Open review queue','queue','primary')}${canScore()?btn('go:upload','Upload CSV'):btn('export','Export CSV','export','outline')}</div>
    </div>
    <div class="scope">${data.preview?btn('about','Preview data','','preview'):''}${btn('about','Sep 26 – Oct 5, 2008','calendar','period')}</div>
  </section>`
 }
 function footer(){
  return `<footer><span>${ic('info',16)} Human review only${data.preview?' · Illustrative preview rows':''}</span><div>${btn('go:models','Models','','text')}${btn('go:data','Dataset','','text')}${btn('go:guide','Help & guide','','text')}</div></footer>`
 }
 let metric='Recall',layer='Missing'
 let window36="All", pair36=0, display36="Rate", wafer36="All"
 let budgetIndex=5, experiment41=0, point41=2
 const summary=()=>({experiment41,point41,budgetIndex,q,m,d,journal,metric,layer,window36,pair36,display36,wafer36,process:data.process,cases:data.cases,version:data.model.model_version,preview:data.preview})
 const canScore=()=>user.canWrite&&!data.preview&&!data.model.reports_only
 const help={
 upload:'New batch · Experimental scores for human review only',
 replay:'Historical simulation · Sensor order, not elapsed time · Human review only',
 analytics:'Historical validation · Sep 26 – Oct 5, 2008 · Human review only',
 queue:'Search ranked records and track human reviews.',
 cases:'Explore the saved explanations for known failures selected by either model.',
 drift:'Compare training and validation readings before filling missing values.',
 models:'Compare the number of failures found at each review budget.',
 data:'Historical measurements used for quality review.',
 guide:'How to interpret the dashboard and work through a review.'}
 function heading(){
 if(page==='overview')return hero()
 if(page==='archive')return '<div class="heading"><div><h1>Batch history</h1><div class="subtitle">Saved prediction shortlists · '+(user.role==='admin'?'All uploaders':'My uploads')+'</div></div>'+btn('go:upload','Upload CSV','','primary')+'</div>'
 if(page==='upload')return '<div class="heading"><div><h1>Batch prediction</h1><div class="subtitle">'+help.upload+'</div></div>'+btn('go:archive','Batch history')+'</div>'
 return `<div class="heading"><div><h1>${titles[page]}</h1><div class="subtitle">${help[page]} ${data.preview?btn('about','Preview data','','preview'):''}</div></div>
 <div class="actions">
 ${page==='cases'?caseActions(caseId,report):''}
 ${page==='drift'?btn('go:replay','Alert center','bell','primary'):''}${page==='analytics'?btn('ask','✦ Ask IQ')+btn('report','Export CSV','export')+btn('print','Print / PDF','','primary'):''}
 ${['overview','queue','drift'].includes(page)?btn('export','Export CSV','export','primary'):btn('refresh','Refresh','reset')}</div></div>`
 }
 function metrics(){
 const caught=m.failures-m.missed_by_both
 return `<div class="stats">${[
 ['Records analyzed','data',q.records,'',d.sensors+' sensors per record','data','a'],
 ['Flagged for review','flag',rows.length,'',pct(rows.length,q.records)+' of records','queue','purple'],
 ['Failures caught','target',caught,' / '+m.failures,pct(caught,m.failures)+' combined recall','models','green'],
 ['Sensor alerts','drift',d.distinct_flagged,'',pct(d.distinct_flagged,d.sensors)+' of sensors','drift','orange']
 ].map(([name,icon,value,end,sub,to,color])=>`<button data-act="go:${to}" class="card metric"><span class="metricTitle"><i class="tile ${color}">${ic(icon,19)}</i>${name}</span><strong>${value}<em>${end}</em></strong><small>${sub}</small></button>`).join('')}</div>`
 }
 function table(){
 const home=page==='overview',all=list(),display=home?all.slice(0,5):all
 const field=tab==='i'?'anomaly_score':'failure_score',max=Math.max(...rows.map(r=>r[field]),.00001)
 const head=tab?['Rank','Record ID',tab==='i'?'Anomaly score':'Classifier score','Missing sensors','Selected by']:['Record ID','Classifier rank','Isolation rank','Missing sensors','Selected by']
 const compact=display.map(r=>`<button class="compactRow" data-act="record:${esc(r.record_id)}">
  <span class="between"><strong class="mono">${esc(r.record_id)}</strong>${badge(group(r))}</span>
  <span class="between">${tab?`<span>Rank <b>${r[tab+'Rank']}</b></span><span>Score <b>${fmt(r[field])}</b></span>`:
   `<span>Classifier rank <b>${r.cRank||'—'}</b></span><span>Isolation rank <b>${r.iRank||'—'}</b></span>`}</span>
  <small class="between"><span>${r.missing_sensors} missing sensors</span>${home?'':seen.has(r.record_id)?'<span class="good">Reviewed</span>':'Pending'}</small>
 </button>`).join('')
 return `<div class="compact">${compact}</div><div class="scroll"><table><thead><tr>${head.concat(home?[]:['Status']).map(h=>`<th>${h}</th>`).join('')}<th aria-label="Details"></th></tr></thead><tbody>${display.map(r=>{
 const id=esc(r.record_id)
 const link=btn('record:'+id,id,'','text mono')
 return `<tr data-act="record:${id}">${tab?`<td>${r[tab+'Rank']}</td><td>${link}</td><td><div class="score">${fmt(r[field])}${bar(r[field],max,tab==='i'?'b':'a')}</div></td>`:`<td>${link}</td><td>${r.cRank||'—'}</td><td>${r.iRank||'—'}</td>`}
 <td>${r.missing_sensors}</td><td>${badge(group(r))}</td>${home?'':`<td>${seen.has(r.record_id)?'<span class="good">Reviewed</span>':'Pending'}</td>`}<td>${ic('right',15)}</td></tr>`
 }).join('')}</tbody></table></div>${display.length?'':empty('No matches. Clear the filters or try another ID.')}
 ${home?'':`<div class="foot">Showing ${all.length} of ${rows.length} records · ${seen.size} marked reviewed ${journal?'on this server':'on this device'}</div>`}`
 }
 function queue(){
 const home=page==='overview'
 return `<section class="card tablecard"><div class="tabletop">${home?'<h2>Review queue</h2>':''}
 ${!home&&journal?btn('refresh','Refresh','reset','text'):''}<div class="tabs">${[['','All records'],['c','Classifier'],['i','Isolation Forest']].filter(([k])=>!home||k).map(([k,n])=>btn('tab:'+k,n,'',tab===k?'chosen':'')).join('')}</div>
 ${home?btn('go:queue','View all ('+rows.length+')','','text'):`<label class="field">${ic('search',16)}<input type="search" id="query" placeholder="Find record ID" aria-label="Filter records" value="${esc(query)}"></label>
 <label class="select"><select id="mode" aria-label="Review status">${[['','All statuses'],['todo','Pending'],['done','Reviewed']].map(([v,n])=>`<option value="${v}" ${mode===v?'selected':''}>${n}</option>`).join('')}</select>${ic('down',15)}</label>`}</div>
 ${filter?`<div class="filter">${badge(filter)}${btn('tab:','Clear filter','close','text')}</div>`:''}<div id="table">${table()}</div></section>`
 }
 function models(){
 const caught=m.failures-m.missed_by_both
 return `<section class="card padded"><h2>Validation results</h2><p>${q.records} records · ${m.failures} known failures · ${q.shared_reviews} reviews on both lists</p>
 ${[['Classifier',m.classifier,q.reviews_per_model,'a'],['Isolation Forest',m.isolation,q.reviews_per_model,'b'],['Combined lists',caught,rows.length,'both']].map(([k,n,total,color])=>`<div class="performance"><div class="between"><strong>${k}</strong>${n} of ${m.failures} caught</div>${bar(n,m.failures,color)}<small>${total} reviews · ${pct(n,m.failures)} recall · ${pct(n,total)} precision · ${total-n} false alerts</small></div>`).join('')}
 <div class="notice">Combining both lists takes ${rows.length-q.reviews_per_model} extra reviews. Both models missed ${m.missed_by_both} failures.</div></section>
 <section class="card padded"><h2>Archived classifier test</h2><p>In Phase 4C the classifier found 1 of 9 failures in 23 reviews of 236 later records. Eight failures were missed. This historical result provides weak evidence for prioritization.</p><strong>Keep all decisions under human review.</strong></section>`
 }
 function drift(){
 const flags=d.flagged.filter(r=>!filter||r[filter]).sort((a,b)=>Math.abs(b.missing_change_pp)-Math.abs(a.missing_change_pp))
 const shifts=d.flagged.filter(r=>r.shift_flag).sort((a,b)=>Math.abs(b.shift_iqr)-Math.abs(a.shift_iqr))
 return `<div class="two"><section class="card padded"><h2>Median shifts</h2><p>Measured in training interquartile ranges (IQR)</p>${effects(shifts.map(r=>({input:r.sensor,contribution:r.shift_iqr})),3)}</section>
 <section class="card padded"><h2>Sensor alerts</h2><p>${d.training_rows.toLocaleString('en-US')} training records compared with ${q.records} validation records</p>${facts([['Median shift above 1 IQR',d.shift_count+' of '+d.measurable],['Missing rate change above 10 pp',d.missing_count+' of '+d.sensors],['Flagged by both checks',d.shift_count+d.missing_count-d.distinct_flagged],['Distinct sensors',d.distinct_flagged]])}</section></div>
 <section class="card tablecard"><div class="tabletop"><h2>Flagged sensors</h2><div class="tabs">${[['','All'],['shift_flag','Median shift'],['missing_flag','Missing rate']].map(([v,n])=>btn('drift:'+v,n,'',filter===v?'chosen':'')).join('')}</div></div>
 <div class="compact">${flags.map(r=>`<button class="compactRow" data-act="sensor:${r.sensor}"><span class="between"><strong class="mono">${r.sensor}</strong><span class="badge">${r.shift_flag?r.missing_flag?'Both checks':'Median shift':'Missing rate'}</span></span>
 <span class="between"><span>Median <b>${signed(r.shift_iqr)} IQR</b></span><span>Missing <b>${signed(r.missing_change_pp)} pp</b></span></span></button>`).join('')}</div>
 <div class="scroll"><table><thead><tr><th>Sensor</th><th>Median shift</th><th>Missing rate change</th><th>Alert</th></tr></thead><tbody>${flags.map(r=>`<tr data-act="sensor:${r.sensor}"><td>${btn('sensor:'+r.sensor,r.sensor,'','mono text')}</td><td>${signed(r.shift_iqr)} IQR</td><td>${signed(r.missing_change_pp)} pp</td><td>${r.shift_flag?r.missing_flag?'Both':'Median shift':'Missing rate'}</td></tr>`).join('')}</tbody></table></div></section>`
 }
 function facts(pairs){
 return `<dl>${pairs.map(([name,val])=>`<div><dt>${name}</dt><dd>${esc(val)}</dd></div>`).join('')}</dl>`
 }
 function effects(arr,p=5){
 const max=Math.max(.00001,...arr.map(e=>Math.abs(e.contribution)))
 return arr.map(e=>`<div class="effect"><span class="mono">${esc(e.input)}</span><div><i style="${e.contribution<0?'right:50%;background:var(--amber)':'left:50%;background:var(--a)'};width:${Math.abs(e.contribution)*50/max}%"></i></div><span>${signed(e.contribution,p)}</span></div>`).join('')
 }
 function investigations(){
 return `<div class="casebar">${data.cases.map(k=>`<button aria-pressed="${caseId===k.record_id}" class="card ${caseId===k.record_id?'selected':''}" data-act="case:${k.record_id}"><strong class="mono">${k.record_id}</strong>${badge(group(find(k.record_id)))}</button>`).join('')}</div>
 ${report?`${casePrintout(report,caseId,data.model.model_version,data.preview)}
 <div class="tools44"><span>Evidence · ${esc(caseId)}</span><button class="outline" data-act="toggle44">Expand all inputs</button></div>
 ${explanationPanel(report,data.preview)}
 <section class="card padded"><div class="between"><h2>Investigation checklist</h2>${data.ai_configured?btn('ai','Prioritize with local AI'):''}</div>
 <p>${esc(report.message)}</p>${report.checks.map(k=>`<div class="check"><strong>${esc(k.action)}</strong><p>${esc(k.evidence)}</p></div>`).join('')}
 <div class="notice">Cause unconfirmed. Feature effects explain model scores. Confirm any physical cause with independent evidence.</div></section>`:caseError?`<section class="card padded">${esc(caseError)} ${btn('case:'+caseId,'Retry')}</section>`:empty('Loading saved evidence…')}`
 }
 function dataset(){
 return `<div class="two"><section class="card padded"><h2>Validation scope</h2>${facts([['Dataset','SECOM'],['Historical period','Sep 26 – Oct 5, 2008'],['Training records',d.training_rows],['Validation records',q.records],['Sensor columns',d.sensors],['Known failures',m.failures],['Model version',data.model.model_version]])}</section>
 <section class="card padded"><h2>Data source</h2><p>${data.preview?'Preview mode combines your historical totals with illustrative records, sensor details and explanations. CSV exports are marked as preview data.':'The shared FastAPI server supplies historical results. Refresh to load the most recent saved reports.'}</p><h3>Review map</h3><p>Each cell represents a record. The positions are illustrative. No physical wafer coordinates are available.</p>
 <h3>Review policy</h3><p>Each model ranked ${q.records} records. Only its top ${q.reviews_per_model} appear in its queue. A missing rank means the record was outside that list.</p>${data.preview||!['admin','backend'].includes(user.role)?btn('go:queue','Explore records'):'<a class="text" href="/docs" target="_blank" rel="noopener">Open API documentation</a>'}</section></div>`
 }
 function guide(){
 return `<section class="card padded guide"><h2>Review workflow</h2>${[
 ['queue','Start with the queue','Switch between models or view the combined list. Open a record to mark it reviewed. In full mode the server stores notes and decisions. In reports mode marks stay in this browser. Neither changes the source labels.'],
 ['cases','Inspect evidence','Only the four flagged historical failures have saved explanations. Effects are estimates. Model scores use different scales and are unsuitable for automatic pass or fail decisions.'],
 ['drift','Check sensor drift','IQR is the distance between the 25th and 75th percentiles. A change in the share of missing readings is measured in percentage points (pp).'],
 ['data','Understand the data','Search with Ctrl K or Command K. On the overview, CSV includes all flagged records. In the queue and sensor views it follows the active filters.']
 ].map(([k,n,t])=>`<article>${ic(k,25)}<div><h3>${n}</h3><p>${t}</p>${btn('go:'+k,pages[k],'','text')}</div></article>`).join('')}</section>`
 }
 const animate = motion(root, ctrl.signal)
 let conversation=[]
 let detach
 function render(){
 detach?.();detach=null
 document.documentElement.dataset.theme=dark?'dark':'light'
 if(page==='admin'&&user.role==='admin'){
  root.innerHTML=`<div class="shell"><div class="main"><main><div class="heading"><div><h1>Admin control center</h1><div class="subtitle">SemiconductorIQ · Signed in as @${esc(user.username)}</div></div><div class="actions">${btn('exitadmin','Overview')}${btn('users','Team accounts','','primary')}${btn('logout','Sign out')}</div></div><section id="adminPanel"></section></main></div></div><dialog id="dialog" aria-labelledby="dialogtitle"></dialog>`
  detach=adminPanel(by('adminPanel'),user)
  return
 }
 if(loading||error){root.innerHTML=`<main class="loading"><section class="card padded"><img src="${chip}" width="42" alt=""><h2>${error?'Cannot load the review data':'Loading SemiconductorIQ…'}</h2>${error?`<p>${esc(error)}</p><p>Check the Phase 14 API and its saved reports.</p>${btn('refresh','Try again','reset','primary')}${user.role==='admin'?btn('admin','Admin control center'):''}`:''}</section></main>`;animate();return}
 const body={archive:()=>'<section id="archive"></section>',upload:()=>'<section id="batchUpload"></section>',replay:()=>'<section id="replay"></section>',overview:()=>metrics()+`<div class="visuals">${lines(choices(),hidden,limit)}${wafer(rows,q.records)}</div>`+queue(),queue,cases:investigations,drift,models,analytics:()=>analysis(summary()),data:dataset,guide}
 root.innerHTML=`<div class="shell ${mobile?'mobile':''}"><div class="main">${top()}<main>${heading()}${body[page]()}${footer()}${['upload','archive','analytics','cases'].includes(page)?'':'<button class="askIQ" data-act="ask" aria-label="Ask IQ about validation"><span>✦</span> Ask IQ</button>'}</main></div></div><dialog id="dialog" aria-labelledby="dialogtitle"></dialog>`
 if(page==='cases')syncEvidence()
 if(page==='archive'&&canScore())detach=archive(by('archive'),download)
 if(page==='upload'&&canScore())detach=upload(by('batchUpload'),download,data.model.model_version)
 if(page==='replay')detach=replay(by('replay'),d.flagged,user.username,data.model.model_version,data.preview)
 animate(page, hidden + ":" + limit)
 }

 function results(term){
 const links=[
 ...Object.entries(pages).map(([k,n])=>['go:'+k,n,k]),
 ...rows.map(r=>['record:'+r.record_id,r.record_id+' · '+names[group(r)],'queue']),
 ...d.flagged.map(r=>['sensor:'+r.sensor,r.sensor,'drift'])
 ].filter(([,n])=>matches(n,term))
 return links.slice(0,15).map(([action,name,icon])=>btn(action,name,icon,'result')).join('')||empty('No matching records, sensors or pages.')
 }
 function show(title,body){
 previousFocus=document.activeElement
 const el=by('dialog')
 el.innerHTML=`<div class="between"><h2 id="dialogtitle">${title}</h2>${tool('close','Close','close')}</div>${body}`
 if(!el.open)el.showModal()
 }
 function modal(action,id){
 if(action==='search'){
 show('Search console',`<label class="field">${ic('search')}<input type="search" id="term" placeholder="Search records, sensors or pages" aria-label="Search console"></label><div id="results">${results('')}</div>`)
 by('term').focus()
 }
 if(action==='profile')show('Workspace',`<div class="person"><span class="avatar">${esc(user.initials)}</span><span>${esc(user.display)} · ${esc(user.roleLabel)}</span></div>${facts([['Model',data.model.model_version],['Source',data.preview?'Preview data':'Phase 14 API'],[journal?'Reviewed on this server':'Reviewed on this device',seen.size+' of '+rows.length]])}<div class="actions">${user.role==='admin'?btn('admin','Admin control center','','primary')+btn('users','Team accounts'):''}${btn('logout','Sign out','','primary')}${btn('go:data','Dataset','data')}${btn('go:guide','Help & guide','guide')}${btn('alerts','Notifications','bell')}${btn('theme',dark?'Light mode':'Dark mode',dark?'sun':'moon')}</div>`)
 if(action==='alerts')show('Notifications',`${btn('go:replay','Open alert center','bell','primary')}<h3>Sensor drift</h3><p>${d.distinct_flagged} sensors crossed at least one monitoring threshold.</p>${btn('go:drift','Inspect sensors','drift')}<h3>Review coverage</h3><p>Both models missed ${m.missed_by_both} of ${m.failures} historical failures. Human inspection remains important.</p>${btn('go:models','Compare performance','models')}`)
 if(action==='about')show('Historical validation',`<p>Sep 26 – Oct 5, 2008 · ${q.records} records</p><p>${data.preview?'This interactive preview uses reported totals with illustrative scores, rows, sensor details and case effects. It has no connection to your local API.':'The shared backend provides a single historical validation period.'}</p>${btn('go:data','View dataset','data')}`)
 if(action==='sensor'){
 const s=d.flagged.find(r=>r.sensor===id)
 show(id,facts([['Median shift',signed(s.shift_iqr)+' IQR'],['Missing rate change',signed(s.missing_change_pp)+' pp'],['Median alert',s.shift_flag?'Yes':'No'],['Missing rate alert',s.missing_flag?'Yes':'No']])+`<p>Compare collection logs and measurement units across the two periods. Drift alone cannot confirm a defect.</p>${btn('ask:'+id,'Ask IQ','','primary')} ${btn('go:drift','All sensor alerts','drift')}`)
 }
 if(action==='record'){
 const r=find(id),has=data.cases.some(k=>k.record_id===id)
 show(id,badge(group(r))+facts([['Classifier score',fmt(r.failure_score)],['Classifier review rank',r.cRank||'Outside list'],['Isolation Forest score',fmt(r.anomaly_score)],['Isolation review rank',r.iRank||'Outside list'],['Missing sensors',r.missing_sensors]])+
 `<p>${has?'This known validation failure has saved investigation evidence.':'No saved explanation for this record. A flag alone does not establish failure.'}</p>
 <div class="actions">${has?btn('ask:'+id,'Ask IQ')+btn('case:'+id,'Investigate','cases'):''}${journal?btn('journal:'+id,user.canWrite?'Review & history':'View history','check','primary'):btn('mark:'+id,seen.has(id)?'Mark pending':'Mark reviewed','check','primary')}</div><small>${journal?'Reviews are saved on this server.':'Review status is local to this browser.'}</small>`)
 }
 }
 async function investigate(id,ai=false){
 const token=++caseVersion
 const next=page!=='cases'
 page='cases';caseId=id;report=null;caseError='';mobile=false;render()
 if(next)window.scrollTo(0,0)
 try{
 const result=await api.investigate(id,ai,ctrl.signal)
 if(ctrl.signal.aborted||token!==caseVersion||page!=='cases')return
 if(result.record_id!==id)throw Error('Mismatched evidence')
 report=result
 }catch(e){if(token!==caseVersion||ctrl.signal.aborted||page!=='cases')return;caseError=e.message}
 render()
 }
 function go(k,g=''){
 filter=g;mode='';query='';page=k;mobile=false;tab=k==='overview'?'c':''
 if(k==='cases')investigate(caseId||data.cases[0].record_id)
 else render()
 window.scrollTo(0,0)
 }
 function csv(){
 const prefix=data.preview?'preview-':''
 if(page==='drift'){
 const fields=['sensor','shift_iqr','missing_change_pp','shift_flag','missing_flag']
 download(prefix+'secom-drift',[fields,...d.flagged.filter(s=>!filter||s[filter]).map(r=>fields.map(f=>r[f]))])
 }else{
 const fields=['record_id','cRank','iRank','failure_score','anomaly_score','missing_sensors','in_both']
 download(prefix+'secom-review',[fields.concat([journal?'server_reviewed':'local_reviewed','source']),...(page==='queue'?list():rows).map(r=>fields.map(f=>r[f]).concat([seen.has(r.record_id),data.preview?'illustrative':'historical_validation']))])
 }
 }
 function act(a){
 const [action,id]=a.split(':')
 if(action==='ask'){
   show('Ask IQ','')
   return chat(by('dialog'),{data,api,signal:ctrl.signal,history:conversation,initial:id})
 }
 if(action==='logout')return user.logout()
 if(action==='users'&&user.role==='admin'){show('Team accounts','');return team(by('dialog'),user)}
 if(['search','profile','about','alerts','sensor','record'].includes(action)){if(mobile){mobile=false;render()}return modal(action,id)}
 if(action==='journal' && journal){
   show('Review · '+esc(id),'')
   return editor(id,journal.batch,by('dialog'),ctrl.signal,load,user)
 }
 if(by('dialog')?.open)by('dialog').close()
 switch(action){
 case 'toggle44':{
  const rows=[...root.querySelectorAll('.explain42 details.input42')]
  toggleEvidence(rows)
  syncEvidence()
  return
 }
 case 'admin':if(user.role==='admin'){mobile=false;caseVersion++;page='admin';render();window.scrollTo(0,0)}return
 case 'exitadmin':page='overview';return load()
 case 'day36': case 'pair36': case 'display36': case 'wafer36': {
  if(action==='day36')window36=id
  if(action==='pair36')pair36=Number(id)
  if(action==='display36')display36=id
  if(action==='wafer36')wafer36=id
  const panel=by('process36')
  if(panel){
   const scrolls=['.trend36','.mxWrap36'].map(k=>[k,panel.querySelector(k)?.scrollLeft||0])
   const focused=[...panel.querySelectorAll('[data-act]')].indexOf(document.activeElement)
   const next=document.createElement('template')
   next.innerHTML=processPanel(summary())
   panel.replaceWith(next.content)
   const updated=by('process36')
   for(const [k,left] of scrolls){
    const region=updated.querySelector(k)
    if(region)region.scrollLeft=left
   }
   updated.querySelectorAll('[data-act]')[focused]?.focus({preventScroll:true})
  }
  return
 }
 case 'measure':metric=id;break
 case 'layer':layer=id;break
 case 'quality45':{
  if(page!=='analytics'||data.preview)return
  const html=qualityReport(summary())
  if(!html)return
  const main=root.querySelector('main')
  main.insertAdjacentHTML('beforeend',html)
  const paper=main.querySelector('.quality45')
  try{window.print()}finally{paper.remove()}
  return
 }
 case 'print':return window.print()
 case 'report':return download((data.preview?'preview-':'')+'secom-analytics',reportRows(summary()))
 case 'close':previousFocus?.focus();return
 case 'refresh':return load()
 case 'menu':mobile=!mobile;break
 case 'theme':dark=!dark;storage('iq:obsidian',dark?'dark':'light');break
 case 'go':return go(id)
 case 'data':return go('data')
 case 'filter':return go('queue',id)
 case 'drift':filter=id;break
 case 'case':return investigate(id)
 case 'ai':return investigate(caseId,true)
 case 'tab':tab=id;filter='';break
 case 'line':hidden=hidden===id?'':id;break
 case 'mark':if(journal)return; if(seen.has(id))seen.delete(id);else seen.add(id)
 storage(key,JSON.stringify([...seen]));break
 case 'export':return csv()
 default:return
 }
 render()
 }
 function tooltip(i){
 const rs=choices(),plot=by('plot'),tip=by('tip')
 pos=Math.max(0,Math.min(i,rs.length-1))
 const r=rs[pos],x=38+pos*548/Math.max(rs.length-1,1)
 by('cursor').setAttribute('d',`M${x} 10V184`)
 tip.hidden=false;tip.innerHTML=`<strong>${r.record_id}</strong>${hidden==='a'?'':'<div>Classifier &nbsp; '+fmt(r.failure_score)+'</div>'}${hidden==='b'?'':'<div>Isolation &nbsp; '+fmt(r.anomaly_score)+'</div>'}`
 tip.style.left=Math.max(0,Math.min(plot.clientWidth-tip.offsetWidth,plot.clientWidth*x/610+(x>305?-tip.offsetWidth-9:9)))+'px'
 }
 on(root,'click',e=>{
 if(e.target===by('dialog')){const b=e.target.getBoundingClientRect();if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)e.target.close();return}
 const el=e.target.closest('[data-act]')
 if(el)act(el.dataset.act)
 })
 function syncEvidence(){
  const b=root.querySelector('[data-act="toggle44"]')
  if(!b)return
  const rows=[...root.querySelectorAll('.explain42 details.input42')]
  b.disabled=!rows.length
  b.textContent=rows.length&&rows.every(r=>r.open)?'Collapse all inputs':'Expand all inputs'
 }
 root.addEventListener('toggle',e=>{
  if(e.target.matches?.('details.input42'))syncEvidence()
 },{capture:true,signal:ctrl.signal})
 on(root,'input',e=>{
 if(e.target.id==='budget37'){
  budgetIndex=Number(e.target.value)
  const state=summary(), n=data.process.budgets[budgetIndex].reviews
  e.target.setAttribute('aria-valuetext',n+' reviews')
  by('capacity37').textContent=n+' of '+q.records
  by('results37').innerHTML=budgetResults(state)
 }
 if(e.target.id==='term')by('results').innerHTML=results(e.target.value)
 if(e.target.id==='query'){query=e.target.value;by('table').innerHTML=table()}
 })
 on(root,'change',e=>{
 if(e.target.id==="strategy41"||e.target.id==="point41"){
  experiment41=by("strategy41").selectedIndex
  point41=by("point41").selectedIndex
  by("results41").innerHTML=experimentResults(summary())
 }
 if(e.target.id==='range'){limit=+e.target.value;render();by('range').focus({preventScroll:true})}
 if(e.target.id==='mode'){mode=e.target.value;render()}
 })
 on(root,'pointermove',e=>{
 const plot=e.target.closest('#plot')
 if(plot){const b=plot.getBoundingClientRect();tooltip(Math.round(((e.clientX-b.left)/b.width*610-38)/548*(choices().length-1)))}
 })
 function hideTip(){if(by('tip')){by('tip').hidden=true;by('cursor').setAttribute('d','')}}
 on(root,'pointerout',e=>{if(e.target.closest('#plot')&&!by('plot').contains(e.relatedTarget))hideTip()})
 on(root,'focusout',hideTip)
 on(document,'keydown',e=>{
 if(error||loading||page==='admin')return
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();modal('search')}
 if(e.key==='Escape'&&mobile&&!by('dialog').open){mobile=false;render()}
 if(e.target.id==='term'&&e.key==='Enter')by('results').querySelector('button')?.click()
 if(e.target.id==='plot'&&['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();tooltip(pos+(e.key==='ArrowLeft'?-1:1))}
 })
 async function load(){
 conversation=[];const token=++version;caseVersion++;loading=true;error='';render()
 try{
 const result=await api.load(ctrl.signal)
 if(ctrl.signal.aborted||token!==version)return
 data=result;q=data.queues;m=data.metrics;d=data.drift
 rows=combine(q)
 if(!data.cases.length||data.cases.some(r=>!find(r.record_id)))throw Error('Saved investigations do not match this batch.')
 key='iq:review:'+String(!!data.preview)+':'+data.model.model_version
 const saved=(data.model.reports_only || data.preview)?null:await readJournal(rows,ctrl.signal)
 if(ctrl.signal.aborted||token!==version)return
 journal=saved
 if(journal)seen=journal.seen
 else try{seen=new Set(JSON.parse(storage(key)||'[]').filter(find))}catch{seen=new Set()}
 loading=false
 if(page==='cases')return investigate(caseId||data.cases[0].record_id)
 render()
 }catch(e){if(!ctrl.signal.aborted&&token===version){loading=false;error=e.message||'Connection failed';render()}}
 }
 load()
 return ()=>{detach?.();ctrl.abort();root.replaceChildren()}
}
