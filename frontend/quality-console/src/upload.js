import {apiFetch} from './session.js'

export const sensors=Array.from({length:590},(_,i)=>'sensor_'+String(i).padStart(3,'0'))
const idPattern=/^secom-[0-9]{6}$/
const fail=msg=>{throw Error(msg)}
function cells(line,n){
 if(line.length>65536)fail('Line '+n+' is too long.')
 return line.split(',').map(raw=>{
  const v=raw.trim()
  if(!v.includes('"'))return v
  if(!/^"[^"]*"$/.test(v))fail('Check quotation marks on line '+n+'. Use one numeric value per field.')
  return v.slice(1,-1).trim()
 })
}
export function parseCSV(text){
 const lines=text.replace(/^\uFEFF/,'').trimEnd().split(/\r\n?|\n/)
 if(lines.length<11||lines.length>501)fail('Include a header and 10–500 data rows.')
 const headers=cells(lines[0],1)
 const map=new Map(headers.map((h,i)=>[h,i]))
 if(map.size!==headers.length)fail('Duplicate column names. Use each sensor exactly once.')
 const missing=sensors.find(h=>!map.has(h))
 if(missing)fail('Missing column '+missing+'. Use the template.')
 const extra=headers.find(h=>h!=='record_id'&&!sensors.includes(h))
 if(extra!==undefined)fail('Unexpected column "'+extra.slice(0,40)+'". Remove labels, timestamps and other metadata.')
 const indexes=sensors.map(h=>map.get(h)),ids=new Set()
 let blanks=0,partial=0
 const records=lines.slice(1).map((line,i)=>{
  const n=i+2,row=cells(line,n)
  if(row.length!==headers.length)fail('Line '+n+': expected '+headers.length+' columns, got '+row.length+'.')
  const record_id=map.has('record_id')?row[map.get('record_id')]:'secom-'+String(i+1).padStart(6,'0')
  if(!idPattern.test(record_id)||record_id==='secom-000000'||ids.has(record_id))fail('Line '+n+': use a unique positive ID such as secom-000001.')
  ids.add(record_id)
  let count=0
  const features=indexes.map((j,k)=>{
   const v=row[j]
   if(/^(?:na|nan|null)?$/i.test(v)){count++;return null}
   if(!/^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(v)||Math.abs(Number(v))>3.4028234663852886e38)
    fail('Line '+n+', '+sensors[k]+': expected a finite number or blank.')
   return Number(v)
  })
  if(count===590)fail('Line '+n+': all sensors are missing.')
  blanks+=count
  if(count)partial++
  return {record_id,features}
 })
 return {records,blanks,partial,generated:!map.has('record_id')}
}
export function shortlist(result,records,version){
 const k=Math.floor(records.length/10),byId=new Map(records.map(r=>[r.record_id,r])),out=new Map()
 const bad=()=>fail('Unexpected model response. Refresh and check the API version.')
 if(!result?.review_only||result.model_version!==version||result.records!==records.length||result.reviews_per_model!==k)bad()
 for(const key of ['classifier','isolation_forest']){
  const list=result[key]
  if(!Array.isArray(list)||list.length!==k)bad()
  list.forEach((r,i)=>{
   const input=byId.get(r.record_id),prev=out.get(r.record_id)
   if(!input||prev?.[key]||r.rank!==i+1||!Number.isFinite(r.failure_score)||!Number.isFinite(r.anomaly_score)||
    r.missing_sensors!==input.features.filter(x=>x===null).length||
    (prev&&(prev.failure_score!==r.failure_score||prev.anomaly_score!==r.anomaly_score)))bad()
   out.set(r.record_id,{...(prev||r),[key]:r.rank})
  })
 }
 if(out.size!==result.unique_reviews||2*k-out.size!==result.shared_reviews)bad()
 return [...out.values()]
}
export function upload(el,download,version){
 const ctrl=new AbortController()
 let batch,results,tab='classifier',busy=false
 el.innerHTML=`<div class="card padded upBox">
 <div class="axHead"><h2>Sensor measurements</h2><button class="outline" id="upTemplate">CSV template ↓</button></div>
 <button class="upDrop" id="upDrop"><b>↑</b><strong>Drop your CSV here or browse</strong><span>10–500 records · 590 sensors · UTF-8 · Up to 12 MiB</span></button>
 <input type="file" accept=".csv,text/csv" hidden id="upFile">
 <p>Use sensor_000 through sensor_589 in any order. Optional record_id uses secom-000001 format. Leave missing values blank. Exclude labels and timestamps.</p>
 <div id="upFileName"></div><progress hidden aria-label="Batch processing"></progress>
 <p role="status" id="upStatus">Validation runs in this browser. Only Run prediction sends measurements to this server.</p>
 <div class="actions"><button class="primary" disabled id="upRun">Run prediction →</button><button class="outline" id="upClear">Clear</button></div>
 <p>Each run saves your account name, batch statistics, shortlisted IDs, ranks and scores. You and administrators can view them in Batch history. Raw readings are excluded.</p></div>
 <section class="card padded" hidden id="upOutput"><div class="axHead"><h2>Review shortlist</h2><button id="upExport" class="outline">Export shortlist ↓</button></div>
 <p id="upSummary"></p><div class="axTabs"><button data-list="classifier">Classifier</button><button data-list="isolation_forest">Isolation Forest</button><button data-list="all">Combined</button></div>
 <div class="axScroll"><table><thead><tr><th>Record ID</th><th>Classifier rank</th><th>Forest rank</th><th>Failure score</th><th>Anomaly score</th><th>Missing</th></tr></thead><tbody></tbody></table></div>
 <p>Each model selects the top 10%, rounded down. A dash means outside that shortlist. Scores have different scales. No pass/fail decision is assigned.</p></section>`
 const get=id=>el.querySelector('#up'+id)
 const status=(msg,error=false)=>{get('Status').textContent=msg;get('Status').classList.toggle('upError',error)}
 function lock(value){
  busy=value
  get('Run').disabled=value||!batch
  get('Drop').disabled=get('Clear').disabled=value
  el.querySelector('progress').hidden=!value
 }
 function reset(){
  batch=results=null;get('Output').hidden=true;get('File').value='';get('FileName').textContent='';lock(false)
  el.querySelector('tbody').replaceChildren();status('Ready for a new file.')
 }
 async function read(files){
  if(busy||!files?.length)return
  const file=files[0],count=files.length
  reset();lock(true)
  try{
   if(count!==1||!file.name.toLowerCase().endsWith('.csv')||file.size>12*1024*1024)fail('Choose one CSV file up to 12 MiB.')
   get('FileName').textContent=file.name
   status('Validating columns and measurements…')
   const bytes=await file.arrayBuffer()
   if(ctrl.signal.aborted)return
   batch=parseCSV(new TextDecoder('utf-8',{fatal:true}).decode(bytes))
   status(`${batch.records.length} records · 590 sensors · ${batch.blanks} missing readings across ${batch.partial} records. ${batch.generated?'IDs assigned in file order.':'IDs verified.'}`)
  }catch(e){status(e.message,true)}finally{lock(false)}
 }
 get('Template').onclick=()=>download('secom-template',[['record_id',...sensors]])
 get('Clear').onclick=reset
 get('File').onchange=e=>read(e.target.files)
 const drop=get('Drop')
 drop.onclick=()=>get('File').click()
 drop.ondragover=e=>{e.preventDefault();drop.classList.add('over')}
 drop.ondragleave=()=>drop.classList.remove('over')
 el.ondrop=e=>{e.preventDefault();drop.classList.remove('over');read(e.dataTransfer.files)}
 el.ondragover=e=>e.preventDefault()
 function render(){
  const list=tab==='all'?results:results.filter(r=>r[tab]).sort((a,b)=>a[tab]-b[tab])
  for(const b of el.querySelectorAll('[data-list]'))b.setAttribute('aria-pressed',String(b.dataset.list===tab))
  el.querySelector('tbody').innerHTML=list.map(r=>`<tr><td>${r.record_id}</td><td>${r.classifier||'—'}</td><td>${r.isolation_forest||'—'}</td><td>${r.failure_score.toFixed(5)}</td><td>${r.anomaly_score.toFixed(5)}</td><td>${r.missing_sensors}</td></tr>`).join('')
 }
 for(const b of el.querySelectorAll('[data-list]'))b.onclick=()=>{tab=b.dataset.list;render()}
 get('Export').onclick=()=>download('secom-shortlist',[['record_id','classifier_rank','isolation_rank','failure_score','anomaly_score','missing_sensors','review_only','model_version'],...results.map(r=>[r.record_id,r.classifier||'',r.isolation_forest||'',r.failure_score,r.anomaly_score,r.missing_sensors,true,version])])
 get('Run').onclick=async()=>{
  if(!batch||busy)return
  lock(true);get('Output').hidden=true;status('Scoring both models and ranking records…')
  try{
   const res=await apiFetch('/api/v1/batches',{method:'POST',signal:ctrl.signal,headers:{'Content-Type':'application/json'},body:JSON.stringify({records:batch.records})})
   const saved=await res.json().catch(()=>null)
   const result=res.ok?saved?.result:saved
   if(!res.ok)fail(typeof result?.detail==='string'?result.detail:'Scoring failed (HTTP '+res.status+'). Check the file and model service.')
   results=shortlist(result,batch.records,version)
   tab='classifier';render()
   get('Summary').textContent=`${result.records} scored · ${result.reviews_per_model} per model · ${result.shared_reviews} shared · ${results.length} distinct · ${version}`
   get('Output').hidden=false;status('Saved to Batch history · '+saved.id)
   get('Output').scrollIntoView({block:'nearest'})
  }catch(e){if(!ctrl.signal.aborted)status(e.message,true)}finally{lock(false)}
 }
 return ()=>ctrl.abort()
}
