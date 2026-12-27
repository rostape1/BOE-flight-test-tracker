// Boeing Field and Moses Lake up close, for replay3d.html: airfield.bfi and airfield.mwh. Everything is placed in runway metres: u along the main runway from its threshold (14R at Boeing
// Field, 32R at Moses Lake), v to the right of a pilot landing there. The paint was measured on the USGS aerial photo; the photo still shows the runway's old numbers
// (13R/31L), so today's 14R/32L are painted over them. Lights follow the published airport data (high-intensity edge lights,
// 1,400 ft approach lights with flashers on 14R, 4-light PAPI on the left at both ends); exact lamp spots are the usual ones.
// Parked planes stand where the laser survey or the photo shows some; which planes are there on a given day is not known. Moses Lake has only the paint and
// lights of runway 14L/32R: edge lights, approach lights with flashers on 32R, PAPI on 14L (its side is assumed, the usual left).
(()=>{
const R=Math.PI/180;
const mx=lo=>(lo+180)/360,my=la=>(1-Math.asinh(Math.tan(la*R))/Math.PI)/2;
const W='#e9ebea',Y='#d9b92f';
// digits and letters as strokes in a box 6 wide, 18 tall, foot at the bottom
const G={1:[[[3,0],[3,18]]],2:[[[0,13],[0,16],[2,18],[4,18],[6,16],[6,12.5],[0,3],[0,.6],[6.6,.6]]],3:[[[0,16],[2,18],[4,18],[6,16],[6,11.5],[4,9.7],[2,9.7]],[[4,9.7],[6,8],[6,2],[4,0],[2,0],[0,2]]],
  4:[[[4.6,0],[4.6,18],[0,5.5],[6.8,5.5]]],R:[[[0,0],[0,18],[4,18],[6,16],[6,11],[4,9],[0,9]],[[3,9],[6,0]]],L:[[[0,18],[0,.6],[6,.6]]]};
// calls r(u0,u1,v0,v1,colour) for boxes and p(points,width,colour) for lines
const numbers=p=>(txt,foot,up,v0)=>{const w=6,g=3.4,n=txt.length,x0=-(n*w+(n-1)*g)/2;[...txt].forEach((c,i)=>G[c].forEach(s=>p(s.map(([x,y])=>[foot+up*y*1.03,v0+up*(x0+i*(w+g)+x)]),1.25,W)))};
function mosesLake(r,p){
  const N=4120.2,num=numbers(p);
  for(const s of[-1,1])r(0,N,s*29.8-.45,s*29.8+.45,W);
  for(let k=0;k<64;k++)r(121.5+k*61,Math.min(158+k*61,3998),-.4,.4,W);
  for(const [o,d] of[[0,1],[N,-1]]){const b=(u0,u1,v0,v1,c=W)=>r(Math.min(o+d*u0,o+d*u1),Math.max(o+d*u0,o+d*u1),v0,v1,c);b(.2,3.8,-29.6,29.6);
    for(const s of[-1,1]){for(let k=0;k<8;k++)b(9.3,55.3,s*(2.6+3.5*k)-.95,s*(2.6+3.5*k)+.95);
      for(const [q,n] of[[161.8,3],[466.6,2],[619.2,2],[771.6,1],[924,1]])for(let k=0;k<n;k++)b(q,q+23.6,s*(11.8+3.4*k)-1.05,s*(11.8+3.4*k)+1.05);b(314.3,360.8,s*15.9-5.6,s*15.9+5.6)}
    for(let k=0;k<9;k++){const q=o-d*(16+30.5*k);for(const e of[-1,1])p([[q,0],[q-d*42,e*42]],.95,'#c9bf86')}}
  num('R',66.5,1,0);num('32',91,1,0);num('L',N-66.5,-1,0);num('14',N-91.5,-1,0);
}
function boeingField(r,p,t){
  const LEN=3052.5,off=u=>.2+u*.0002,num=numbers(p);
  const end=(o,up,bars)=>{for(const [d,c] of bars)for(const s of[-1,1])for(const v of c)r(o+up*d,o+up*(d+23.5),off(o)+s*(v-1.05),off(o)+s*(v+1.05),W)};
  // 14R/32L
  for(const s of[-1,1])r(0,LEN,s*29.6-.45,s*29.6+.45,W,1);
  for(let k=0;k<42;k++)r(124+k*60.976,160.4+k*60.976,-.45,.45,W,1);
  r(.8,4.6,-29.5,29.5,W);r(2775.5,2778.8,-29.2,30,W);
  for(const [q,z] of[[10.5,46],[2727.5,46]])for(const s of[-1,1])for(let k=0;k<8;k++)r(q,q+z,off(q)+s*(2.6+3.5*k)-.88,off(q)+s*(2.6+3.5*k)+.88,W);
  end(163.2,1,[[0,[11.2,14.7,18.2]],[304.4,[11.2,14.7]],[456.8,[11.2,14.7]],[609.4,[11.2]],[761.8,[11.2]]]);end(2621,-1,[[0,[11.2,14.7,18.2]],[304.6,[11.2,14.7]],[457.2,[11.2,14.7]],[609.8,[11.2]],[762.2,[11.2]]]);
  for(const q of[315.4,2422.2])for(const s of[-1,1])r(q,q+46.4,off(q)+s*14.3-4.4,off(q)+s*14.3+4.4,W);
  t(66,114,-6.5,10.5,'#66736a');t(2668,2717,-5,11.5,'#616f68');
  num('R',68,1,1);num('14',92.5,1,1.2);num('L',2714,-1,1);num('32',2690.5,-1,1.6);
  for(const v of[-22.5,-7.5,7.5,22.5]){p([[2796,.7+v-1.5],[2784.5,.7+v]],.9,W);p([[2796,.7+v+1.5],[2784.5,.7+v]],.9,W)}
  for(let k=0;k<4;k++){const q=2805.5+k*61.2;r(q+3,q+36,.35,1.25,W);p([[q+12,-1.4],[q,.8],[q+12,3]],.9,W)}
  r(LEN-.2,LEN+1,-29,30.4,Y);for(const [q,s] of[[3068.5,1]])for(const e of[-1,1])p([[q,.8],[q+27*s,.8+e*27.5]],.95,Y);
  for(let k=0;k<9;k++){const q=-15-30.5*k;for(const e of[-1,1])p([[q,0],[q-28,e*28]],.95,k<2?Y:'#a39a4c')}
  // 14L/32R
  const S=-114.6;for(const e of[-1,1])r(391,1522.5,S+e*14.65-.5,S+e*14.65+.5,W);
  for(let k=0;k<14;k++)r(530.6+k*61,Math.min(567.4+k*61,1346),S-.25,S+.25,W);
  r(466.2,470.6,S-14.6,S+14.6,W);r(1404,1408.2,S-14.6,S+14.6,W);r(1521.4,1522.6,S-14.6,S+14.6,Y);
  t(473,521,S-9.5,S+9.5,'#4a5b59');t(1353,1401.5,S-9.5,S+9.5,'#4e5f5c');
  num('L',475.5,1,S);num('14',499.8,1,S);num('R',1399,-1,S);num('32',1374,-1,S);
  for(const [q,d] of[[463,1],[1412,-1]])for(const v of[-11,-3.7,3.7,11]){p([[q-d*11,S+v-1.5],[q,S+v]],.8,W);p([[q-d*11,S+v+1.5],[q,S+v]],.8,W)}
  for(const [q,d] of[[445.4,1],[1429.4,-1]]){r(Math.min(q-d*3,q-d*36),Math.max(q-d*3,q-d*36),S-.4,S+.4,W);p([[q-d*12,S-2.2],[q,S],[q-d*12,S+2.2]],.8,W)}
}
// ---- ground tiles: the photo has one dot per 40 cm. Below that, draw the paint sharply and give tarmac and grass a fine grain
const mk=(id,A,B,LEN,off,marks,box,has,dry)=>{
const a=[mx(A[0]),my(A[1])],b=[mx(B[0]),my(B[1])],L=Math.hypot(b[0]-a[0],b[1]-a[1]),U=[(b[0]-a[0])/L,(b[1]-a[1])/L],m=L/LEN;   // m = one metre in map units (0..1)
// how far a photo tile's middle is from the runway and its approach, in metres: the photo is cut to that shape
const away=(z,x,y)=>{const n=2**z,X=((x+.5)/n-a[0])/m,Y=((y+.5)/n-a[1])/m,u=X*U[0]+Y*U[1],v=Y*U[0]-X*U[1];return Math.hypot(Math.max(-900-u,0,u-4400),v)};
const N=256,grain=(()=>{let s=7;const rnd=()=>(s=(s*16807)%2147483647)/2147483647,o=[];   // three layers of noise that repeat without a seam
  for(const c of[1,3,17]){const n=Math.max(2,Math.round(N/c)),g=Float32Array.from({length:n*n},()=>rnd()*2-1),q=new Float32Array(N*N);
    for(let y=0;y<N;y++)for(let x=0;x<N;x++){const X=x/N*n,Z=y/N*n,i=X|0,j=Z|0,f=X-i,h=Z-j,i1=(i+1)%n,j1=(j+1)%n;q[y*N+x]=(g[j*n+i]*(1-f)+g[j*n+i1]*f)*(1-h)+(g[j1*n+i]*(1-f)+g[j1*n+i1]*f)*h}o.push(q)}return o})();
const photos=new Map();
async function photo(base,z,x,y,signal){
  const k=z+'/'+x+'/'+y;if(photos.has(k)){const v=photos.get(k);photos.delete(k);photos.set(k,v);return v}
  const r=await fetch(base+k+'.webp',{signal});if(!r.ok)throw new Error('no photo here');const v=await createImageBitmap(await r.blob());
  photos.set(k,v);if(photos.size>24)photos.delete(photos.keys().next().value);return v;
}
async function tile(base,z,x,y,signal){
  let d=Math.max(0,z-17);if(has){if(!d&&away(z,x,y)>has[z])throw new Error('no photo here');if(z>16&&away(17,x>>d,y>>d)>has[17])d++;if(away(z-d,x>>d,y>>d)>has[z-d])throw new Error('no photo here')}
  const q=2**d,im=await photo(base,z-d,x>>d,y>>d,signal);if(z<16&&!dry)return im;
  const S=512,c=new OffscreenCanvas(S,S),g=c.getContext('2d',{willReadFrequently:true});g.imageSmoothingQuality='high';
  g.drawImage(im,(x%q)*S/q,(y%q)*S/q,S/q,S/q,0,0,S,S);
  // the photo is from a dry summer; for the wet months, turn the yellow-brown grass green
  const wet=dry?api.green:0;
  if(wet>0){const I=g.getImageData(0,0,S,S),D=I.data;for(let i=0;i<D.length;i+=4){const r=D[i],e=D[i+1],b=D[i+2],w=wet*Math.min(1,Math.max(0,(Math.min(r,e)-b-16)/18))*Math.min(1,Math.max(0,(e-b)/Math.max(1,r-b)-.42)/.16);
      if(w>0){const l=r*.35+e*.5+b*.15;D[i]=r+(l*.66-r)*w*.8;D[i+1]=e+(l*.83-e)*w*.8;D[i+2]=b+(l*.47-b)*w*.8}}g.putImageData(I,0,0)}
  if(z<16)return createImageBitmap(c);
  const n=2**z*S,px=m*n,ox=a[0]*n-x*S,oy=a[1]*n-y*S,cx=(S/2-ox)/px,cy=(S/2-oy)/px,cu=cx*U[0]+cy*U[1],cv=-cx*U[1]+cy*U[0],far=S*.71/px+1;
  if(cu>box[0]-far&&cu<box[1]+far&&cv>box[2]-far&&cv<box[3]+far){
    g.setTransform(U[0]*px,U[1]*px,-U[1]*px,U[0]*px,ox,oy);g.lineJoin='miter';
    const out=(u0,u1,v0,v1)=>u1<cu-far||u0>cu+far||v1<cv-far||v0>cv+far;
    marks((u0,u1,v0,v1,col,mid)=>{if(out(u0,u1,v0-1,v1+1))return;g.fillStyle=col;
        if(!mid)return g.fillRect(u0,v0,u1-u0,v1-v0);
        g.beginPath();g.moveTo(u0,v0+off(u0));g.lineTo(u1,v0+off(u1));g.lineTo(u1,v1+off(u1));g.lineTo(u0,v1+off(u0));g.fill()},
      (P,w,col)=>{const u=P.map(p=>p[0]),v=P.map(p=>p[1]);if(out(Math.min(...u)-1,Math.max(...u)+1,Math.min(...v)-1,Math.max(...v)+1))return;g.strokeStyle=col;g.lineWidth=w;g.beginPath();P.forEach((p,i)=>i?g.lineTo(...p):g.moveTo(...p));g.stroke()},
      (u0,u1,v0,v1,col)=>{if(out(u0,u1,v0,v1))return;g.fillStyle=col;g.filter=`blur(${Math.min(12,px*.8)}px)`;g.fillRect(u0,v0,u1-u0,v1-v0);g.filter='none'});
    g.setTransform(1,0,0,1,0,0);
  }
  if(z>17){const I=g.getImageData(0,0,S,S),D=I.data,[f,h,w]=grain,fine=z>19,k=z>18?1:.7;
    for(let j=0,i=0;j<S;j++)for(let e=0;e<S;e++,i+=4){const s=(j&255)*N+(e&255),gr=Math.min(1,Math.max(0,(Math.max(D[i],D[i+1])-D[i+2]-14)/40)),v=1+(fine?(grain[0][((j>>1)&255)*N+((e>>1)&255)])*(.03+.12*gr):0)+k*(f[s]*(.05+.1*gr)+h[s]*(.03+.15*gr)+w[s]*(.02+.06*gr));D[i]*=v;D[i+1]*=v;D[i+2]*=v}
    g.putImageData(I,0,0)}
  return createImageBitmap(c);
}
// ---- things that stand up: lamps, parked planes, windsocks. o = origin of the scene [lon,lat]; ground(lon,lat) gives the height in metres
async function build(THREE,o,ground,mat){
  const kx=111320*Math.cos(o[1]*R),ax=(A[0]-o[0])*kx,az=-(A[1]-o[1])*111320,l=[(B[0]-A[0])*kx/LEN,-(B[1]-A[1])*111320/LEN];
  const at=(u,v)=>[ax+l[0]*u-l[1]*v,az+l[1]*u+l[0]*v],high=([x,z])=>ground(o[0]+x/kx,o[1]-z/111320).then(h=>h??5),scene=new THREE.Group();
  // lamps: [u,v,height,size,colour seen by someone landing on 14R,colour seen from the other side,kind,number]
  const Q=[],w=[1,.93,.78],am=[1,.62,.12],gn=[.15,1,.42],rd=[1,.07,.04],bl=[.12,.3,1],no=[0,0,0],lamp=(u,v,h,s,c,d,k=0,n=0)=>Q.push([u,v,h,s,c,d,k,n]);
  if(id==='mwh'){
    for(let u=60;u<LEN-20;u+=60.96)for(const e of[-1,1])lamp(u,e*45,.6,1,u>LEN-610?am:w,u<610?am:w);
    for(let i=-14;i<=14;i++)if(Math.abs(i)>2){lamp(-2,i*3,.4,1.1,gn,rd);lamp(LEN+2,i*3,.4,1.1,rd,gn)}
    for(let k=1;k<=7;k++)for(const c of k===5?[-6.5,0,6.5]:[0])for(let i=-2;i<=2;i++)lamp(-61*k,c+i,1.2,1.5,w,no,1);
    for(let k=8;k<=12;k++)lamp(-61*k,0,1.4,5,[.95,.97,1],no,2,12-k);
    for(let i=0;i<4;i++)lamp(LEN-330,61+i*9,.8,2.2,no,w,4,3.5-i/3);
  }else{
  for(let u=60;u<LEN-20;u+=60)for(const s of[-1,1])lamp(u,s*31.5+off(u),.5,1,u>LEN-610?am:w,u<610?am:u>2777?rd:w);
  for(let i=-7;i<=7;i++)if(Math.abs(i)>1){lamp(-2,i*4,.4,1.1,gn,rd);lamp(LEN+2,i*4+.8,.4,1.1,rd,no)}
  for(const s of[-1,1])for(let i=0;i<4;i++)lamp(2777,s*(31.5+i*3)+.8,.4,1.1,no,gn);
  for(let k=1;k<=7;k++)for(const c of k===5?[-6.5,0,6.5]:[0])for(let i=-2;i<=2;i++)lamp(-61*k,c+i*1,1.2,1.5,w,no,1);
  for(let k=5;k<=7;k++)lamp(-61*k-1,0,1.4,5,[.95,.97,1],no,2,7-k);
  for(let i=0;i<4;i++){lamp(330,-(46+i*9),.8,2.2,w,no,3,3.5-i/3);lamp(2447,46+i*9,.8,2.2,no,w,4,3.6-i/3)}
  for(const e of[-1,1])lamp(2777,.8+e*43,.8,4,no,[.95,.97,1],2,0);
  for(let u=460;u<1405;u+=60)for(const e of[-1,1])lamp(u,-114.6+e*16.5,.5,.8,w,w);
  for(let u=40;u<3040;u+=60)lamp(u,109+u*.0002,.4,.6,bl,bl);
  }
  const n=Q.length,H=await Promise.all(Q.map(q=>high(at(q[0],q[1])))),geo=new THREE.BufferGeometry(),P=[],C=[],D=[],K=[];
  Q.forEach((q,i)=>{const p=at(q[0],q[1]);P.push(p[0],H[i]+q[2],p[1]);C.push(...q[4]);D.push(...q[5]);K.push(q[3],q[6],q[7])});
  geo.setAttribute('position',new THREE.Float32BufferAttribute(P,3));geo.setAttribute('cA',new THREE.Float32BufferAttribute(C,3));geo.setAttribute('cB',new THREE.Float32BufferAttribute(D,3));geo.setAttribute('look',new THREE.Float32BufferAttribute(K,3));
  const F={uEye:{value:new THREE.Vector3()},uAx:{value:new THREE.Vector2(...l).normalize()},uF:{value:900},uNight:{value:0},uDim:{value:0},uT:{value:0},uPx:{value:1},uFar:{value:14000}};
  const pts=new THREE.Points(geo,new THREE.ShaderMaterial({uniforms:F,transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,
    vertexShader:`attribute vec3 cA,cB,look;uniform vec3 uEye;uniform vec2 uAx;uniform float uF,uNight,uDim,uT,uPx,uFar;varying vec4 vC;
      void main(){vec3 e=uEye-position;float d=length(e),al=dot(e.xz,uAx)/max(1.,length(e.xz)),k=look.y;vec3 c=al<0.?cA:cB;float s=mix(1.,uNight,step(k,.5));
        if(k>.5&&k<1.5)s=max(uNight,uDim);                                                        // approach lights: at night and under heavy cloud
        if(k>1.5&&k<2.5)s=max(uNight,uDim)*step(.5,1.-abs(fract(uT*2.-look.z*.08)-.04)*14.);          // flashers run toward the runway twice a second
        if(k>2.5)c=degrees(asin(clamp(e.y/d,-1.,1.)))>look.z?vec3(1.,.96,.88):vec3(1.,.05,.03);
        if(k>.5)s*=smoothstep(.1,.35,abs(al));                                                          // these shine one way only
        s*=exp(-d/(uFar*2.5));gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);float z=look.x*uF/d*1.3,mn=2.4*uPx;gl_PointSize=clamp(z,mn,46.*uPx);
        vC=vec4(c,s*min(1.,mix(.35,1.,z/mn)+uNight*.45)*step(.01,c.r+c.g+c.b));if(vC.a<.01)gl_Position=vec4(0.,0.,2.,0.);}`,
    fragmentShader:'varying vec4 vC;void main(){float r=length(gl_PointCoord-.5)*2.;if(r>1.)discard;float h=smoothstep(.45,.1,r);gl_FragColor=vec4(mix(vC.rgb,vec3(1.),h*.45),vC.a*(h+.5*pow(1.-r,2.)));}'}));
  pts.frustumCulled=false;pts.renderOrder=9;scene.add(pts);
  const stand=[],gone=new THREE.Matrix4().makeScale(0,0,0),socks=[];
  if(id==='bfi'){
  // parked planes, nose toward +z in the shapes below: [u,v,turn from "nose to +v" in degrees,size,tail colour]
  const shape=(biz)=>{const body=[],tail=[],add=(l,g,x=0,y=0,z=0,c=0xf3f5f6)=>{g=g.toNonIndexed();g.translate(x,y,z);const q=new THREE.Color(c),n=g.attributes.position.count;g.setAttribute('color',new THREE.Float32BufferAttribute(Array.from({length:n*3},(_,i)=>[q.r,q.g,q.b][i%3]),3));g.deleteAttribute('uv');l.push(g)};
    const r=biz?1.15:1.95,z=biz?.5:1,y0=biz?1.9:3.4,prof=[[0,20],[.35,19.7],[.7,18.8],[.95,17],[1,15],[1,-7],[.8,-12],[.45,-17],[.12,-19.5],[0,-19.6]].map(([q,w])=>new THREE.Vector2(q*r,w*z));
    const f=new THREE.LatheGeometry(prof,14);f.rotateX(Math.PI/2);add(body,f,0,y0,0);
    const wing=(l,root,tip,sp,sw,th,x,y,zz,rise,c)=>{for(const s of[-1,1]){const g=new THREE.BoxGeometry(1,th,1,1,1,1),p=g.attributes.position;for(let i=0;i<p.count;i++){const out=p.getX(i)*s>0?1:0,w=out?tip:root;p.setXYZ(i,s*(x+out*sp),p.getY(i)*(out?.5:1)+out*rise,p.getZ(i)*w-out*sw)}g.computeVertexNormals();add(l,g,0,y,zz,c)}};
    wing(body,biz?3.4:7.2,biz?1:1.7,biz?7.6:16,biz?3:8.2,biz?.22:.45,r*.7,y0-r*.5,biz?-1:1.5,biz?.5:1.5,0xc9cfd4);wing(body,biz?1.6:3.6,biz?.8:1.3,biz?2.6:6,biz?1.2:3,.18,.2,biz?y0+r+2.6:y0+.7,biz?-9:-16.5,.3,0xd6dade);
    {const g=new THREE.BoxGeometry(.35,1,1),p=g.attributes.position,h=biz?2.9:7;for(let i=0;i<p.count;i++){const t=p.getY(i)>0;p.setXYZ(i,p.getX(i),t?h:0,p.getZ(i)*(t?(biz?1.4:2.2):(biz?2.8:6))-(t?(biz?1.6:4):0))}g.computeVertexNormals();add(tail,g,0,y0+r*.6,biz?-7.4:-14.2,0xffffff)}
    for(const s of[-1,1]){const g=new THREE.CylinderGeometry(biz?.55:1.1,biz?.42:.8,biz?2.6:4.2,12);g.rotateX(Math.PI/2);add(body,g,s*(biz?1.75:5),biz?y0+.45:1.75,biz?-5.6:4.2,0xb7bec5);for(const q of biz?[-1.6]:[-1.6])add(body,new THREE.BoxGeometry(biz?.25:.9,y0-r*.6,biz?.5:1),s*(biz?1.2:2.8),(y0-r*.6)/2,q,0x3a3d41)}
    add(body,new THREE.BoxGeometry(.3,y0-r*.6,.6),0,(y0-r*.6)/2,biz?7:14.5,0x3a3d41);add(body,new THREE.BoxGeometry(r*1.25,.55,.7),0,y0+r*.42,biz?8.4:17.3,0x2c3640);
    for(const s of[-1,1])add(body,new THREE.BoxGeometry(.05,.34,biz?8:26),s*r*.985,y0+.35,biz?1.5:2.5,0x59646f);
    const join=l=>{const g=new THREE.BufferGeometry();for(const k of['position','normal','color']){const v=[];for(const q of l)for(const x of q.attributes[k].array)v.push(x);g.setAttribute(k,new THREE.Float32BufferAttribute(v,3))}return g};return[join(body),join(tail)]};
  const T=[0x2a4d8f,0xffffff,0x9aa6b1,0xb23a34,0x2f7f86,0x24324a],S=[];
  for(const [i,u] of[110,189,343].entries())S.push([u,187,0,1.26,0x7c8a97]);
  for(const [i,u] of[404,497,544,590,637,728,775,822,868].entries())S.push([u,181,0,1,T[i%6]]);
  for(const [i,u] of[437,480,573,620,667,763].entries())S.push([u,298,180,1,T[(i+2)%6]]);
  for(const [i,q] of[[1069,217],[1115,204],[1160,193],[1211,178]].entries())S.push([...q,15,1,T[(i+1)%6]]);
  S.push([3139,195,0,1,T[4]],[3197,204,0,1,T[0]],[3078,312,180,1,T[1]],[3140,317,180,1,T[5]]);
  const J=[[403,-250,65],[447,-275,75],[493,-286,78],[495,-261,75],[503,-240,75],[555,-219,60,1.45],[596,-218,55],[627,-218,55],[1791,-255,85],[1791,-212,85],[1845,-228,85],[1845,-190,85],[1845,-171,85],[1940,-212,70],[1940,-196,70],[1942,-176,70],[1940,-158,60,1.3],[2216,-165,90,1.3],[2395,-155,90,1.1]].map((q,i)=>[q[0],q[1],q[2],q[3]||1,T[(i*5+1)%6]]);
  // where the 2021 laser survey found planes and vehicles (scripts/make_ramp.py); of the list above, only what stands clear of those stays
  const ramp=await fetch('bfi/ramp.json').then(r=>{if(!r.ok)throw 0;return r.json()}).catch(()=>({planes:[],cars:[]})),free=(q,own,other)=>ramp.planes.every(p=>Math.hypot(p[0]-q[0],p[1]-q[1])>(p[4]?own:other)*Math.max(1,p[3]));
  for(const [list,own,other] of[[S,24,36],[J,17,26]]){const keep=list.filter(q=>free(q,own,other));list.length=0;list.push(...keep)}
  ramp.planes.forEach(([u,v,d,s,biz],i)=>(biz?J:S).push([u,v,biz?-d:d,s,T[(i*7+(u|0))%6]]));
  const base=Math.atan2(-l[1],l[0]);                                                                        // direction of +v, as a turn about the vertical
  for(const [list,biz] of[[S,false],[J,true]]){const hs=await Promise.all(list.map(q=>high(at(q[0],q[1])))),M=new THREE.Matrix4(),E=new THREE.Quaternion(),up=new THREE.Vector3(0,1,0),c=new THREE.Color();
    shape(biz).forEach((g,part)=>{const I=new THREE.InstancedMesh(g,mat,list.length);list.forEach((q,i)=>{const p=at(q[0],q[1]);M.compose(new THREE.Vector3(p[0],hs[i],p[1]),E.setFromAxisAngle(up,base+q[2]*R*(biz?-1:1)),new THREE.Vector3(q[3],q[3],q[3]));I.setMatrixAt(i,M);stand.push([I,i,M.clone(),p,hs[i],(biz?11:24)*q[3]]);I.setColorAt(i,c.set(part?q[4]:0xffffff))});I.frustumCulled=false;scene.add(I)})}
  // cars and vans with a cabin; trucks, carts and containers as plain boxes
  {const box=(x,y,z,w,h,d,c)=>{const g=new THREE.BoxGeometry(w,h,d).toNonIndexed();g.translate(x,y,z);const k=new THREE.Color(c),n=g.attributes.position.count;g.setAttribute('color',new THREE.Float32BufferAttribute(Array.from({length:n*3},(_,i)=>[k.r,k.g,k.b][i%3]),3));return g},
    join=l=>{const g=new THREE.BufferGeometry();for(const k of['position','normal','color'])g.setAttribute(k,new THREE.Float32BufferAttribute(l.flatMap(q=>[...q.attributes[k].array]),3));return g},
    car=join([box(0,.4,0,1,.42,1,0xffffff),box(0,.78,-.04,.86,.3,.56,0x3c4650),box(0,.95,-.04,.84,.07,.5,0xffffff),box(0,.12,.3,.96,.22,.15,0x1c1d1f),box(0,.12,-.3,.96,.22,.15,0x1c1d1f)]),
    van=join([box(0,.58,-.08,1,.84,.84,0xffffff),box(0,.45,.42,.94,.58,.16,0xb9bfc4),box(0,.6,.47,.8,.2,.08,0x3c4650),box(0,.1,.3,.9,.2,.12,0x1c1d1f),box(0,.1,-.3,.9,.2,.12,0x1c1d1f)]),
    CC=[0xf2f3f3,0xe4e6e8,0x2a2d31,0x8d949b,0x5b626a,0x7b2626,0x274064,0xc9ccce],VC=[0xf4f4f2,0xe9ebec,0xd9dcdd,0xe3c65a,0x9fb0bd],M=new THREE.Matrix4(),E=new THREE.Quaternion(),up=new THREE.Vector3(0,1,0),c=new THREE.Color();
    for(const [g,pal,list] of[[car,CC,ramp.cars.filter(q=>q[3]<6&&q[5]<2.2)],[van,VC,ramp.cars.filter(q=>!(q[3]<6&&q[5]<2.2))]]){if(!list.length)continue;const hs=await Promise.all(list.map(q=>high(at(q[0],q[1])))),I=new THREE.InstancedMesh(g,mat,list.length);
      list.forEach((q,i)=>{const p=at(q[0],q[1]),h=(i*37+(q[0]|0))%97;M.compose(new THREE.Vector3(p[0],hs[i],p[1]),E.setFromAxisAngle(up,base+(q[2]+(h%2)*180)*R),new THREE.Vector3(Math.max(1.8,Math.min(q[4],2.9)),q[5],q[3]));I.setMatrixAt(i,M);I.setColorAt(i,c.set(pal[h%pal.length]));stand.push([I,i,M.clone(),p,hs[i]-8,4])});I.frustumCulled=false;scene.add(I)}}
  // windsocks near both touchdown zones (about there), turned and filled by the day's wind
  for(const [u,v] of[[420,-62],[2380,58]]){const p=at(u,v),h=await high(p),g=new THREE.Group();g.position.set(p[0],h,p[1]);
    const col=(q,c)=>{const n=q.attributes.position.count,k=new THREE.Color(c);q.setAttribute('color',new THREE.Float32BufferAttribute(Array.from({length:n*3},(_,i)=>[k.r,k.g,k.b][i%3]),3));return q};
    g.add(new THREE.Mesh(col(new THREE.CylinderGeometry(.07,.1,6,8).translate(0,3,0),0xe8e8e8),mat));const arm=new THREE.Group();arm.position.y=6;g.add(arm);const segs=[];let par=arm;
    for(let i=0;i<5;i++){const s=new THREE.Group();if(i)s.position.z=.75;const r0=.46-.05*i;s.add(new THREE.Mesh(col(new THREE.CylinderGeometry(r0-.05,r0,.75,12,1,true).rotateX(Math.PI/2).translate(0,0,.375),i%2?0xf4f1ea:0xf26a1b),mat));par.add(s);segs.push(s);par=s}
    scene.add(g);socks.push([arm,segs])}
  }
  return {scene,
    // takes away the parked planes that stand near the lines of sight Q ([x,z,height] points); none = all back
    // room = [x,z,metres]: also those standing that close to our own plane
    clear(Q,room){for(const [I,i,M,p,h,r] of stand){I.setMatrixAt(i,room&&Math.hypot(room[0]-p[0],room[1]-p[1])<room[2]+r||Q.some(q=>q[2]<h+13&&Math.hypot(q[0]-p[0],q[1]-p[1])<r)?gone:M);I.instanceMatrix.needsUpdate=true}},
    // eye in scene metres, f = lens in dots per unit angle, sun height in degrees, cloud 0..1, wind [from, knots]
    set({eye,f,px,sun,cloud,time,wind,far}){F.uEye.value.copy(eye);F.uF.value=f;F.uPx.value=px;F.uT.value=time;F.uFar.value=far;F.uNight.value=Math.max(0,Math.min(1,(5-sun)/8));F.uDim.value=.55*Math.max(0,Math.min(1,(cloud-.5)*2.5));
      const [dir,kt]=wind||[180,3],lift=Math.min(1,kt/15);for(const [arm,segs] of socks){arm.rotation.y=(180-dir-180)*R+Math.sin(time*.7)*.08;segs.forEach((s,i)=>s.rotation.x=(i?.16:.95)*(1-lift)+Math.sin(time*3.1-i)*.03*(.3+lift))}}};
}
return {tile,build};
};
// green = how much of the dry grass to turn green, 0 to 1; set it before the first tile is drawn
const api=window.airfield={green:0,season:month=>[1,1,1,1,1,.7,.2,0,.1,.6,1,1][month],
  bfi:mk('bfi',[-122.31138357431706,47.540562939611746],[-122.29124743067223,47.516748818981554],3052.5,u=>.2+u*.0002,boeingField,[-300,3110,-131,32],null,true),
  mwh:mk('mwh',[-119.30985320237761,47.190433338407736],[-119.3265157942791,47.22564775101952],4120.2,()=>0,mosesLake,[-310,4430,-46,46],{17:430,16:1000,15:1300},false)};
})();
