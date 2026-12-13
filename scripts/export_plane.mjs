import * as THREE from 'three';
import fs from 'fs';
const html=fs.readFileSync(new URL('../replay3d.html', import.meta.url),'utf8');
const a=html.indexOf('function make777(){'),b=html.indexOf('\n}\n',a)+2;
const DEG=Math.PI/180;
const make777=new Function('THREE','DEG',html.slice(a,b)+'\nreturn make777;')(THREE,DEG);
const g=make777();g.rotation.set(0,0,0);g.updateMatrixWorld(true);
const out={};
g.traverse(m=>{if(!m.isMesh||m.parent?.name==='gear'||m.userData.noAR)return;   // the diorama flies gear-up
  let geo=m.geometry.clone().applyMatrix4(m.matrixWorld);if(!geo.index){const n=geo.attributes.position.count;geo.setIndex([...Array(n).keys()])}
  geo.computeVertexNormals();
  const k=m.userData.arColor||'#'+m.material.color.getHexString(THREE.SRGBColorSpace);const o=out[k]||(out[k]={pos:[],nrm:[],idx:[]});const base=o.pos.length/3;
  o.pos.push(...geo.attributes.position.array);o.nrm.push(...geo.attributes.normal.array);o.idx.push(...Array.from(geo.index.array,i=>i+base));});
fs.writeFileSync('plane.json',JSON.stringify(out));
for(const[k,v]of Object.entries(out))console.log(k,v.idx.length/3,'triangles');
