const base='/api/v1/auth'
const roles={admin:'Administrator',backend:'Backend engineer',data:'Data engineer',frontend:'Frontend engineer'}
const esc=value=>String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const style=new URL('./access.css',import.meta.url).href
const logo=new URL('./chip.svg',import.meta.url).href
let expired
export async function apiFetch(url,options={}){
 const response=await fetch(url,{...options,headers:{...options.headers,'X-SIQ-Request':'1'}})
 if(response.status===401)expired?.()
 return response
}
async function auth(path,body){
 const r=await fetch(base+path,{cache:'no-store',headers:{'X-SIQ-Request':'1','Content-Type':'application/json'},
   ...(body?{method:'POST',body:JSON.stringify(body)}:{})})
 const value=await r.json().catch(()=>null)
 if(r.status===401 && path==='/me')return null
 if(r.status===401 && path!=='/login')expired?.()
 if(!r.ok||!value)throw Error(typeof value?.detail==='string'?value.detail:'Cannot connect to the Phase 18 API.')
 return value
}
export function access(root,start){
 if(!document.querySelector('link[data-access]')){
  const link=document.createElement('link')
  link.rel='stylesheet';link.href=style;link.dataset.access='';document.head.append(link)
 }
 let dispose,timeout,dead=false,current
 function clear(){
  clearTimeout(timeout);current=null
  dispose?.();dispose=null
  root.replaceChildren()
 }
 function login(message=''){
  if(dead)return
  clear()
  document.documentElement.dataset.theme='dark'
  root.innerHTML=`<main class="signin"><div class="loginArt"><div class="loginBrand"><img alt="" src="${logo}">Semiconductor<em>IQ</em></div>
   <div><div class="eyebrow"><i></i>SECOM / Quality console</div><h1>Quality<br>intelligence<em>.</em></h1></div></div>
   <section class="loginPanel"><form><div class="eyebrow"><i></i>Team workspace</div><h2>Sign in</h2>
   <p>Access the review queue and investigation history.</p>
   <label>Username<input required maxlength="32" autocomplete="username" name="username" placeholder="Your username" autocapitalize="none"></label>
   <label>Password<input required type="password" maxlength="256" autocomplete="current-password" name="password" placeholder="Enter your password"></label>
   <button type="submit" class="primary">Sign in</button><div class="authMessage" role="alert">${esc(message)}</div>
   <small>Need access? Ask your workspace administrator.</small></form></section></main>`
  const form=root.querySelector('form'), button=form.querySelector('button')
  form.onsubmit=async e=>{
   e.preventDefault()
   if(button.disabled)return
   button.disabled=true
   button.textContent='Signing in…'
   try {const user=await auth('/login',Object.fromEntries(new FormData(form)))
    if(!dead && form.isConnected)open(user)
   }catch(err){form.querySelector('[role=alert]').textContent=err.message;button.disabled=false;button.textContent='Sign in'}
  }
 }
 function open(user){
  if(dead)return
  clear()
  if(!user)return login()
  current=user
  timeout=setTimeout(()=>login('Session expired. Please sign in again.'),Math.max(0,user.expires*1000-Date.now()))
  dispose=start({...user,roleLabel:roles[user.role],canWrite:user.role!=='frontend',
    initials:user.display.split(/\s+/).slice(0,2).map(k=>k[0]).join('').toUpperCase(),
    logout:async()=>{try{await auth('/logout',{});login()}catch(e){if(current)window.alert('Sign out failed. Check your connection and try again.')}}})
 }
 expired=()=>{if(current)login('Session ended. Please sign in again.')}
 async function check(){
  try{
   const user=await auth('/me')
   if(current&&(!user||current.username!==user.username||current.expires!==user.expires))open(user)
  }catch{if(current)login('Connection lost. Sign in again.')}
 }
 window.addEventListener('focus',check)
 window.addEventListener('pageshow',check)
 auth('/me').then(open).catch(e=>login(e.message))
 return ()=>{dead=true;window.removeEventListener('focus',check);window.removeEventListener('pageshow',check);expired=null;clear()}
}
export async function team(dialog,user){
 const node=document.createElement('div')
 dialog.append(node)
 node.className='accounts'
 node.textContent='Loading accounts…'
 try{
  const users=await auth('/users')
  node.innerHTML=users.map(u=>`<div class="member"><div><strong>${esc(u.display)}</strong><small>@${esc(u.username)} · ${roles[u.role]} · ${u.active?'Active':'Disabled'}</small></div>
   ${u.username===user.username?'<small>You</small>':`<button class="outline" data-user="${esc(u.username)}">${u.active?'Disable':'Enable'}</button>`}</div>`).join('')+
  `<form><h3>Add account</h3><label>Full name<input required name="display" maxlength="24" autocomplete="off"></label>
  <label>Username<input name="username" required maxlength="32" autocomplete="off" placeholder="amit"></label>
  <label>Access level<select name="role">${['frontend','data','backend','admin'].map(k=>`<option value="${k}">${roles[k]}</option>`).join('')}</select></label>
  <label>Password<input name="password" type="password" required minlength="15" maxlength="256" autocomplete="new-password" placeholder="At least 15 characters"></label>
  <button class="primary">Create account</button></form><div role="alert"></div>`
  async function change(path,body){
   try{await auth(path,body);if(node.isConnected){node.remove();await team(dialog,user)}}
   catch(e){node.querySelector('[role=alert]').textContent=e.message}
  }
  for(const btn of node.querySelectorAll('[data-user]'))btn.onclick=()=>{
   if(window.confirm(btn.textContent+' '+btn.dataset.user+'?'))change('/users/'+encodeURIComponent(btn.dataset.user)+'/toggle',{})
  }
  const form=node.querySelector('form')
  form.onsubmit=e=>{e.preventDefault();change('/users',Object.fromEntries(new FormData(form)))}
 }catch(e){node.textContent=e.message}
}
