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
    set(s,w=ctx.currentTime){const pitch=s.pitch??.6,dop=s.dop??1,far=s.far??200,f=(500+1750*pitch)*dop;
      to(out.gain,.62,w,.12);to(roar.gain,(s.roar||0)*1.15,w);to(whine.gain,(s.whine||0)*.55,w);to(wind.gain,(s.wind||0)*.75,w);to(hum.gain,s.hum||0,w,.4);
      for(const [o,k] of tones)to(o.frequency,f*k,w);to(hf.frequency,f*1.02,w);to(mf.frequency,(380+420*pitch)*dop,w);to(wf.frequency,450+900*(s.wind||0),w);
      to(air.frequency,700+11000*Math.exp(-far/450),w);to(pan.pan,Math.max(-.8,Math.min(.8,s.pan||0)),w)},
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
  const k={dive:[.16,.12,.5+.45*s.u,.3],climb:[.85,.4,.25,.95],turn:[.5,.25,.42,.7],circle:[.32,.16,.22,.6],low:[.6,.42,.2,.65],cruise:[.3,.2,.34,.65]}[s.kind]||[.3,.2,.3,.6];
  return {far:Math.min(s.far,260),dop:1,pan,roar:k[0],whine:k[1],wind:k[2]*(.55+.45*fast),pitch:k[3]};
};
// the arrival scene, T seconds in: engines running down, then a quiet apron
window.jetPark=T=>{const e=Math.max(0,1-T/8.5);return {far:170,pan:-.15+.3*Math.min(1,T/9),dop:1,roar:.3*e*e,whine:.5*Math.pow(e,1.3),pitch:.06+.4*e,wind:.07,hum:.3*Math.min(1,T/5)}};
