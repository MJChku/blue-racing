// The way in for a guest: the code from the host's screen, typed or out of the QR code, for a cookie that this script never sees.
// A device that is not in yet gets this page and nothing else, so it brings its own few words of Chinese. The choice is kept for the game (words.js).
const ZH={'Slipstream · Join':'Slipstream · 加入','Code from the computer that runs the game':'运行游戏的电脑上显示的配对码',Join:'加入','No connection to the game':'连不上游戏',
 'That is not a code':'这不是配对码','That is not the code':'配对码不对','Too many tries. Wait a few seconds':'尝试次数太多，请等几秒','This code has run out. Ask for a new one on the computer that runs the game':'这个配对码已失效，请在运行游戏的电脑上生成新的',
 'The game is full':'游戏已满员','Open the address that the game shows':'请打开游戏显示的地址','Too many requests':'请求过多，请稍后再试'}
const form=document.getElementById('form'),code=document.getElementById('code'),say=document.getElementById('say'),go=form.querySelector('button'),label=form.querySelector('label'),tongue=document.getElementById('tongue')
let lang='en',said='';try{lang=localStorage.getItem('language')}catch{}
if(lang!=='en'&&lang!=='zh')lang=/^zh\b/i.test(navigator.language||'')?'zh':'en'
const word=t=>lang==='zh'?ZH[t]||t:t,tell=t=>{said=t;say.textContent=word(t)}
function show(){
 document.documentElement.lang=lang==='zh'?'zh-CN':'en';document.title=word('Slipstream · Join');label.textContent=word('Code from the computer that runs the game');go.textContent=word('Join');say.textContent=word(said)
 for(const b of tongue.children)b.setAttribute('aria-pressed',String(b.value===lang))
}
for(const b of tongue.children)b.onclick=()=>{lang=b.value;try{localStorage.setItem('language',lang)}catch{}show()}
show()
const enter=()=>location.replace('/')
async function pair(){
 go.disabled=true;tell('')
 try{
  const r=await fetch('/pair',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code:code.value})})
  if(r.ok)return enter()
  tell((await r.json()).error.message)
 }catch{tell('No connection to the game')}
 go.disabled=false;code.select()
}
form.onsubmit=e=>{e.preventDefault();pair()}
// The code stands behind the # and so was never sent to a server on the way here. It does not stay in the address either.
const given=decodeURIComponent(location.hash.slice(1));if(given)history.replaceState(null,'','/')
// Someone who followed a link from another page is asked although they are in already.
fetch('/rooms').then(r=>{if(r.ok)return enter();if(given){code.value=given;pair()}else code.focus()}).catch(()=>{})
