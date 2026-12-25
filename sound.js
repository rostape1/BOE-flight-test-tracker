// Sounds for the highlights film and the arrival scene, made here from noise and tones: no recordings, and not the real
// engine's sound. jetSound(ctx) gives {set(s, when), hit(name, when), quiet(when, fall), out}; s holds levels from 0 to 1:
// roar (exhaust), whine (fan), wind, hum (ground power), pitch (fan speed), dop (1 = no Doppler), far (metres), pan (-1..1)
window.jetSound=ctx=>{
  const noise=brown=>{const n=ctx.sampleRate*5,b=ctx.createBuffer(2,n,ctx.sampleRate);
    for(let c=0;c<2;c++){const d=b.getChannelData(c);let l=0;for(let i=0;i<n;i++){const w=Math.random()*2-1;if(brown){l=(l+.02*w)/1.02;d[i]=l*3.5}else d[i]=w}
      const m=ctx.sampleRate/4|0;for(let i=0;i<m;i++){const u=i/m;d[i]=d[i]*Math.sqrt(u)+d[n-m+i]*Math.sqrt(1-u)}   // no click where the loop closes
      d.copyWithin(n-m,n-2*m,n-m)}
    return b};
  const white=noise(false),brown=noise(true),start=ctx.currentTime;
  const G=v=>{const g=ctx.createGain();g.gain.value=v;return g},F=(type,f,q=.7)=>{const x=ctx.createBiquadFilter();x.type=type;x.frequency.value=f;x.Q.value=q;return x};
  const chain=(...n)=>{n.reduce((a,b)=>(a.connect(b),b));return n.at(-1)},loop=b=>{const s=ctx.createBufferSource();s.buffer=b;s.loop=true;s.loopEnd=b.duration-.25;s.start(start,Math.random()*2);return s};
  const out=G(0),air=F('lowpass',9000,.3),pan=ctx.createStereoPanner(),mix=G(1),comp=ctx.createDynamicsCompressor();
  comp.threshold.value=-16;comp.ratio.value=5;chain(mix,air,pan,comp,out);out.connect(ctx.destination);
  // exhaust: a deep rumble, a rough middle, and a slow uneven tremble like far-off jet noise
  const roar=G(0),rum=loop(brown),mid=loop(white),mf=F('bandpass',420,.5),crackle=G(1),lfo=loop(brown),depth=G(.55);
  chain(rum,F('lowpass',230),G(1.5),crackle);chain(mid,mf,G(1.25),crackle);chain(lfo,F('lowpass',7),depth,crackle.gain);chain(crackle,roar,mix);
  // fan: a few tones with a little noise round them
  const whine=G(0),tones=[[1,.5],[1.007,.35],[2.01,.16],[.5,.3]].map(([k,a])=>{const o=ctx.createOscillator();o.type='sine';o.start(start);chain(o,G(a*.3),whine);return [o,k]}),hiss=loop(white),hf=F('bandpass',1900,5);
  chain(hiss,hf,G(.9),whine);whine.connect(mix);
  const wind=G(0),wn=loop(white),wf=F('bandpass',700,.6),wl=loop(brown),wd=G(.6),wg=G(1);chain(wl,F('lowpass',1.5),wd,wg.gain);chain(wn,wf,wg,wind,mix);
  const hum=G(0);for(const [f,a] of[[118,.10],[236,.05],[400,.035]]){const o=ctx.createOscillator();o.frequency.value=f;o.start(start);chain(o,G(a),hum)}
  chain(loop(white),F('bandpass',900,.8),G(.05),hum);hum.connect(mix);
  const to=(p,v,w,k=.07)=>p.setTargetAtTime(v,w,k);
  return {out,
    set(s,w=ctx.currentTime,k=.07){const pitch=s.pitch??.6,dop=s.dop??1,far=s.far??200,f=(500+1750*pitch)*dop;
      to(out.gain,.62,w,.12);to(roar.gain,(s.roar||0)*1.15,w,k);to(whine.gain,(s.whine||0)*.55,w,k);to(wind.gain,(s.wind||0)*.75,w,k);to(hum.gain,s.hum||0,w,.4);
      for(const [o,m] of tones)to(o.frequency,f*m,w,k);to(hf.frequency,f*1.02,w,k);to(mf.frequency,(380+420*pitch)*dop,w,k);to(wf.frequency,450+900*(s.wind||0),w,k);
      to(air.frequency,700+11000*Math.exp(-far/450),w,k);to(pan.pan,Math.max(-.8,Math.min(.8,s.pan||0)),w,k)},
    quiet(w=ctx.currentTime,fall=.12){out.gain.cancelScheduledValues(w);to(out.gain,0,w,fall)},
    hit(name,w=ctx.currentTime){
      const puff=(buf,f,g,at,len,q=.8,f2=f)=>{const s=ctx.createBufferSource(),e=G(0),x=F('bandpass',f,q);s.buffer=buf;x.frequency.setValueAtTime(f,at);x.frequency.exponentialRampToValueAtTime(f2,at+len);
        e.gain.setValueAtTime(0,at);e.gain.linearRampToValueAtTime(g,at+.012);e.gain.exponentialRampToValueAtTime(.0008,at+len);chain(s,x,e,mix);s.start(at,Math.random()*3,len+.1)};
      if(name==='touch')for(const [d,g] of[[0,1],[.13,.7]]){puff(white,2100,1.5*g,w+d,.3,4,1250);puff(brown,95,3.2*g,w+d,.4)}   // both main gears, one after the other
      if(name==='door'){puff(brown,130,2.4,w,.3);puff(white,900,.35,w+.05,.12,2);puff(white,2600,.16,w+.35,.9,.7,1500)}
      if(name==='stairs'){puff(brown,170,1.6,w,.25);puff(white,700,.25,w,.1,3)}
    }};
};
// what to hear at a moment of a film scene: s = {kind, v (speed, m/s), far (m), closing (m/s towards the camera), side (-1..1), u (0..1), td (seconds since touchdown)}
window.jetScene=s=>{
  const near=Math.min(1,Math.pow(230/Math.max(120,s.far),.9)),dop=343/(343-Math.max(-120,Math.min(120,s.closing||0))),ahead=Math.max(0,Math.min(1,.5+(s.closing||0)/140)),fast=Math.min(1,(s.v||0)/260),pan=(s.side||0)*.6;
  const b={far:s.far,dop,pan};
  if(s.kind==='takeoff')return {...b,roar:near*(1.05-.35*ahead),whine:near*(.25+.6*ahead),wind:.05,pitch:.95};
  if(s.kind==='landing'){const rev=s.td>1.2?Math.min(1,(s.td-1.2)/1.5)*Math.max(.35,1-Math.max(0,s.td-6)/8):0;                 // reverse thrust just after touchdown
    return {...b,roar:near*(.3+.6*rev),whine:near*(.35+.3*ahead),wind:.12*near,pitch:.45+.35*rev}}
  const k={dive:[.16,.12,.5+.45*s.u,.3],climb:[.85,.4,.25,.95],turn:[.5,.25,.42,.7],circle:[.32,.16,.22,.6],low:[.6,.42,.2,.65],cruise:[.3,.2,.34,.65],cabin:[.12,.16,.5,.4]}[s.kind]||[.3,.2,.3,.6];
  return {far:Math.min(s.far,260),dop:1,pan,roar:k[0],whine:k[1],wind:k[2]*(.55+.45*fast),pitch:k[3]};
};
// the arrival scene, T seconds in: engines running down, then a quiet apron
window.jetPark=T=>{const e=Math.max(0,1-T/8.5);return {far:170,pan:-.15+.3*Math.min(1,T/9),dop:1,roar:.3*e*e,whine:.5*Math.pow(e,1.3),pitch:.06+.4*e,wind:.07,hum:.3*Math.min(1,T/5)}};
// Music for the film, composed for this site and played by the browser: D minor, 96 beats a minute, four chords that keep
// turning while the layers come and go with level (0 calm, 1 everything). settle() leads to a last, warm F major chord.
// pump(until) writes the notes up to that time; call it often, a little ahead of the clock.
window.jetMusic=ctx=>{
  const G=v=>{const g=ctx.createGain();g.gain.value=v;return g},F=(t,f,q=.7)=>{const x=ctx.createBiquadFilter();x.type=t;x.frequency.value=f;x.Q.value=q;return x},hz=m=>440*2**((m-69)/12);
  const BEAT=60/96,BAR=4*BEAT,out=G(0),bus=G(1),comp=ctx.createDynamicsCompressor(),rev=ctx.createConvolver(),wet=G(.34),send=G(1);
  comp.threshold.value=-18;comp.ratio.value=3;bus.connect(comp);send.connect(rev);rev.connect(wet);wet.connect(comp);comp.connect(out);out.connect(ctx.destination);
  {const n=ctx.sampleRate*2.4|0,b=ctx.createBuffer(2,n,ctx.sampleRate);for(let c=0;c<2;c++){const d=b.getChannelData(c);let l=0;for(let i=0;i<n;i++){const k=.25+.6*i/n;l=l*k+(Math.random()*2-1)*(1-k);d[i]=l*Math.exp(-4.6*i/n)}}rev.buffer=b}
  const noise=ctx.createBuffer(1,ctx.sampleRate,ctx.sampleRate);{const d=noise.getChannelData(0);for(let i=0;i<d.length;i++)d[i]=Math.random()*2-1}
  // layers, each with its own gain that follows the level
  const lay=(dry,sendAmt)=>{const g=G(0);const d=G(dry),s=G(sendAmt);g.connect(d);d.connect(bus);g.connect(s);s.connect(send);return g};
  const pad=lay(1,.6),bass=lay(1,0),pulse=lay(1,.08),arp=lay(1.35,.9),drum=lay(1,.22),hat=lay(1,.2),lead=lay(1.3,1),keys=lay(1.1,.9),pf=F('lowpass',700,.4);pf.connect(pad);
  const echo=ctx.createDelay(1),fb=G(.32);echo.delayTime.value=BEAT*.75;arp.connect(echo);echo.connect(fb);fb.connect(echo);{const e=G(.3);echo.connect(e);e.connect(bus)}
  const tone=(type,m,at,len,g,to,a=.02,r=.2,det=0)=>{const o=ctx.createOscillator(),e=G(0);o.type=type;o.frequency.value=hz(m);o.detune.value=det;e.gain.setValueAtTime(0,at);e.gain.linearRampToValueAtTime(g,at+a);
    e.gain.setValueAtTime(g,Math.max(at+a,at+len-r));e.gain.linearRampToValueAtTime(0,Math.max(at+a,at+len-r)+r);o.connect(e);e.connect(to);o.start(at);o.stop(at+Math.max(len,a+r)+.05)};
  const pluck=(type,m,at,len,g,to)=>{const o=ctx.createOscillator(),e=G(0);o.type=type;o.frequency.value=hz(m);e.gain.setValueAtTime(0,at);e.gain.linearRampToValueAtTime(g,at+.006);e.gain.exponentialRampToValueAtTime(.0006,at+len);o.connect(e);e.connect(to);o.start(at);o.stop(at+len+.05)};
  const boom=(at,g,f=118)=>{const o=ctx.createOscillator(),e=G(0);o.frequency.setValueAtTime(f,at);o.frequency.exponentialRampToValueAtTime(44,at+.16);e.gain.setValueAtTime(g,at);e.gain.exponentialRampToValueAtTime(.0008,at+.5);o.connect(e);e.connect(drum);o.start(at);o.stop(at+.55);tick(at,g*.22,900,.07,drum)};
  const tick=(at,g,f,len,to)=>{const s=ctx.createBufferSource(),x=F('bandpass',f,.8),e=G(0);s.buffer=noise;e.gain.setValueAtTime(g,at);e.gain.exponentialRampToValueAtTime(.0006,at+len);s.connect(x);x.connect(e);e.connect(to);s.start(at,Math.random()*.8,len+.05)};
  // chords as [bass, notes, long melody notes]; the second line answers the first
  const Dm=[38,[57,62,65,69],[81,77]],Bb=[34,[58,62,65,70],[77,74]],Fj=[41,[57,60,65,69],[76,72]],C=[36,[55,60,64,67],[79,76]],Gm=[43,[58,62,67,70],[82,79]],Am=[33,[57,60,64,69],[76,79]];
  const SONG=[Dm,Bb,Fj,C,Dm,Bb,Gm,Am],END=[Bb,C,Dm,Bb,C];
  let bar=0,next=0,on=false,lev=0,ending=-1;
  const set=(p,v,w,k=.5)=>p.setTargetAtTime(v,w,k),ramp=(a,b)=>Math.max(0,Math.min(1,(lev-a)/(b-a)));
  const write=at=>{
    let ch=SONG[bar%SONG.length];
    if(ending>=0){if(ending===END.length){                                              // the last chord
        for(const [i,m] of[41,53,60,65,69,72].entries()){tone('sawtooth',m,at,BAR*2.6,.045,pf,.5,BAR*1.6,i%2?5:-5);pluck('triangle',m+12,at+i*.09,3.2,.13,keys)}
        tone('sine',29,at,BAR*2,.12,bass,.05,BAR);on=false;return}
      ch=END[ending++]}
    const [b,N,M]=ch;
    N.forEach((m,i)=>{for(const d of[-7,6])tone('sawtooth',m,at,BAR+.35,.045,pf,.45,.6,d+(i%2?2:-2))});
    tone('sine',b,at,BAR+.05,.13,bass,.05,.2);tone('triangle',b+12,at,BAR+.05,.14,bass,.05,.2);
    for(let i=0;i<8;i++)pluck('sawtooth',b+(i%4===3?12:0),at+i*BEAT/2,.26,i%2?.12:.17,pulse);
    const up=[0,1,2,3,2,1,3,2],o=bar%2?12:0;for(let i=0;i<16;i++)pluck('triangle',N[up[i%8]]+(i>7?12:o),at+i*BEAT/4,.34,i%4?.10:.15,arp);
    for(const [q,g] of[[0,1],[1.5,.55],[2,.8],[3.5,.5]])boom(at+q*BEAT,g*.75);if(bar%4===3)for(let i=0;i<4;i++)boom(at+(3+i/4)*BEAT,.3+.12*i,150);
    for(const q of[1,3])tick(at+q*BEAT,.5,1700,.2,drum);for(let i=0;i<8;i++)tick(at+i*BEAT/2,i%2?.3:.16,7500,.06,hat);
    for(const [i,m] of M.entries())for(const d of[-5,5])tone('sawtooth',m-12,at+i*BEAT*2,BEAT*2+.15,.05,lead,.18,.25,d);
    pluck('triangle',N[3]+12,at,2.6,.12,keys);if(bar%2)pluck('triangle',N[1]+12,at+BEAT*2.5,2,.08,keys);
    bar++};
  return {out,
    get playing(){return on},
    start(w=ctx.currentTime){bar=0;ending=-1;next=w+.08;on=true;out.gain.cancelScheduledValues(w);out.gain.setTargetAtTime(.78,w,.5);this.level(lev,w)},
    level(x,w=ctx.currentTime){lev=x;set(pad.gain,.75+.25*x,w);set(pf.frequency,620+2900*x*x,w);set(bass.gain,.45+.4*x,w);set(keys.gain,1-.6*ramp(.3,.8),w);
      set(arp.gain,ramp(.18,.5)*.85,w);set(pulse.gain,ramp(.38,.75)*.8,w);set(drum.gain,ramp(.45,.8)*.85,w);set(hat.gain,ramp(.62,.95)*.7,w);set(lead.gain,ramp(.7,1)*.95,w)},
    settle(){if(ending<0)ending=0},
    pump(until){if(on&&next<ctx.currentTime)next=ctx.currentTime+.05;while(on&&next<until){write(next);next+=BAR}},
    stop(w=ctx.currentTime,fall=.35){on=false;out.gain.cancelScheduledValues(w);out.gain.setTargetAtTime(0,w,fall)}};
};
// how full the music is at moment u of film scene i: it grows from the takeoff on and is fullest in the hardest turn
window.jetLevel=(shots,i,u)=>{
  const s=shots[i],mid=shots.filter(x=>!x.fix&&!x.arrive),k=mid.indexOf(s);
  if(s.title==='Takeoff')return .15+.5*u*u;
  if(s.title==='Landing')return .55-.25*u;
  if(s.top||s.in&&s.title!=='On approach')return 1;
  const calm=/Cruising|At the top/.test(s.title)?-.3:0;return Math.min(.92,.55+.35*(k+u)/Math.max(1,mid.length)+calm);
};
