// Makes the vertical highlights video of a flight (1080x1920, 30 frames a second, 30-35 s, MP4 with a silent sound track).
// Every frame is drawn and saved on its own, so the result is smooth however slow the computer is.
// Usage: node scripts/make_video.mjs 2026-12-18_BOE003_1059 out.mp4 [workers]      needs playwright and ffmpeg
import {createRequire} from 'node:module';import http from 'node:http';import fs from 'node:fs';import os from 'node:os';import path from 'node:path';import {spawnSync} from 'node:child_process';
const {chromium}=createRequire(import.meta.url)('playwright'),root=path.resolve(import.meta.dirname,'..');
const [flight,out,workers=3]=process.argv.slice(2),only=process.env.ONLY,FPS=+(process.env.FPS||30);
if(!/^[\w-]+$/.test(flight||'')||!out)throw new Error('usage: make_video.mjs FLIGHT OUT.mp4 [workers]');
const TYPES={'.html':'text/html','.json':'application/json','.svg':'image/svg+xml','.webp':'image/webp','.gz':'application/gzip'};
const srv=http.createServer((q,r)=>{const f=path.join(root,decodeURIComponent(new URL(q.url,'http://x').pathname));
  if(!f.startsWith(root+path.sep)||!fs.existsSync(f)||!fs.statSync(f).isFile()){r.writeHead(404);return r.end()}
  r.writeHead(200,{'content-type':TYPES[path.extname(f)]||'application/octet-stream'});fs.createReadStream(f).pipe(r)});
await new Promise(r=>srv.listen(0,'127.0.0.1',r));
const url=`http://127.0.0.1:${srv.address().port}/replay3d.html?f=${flight}.json.gz&video=1`,dir=fs.mkdtempSync(path.join(os.tmpdir(),'video-'));
const browser=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
const open=async()=>{const p=await browser.newPage({viewport:{width:540,height:960},deviceScaleFactor:+(process.env.SCALE||2)});p.setDefaultTimeout(180000);p.on('pageerror',e=>{console.error('page error:',e.message);process.exitCode=1});
  await p.goto(url);await p.waitForFunction(()=>window.replayVideo);return [p,await p.evaluate(f=>replayVideo.init(f),FPS)]};
// closing the browser can hang for good once everything is drawn: give it 20 seconds, then go on without it
const close=async()=>{srv.close();srv.closeAllConnections();await Promise.race([browser.close().catch(()=>{}),new Promise(r=>setTimeout(r,20000,'slow'))]).then(x=>x==='slow'&&console.log('browser did not close, going on'))};
const [p0,L]=await open(),start=[];let n=0;for(const s of L){start.push(n);n+=s.frames}
console.log(`${(n/FPS).toFixed(1)} s:`,L.map(s=>`${s.title} ${s.sub}`).join(' | '));
// FLAGGED_ONLY: quiet flights, with nothing but takeoff, cruise and landing, or whose only moments are hidden in cloud, get no video (and no error)
if(!L.length||process.env.FLAGGED_ONLY&&!L.some(s=>!s.murk&&!['Takeoff','Landing','On approach','Arrival','Cruising','At the top'].includes(s.title))){console.log('nothing flagged on this flight: no video');await close();process.exit(L.length||process.env.FLAGGED_ONLY?0:1)}
const todo=L.map((_,i)=>i).sort((a,b)=>L[b].frames-L[a].frames),file=k=>path.join(dir,String(k).padStart(5,'0')+'.jpg');
await Promise.all(Array.from({length:Math.min(+workers,L.length)},async(_,w)=>{const p=w?(await open())[0]:p0;
  for(let i;(i=todo.shift())!==undefined;){const T=Date.now();
    for(let k=0;k<L[i].frames;k++){if(only&&k%+only)continue;await p.evaluate(([i,k])=>replayVideo.frame(i,k),[i,k]);await p.screenshot({path:file(start[i]+k),type:'jpeg',quality:95,scale:'device',animations:'allow'})}
    console.log(`${L[i].title}: ${L[i].frames} frames in ${Math.round((Date.now()-T)/1000)} s`)}}));
await close();console.log('all drawn, joining');
if(only){console.log('frames in',dir);process.exit()}
// between scenes the last picture melts into the next scene over a third of a second
const B=Math.round(FPS*.33);
for(const [i,s] of start.entries()){if(!i||L[i].frames<=B)continue;const tmp=path.join(dir,'b%05d.jpg');
  const q=spawnSync('ffmpeg',['-y','-loglevel','error','-loop','1','-framerate',String(FPS),'-i',file(s-1),'-framerate',String(FPS),'-start_number',String(s),'-i',path.join(dir,'%05d.jpg'),'-filter_complex',`[0][1]blend=all_expr='A+(B-A)*(N+1)/${B+1}'`,'-frames:v',String(B),'-q:v','2','-start_number',String(s),tmp],{stdio:['ignore','inherit','inherit'],timeout:900000});
  if(q.status!==0)process.exit(1);for(let k=0;k<B;k++)fs.renameSync(path.join(dir,'b'+String(s+k).padStart(5,'0')+'.jpg'),file(s+k))}
const r=spawnSync('ffmpeg',['-y','-loglevel','error','-framerate',String(FPS),'-i',path.join(dir,'%05d.jpg'),'-f','lavfi','-i','anullsrc=r=48000:cl=stereo','-shortest','-c:v','libx264','-preset','slow','-crf','19','-maxrate','12M','-bufsize','24M','-pix_fmt','yuv420p','-vf','scale=1080:1920:out_color_matrix=bt709:out_range=tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-g',String(FPS*2),'-c:a','aac','-b:a','128k','-movflags','+faststart',out],{stdio:['ignore','inherit','inherit'],timeout:900000});
fs.rmSync(dir,{recursive:true});if(r.status!==0)process.exit(1);console.log(out,(fs.statSync(out).size/1e6).toFixed(1)+' MB');
process.exit(process.exitCode||0);                      // also when a browser that did not close is still around
