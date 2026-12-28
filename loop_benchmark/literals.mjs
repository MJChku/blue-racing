// The literals of a script, for chinese.mjs, and which of them look like text for people.
import {readFileSync,readdirSync,statSync} from 'node:fs'
export function literals(src){
 const out=[];let i=0,line=1,prev=''
 const word=/[\w$]/
 function string(q){let s='';i++;while(i<src.length&&src[i]!==q){if(src[i]==='\\'){const c=src[i+1];s+=c==='n'?'\n':c==='u'?String.fromCharCode(parseInt(src.slice(i+2,i+6),16)):c;i+=c==='u'?6:2}else s+=src[i++]}i++;return s}
 function code(end){
  let depth=0
  while(i<src.length){
   const c=src[i]
   if(c==='\n'){line++;i++;continue}
   if(c===' '||c==='\t'){i++;continue}
   if(c==='/'&&src[i+1]==='/'){while(i<src.length&&src[i]!=='\n')i++;continue}
   if(c==='/'&&src[i+1]==='*'){while(!(src[i]==='*'&&src[i+1]==='/')){if(src[i]==='\n')line++;i++}i+=2;continue}
   if(c==="'"||c==='"'){const l=line,p=prev;const s=string(c);out.push({s,line:l,prev:p});prev='"';continue}
   if(c==='`'){const l=line;let s='';i++;while(src[i]!=='`'){if(src[i]==='\\'){s+=src[i+1];i+=2}else if(src[i]==='$'&&src[i+1]==='{'){i+=2;prev='{';code('}');s+='{}'}else{if(src[i]==='\n')line++;s+=src[i++]}}i++;out.push({s,line:l,prev:'`'});prev='"';continue}
   if(c==='/'&&!(word.test(prev.at(-1)||'')&&!/^(return|typeof|case|in|of)$/.test(prev)||/[)\]}"]/.test(prev.at(-1)||''))){
    i++;let cls=false;while(src[i]!=='/'||cls){if(src[i]==='\\')i++;else if(src[i]==='[')cls=true;else if(src[i]===']')cls=false;i++}i++;while(word.test(src[i]))i++;prev='"';continue}
   if(word.test(c)){let w='';while(word.test(src[i]||''))w+=src[i++];prev=w;continue}
   if(c==='{')depth++
   if(c==='}'){if(end&&depth===0){i++;prev='}';return}depth--}
   prev=c;i++
  }
 }
 code();return out
}
// Paint on the car, posters on the wall and boards beside the track stay as they are, and so do the names in the 3D models and in the console.
const DRAWN=/^(film|forest|light|rain|driver|partmesh|view|sound|world)\.js$|^shop\/(room|skin|tools|kit|figure)\.js$|^figure\.js$/
export const shown=(s,file='')=>!DRAWN.test(file)&&!/^((none done )?far blocked held .*|Paint 1|SLIPSTREAM_KEY.*|Content-Type|\(prefers-.*|Free the engine: \{\}, \{\}|\{\} km\/h\{\}\{\}|\{\}° from the \{\}| For comparison: .*)$/.test(s)&&!(file==='car.js'&&/^Wheel(Front|Rear)|OFF$|°C$/.test(s))&&/[A-Za-z]{2}/.test(s)&&!/^[a-z]+([A-Z][a-z]*)+$/.test(s)&&(/^[A-Z][a-z]/.test(s)||/[a-z]{2,} [a-z(]/i.test(s)||/ [a-z]{2,}|[a-z]{2,} $/.test(s))&&!/[;{}<>=]\s*\w+\s*[:;=(]|^#|^\.|^\w+\/|gl_|vec\d|vMap|^M[\d. ]|px|svg|void main|smoothstep|noopener|translate\(|claude mcp|Shader library|uniform|float |Saira|^(Arrow|Key|Shift|Digit|Escape|Enter|Space|Tab|Numpad)/.test(s)&&!/^((g|l)-[\w-]+ ?)+$|^(g-\w+|l-\w+|lamp|msg|glove|marked) \w*$/.test(s)
