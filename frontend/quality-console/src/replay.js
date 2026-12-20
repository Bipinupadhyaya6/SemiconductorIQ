const fmt=n=>n==null?'N/A':(n>0?'+':'')+n.toFixed(2)
export function classify(r,pp,iqr){
 const ratio=Math.max(Math.abs(r.missing_change_pp)/pp,Math.abs(r.shift_iqr??0)/iqr)
 return ratio>=2?'Critical':ratio>1?'Warning':r.shift_iqr==null?'Partial':'Normal'
}
export function plot(rows,field,limit){
 const max=Math.max(limit,...rows.map(r=>Math.abs(r[field]??0)))
 const y=v=>65-v/max*55
 const w=700/Math.max(rows.length,1)
 return `<svg viewBox="0 0 700 130" aria-hidden="true"><path d="M0 65H700" stroke="currentColor" opacity=".4"/>
 <path d="M0 ${y(limit)}H700 M0 ${y(-limit)}H700" stroke="#d69c56" stroke-dasharray="5 5"/>
 ${rows.map((r,i)=>{
 const v=r[field],h=Math.abs(y(v)-65)
 return `<rect x="${i*w+w*.15}" y="${v==null?62:Math.min(y(v),65)}" width="${w*.7}" height="${v==null?6:Math.max(1,h)}" rx="2" fill="${v==null?'#888':v<0?'#ec9467':'#a6d73f'}"><title>${r.sensor} · ${fmt(v)}</title></rect>`
 }).join('')}</svg>`
}
export function replay(el,input,username,version,preview){
 const rows=input.filter(r=>/^sensor_\d{3}$/.test(r.sensor)).sort((a,b)=>a.sensor.localeCompare(b.sensor))
 if(!rows.length){el.textContent='No flagged sensors available for replay.';return ()=>{}}
 const key=JSON.stringify(['siq20',username,version,!!preview,rows.map(r=>[r.sensor,r.shift_iqr,r.missing_change_pp])])
 let pp=10,iqr=1,n=0,timer,filter='All',ack={},local=true
 try{
  const state=JSON.parse(localStorage.getItem(key))
  if(state&&valid(state.pp,state.iqr)&&Number.isInteger(state.n)&&state.n>=0&&state.n<=rows.length){
   pp=state.pp;iqr=state.iqr;n=state.n;ack=state.ack||{}
  }
 }catch{local=false}
 function valid(a,b){return Number.isFinite(a)&&Number.isFinite(b)&&a>=.01&&a<=100&&b>=.01&&b<=100}
 const get=id=>el.querySelector('#rp'+id)
 el.innerHTML=`<section class="card padded rpTop"><div class="axHead"><div><small>SECOM / ${preview?'PREVIEW':'HISTORICAL REPLAY'}</small><h2 id="rpTitle"></h2></div>
 <div class="actions"><button class="primary" id="rpRun">Start replay</button><button class="outline" id="rpStep">Step</button><button class="outline" id="rpReset">Restart</button></div></div>
 <p>Scanning ${rows.length} previously flagged sensors in ID order. Each step shows one sensor’s change from training to validation.</p>
 <progress id="rpProgress" aria-label="Sensors scanned" max="${rows.length}"></progress>
 <div id="rpNotice" role="status"></div><div id="rpCounts"></div></section>
 <div class="rpPair"><section class="card padded"><h2>Missing readings</h2><p>Change in percentage points (pp)</p><div id="rpMissing"></div></section>
 <section class="card padded"><h2>Median shift</h2><p>Training interquartile ranges (IQR)</p><div id="rpShift"></div></section></div>
 <section class="card padded"><div class="axHead"><h2>Simulation thresholds</h2><form><label>Missing · pp<input type="number" required min=".01" max="100" step=".01" value="${pp}" id="rpPP"></label>
 <label>Median · IQR<input type="number" required min=".01" max="100" step=".01" value="${iqr}" id="rpIQR"></label><button class="outline">Apply</button></form></div>
 <p>Dashed lines show ± each limit. Warning above either limit, Critical at twice either limit or higher. Gray marks unavailable values. Partial means the median is missing and no alert was triggered. Applying limits reclassifies this sample only.</p></section>
 <section class="card padded"><div class="axHead"><h2>Scan history</h2><select id="rpFilter" aria-label="Filter scan history">${['All','Open alerts','Acknowledged','Critical','Warning','Normal','Partial'].map(x=>`<option>${x}</option>`).join('')}</select></div>
 <p>Newest first. Acknowledgements are personal to this browser and threshold pair. Restart repeats the scan and keeps acknowledgements.</p><p id="rpStorage"></p>
 <div class="axScroll"><table><thead><tr><th>Sensor</th><th>Missing · pp</th><th>Shift · IQR</th><th>Severity</th><th>Action</th></tr></thead><tbody></tbody></table></div></section>`
 function stop(){clearInterval(timer);timer=null}
 function draw(){
  const active=rows.slice(0,n)
  const list=active.map(r=>{
   const level=classify(r,pp,iqr),id=[r.sensor,pp,iqr].join(':')
   const date=new Date(ack[id])
   return {r,level,id,alert:['Critical','Warning'].includes(level),time:Number.isFinite(+date)?date.toLocaleString():''}
  })
  const last=list.at(-1)
  get('Title').textContent=`${n} / ${rows.length} sensors scanned`
  get('Progress').value=n
  get('Run').textContent=timer?'Pause':n===rows.length?'Replay again':n?'Resume':'Start replay'
  get('Step').disabled=n===rows.length
  get('Notice').className=last?.level||''
  get('Notice').textContent=last?`${last.r.sensor} · ${last.level} · ${fmt(last.r.missing_change_pp)} pp / ${fmt(last.r.shift_iqr)} IQR`:'Ready to replay'
  get('Counts').textContent=['Critical','Warning','Normal','Partial'].map(x=>list.filter(a=>a.level===x).length+' '+x).join('   ·   ')+'   ·   '+list.filter(a=>a.alert&&!a.time).length+' open'
  get('Missing').innerHTML=plot(active,'missing_change_pp',pp)
  get('Shift').innerHTML=plot(active,'shift_iqr',iqr)
  el.querySelector('tbody').innerHTML=list.reverse().filter(a=>filter==='All'||filter===a.level||(filter==='Open alerts'&&a.alert&&!a.time)||(filter==='Acknowledged'&&a.time)).map(({r,level,id,time,alert})=>`<tr><td>${r.sensor}</td><td>${fmt(r.missing_change_pp)}</td><td>${fmt(r.shift_iqr)}</td><td class="${level}">${level}</td><td>${!alert?'—':time?'Acknowledged · '+time:`<button class="outline" data-ack="${id}">Acknowledge</button>`}</td></tr>`).join('')||'<tr><td colspan="5">No matching sensors yet.</td></tr>'
  try{localStorage.setItem(key,JSON.stringify({n,pp,iqr,ack}))}catch{local=false}
  get('Storage').textContent=local?'':'Storage unavailable. Changes may disappear when you leave.'
 }
 function step(){n=Math.min(n+1,rows.length);if(n===rows.length)stop();draw()}
 get('Run').onclick=()=>{if(timer){stop();draw();return}if(n===rows.length)n=0;timer=setInterval(step,1500);step()}
 get('Step').onclick=()=>{stop();step()}
 get('Reset').onclick=()=>{stop();n=0;draw()}
 get('Filter').onchange=e=>{filter=e.target.value;draw()}
 el.querySelector('form').onsubmit=e=>{e.preventDefault();const a=get('PP').valueAsNumber,b=get('IQR').valueAsNumber;if(valid(a,b)){stop();pp=a;iqr=b;draw()}}
 el.querySelector('tbody').onpointerdown=()=>{if(timer){stop();get('Run').textContent='Resume'}}
 el.querySelector('tbody').onfocusin=el.querySelector('tbody').onpointerdown
 el.querySelector('tbody').onclick=e=>{const id=e.target.dataset.ack;if(id){stop();ack[id]=Date.now();draw()}}
 draw()
 return stop
}
