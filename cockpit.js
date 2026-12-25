// The cockpit view's foreground: window posts, glareshield and the wide screens of a 777X-style flight deck, drawn on one
// canvas. A recreation from general knowledge of Boeing's displays, not a copy of the real ones; everything shown comes from
// the recorded flight or is marked "est.". Engine readings are not in the data, so there are none.
// cockpit(canvas) gives {draw(d,look)}; panelShare(w,h) is the part of the height the panel covers.
window.panelShare=(w,h)=>w<620?Math.min(.5,Math.max(.36,w*.56/h)):Math.min(.42,Math.max(.3,w*.235/h));
window.cockpit=cv=>{
  const x=cv.getContext('2d'),R=Math.PI/180,W1='#f4f6f8',GN='#3fe05a',MG='#ff5bf0',CY='#55d8ff',AM='#ffb52e',GY='#8b949e';
  const font=(s,b)=>{x.font=(b?'700 ':'')+Math.max(7,s).toFixed(1)+'px "B612 Mono",ui-monospace,Menlo,monospace'},T=(t,X,Y,c=W1,a='left',base='middle')=>{x.fillStyle=c;x.textAlign=a;x.textBaseline=base;x.fillText(t,X,Y)};
  const line=(c,w,...p)=>{x.strokeStyle=c;x.lineWidth=w;x.beginPath();p.forEach(([a,b],i)=>i?x.lineTo(a,b):x.moveTo(a,b));x.stroke()},poly=(c,...p)=>{x.fillStyle=c;x.beginPath();p.forEach(([a,b],i)=>i?x.lineTo(a,b):x.moveTo(a,b));x.closePath();x.fill()};
  const clip=(a,b,w,h,f)=>{x.save();x.beginPath();x.rect(a,b,w,h);x.clip();f();x.restore()},pad=(v,n=3)=>String(Math.round(v)).padStart(n,'0'),mod=(a,b)=>((a%b)+b)%b;
  // a moving scale, with the present value in a black box
  const tape=(X,Y,w,h,v,step,every,px,left,label)=>{const f=Math.min(h*.062,w*.27);x.fillStyle='rgba(70,80,96,.92)';x.fillRect(X,Y,w,h);const c=Y+h/2,e=left?X+w:X;
    clip(X,Y,w,h,()=>{font(f);for(let q=Math.ceil((v-h/2/px)/step)*step;q<=v+h/2/px;q+=step){if(q<0)continue;const y=c-(q-v)*px,big=mod(Math.round(q/step),every)===0;line(W1,1,[e,y],[e+(left?-1:1)*(big?w*.16:w*.1),y]);if(big)T(label(q),left?e-w*.24:e+w*.24,y,W1,left?'right':'left')}});
    const bh=f*1.75;x.fillStyle='#000';x.strokeStyle=W1;x.lineWidth=1.2;x.beginPath();const a=left?X:X+w,b=left?X+w*.9:X+w*.1;x.moveTo(a,c-bh/2);x.lineTo(b,c-bh/2);x.lineTo(e,c);x.lineTo(b,c+bh/2);x.lineTo(a,c+bh/2);x.closePath();x.fill();x.stroke();
    font(f*1.18,true);T(label(v,true),left?X+w*.8:X+w*.95,c+1,W1,'right')};
  // primary flight display: speed, attitude, altitude, climb rate, track
  function pfd(X,Y,w,h,d){
    const s=Math.min(h,w*.92),tw=s*.2,g=s*.03,top=Y+h*.09,H=h*.7,aw=w-tw*2-s*.13-g*4,ax=X+g*2+tw,cx=ax+aw/2,cy=top+H/2,pp=H/46;
    clip(ax,top,aw,H,()=>{x.save();x.translate(cx,cy);x.rotate(-d.bank*R);const o=d.pitch*pp,L=w+h;
      x.fillStyle='#2f86d8';x.fillRect(-L,-L,2*L,L+o);x.fillStyle='#7c4f22';x.fillRect(-L,o,2*L,L);line(W1,1.5,[-L,o],[L,o]);font(s*.042);
      for(let q=-60;q<=60;q+=2.5){const y=o-q*pp;if(!q||Math.abs(y)>H*.33)continue;const l=q%10===0?.2:q%5===0?.1:.05;line(W1,1.2,[-aw*l,y],[aw*l,y]);if(q%10===0){T(Math.abs(q),-aw*l-3,y,W1,'right');T(Math.abs(q),aw*l+3,y)}}
      const r=H*.42;x.fillStyle=W1;x.beginPath();x.moveTo(0,-r);x.lineTo(-s*.022,-r+s*.036);x.lineTo(s*.022,-r+s*.036);x.fill();x.restore();
      x.save();x.translate(cx,cy);for(const q of[-60,-45,-30,-20,-10,0,10,20,30,45,60]){const a=(q-90)*R,l=q%30===0?.045:.028;line(W1,1.4,[r*Math.cos(a),r*Math.sin(a)],[(r+s*l)*Math.cos(a),(r+s*l)*Math.sin(a)])}
      for(const k of[-1,1]){const u=aw*.3;x.fillStyle='#000';x.strokeStyle=W1;x.lineWidth=1.2;x.beginPath();x.moveTo(k*u*1.35,-s*.012);x.lineTo(k*u*.6,-s*.012);x.lineTo(k*u*.6,s*.05);x.lineTo(k*u*.72,s*.05);x.lineTo(k*u*.72,s*.014);x.lineTo(k*u*1.35,s*.014);x.closePath();x.fill();x.stroke()}
      x.fillStyle='#000';x.fillRect(-3,-3,6,6);x.strokeRect(-3,-3,6,6);
      if(d.agl!=null&&d.agl<2500){font(s*.058,true);T(Math.round(d.agl/(d.agl>100?10:1))*(d.agl>100?10:1),0,H*.42,W1,'center')}x.restore()});
    tape(X+g,top,tw,H,d.ias,10,2,H/125,true,(q,now)=>String(Math.round(q)));
    const Ax=ax+aw+g;tape(Ax,top,tw*1.08,H,d.alt,100,2,H/850,false,(q,now)=>String(now?Math.round(q/20)*20:q));
    const vx=Ax+tw*1.08+g*.7,vw=s*.075,vy=v=>cy-Math.sign(v)*Math.min(1,Math.abs(v)<=2000?Math.abs(v)/4000:.5+(Math.abs(v)-2000)/16000)*H*.4;poly('rgba(70,80,96,.92)',[vx,top+H*.06],[vx+vw*.6,top+H*.06],[vx+vw,top+H*.3],[vx+vw,top+H*.7],[vx+vw*.6,top+H*.94],[vx,top+H*.94]);
    for(const q of[-6000,-2000,-1000,1000,2000,6000])line(W1,1,[vx+1,vy(q)],[vx+vw*.35,vy(q)]);line(W1,2.2,[vx+vw*1.3,cy],[vx+vw*.25,vy(d.vs)]);
    font(s*.04);if(Math.abs(d.vs)>=400)T(Math.round(d.vs/50)*50,vx+vw*1.2,top+H+Math.max(5,s*.035),W1,'right');
    font(s*.045);T('IAS'+(d.iasEst?' est.':''),X+g,Y+h*.045,GY);T('ALT ft',Ax,Y+h*.045,GY);if(d.mach>=.4)T('.'+pad(d.mach*1000).slice(-3)+(s>150?' M':''),X+g,top+H+s*.04,W1);
    // track arc at the bottom
    const ry=h*.5,hy=Y+h*.86+ry;clip(ax-tw*.3,Y+h*.84,aw+tw*.6,h*.16,()=>{x.fillStyle='rgba(70,80,96,.92)';x.beginPath();x.arc(cx,hy,ry,0,7);x.fill();font(s*.04);for(let q=0;q<360;q+=10){const a=mod(q-d.hdg+180,360)-180;if(Math.abs(a)>60)continue;const b=(a-90)*R;line(W1,1,[cx+ry*Math.cos(b),hy+ry*Math.sin(b)],[cx+ry*.95*Math.cos(b),hy+ry*.95*Math.sin(b)]);if(q%30===0)T(q/10,cx+ry*.87*Math.cos(b),hy+ry*.87*Math.sin(b),W1,'center')}
      poly(W1,[cx,Y+h*.862],[cx-4,Y+h*.842],[cx+4,Y+h*.842])});
    font(s*.046,true);T(pad(mod(Math.round(d.hdg),360)||360)+'° TRK',cx,Y+h*.965,GN,'center')}
  // navigation display: the track flown (white) and still to fly (magenta), track up
  function nd(X,Y,w,h,d){
    const cx=X+w/2,cy=Y+h*.86,r=Math.min(h*.72,w*.62),k=r/d.range,f=Math.min(h,w)*.05;clip(X,Y,w,h,()=>{
      // range rings, only the part inside the screen: some iPhones draw a whole circle past the edge of a clipped area
      const ring=(q,c)=>{x.strokeStyle=c;x.lineWidth=1;x.beginPath();let on=false;for(let i=0;i<=180;i++){const a=i*2*R,px=cx+q*Math.sin(a),py=cy-q*Math.cos(a);if(px<X+1||px>X+w-1||py>Y+h-1||py<Y){on=false;continue}on?x.lineTo(px,py):x.moveTo(px,py);on=true}x.stroke()};ring(r/2,'#5d6672');ring(r,W1);font(f);
      for(let q=0;q<360;q+=5){const b=(q-d.hdg-90)*R,l=q%10===0?.045:.022;line(W1,1,[cx+r*Math.cos(b),cy+r*Math.sin(b)],[cx+r*(1-l)*Math.cos(b),cy+r*(1-l)*Math.sin(b)]);if(q%30===0){x.save();x.translate(cx+r*.9*Math.cos(b),cy+r*.9*Math.sin(b));x.rotate(b+Math.PI/2);T(q/10,0,0,W1,'center');x.restore()}}
      const path=(P,c,w)=>{if(P.length<2)return;x.strokeStyle=c;x.lineWidth=w;x.lineJoin='round';x.beginPath();P.forEach(([a,b],i)=>i?x.lineTo(cx+a*k,cy-b*k):x.moveTo(cx+a*k,cy-b*k));x.stroke()};path(d.past,W1,1.3);path(d.next,MG,2);
      const used=[];for(const [a,b,n] of d.places){const px=cx+a*k,py=cy-b*k;x.strokeStyle=CY;x.lineWidth=1.3;x.beginPath();x.arc(px,py,f*.42,0,7);x.stroke();font(f*.9);const u=x.measureText(n).width+f*.4,hit=q=>used.some(z=>Math.abs(z[0]-q)<u&&Math.abs(z[1]-py)<f*1.1),q=[px+f*.7,px-f*.7-u+f*.4].find(q=>!hit(q));if(q!=null){used.push([q,py]);T(n,q,py,CY)}}
      x.strokeStyle=W1;x.lineWidth=1.6;x.beginPath();x.moveTo(cx,cy-f*.9);x.lineTo(cx-f*.6,cy+f*.7);x.lineTo(cx+f*.6,cy+f*.7);x.closePath();x.stroke();
      poly('#05070a',[X,Y],[X+w,Y],[X+w,Y+f*2.5],[X,Y+f*2.5]);font(f);{const u=x.measureText('0').width;let a=X+f*.5;const put=(q,c)=>{T(q,a,Y+f*.95,c);a+=u*(String(q).length+.5)};put('GS',GY);put(Math.round(d.gs));if(d.tas&&a+u*17<X+w){a+=u*.5;put('TAS',GY);put(Math.round(d.tas))}}
      T(d.clock,X+w-f*.5,Y+f*.95,W1,'right');if(d.wind){T(pad(d.wind[0])+'°/'+Math.round(d.wind[1])+' est.',X+f*.5,Y+f*2.05,W1);x.save();x.translate(X+w-f*1.3,Y+f*3.4);x.rotate((d.wind[0]-d.hdg+180)*R);line(W1,1.3,[0,f*.8],[0,-f*.8],[-f*.3,-f*.3]);line(W1,1.3,[0,-f*.8],[f*.3,-f*.3]);x.restore()}
      T(String(d.range/2)+' nm',cx+f*.4,cy-r/2-f*.6,GY)})}
  // systems: what the moving parts of the 3D plane are doing (worked out from speed and height, so all "est.")
  function sys(X,Y,w,h,d){
    const f=Math.min(h*.07,w*.055);font(f);T('SYSTEMS est.',X+w/2,Y+f*1.2,GY,'center');const col=(a,n)=>{T(n,a,Y+h*.24,CY,'center')};
    const g=X+w*.27,e=X+w*.73;col(g,'GEAR');for(const [a,b] of[[0,0],[-1,1],[1,1]]){const u=d.gear>.98,m=d.gear>.02&&!u,bx=g+a*f*2.4,by=Y+h*.38+b*f*2.3;x.strokeStyle=u?GN:m?AM:W1;x.lineWidth=1.5;x.strokeRect(bx-f*1.9,by-f*.85,f*3.8,f*1.7);font(f*.85);T(u?'DOWN':m?'- - -':'UP',bx,by+1,u?GN:m?AM:W1,'center');font(f)}
    col(e,'FLAPS');const fh=h*.34,fy=Y+h*.32;x.strokeStyle=W1;x.lineWidth=1.3;x.strokeRect(e-f*.7,fy,f*1.4,fh);x.fillStyle=W1;x.fillRect(e-f*.7,fy,f*1.4,fh*d.flap);line(GN,2,[e-f*1.3,fy+fh*d.flap],[e+f*1.3,fy+fh*d.flap]);T(d.flap<.02?'UP':String([1,5,15,20,25,30][Math.min(5,Math.floor(d.flap*5.99))]),e+f*1.7,fy+fh*d.flap,GN);
    font(f);T('SPOILERS',X+w*.12,Y+h*.79,CY);T(d.spoil>.1?'OUT':'IN',X+w*.62,Y+h*.79,d.spoil>.1?GN:W1);T('G',X+w*.12,Y+h*.89,CY);T(d.g?d.g.toFixed(1):'1.0',X+w*.62,Y+h*.89)}
  let S='';
  return {draw(d,look=[0,0]){
    const w=cv.clientWidth,h=cv.clientHeight,r=Math.min(2,window.devicePixelRatio||1);if(!w||!h)return;if(S!==w+'x'+h+r){S=w+'x'+h+r;cv.width=w*r;cv.height=h*r}
    x.setTransform(r,0,0,r,0,0);x.clearRect(0,0,w,h);x.translate(-look[0]*w/62,look[1]*h/52);
    const ph=h*panelShare(w,h),y=h-ph,E=w*2.2,n=w<620,post=(a,b,c,e)=>{const g=x.createLinearGradient(Math.min(a,c),0,Math.max(b,e),0);g.addColorStop(0,'#1d2126');g.addColorStop(.5,'#363c44');g.addColorStop(1,'#15181c');poly(g,[a,-h],[b,-h],[e,y+4],[c,y+4])};
    // posts between the windows, seen from the left seat
    const m=n?.05:.035;post(-w*.14,-w*.05,-w*(.04+m),w*.0);post(w*(1.05),w*1.16,w*.99,w*(1.04+m));
    const lip=x.createLinearGradient(0,y-ph*.06,0,y+ph*.2);lip.addColorStop(0,'#3b4047');lip.addColorStop(.25,'#1c1f24');lip.addColorStop(1,'#101215');
    x.fillStyle=lip;x.beginPath();x.moveTo(-E,h+h);x.lineTo(-E,y+ph*.14);x.quadraticCurveTo(w*.1,y-ph*.07,w*.5,y-ph*.03);x.quadraticCurveTo(w*.9,y-ph*.07,w+E,y+ph*.14);x.lineTo(w+E,h+h);x.closePath();x.fill();
    x.fillStyle='#23272d';x.fillRect(-E,y+ph*.13,E*2+w,h*2);
    // the screens: two on an upright phone, four across on a wide window
    const K=n?[pfd,nd]:[pfd,nd,sys,pfd],pt=ph*.17,g=Math.max(4,w*.008),sh=ph-pt-g*1.4,sw=(w-g*(K.length+1))/K.length;
    K.forEach((f,i)=>{const X=g+i*(sw+g),Y=y+pt;x.fillStyle='#0b0d10';x.fillRect(X-2,Y-2,sw+4,sh+4);x.fillStyle='#05070a';x.fillRect(X,Y,sw,sh);clip(X,Y,sw,sh,()=>f(X,Y,sw,sh,d));x.strokeStyle='#454c55';x.lineWidth=1;x.strokeRect(X-2,Y-2,sw+4,sh+4)});
  }}};
