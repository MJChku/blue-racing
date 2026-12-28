// The way in for a guest: the code from the host's screen, typed or out of the QR code, for a cookie that this script never sees.
const form=document.getElementById('form'),code=document.getElementById('code'),say=document.getElementById('say'),go=form.querySelector('button')
const enter=()=>location.replace('/')
async function pair(){
 go.disabled=true;say.textContent=''
 try{
  const r=await fetch('/pair',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code:code.value})})
  if(r.ok)return enter()
  say.textContent=(await r.json()).error.message
 }catch{say.textContent='No connection to the game'}
 go.disabled=false;code.select()
}
form.onsubmit=e=>{e.preventDefault();pair()}
// The code stands behind the # and so was never sent to a server on the way here. It does not stay in the address either.
const given=decodeURIComponent(location.hash.slice(1));if(given)history.replaceState(null,'','/')
// Someone who followed a link from another page is asked although they are in already.
fetch('/rooms').then(r=>{if(r.ok)return enter();if(given){code.value=given;pair()}else code.focus()}).catch(()=>{})
