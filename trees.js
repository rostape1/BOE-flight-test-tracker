// The trees around Boeing Field, for replay3d.html: where they stand, how tall and how wide they are comes from the 2021 King County
// laser survey (scripts/make_trees.py). Each is a painted picture that turns to face the camera. Which are conifers is a guess from the
// crown's shape; the others are green, turning or bare with the month.
window.trees=(()=>{
const X0=-1486.74,Z0=-2703.96;                              // north-west corner of the survey box, in metres from the scene's origin
const pics=(kind,seed)=>{                                   // two pictures side by side: kind is fir, leaf, fall or bare
  const S=256,c=document.createElement('canvas');c.width=2*S;c.height=S;const g=c.getContext('2d');let s=seed;const rnd=()=>(s=(s*16807)%2147483647)/2147483647;
  const hsl=(h,q,l)=>`hsl(${h} ${q}% ${l}%)`;
  for(let v=0;v<2;v++){g.save();g.beginPath();g.rect(v*S+2,0,S-4,S);g.clip();g.translate(v*S+S/2,S);g.scale(1,-1);
    if(kind==='fir'){g.fillStyle='#3b3128';g.fillRect(-4,0,8,40);
      for(let i=0;i<1500;i++){const y=Math.pow(rnd(),1.15),tier=.78+.22*Math.sin(y*46+v*2),w=(1-y)*S*.44*tier+4,x=(rnd()*2-1)*w,k=1-Math.abs(x)/w;g.strokeStyle=hsl(105+rnd()*40,22+rnd()*14,11+rnd()*11+(1-k)*7+y*5);g.lineWidth=2.5+rnd()*3;
        g.beginPath();g.moveTo(x,18+y*(S-26));g.lineTo(x+Math.sign(x)*(5+rnd()*9),18+y*(S-26)-5-rnd()*7);g.stroke()}}
    else{
      const limb=(x,y,a,l,w,n)=>{const X=x+Math.cos(a)*l,Y=y+Math.sin(a)*l;g.strokeStyle=hsl(32+rnd()*24,kind==='bare'?5+rnd()*7:14,(kind==='bare'?19:17)+rnd()*11+(5-n)*2);g.lineWidth=w;g.beginPath();g.moveTo(x,y);g.quadraticCurveTo(x+Math.cos(a+.12)*l*.5,y+Math.sin(a+.12)*l*.5,X,Y);g.stroke();
        if(n)for(let i=0,m=n>3?3:n>1?3:4;i<m;i++){const b=a+(i-(m-1)/2)*(.62+rnd()*.3)+(rnd()-.5)*.3;limb(X,Y,b+(Math.PI/2-b)*.1,l*(.66+rnd()*.2),Math.max(1.1,w*.6),n-1)}};
      limb(0,0,Math.PI/2+(rnd()-.5)*.1,S*.25,11,5);
      if(kind!=='bare'){const B=Array.from({length:26},()=>{const a=rnd()*6.28,r=Math.sqrt(rnd());return[Math.cos(a)*r*S*.33,S*.58+Math.sin(a)*r*S*.29,S*(.09+rnd()*.05)]});
        for(let i=0;i<2600;i++){const b=B[i%26],a=rnd()*6.28,r=Math.sqrt(rnd())*b[2],x=b[0]+Math.cos(a)*r,y=b[1]+Math.sin(a)*r,up=(y-S*.2)/(S*.8);
          g.fillStyle=kind==='fall'?hsl(22+rnd()*28,45+rnd()*20,24+rnd()*14+up*12):hsl(80+rnd()*32,28+rnd()*16,16+rnd()*12+up*13);g.beginPath();g.arc(x,y,2.5+rnd()*4,0,7);g.fill()}}
    }g.restore()}
  return c};
async function build(THREE,month,dress,demo){
  const b=demo||await fetch('bfi/trees.bin').then(r=>{if(!r.ok)throw 0;return r.arrayBuffer()}),d=new DataView(b),n=b.byteLength>>3,all=[[],[]];
  for(let i=0;i<n;i++){const o=i*8,q=d.getUint8(o+7);all[q>>7].push([X0+d.getUint16(o,true)/10,d.getUint16(o+4,true)/10,Z0+d.getUint16(o+2,true)/10,d.getUint8(o+6)/4,(q&63)/4])}
  const eye={value:new THREE.Vector3()},kinds=[month>10||month<3?'bare':month>8?'fall':'leaf','fir'],scene=new THREE.Group(),sets=[];
  all.forEach((L,fir)=>{
    const g=new THREE.InstancedBufferGeometry(),at=new Float32Array(L.length*3),dim=new Float32Array(L.length*4);
    L.forEach((t,i)=>{at.set(t.slice(0,3),i*3);const h=Math.abs(Math.sin(t[0]*12.9898+t[2]*78.233)*43758.5453)%1;dim.set([t[3],t[4],h,h*7%1],i*4)});
    g.setAttribute('position',new THREE.Float32BufferAttribute([-1,0,0,1,0,0,1,1,0,-1,1,0],3));g.setAttribute('normal',new THREE.Float32BufferAttribute([0,1,0,0,1,0,0,1,0,0,1,0],3));
    g.setAttribute('uv',new THREE.Float32BufferAttribute([0,0,1,0,1,1,0,1],2));g.setIndex([0,1,2,0,2,3]);
    g.setAttribute('at',new THREE.InstancedBufferAttribute(at,3));const D=new THREE.InstancedBufferAttribute(dim,4);g.setAttribute('dim',D);g.instanceCount=L.length;
    const map=new THREE.CanvasTexture(pics(kinds[fir],fir?77:4211));map.colorSpace=THREE.SRGBColorSpace;map.anisotropy=4;
    const m=dress(new THREE.MeshLambertMaterial({map,alphaTest:.42,side:THREE.DoubleSide})),old=m.onBeforeCompile;
    m.onBeforeCompile=(q,r)=>{old?.(q,r);q.uniforms.uEye=eye;
      q.vertexShader=q.vertexShader.replace('void main() {',`attribute vec3 at;attribute vec4 dim;uniform vec3 uEye;varying vec3 vTint;
void main() {vec3 to=uEye-at-vec3(0.,dim.x*.5,0.);float far=length(to);vec3 e=to/far,rt=normalize(vec3(e.z,0.,-e.x)+vec3(1e-5,0.,0.));
float tilt=clamp(e.y,0.,1.)*${fir?'.55':'.85'};vec3 up=normalize(mix(vec3(0.,1.,0.),cross(e,rt),tilt));
float big=dim.x<=0.||far<dim.y*2.2?0.:1.,wide=dim.y*${fir?'1.15':'1.2'},high=mix(dim.x+1.,wide*2.,tilt);`)
        .replace('#include <uv_vertex>',`#include <uv_vertex>\nvMapUv=vec2((dim.w>.5?1.-uv.x:uv.x)*.5+(dim.z>.5?.5:0.),uv.y);vTint=vec3(.78+.44*dim.z)*mix(vec3(1.04,1.,.92),vec3(.86,1.02,.84),dim.w);`)
        .replace('#include <beginnormal_vertex>','vec3 objectNormal=normalize(rt*position.x*.8+up*(position.y-.35)*1.5+e*.5+vec3(0.,.35,0.));')
        .replace('#include <begin_vertex>','vec3 transformed=at+big*(rt*position.x*wide+vec3(0.,dim.x*.5-.5,0.)+up*(position.y-.5)*high);');
      q.fragmentShader=q.fragmentShader.replace('void main() {','varying vec3 vTint;\nvoid main() {')
        // far away the fine twigs would average out to nothing: lift the edge with the picture's reduction
        .replace('#include <alphatest_fragment>',`diffuseColor.rgb*=vTint;{vec2 k=fwidth(vMapUv)*vec2(512.,256.);diffuseColor.a*=1.+max(0.,log2(max(k.x,k.y)))*${fir||kinds[0]!=='bare'?'.3':'.16'};}\n#include <alphatest_fragment>`)};
    const M=new THREE.Mesh(g,m);M.frustumCulled=false;scene.add(M);sets.push([L,D,[]])});
  return {scene,count:n,set:p=>eye.value.copy(p),
    // takes away the trees that stand near the lines of sight Q ([x,z,height] points); none = all back
    clear(Q){for(const [L,D,cut] of sets){for(const i of cut)D.array[i*4]=L[i][3];const had=cut.length;cut.length=0;
      if(Q.length){let x0=1e9,x1=-1e9,z0=1e9,z1=-1e9;for(const q of Q){x0=Math.min(x0,q[0]);x1=Math.max(x1,q[0]);z0=Math.min(z0,q[1]);z1=Math.max(z1,q[1])}
        L.forEach((t,i)=>{if(t[0]<x0-12||t[0]>x1+12||t[2]<z0-12||t[2]>z1+12)return;const r=t[4]+4;if(Q.some(q=>q[2]<t[1]+t[3]+4&&(q[0]-t[0])**2+(q[1]-t[2])**2<r*r)){D.array[i*4]=0;cut.push(i)}})}
      if(had||cut.length)D.needsUpdate=true}}};
}
return {build};
})();
