// The page in another language. All scripts and the server go on speaking English; what reaches the page is translated where it enters it:
// text and the attributes title, placeholder, aria-label and aria-valuetext. zh.json has the words, and its first lines say how to write them.
// A script that reads its own text back gets the English that it wrote, so nobody has to know about this file. Import it before all others.
const SHOWN=['title','placeholder','aria-label','aria-valuetext'],ATTR={title:'title',placeholder:'placeholder','aria-label':'ariaLabel','aria-valuetext':'ariaValueText'}
const FIRST=0xe000,MARK=/[\ue000-\uefff]/g,NUMBER=/\d[\d.,]*\d|\d/g
const mark=i=>String.fromCharCode(FIRST+i),hash=s=>s.replace(MARK,'#'),letters=s=>/[A-Za-z]/.test(s)
const escape=s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')

/** Turns English into the language of one book: {terms, texts, at}. `missing` collects what the book lacks. */
export function translator(book){
 const exact=new Map(),lower=new Map(),byWord=new Map(),loose=[],count=new Map(),missing=new Set(),keep=new Set((book.keep||[]).map(x=>x.toLowerCase()))
 const patterns=[]
 for(const [en,zh] of Object.values(book.texts).flatMap(Object.entries).concat(Object.entries(book.terms))){
  if(!/\{\w+\}/.test(en)){exact.set(en,zh);if(!lower.has(en.toLowerCase()))lower.set(en.toLowerCase(),zh);continue}
  const names=[],source=en.split(/(\{\w+\}|#)/).map(x=>x==='#'?'([\ue000-\uefff])':/^\{\w+\}$/.test(x)?(names.push(x.slice(1,-1)),`(?<${names.at(-1)}>.+?)`):escape(x)).join('')
  const plain=en.replace(/\{\w+\}/g,' '),words=plain.toLowerCase().match(/[a-zà-ž]{2,}/g)||[]
  const p={re:new RegExp('^'+source+'$','i'),names,zh,words,size:plain.replace(/\s/g,'').length};patterns.push(p);for(const w of new Set(words))count.set(w,(count.get(w)||0)+1)
 }
 // A pattern is looked up by its rarest word, so that a sentence meets few of them. The one with the most text of its own comes first.
 patterns.sort((a,b)=>b.size-a.size);patterns.forEach((p,i)=>{p.at=i;if(!p.words.length){loose.push(p);return}const w=p.words.reduce((a,b)=>count.get(b)<count.get(a)?b:a);byWord.has(w)?byWord.get(w).push(p):byWord.set(w,[p])})
 // # in a text of the book is the next number, {#2} the second.
 const put=(zh,numbers,named)=>{let n=0;return zh.replace(/\{#(\d)\}|#|\{(\w+)\}/g,(m,k,name)=>k?numbers[k-1]??'':name?named[name]??m:numbers[n++]??'').replace(/胎胎/g,'胎')}
 const whole=(s,deep=0)=>{
  const key=hash(s),hit=exact.get(key)??lower.get(key.toLowerCase());if(hit!==undefined)return put(hit,s.match(MARK)||[])
  // Units, names of things that are the same in every language, and figures.
  if((s.toLowerCase().match(/[a-zà-ž]+/g)||[]).every(w=>w.length<2||keep.has(w)))return s
  if(deep>6)return null
  // The mechanic names a screw with its number in the parts list, which stays: front wheel nut rim.fl.nut2.
  const id=/^(.+?) ([a-z_]+[\ue000-\uefff]?(?:\.[a-z_\ue000-\uefff]+)+)$/i.exec(s);if(id){const t=whole(id[1],deep+1);if(t!==null)return t+' '+id[2]}
  const near=[];for(const w of new Set(s.toLowerCase().match(/[a-zà-ž]{2,}/g)))if(byWord.has(w))near.push(...byWord.get(w))
  near.sort((a,b)=>a.at-b.at)
  for(const p of near.concat(loose)){
   const m=p.re.exec(s);if(!m)continue
   const named={};let ok=true
   // {name} is a name that somebody gave and stays, {list} may be several, {rest} whole sentences. All but the name has to be known as well.
   for(const n of p.names){const x=m.groups[n].trim(),t=n.startsWith('name')?x:whole(x,deep+1)??(n.startsWith('list')?list(x,deep+1):n.startsWith('rest')?parts(x,true):null);if(t===null){ok=false;break}named[n]=t}
   if(ok)return put(p.zh,m.slice(1).filter(x=>x&&x.length===1&&x>=mark(0)&&x<='\uefff'&&!p.names.some(n=>m.groups[n]===x)),named)
  }
  return null
 }
 // The book need not have a sentence twice, with its full stop and without.
 const sentence=s=>{const t=whole(s);if(t!==null||!s.endsWith('.'))return t;const u=whole(s.slice(0,-1));return u===null?null:/[\u4e00-\u9fff）”]$/.test(u)?u+'。':u+'.'}
 // Several sentences, or facts with dots between them. What is unknown stays English.
 const miss=s=>{if(missing.size<5000)missing.add(hash(s))}
 function parts(s,quiet){
  const all=whole(s);if(all!==null)return all
  const l=s.split(/(\n+| · |(?<=[.!?;:])\s+)/),many=l.length>1
  if(many){
   // The longest run of sentences that the book has as one.
   let out='',i=0,known=false
   while(i<l.length){let j=l.length;for(;j>i;j-=2){const t=sentence(l.slice(i,j).join(''));if(t!==null){out+=t;known=true;break}}
    if(j<=i){const t=list(l[i]);if(t===null){if(quiet)return null;miss(l[i]);out+=l[i]}else out+=t;j=i+1}
    const gap=l[j];if(gap!==undefined)out+=gap.trim()||/\n/.test(gap)||/[A-Za-z]$/.test(out)||/[.!?;:]$/.test(out)?gap:'';i=j+1}
   return known||!quiet?out:null
  }
  const t=list(s);if(t!==null)return t
  if(!quiet)miss(s);return null
 }
 // Names with commas between them, where a name may have commas itself.
 function list(s,deep=0){
  const l=s.split(', ');if(l.length<2||l.length>60)return null
  const best=[[]];for(let j=1;j<=l.length;j++)for(let i=Math.max(0,j-4);i<j;i++){if(!best[i])continue;const t=whole(l.slice(i,j).join(', '),deep);if(t!==null&&(!best[j]||best[i].length+1<best[j].length))best[j]=[...best[i],t]}
  return best[l.length]?best[l.length].join('、'):null
 }
 // Figures that change with every picture meet two maps and nothing else: one with the whole text, one with its shape without the numbers.
 const done=new Map(),shapes=new Map()
 /** The translation, or null when there is none. With `quiet` only a text that is known as a whole is translated and nothing is noted. */
 function say(text,quiet=false){
  if(!letters(text))return null
  const key=quiet?'\u0001'+text:text,old=done.get(key);if(old!==undefined)return old
  const head=/^\s*/.exec(text)[0],body=text.trim(),tail=text.slice(head.length+body.length),numbers=body.match(NUMBER)||[],shape=(quiet?'\u0001':'')+body.replace(NUMBER,'#')
  // Chinese already, with an English name in it: only the name is translated, and a full stop that the script put after it.
  if(/[\u4e00-\u9fff]/.test(body)){let out=quiet?text:text.replace(/[A-Za-z][A-Za-zà-ž0-9’' ,()-]*[A-Za-z0-9)]/g,x=>say(x)??x);out=out.replace(/(?<=[\u4e00-\u9fff”）])\.(?=\s*$)/,'。');out=out===text?null:out;if(done.size>6000)done.clear();done.set(key,out);return out}
  let form=shapes.get(shape)
  if(form===undefined){let i=0;const s=body.replace(NUMBER,()=>mark(i++));form=numbers.length>4000?null:parts(s,quiet);if(form===s)form=null;if(shapes.size>20000)shapes.clear();shapes.set(shape,form)}
  const out=form===null?null:head+form.replace(MARK,c=>numbers[c.charCodeAt(0)-FIRST])+tail
  if(done.size>6000)done.clear();done.set(key,out);return out
 }
 return {say,missing,keep}
}

/* ---------- the page ---------- */
const LANGUAGES={en:['English','en'],zh:['中文','zh-CN']}
const saved=()=>{try{return localStorage.getItem('language')}catch{return null}}
const first=()=>{const s=saved();return s in LANGUAGES?s:/^zh\b/i.test(navigator.language||'')?'zh':'en'}
let now='en',book=null,tongue=null,watcher=null
const texts=new WeakMap(),named=new WeakMap()       // node -> what the page wrote and what stands there; element -> the same for its attributes
/** Which language the page speaks: en or zh. */
export const language=()=>now
export const say=t=>now==='en'||!tongue?t:tongue.say(t)??t

let places=[],nearest=''
const RAW='script,style,textarea,code,pre,[data-raw]'
// Some places have words of their own, and some hold what people wrote.
function place(e){
 if(!e?.closest)return null
 if(e.closest(RAW))return false
 const hit=nearest&&e.closest(nearest);return hit?places.find(p=>hit.matches(p.where)):null
}
function translate(text,e){
 const p=place(e);if(p===false)return null
 if(p){const t=p.said.say(text,true);if(t!==null)return t;if(p.only)return null}
 return tongue.say(text,!!p?.quiet)
}
function textNode(t){
 const was=texts.get(t);let en=t.data
 if(was&&was.out===en){if(was.lang===now)return;en=was.en}
 const out=now==='en'?en:translate(en,t.parentElement)
 if(out===null||out===en){if(was){texts.delete(t);if(t.data!==en)t.data=en}return}
 texts.set(t,{en,out,lang:now});t.data=out
}
function attribute(e,k){
 let v=getAttribute.call(e,k);if(v===null)return
 const all=named.get(e)||{},was=all[k];if(was&&was.out===v){if(was.lang===now)return;v=was.en}
 const out=now==='en'?v:translate(v,e.matches('textarea')?e.parentElement:e)     // what stands in it was written by a person
 if(out===null||out===v){if(was){delete all[k];if(getAttribute.call(e,k)!==v)e.setAttribute(k,v)}return}
 all[k]={en:v,out,lang:now};named.set(e,all);e.setAttribute(k,out)
}
function tree(n){
 if(n.nodeType===3)return textNode(n)
 if(n.nodeType!==1)return
 for(const k of SHOWN)if(n.hasAttribute(k))attribute(n,k)
 const w=document.createTreeWalker(n,5);let x;while((x=w.nextNode()))if(x.nodeType===3)textNode(x);else for(const k of SHOWN)if(x.hasAttribute(k))attribute(x,k)
}
function changed(list){
 for(const m of list)if(m.type==='childList')for(const n of m.addedNodes){if(n.isConnected)tree(n)}else if(m.type==='characterData')textNode(m.target);else attribute(m.target,m.attributeName)
 watcher.takeRecords()                                 // what was changed just now by this function
}

// Reading back. A text that was translated answers with the English that a script put there.
const getAttribute=globalThis.Element?.prototype.getAttribute
function readEnglish(){
 const own=Object.getOwnPropertyDescriptor(Node.prototype,'textContent')
 const english=t=>{const x=texts.get(t);return x&&x.out===t.data?x.en:t.data}
 Object.defineProperty(Node.prototype,'textContent',{...own,get(){
  if(this.nodeType===3)return english(this)
  if(this.nodeType!==1&&this.nodeType!==11)return own.get.call(this)
  const f=this.firstChild;if(!f)return ''
  if(f===this.lastChild&&f.nodeType===3)return english(f)
  let s='';const w=document.createTreeWalker(this,4);let x;while((x=w.nextNode()))s+=english(x);return s
 }})
 const attr=(e,k,v)=>{const x=named.get(e)?.[k];return x&&x.out===v?x.en:v}
 Element.prototype.getAttribute=function(k){const v=getAttribute.call(this,k);return v===null||!named.has(this)?v:attr(this,String(k).toLowerCase(),v)}
 for(const [k,prop] of Object.entries(ATTR))for(const P of [HTMLElement,HTMLInputElement,HTMLTextAreaElement,Element]){
  const d=Object.getOwnPropertyDescriptor(P.prototype,prop);if(d?.get)Object.defineProperty(P.prototype,prop,{...d,get(){const v=d.get.call(this);return v&&named.has(this)?attr(this,k,v):v}})}
 // Dates follow the language of the page, not that of the browser.
 for(const f of ['toLocaleString','toLocaleDateString','toLocaleTimeString']){const real=Date.prototype[f];Date.prototype[f]=function(l,o){return real.call(this,l??(now==='en'?undefined:LANGUAGES[now][1]),o)}}
}

const LOOK=`
#tongue{display:inline-flex;gap:2px;margin-inline-start:18px;vertical-align:middle;letter-spacing:0;font-style:normal}
#tongue button{min-height:32px;padding:4px 12px;font:500 14px Saira,"PingFang SC","Hiragino Sans GB","Microsoft YaHei","Noto Sans CJK SC","Noto Sans SC",sans-serif;letter-spacing:0;text-transform:none}
#tongue button[aria-pressed=true]{background:#fff;color:#0b1016}
:root:lang(zh) :is(body,button,input,textarea,select,dialog,svg text){font-family:Saira,"PingFang SC","Hiragino Sans GB","Microsoft YaHei","Noto Sans CJK SC","Noto Sans SC",sans-serif}
:root:lang(zh) body{line-break:strict}
:root:lang(zh) #bar button{word-break:keep-all}:root:lang(zh) #bar.open #settings{width:max-content;max-width:calc(100vw - 24px)}
`
/* ---------- what a player says ---------- */
// Orders for the pit wall and the driver are understood by rules in the server, in English. A usual Chinese order goes out as the English one;
// anything else goes out as it was written.
const ORDERS=[[/全力|进攻|推进|快一点|快点|再快|加快/,'Push'],[/均衡|正常(开|跑|节奏)/,'Balanced'],[/省油|节油/,'Save fuel'],[/保胎|护胎|省胎|保护轮胎/,'Protect tyres'],[/慢一点|慢点|放慢|减速|悠着/,'Slow down'],[/漂移|甩尾|横着(开|走|跑)/,'Drift']]
const DIGIT={零:0,一:1,二:2,两:2,三:3,四:4,五:5,六:6,七:7,八:8,九:9}
const figures=t=>t.replace(/([一二两三四五六七八九])?十([一二三四五六七八九])?/g,(_,a,b)=>(a?DIGIT[a]:1)*10+(b?DIGIT[b]:0)).replace(/[零一二两三四五六七八九](?=\s*(升|公升))/g,c=>DIGIT[c])
export function order(text){
 if(!/[\u4e00-\u9fff]/.test(text))return text
 const t=figures(text.replace(/\s+/g,'')),open=/(.)不\1|可不可以|需不需要/.test(t),ask=open||/[?？吗呢]|什么|为何|怎么|几圈|多少|何时/.test(t)
 const stop=/进站|进维修区|回维修区|回站|停站/
 if(stop.test(t)){
  if(!open&&/(不|别|不要|不用|取消|先别|先不|暂不)(再|要|用|急着)?(这次|本圈)?(进站|进维修区|回维修区|回站|停站)|(进站|停站)(取消|不要了|算了)|留在赛道/.test(t))return 'Stay out'
  if(ask||/(刚才|上次|之前|已经).*(进站|停站)|(进站|停站)(的时候|时|之后|以后)/.test(t))return text
  const fuel=/(\d+(?:\.\d+)?)(升|公升|[lL](?![a-z]))/.exec(t),l=[/雨胎|湿胎|湿地胎/.test(t)?'wets':/硬胎|换硬/.test(t)?'hard tyres':/中性胎|中胎|换中性/.test(t)?'medium tyres':/软胎|换软/.test(t)?'soft tyres':/光头胎|干胎|干地胎|晴天胎/.test(t)?'slicks':'']
  if(/(不|别|不用|不要)换(轮)?胎|轮胎不(用)?(换|动)/.test(t))l.push('no tyres')
  if(/(只|光|仅)换(轮)?胎/.test(t))l.push('tyres only');if(/(只|光|仅)加油/.test(t))l.push('fuel only')
  if(fuel)l.push(fuel[1]+' litres');else if(/(不|别|不用|不要)加油/.test(t))l.push('no fuel')
  if(/(不|别|不用|不要)(修|维修|修理)/.test(t))l.push('no repairs')
  return ['Box',...l.filter(Boolean)].join(', ')
 }
 if(/留在赛道/.test(t)&&!ask)return 'Stay out'
 if(ask||/不|别|停止|取消/.test(t)||t.length>12)return text
 return ORDERS.find(([re])=>re.test(t))?.[1]??text
}
// The mechanic and the driver are models. They are told which language the player reads.
function sending(url,options){
 const to=String(url?.url||url),body=options?.body;if(now==='en'||typeof body!=='string'||!/\/(radio|arena|garage)$/.test(to)||!/"(message|write)"/.test(body))return options
 try{
  const d=JSON.parse(body)
  if(typeof d.message==='string')d.message=order(d.message)
  if(d.op==='write'&&typeof d.text==='string')d.text=d.text.replace(/^[^\n]+:(?=\n)/,x=>tongue.say(x,true)??x)
  if(d.op==='write'||to.endsWith('/radio'))d.lang=now
  return {...options,body:JSON.stringify(d)}
 }catch{return options}
}

/** Speaks another language from now on. The choice is remembered when a person made it. */
export async function speak(to,chosen=true){
 if(!(to in LANGUAGES))return
 if(to!=='en'&&!book){
  const r=await fetch(new URL('zh.json',import.meta.url));if(!r.ok)throw Error('No words: '+r.status)
  book=await r.json();tongue=translator(book)
  places=(book.at||[]).map(p=>({...p,said:translator({terms:{},texts:{own:p.texts||{}}})}));nearest=places.map(p=>p.where).join(',')
  readEnglish();watcher=new MutationObserver(changed);const send=fetch;window.fetch=(url,options)=>send(url,sending(url,options))
 }
 now=to;document.documentElement.lang=LANGUAGES[to][1]
 if(chosen)try{localStorage.setItem('language',to)}catch{}
 if(watcher){watcher.disconnect();tree(document.documentElement);watcher.observe(document.documentElement,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:SHOWN})}
 for(const b of document.querySelectorAll('#tongue button'))b.setAttribute('aria-pressed',String(b.lang===LANGUAGES[to][1]))
 dispatchEvent(new CustomEvent('language',{detail:to}))
}
function button(){
 const style=document.createElement('style'),box=document.createElement('span');style.textContent=LOOK;document.head.append(style)
 box.id='tongue';box.dataset.raw='';box.setAttribute('role','group');box.setAttribute('aria-label','Language / 语言')
 for(const [k,[name,code]] of Object.entries(LANGUAGES)){const b=document.createElement('button');b.type='button';b.lang=code;b.textContent=name;b.setAttribute('aria-pressed',String(k===now));b.onclick=()=>speak(k).catch(e=>console.warn(e));box.append(b)}
 document.querySelector('#lobby .brand')?.append(box)
}
if(globalThis.document){
 button()
 // The first start follows the browser. Without its words the page stays English and works.
 if(first()!=='en')try{await speak(first(),false)}catch(e){console.warn(e)}
 window.words={language,speak,say,order,get missing(){return tongue?.missing||new Set()},get tongue(){return tongue}}
}
