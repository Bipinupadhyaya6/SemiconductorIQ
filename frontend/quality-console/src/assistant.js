const percent=(n,t)=>t?(100*n/t).toFixed(1)+'%':'N/A'
const signed=x=>x==null?'unavailable':(x>0?'+':'')+x.toFixed(3)
const reply=(text,source='',link='',topic='')=>({text,source,link,topic})
export async function answer(question,{data,api,signal},topic='',useAI=false){
 const {queues:q,metrics:m,drift:d,cases}=data
 const text=question.trim().toLowerCase()
 const sensor=text.match(/\bsensor[ _-]*(\d+)\b/)
 const record=text.match(/\b(?:secom|record|case)[ _-]*(\d+)\b/)
 const follow=/^(why|what next|tell me more|what should|how do|how to|investigate|next steps|explain it|prioritize|checks)\b/.test(text)
 const context=follow&&!sensor&&!record&&!/model|drift|failure|recall|precision|sensors/.test(text)?topic:''
 const id=record?'secom-'+record[1].padStart(6,'0'):context.startsWith('secom-')?context:''
 if(id){
  if(!cases.some(c=>c.record_id===id))return reply('No saved explanation for '+id+'. Available cases: '+cases.map(c=>c.record_id).join(', ')+'.','Saved cases','go:cases')
  const r=await api.investigate(id,Boolean(useAI&&data.ai_configured),signal)
  const lines=r.models.map(model=>{
   const effect=[...model.effects].sort((a,b)=>Math.abs(b.contribution)-Math.abs(a.contribution))[0]
   return model.model+' · rank '+model.rank+' · score '+model.score.toFixed(5)+(effect?'\nLargest estimated effect: '+effect.input+' ('+signed(effect.contribution)+').':'')
  })
  return reply(id+'\n'+lines.join('\n\n')+'\n\nChecks\n'+r.checks.slice(0,3).map((c,i)=>(i+1)+'. '+c.action).join('\n')+'\n\n'+(r.message||'Saved evidence order.')+' These effects cannot establish a physical cause.','Investigation · '+id,'case:'+id,id)
 }
 const sid=sensor?'sensor_'+sensor[1].padStart(3,'0'):context
 if(sid){
  const r=d.flagged.find(x=>x.sensor===sid)
  if(!r)return reply('No flagged summary for '+sid+'. The report covers only '+d.distinct_flagged+' flagged sensors. I cannot infer its condition.','Sensor drift','go:drift')
  const reasons=[]
  if(r.shift_flag)reasons.push('absolute median shift exceeded 1 IQR')
  if(r.missing_flag)reasons.push('missing rate changed by more than 10 percentage points')
  return reply(sid+' · '+(reasons.join(' and ')||'flagged in the saved report')+'.\n\nMedian shift: '+(r.shift_iqr==null?'unavailable':signed(r.shift_iqr)+' training IQRs')+'\nMissing readings: '+signed(r.missing_change_pp)+' percentage points.\n\n'+(r.missing_flag?'Check collection logs and missing-value codes across both periods. ':'')+(r.shift_flag?'Compare calibration records and measurement units. ':'')+'This is historical drift. A defect or root cause is unconfirmed.','Sensor drift · '+sid,'sensor:'+sid,sid)
 }
 if(/model|compar|precision|recall|caught|missed|failure|classifier|forest|workload/.test(text)){
  const row=(name,hits,total)=>name+' · '+hits+' found in '+total+' selections\n'+percent(hits,m.failures)+' recall · '+percent(hits,total)+' precision'
  return reply([row('Classifier',m.classifier,q.reviews_per_model),row('Isolation Forest',m.isolation,q.reviews_per_model),row('Combined',m.failures-m.missed_by_both,q.unique_reviews)].join('\n\n')+'\n\nBoth missed '+m.missed_by_both+' of '+m.failures+' failures. Combining lists adds '+(q.unique_reviews-q.reviews_per_model)+' reviews. Human inspection remains necessary.','Validation analytics','go:analytics')
 }
 if(/drift|sensor|missing|shift|alert/.test(text)){
  const top=[...d.flagged].sort((a,b)=>Math.abs(b.missing_change_pp)-Math.abs(a.missing_change_pp))[0]
  return reply(d.distinct_flagged+' of '+d.sensors+' sensors flagged. '+d.shift_count+' had median shifts above 1 IQR and '+d.missing_count+' had missing-rate changes above 10 percentage points. Some sensors can appear in both counts.'+(top?'\n\nOne of the largest missing-rate changes was '+top.sensor+' ('+signed(top.missing_change_pp)+' pp).':'')+' Replay thresholds do not change these historical results.','Sensor drift','go:drift')
 }
 return reply('Ask about a sensor ID, compare model recall and precision, or choose a saved case for recommended checks.\n\n'+cases.map(c=>c.record_id).join(' · '),'Saved investigations','go:cases')
}
export function chat(dialog,ctx){
 const {data,history,initial}=ctx
 const panel=document.createElement('div')
 panel.className='iqChat'
 panel.innerHTML=`<div class="iqLabel">✦ ${data.preview?'Preview':'Historical validation'} · Read only</div>
 <div class="iqLog" role="log" aria-label="Conversation"></div>
 <div class="iqPrompts"></div>
 <form><div class="iqCompose"><input maxlength="300" required aria-label="Question" placeholder="Ask about a sensor or case…"><button class="primary" type="submit">Send ↑</button></div>
 <div class="iqBottom">${data.ai_configured?'<label><input type="checkbox"> Ollama for case check order</label>':'<span>Saved evidence · Ollama off</span>'}<button type="button" class="text">Clear chat</button></div></form>`
 dialog.append(panel)
 const log=panel.querySelector('.iqLog'),form=panel.querySelector('form'),field=form.querySelector('input'),clear=form.querySelector('[type=button]')
 let busy=false
 function paint(){
  log.replaceChildren()
  const welcome={text:'What would you like to investigate? I can explain a flagged sensor, compare the two models or suggest checks for a saved case.'}
  for(const item of history.length?history:[welcome]){
   const bubble=document.createElement('div')
   bubble.className=item.mine?'iqMine':'iqReply'
   bubble.textContent=item.text
   if(item.source){
    const button=document.createElement('button')
    button.type='button';button.dataset.act=item.link;button.textContent=item.source+' ↗'
    bubble.append(button)
   }
   log.append(bubble)
  }
  if(busy){const wait=document.createElement('div');wait.className='iqWait';wait.textContent='Checking evidence…';log.append(wait)}
  log.scrollTop=log.scrollHeight
  for(const el of panel.querySelectorAll('input,button:not([data-act])'))el.disabled=busy
 }
 async function send(q){
  if(busy||!q.trim())return
  const topic=history.at(-1)?.topic
  const ai=!!form.querySelector('[type=checkbox]')?.checked
  history.push({mine:true,text:q});field.value='';busy=true;paint()
  let result
  try{result=await answer(q,ctx,topic,ai)}
  catch{result=reply('Could not load the case. Check the server connection and try again.')}
  if(!panel.isConnected||ctx.signal.aborted)return
  history.push(result);if(history.length>30)history.splice(0,2)
  busy=false;paint();if(dialog.open)field.focus()
 }
 for(const q of ['Compare models','Sensor drift',initial||data.cases[0]?.record_id].filter(Boolean)){
  const b=document.createElement('button');b.textContent=q;b.onclick=()=>send(q);panel.querySelector('.iqPrompts').append(b)
 }
 clear.onclick=()=>{history.length=0;paint();field.focus()}
 form.onsubmit=e=>{e.preventDefault();send(field.value)}
 paint();field.focus()
 if(initial)send('Explain '+initial)
}
