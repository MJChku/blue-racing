// Pictures of the workshop alone, without server and car:
// node tools/shop/view.mjs PLAYWRIGHT OUT '[{"n":name,"p":[eye],"a":[at],"f":degrees,"w":1400,"h":800,"js":"..."}]'
import {readFileSync,writeFileSync,existsSync} from 'node:fs'
import {pathToFileURL,fileURLToPath} from 'node:url'
const [,,play,out,spec]=process.argv,{chromium}=await import(pathToFileURL(play+'/index.mjs')),here=fileURLToPath(new URL('.',import.meta.url)),race=fileURLToPath(new URL('../../loop_transformer/race/',import.meta.url))
const b=await chromium.launch({...(process.env.CHROMIUM?{executablePath:process.env.CHROMIUM}:{}),args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']}),p=await b.newPage();p.setDefaultTimeout(500000)
p.on('pageerror',e=>console.log('PAGE',e.message,(e.stack||'').split('\n').slice(1,3).join('|')));p.on('console',m=>{if(['error','warning'].includes(m.type())&&!/GPU stall/.test(m.text()))console.log('C',m.text().slice(0,1500))})
const type={js:'text/javascript',html:'text/html',json:'application/json',jpg:'image/jpeg'}
await p.route('http://shop/**',r=>{const u=new URL(r.request().url()).pathname,f=u==='/'?here+'view.html':race+u.replace('/race/','');existsSync(f)?r.fulfill({body:readFileSync(f),contentType:type[f.split('.').at(-1)]||'application/octet-stream'}):r.fulfill({status:404,body:''})})
await p.goto('http://shop/');await p.waitForFunction(()=>window.ready,null,{polling:300});console.log('built in',await p.evaluate(()=>built.toFixed(0)),'ms, triangles',await p.evaluate(()=>shop.count()))
for(const x of JSON.parse(spec))try{const d=await p.evaluate(async x=>{if(x.js)await eval('(async()=>{'+x.js+'})()');return shot(x.w||1400,x.h||800,x.p,x.a,x.f||45)},x);writeFileSync(out+x.n+'.jpg',Buffer.from(d.split(',')[1],'base64'));console.log(x.n,await p.evaluate(()=>R.info.render.triangles+' triangles, '+R.info.render.calls+' drawings'))}catch(e){console.log(x.n,e.message.slice(0,300))}
await b.close()
