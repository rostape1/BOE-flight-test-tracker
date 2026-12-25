// Adds to flights/index.json what the home page's flight list shows about each flight: "best" (its best moments in a few words)
// and "film" (0 = nothing to film, 1 = highlights, 2 = highlights and flight story).
// It runs the 3D replay's own code (cut out of replay3d.html), so the list always agrees with the replay.
// Run from anywhere: node scripts/add_moments.mjs [--force]
import fs from 'node:fs';import path from 'node:path';import zlib from 'node:zlib';import {fileURLToPath} from 'node:url';
const root=path.join(path.dirname(fileURLToPath(import.meta.url)),'..'),html=fs.readFileSync(path.join(root,'replay3d.html'),'utf8'),file=path.join(root,'flights/index.json');
const cut=re=>{const m=html.match(re);if(!m)throw new Error('replay3d.html has changed: '+re);return m[0]},fn=n=>cut(new RegExp('^function '+n+'\\([\\s\\S]*?^}','m'));
const run=new Function('d',`const DEG=Math.PI/180,FT=.3048,any=()=>new Proxy(function(){},{get:(o,k)=>k===Symbol.toPrimitive?()=>'':any(),set:()=>true,apply:any}),$=any,clock=()=>'',msg=()=>{},WX={load(){}},Option=function(){};
let info,legs=[],pts=[],best=0;const useLeg=i=>{pts=legs[i]};
${cut(/^const ias=.*$/m)}\n${cut(/^const KIND=[\s\S]*?};$/m)}\nlet EVENTS=[];\n${['open','tidy','estBank','findEvents'].map(fn).join('\n').replace('.slice(0,6)','.slice(0,99)')}
// (the replay marks at most six of a kind; here all are counted)
open(d);if(!pts?.length)return null;estBank(pts);findEvents();const air=pts.filter(p=>!p.gnd);return {ev:EVENTS,up:air.length?air.at(-1).t-air[0].t:0}`);
const words=(ev,f)=>{
  const of=k=>ev.filter(e=>e.k===k).sort((a,b)=>b.v-a.v),deg=Math.round(of('turn')[0]?.v||0),low=of('low').length,out=[];
  if(deg>=45)out.push(deg+'° turn');if(low)out.push(low>1?low+' low passes':'Low pass');
  if(of('descent').length)out.push('Steep descent');if(of('circle').length)out.push('Full circle');if(of('climb').length)out.push('Steep climb');if(deg&&deg<45)out.push(deg+'° turn');
  if(!out.length&&f.max_alt)out.push('Up to '+(Math.round(f.max_alt/100)*100).toLocaleString('en-US')+' ft');
  return out.slice(0,2).map((x,i)=>i?x[0].toLowerCase()+x.slice(1):x).join(', ')};
const idx=JSON.parse(fs.readFileSync(file,'utf8'));let n=0;
for(const f of idx.flights||[]){
  if(!f.start||f.best!=null&&!process.argv.includes('--force'))continue;
  try{const r=run(JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(root,'flights',f.file)))));if(!r)continue;
    f.best=words(r.ev,f);f.film=!r.ev.length?0:r.up>1500?2:1;n++;console.log(f.file.slice(0,22),f.film,f.best)}catch(e){console.log(f.file,'skipped:',e.message)}}
if(n)fs.writeFileSync(file,JSON.stringify(idx,null,process.env.INDENT?+process.env.INDENT:1)+'\n');
