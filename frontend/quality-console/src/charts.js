import {icon} from './icons.js'
export const fmt=(n,p=5)=>Number.isFinite(n)?n.toFixed(p):'—'
export const group=r=>r.in_both?'both':r.cRank?'a':'b'
export const names={a:'Classifier only',b:'Isolation only',both:'Both models',none:'Unflagged'}
export function combine(q){
 const all=new Map()
 for(const r of q.classifier) all.set(r.record_id,{...r,cRank:r.rank})
 for(const r of q.isolation_forest) all.set(r.record_id,{...all.get(r.record_id),...r,iRank:r.rank})
 const rows=[...all.values()].sort((a,b)=>a.record_id.localeCompare(b.record_id))
 if(rows.length!==q.unique_reviews||rows.some(r=>r.in_both!==!!(r.cRank&&r.iRank)))throw Error('Inconsistent review lists')
 return rows
}
export function wafer(rows,total){
 const list=['a','b','both','none']
 const counts=list.map(k=>k==='none'?total-rows.length:rows.filter(r=>group(r)===k).length)
 // Place one die per record. This layout has no spatial or manufacturing meaning.
 const widths=[7,11,13,15,15,15,17,17,17,17,17,15,15,15,13,11,5]
 const cells=Array(total).fill('none')
 rows.forEach((r,i)=>{cells[i*89%total]=group(r)})
 let j=0, dies=''
 widths.forEach((n,y)=>{for(let x=0;x<n;x++){
 const g=cells[j++]
 dies+=`<rect x="${107+(x-(n-1)/2)*12}" y="${107+(y-8)*12}" width="10.65" height="10.65" rx="1.75" class="die ${g}" style="--phase:-${(j*37)%43/10}s"/>`
 }})
 const legend=list.map((k,i)=>`<button class="key" data-act="${k==='none'?'data':'filter:'+k}"><i class="dot ${k}"></i>${names[k]} <strong>${counts[i]}</strong></button>`).join('')
 return `<section class="card wafer"><div class="between"><h2>Review map</h2><button class="icon" aria-label="About this schematic" data-act="go:data">${icon('info',17)}</button></div>
 <div class="waferbody"><svg viewBox="0 0 226 226" role="img" aria-label="Review groups across ${total} records, schematic layout">
 <circle cx="112.5" cy="112.5" r="110" fill="none" stroke="var(--edge)" stroke-width="1.5"/>
 <circle cx="112.5" cy="112.5" r="107.5" fill="none" stroke="var(--idle)" stroke-dasharray="1 6"/>
 ${dies}<path d="M106 223l6.5-7 6.5 7" fill="var(--card)" stroke="var(--edge)" stroke-width="2"/></svg>
 <div class="keys">${legend}</div></div><small>Schematic layout · One cell per record</small></section>`
}
export function lines(rows,hidden,limit){
 const series=[['failure_score','Classifier','a'],['anomaly_score','Isolation Forest','b']]
 const n=rows.length
 const max=Math.max(.5,Math.ceil(10*Math.max(...rows.map(r=>Math.max(r.failure_score,r.anomaly_score))))/10)
 const X=i=>38+i*548/Math.max(1,n-1),Y=v=>184-v/max*174
 let grid='',curves='',legend=''
 for(let i=0;i<=5;i++)grid+=`<text x="26" y="${Y(max*i/5)+4}" text-anchor="end">${fmt(max*i/5,max===.5?1:2)}</text><path d="M38 ${Y(max*i/5)}H586" class="gridline"/>`
 for(let i=0;i<=5;i++){
 const j=Math.round((n-1)*i/5)
 grid+=`<text x="${X(j)}" y="209" text-anchor="middle">${Number(rows[j].record_id.slice(-6))}</text>`
 }
 for(const [field,title,key] of series){
 legend+=`<button data-act="line:${key}" aria-pressed="${hidden!==key}"><i class="trace ${key}"></i>${title}</button>`
 if(hidden===key)continue
 let path=`M38 ${Y(rows[0][field])}`
 for(let i=1;i<n;i++){
 const step=(X(i)-X(i-1))*.34
 path+=`C${X(i-1)+step},${Y(rows[i-1][field])} ${X(i)-step},${Y(rows[i][field])} ${X(i)},${Y(rows[i][field])}`
 }
 curves+=`<defs><linearGradient id="grad-${key}" x1="0" x2="0" y1="0" y2="1"><stop stop-color="var(--${key})" stop-opacity=".24"/><stop offset="1" stop-color="var(--${key})" stop-opacity=".015"/></linearGradient></defs>
 <g class="series ${key}"><path d="${path} L586 184H38Z" fill="url(#grad-${key})"/><path d="${path}" fill="none" stroke="var(--${key})" stroke-width="2.1" stroke-linejoin="round" vector-effect="non-scaling-stroke"/><path class="glint" d="${path}" pathLength="100" fill="none" stroke="var(--${key})" stroke-width="3" stroke-linecap="round"/></g>`
 }
 return `<section class="card chart"><div class="between"><h2>Model scores</h2><label class="select"><select id="range" aria-label="Score window"><option value="0">All flagged</option><option value="20" ${limit?'selected':''}>Last 20 IDs</option></select>${icon('down',15)}</label></div>
 <div class="legend">${legend}</div>
 <div id="plot" tabindex="0" role="group" aria-label="Scores in record ID order. Use left and right arrow keys to inspect.">
 <svg viewBox="0 0 610 218" preserveAspectRatio="none" aria-hidden="true">${grid}${curves}<path id="cursor" stroke="var(--muted)" stroke-dasharray="3 4" d=""/></svg>
 <div id="tip" hidden></div></div>
 <small>Flagged record IDs · Each model uses its own score scale</small></section>`
}
