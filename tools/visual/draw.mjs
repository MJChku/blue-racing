// Draws pictures or a film from a recorded race with the software renderer. No server: every file is read from disk.
// node tools/visual/draw.mjs out-prefix spec.json [folder of the page]
// spec: {tape, w, h, shots:[{n,t,mode,light,quality,hero,warm}]} or {tape,w,h,fps,film:[{from,to,mode,hero}]}
// Set TOOLS to a folder whose node_modules has playwright, DATA to the folder written by data.py.
import {createRequire} from 'module';import fs from 'fs';import path from 'path';import {execSync} from 'child_process';import {fileURLToPath} from 'url'
const here=path.dirname(fileURLToPath(import.meta.url)),{chromium}=createRequire(path.join(process.env.TOOLS,'x.js'))('playwright')
const [out,file,page=path.join(here,'../../loop_transformer/race')]=process.argv.slice(2),spec=JSON.parse(fs.readFileSync(file)),DATA=process.env.DATA
const exe=process.env.CHROME||execSync('find ~/.cache/ms-playwright/chromium_headless_shell-1254 -type f -name chrome-headless-shell').toString().trim()
const b=await chromium.launch({executablePath:exe,args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage']}),p=await b.newPage({viewport:{width:spec.w||1280,height:spec.h||720}});p.setDefaultTimeout(600000)
p.on('pageerror',e=>console.log('PAGE',e.message,(e.stack||'').split('\n').slice(1,4).join(' | ')));const said=new Set();p.on('console',m=>{const k=m.text().slice(0,60);if(said.has(k)&&!/^\d/.test(k))return;said.add(k);if(['error','warning','log'].includes(m.type())&&!/GPU stall/.test(m.text()))console.log('C',m.text().replace(/\n\s*\d+: .*/g,'').slice(0,3000))})
const MIME={js:'text/javascript',css:'text/css',html:'text/html',json:'application/json',jpg:'image/jpeg',webp:'image/webp',png:'image/png',woff2:'font/woff2'}
await p.route('http://stage/**',r=>{const u=decodeURIComponent(new URL(r.request().url()).pathname);let f=u==='/'?path.join(here,'stage.html'):u==='/circuit'?path.join(DATA,'circuit.json'):u==='/parts'?path.join(DATA,'parts.json'):u==='/fonts.css'?null:u.startsWith('/tape/')?path.join(DATA,u.slice(6)):path.join(page,u)
 try{r.fulfill({body:f?fs.readFileSync(f):"@font-face{font-family:Saira;src:url(/assets/saira.woff2);font-weight:100 900}",contentType:u==='/'?'text/html':f?MIME[f.split('.').pop()]||'application/octet-stream':'text/css'})}catch{r.fulfill({status:404,body:''})}})
await p.goto('http://stage/');const began=Date.now();await p.waitForFunction(()=>window.up,null,{polling:200});console.log('ready',((Date.now()-began)/1000).toFixed(1)+' s')
if(spec.tape)await p.evaluate(t=>stage.load(t),spec.tape)
const save=async n=>fs.writeFileSync(n,Buffer.from((await p.evaluate(()=>stage.grab())).split(',')[1],'base64'))
for(const s of spec.shots||[])try{const t=Date.now();if(s.w)await p.setViewportSize({width:s.w,height:s.h}),await p.waitForTimeout(300);console.log(s.n,await p.evaluate(s=>stage.shot(s),{quality:spec.quality||'High',...s}),((Date.now()-t)/1000).toFixed(1)+' s');await save(out+s.n+'.jpg')}catch(e){console.log(s.n,'FAILED',e.message.slice(0,300))}
if(spec.film){let n=0;const skip=+(process.env.FROM||0);for(const c of spec.film){const count=Math.round((c.to-c.from)/(c.rate||1)*spec.fps);for(let k=0;k<count;k++,n++){const t=Date.now();if(n<skip&&k)continue;await p.evaluate(([c,k,f])=>stage.reel(c,k,f),[{quality:spec.quality||'High',...c},k,spec.fps]);await save(out+String(n).padStart(5,'0')+'.jpg');if(n%25===0)console.log(n,((Date.now()-t)/1000).toFixed(1)+' s')}}}
await b.close()
