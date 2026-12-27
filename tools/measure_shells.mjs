// Measures the drawn body panels for loop_transformer/parts/shells.py: painted areas, frontal area, side silhouettes.
// npm install --no-save playwright, then: python3 -c "import json,assembly;print(json.dumps(assembly.catalogue()))" > parts.json (in loop_transformer)
// node tools/measure_shells.mjs parts.json [path of a Chromium]
import {chromium} from 'playwright'
import {readFileSync} from 'node:fs'
import {join} from 'node:path'
const root=join(import.meta.dirname,'../loop_transformer/race'),types={js:'text/javascript',glb:'model/gltf-binary',json:'application/json',html:'text/html'}
const browser=await chromium.launch(process.argv[3]?{executablePath:process.argv[3]}:{}),page=await browser.newPage()
await page.route('http://car/**',r=>{const p=new URL(r.request().url()).pathname,body=p==='/'?'<!doctype html>':readFileSync(p==='/parts.json'?process.argv[2]:join(root,p));return r.fulfill({body,contentType:types[p==='/'?'html':p.split('.').at(-1)]})})
await page.goto('http://car/')
console.log(await page.evaluate(async()=>{
 const T=await import('/assets/three.js'),{mend,readCar}=await import('/car.js'),{owners,Showroom,full}=await import('/look.js')
 const book=await (await fetch('/parts.json')).json(),g=await new T.GLTFLoader().loadAsync('/assets/car.glb');mend(g.scene);const kit=readCar(g,owners(book)),rooms=new Showroom(book,[kit,kit]),out=[]
 const CELL=.004
 // Area of the shadow along an axis, m2. b is the height.
 const shadow=(list,a,b,least=-9,most=9)=>{
  const w=1500,h=400,S=new Uint8Array(w*h);let n=0
  for(const {g} of list){const P=g.attributes.position.array,I=g.index.array
   for(let i=0;i<I.length;i+=3){const p=I[i]*3,q=I[i+1]*3,r=I[i+2]*3,X=k=>P[k+a]/CELL+w/2,Y=k=>P[k+b]/CELL,pa=X(p),pb=Y(p),qa=X(q),qb=Y(q),ra=X(r),rb=Y(r),d=(qb-rb)*(pa-ra)+(ra-qa)*(pb-rb);if(Math.abs(d)<1e-9)continue
    for(let y=Math.max(0,Math.ceil(Math.min(pb,qb,rb)));y<=Math.min(h-1,Math.max(pb,qb,rb));y++)for(let x=Math.max(0,Math.ceil(Math.min(pa,qa,ra)));x<=Math.min(w-1,Math.max(pa,qa,ra));x++){const s=((qb-rb)*(x-ra)+(ra-qa)*(y-rb))/d,t=((rb-pb)*(x-ra)+(pa-ra)*(y-rb))/d,z=(x-w/2)*CELL;if(s>=0&&t>=0&&s+t<=1&&z>=least&&z<=most&&!S[y*w+x]){S[y*w+x]=1;n++}}}}
  return n*CELL*CELL}
 const body=v=>{const look=full({variant:v});return rooms.body(look,true).filter(p=>p.m.name!=='Parts')},fixed=n=>n.toFixed(4)
 const areas={};for(const {g,m} of kit.body)if(/^Paint 1/.test(m.name))for(const [id,l] of g.userData.ranges){const P=g.attributes.position.array,I=g.index.array,u=new T.Vector3(),v=new T.Vector3(),o=new T.Vector3();for(const [s,c] of l)for(let i=s;i<s+c;i+=3){o.fromArray(P,I[i]*3);u.fromArray(P,I[i+1]*3).sub(o);v.fromArray(P,I[i+2]*3).sub(o);areas[id]=(areas[id]||0)+u.cross(v).length()/2}}
 out.push('Painted area, m2: '+Object.entries(areas).map(([i,a])=>i+' '+a.toFixed(2)).join(', '))
 const std=body({}),F=shadow(std,0,1),S=shadow(std,2,1),front={'arch.fl':'wide','arch.fr':'wide'},rear={'arch.rl':'wide','arch.rr':'wide'}
 out.push('Body: frontal '+fixed(F)+', side '+fixed(S))
 out.push('Each wide front arch: '+fixed((shadow(body(front),0,1)-F)/2)+', each wide rear arch: '+fixed((shadow(body(rear),0,1)-F)/2)+', rear ones behind wide front ones: '+fixed((shadow(body({...front,...rear}),0,1)-shadow(body(front),0,1))/2))
 out.push('Long tail, side: '+fixed(shadow(body({rear_clam:'longtail'}),2,1)-S))
 for(const v of ['short','tall'])out.push('Fin '+v+', side: '+fixed(shadow(body({fin:v}),2,1)-S))
 out.push('Roof scoop, frontal: '+fixed(shadow(body({roof:'scoop'}),0,1)-F));out.push('Mirror, frontal: '+fixed((F-shadow(body({'mirror.l':'camera','mirror.r':'camera'}),0,1))/2)+' more than its camera pod')
 return out.join('\n')
}))
await browser.close()
