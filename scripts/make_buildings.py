"""Buildings around Boeing Field and the tall ones of Seattle (bfi/buildings.json), plus one roof photo (bfi/roofs.webp).
Outlines and heights: OpenStreetMap (ODbL) through OpenFreeMap tiles; ground heights: AWS terrain tiles. Run after
make_airport_tiles.py. Needs mapbox-vector-tile, shapely, Pillow. Usage: python3 scripts/make_buildings.py CACHE_DIR
Each building: [height, base, ground in 0.1 m, then outline steps in 0.2 m, east and south of the origin]."""
import sys,os
OUT=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'bfi')
os.makedirs(sys.argv[1],exist_ok=True);os.chdir(sys.argv[1])
import math,json,os,gzip,urllib.request,concurrent.futures as cf,io
import mapbox_vector_tile as mvt
from shapely.geometry import shape,Polygon
from shapely.ops import unary_union,transform
from shapely.strtree import STRtree
from PIL import Image
Z=14;n=2**Z;O=(-122.302,47.53);K=111320
tx=lambda l:int((l+180)/360*n);ty=lambda a:int((1-math.asinh(math.tan(math.radians(a)))/math.pi)/2*n)
W=(-122.42,47.45,-122.21,47.66);IN=(-122.32178,47.50978,-122.27783,47.55429)
T=json.load(urllib.request.urlopen(urllib.request.Request('https://tiles.openfreemap.org/planet',headers={'User-Agent':'curl/8'})))['tiles'][0]
def get(u,f):
  if not os.path.exists(f):
    d=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'curl/8'}),timeout=40).read();open(f,'wb').write(d)
  d=open(f,'rb').read();return gzip.decompress(d) if d[:2]==b'\x1f\x8b' else d
mx=K*math.cos(math.radians(O[1]))
def tile(a):
  x,y=a;out=[];d=mvt.decode(get(T.replace('{z}','14').replace('{x}',str(x)).replace('{y}',str(y)),f't_{x}_{y}.pbf'),default_options={'y_coord_down':True}).get('building')
  if not d:return out
  E=d['extent']
  def f(px,py,z=None):
    lon=[(x+p/E)/n*360-180 for p in px];lat=[math.degrees(math.atan(math.sinh(math.pi*(1-2*(y+q/E)/n)))) for q in py]
    return [(l-O[0])*mx for l in lon],[-(a-O[1])*K for a in lat]
  for q in d['features']:
    p=q['properties']
    if p.get('hide_3d'):continue
    g=transform(lambda X,Y:f(list(X),list(Y)),shape(q['geometry']))
    if not g.is_valid:g=g.buffer(0)
    out.append((g,p.get('render_height') or 5,p.get('render_min_height') or 0))
  return out
L=[(x,y) for x in range(tx(W[0]),tx(W[2])+1) for y in range(ty(W[3]),ty(W[1])+1)]
with cf.ThreadPoolExecutor(6) as p:F=[b for r in p.map(tile,L) for b in r]
print(len(L),'tiles',len(F),'features')
DC={}
def dem(X,Y):
  lon=O[0]+X/mx;lat=O[1]-Y/K;m=2**14;x=(lon+180)/360*m;y=(1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*m;k=(int(x),int(y))
  if k not in DC:DC[k]=Image.open(io.BytesIO(get(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/14/{k[0]}/{k[1]}.png',f'd_{k[0]}_{k[1]}.png'))).convert('RGB').load()
  r,g,b=DC[k][int((x%1)*256),int((y%1)*256)];return r*256+g+b/256-32768
x0,x1=(IN[0]-O[0])*mx,(IN[2]-O[0])*mx;y0,y1=-(IN[3]-O[1])*K,-(IN[1]-O[1])*K
near=[];far=[]
for g,h,b in F:
  c=g.centroid
  if x0<c.x<x1 and y0<c.y<y1:near.append((g,h,b))
  elif h-b>=(12 if abs(c.x)<4500 and abs(c.y)<4500 else 22):far.append((g,h,b))
# join pieces cut at tile borders (same height, touching)
def join(A):
  by={}
  for g,h,b in A:by.setdefault((h,b),[]).append(g)
  out=[]
  for (h,b),G in by.items():
    u=unary_union([g.buffer(.05,join_style=2) for g in G]);out+=[(p,h,b) for p in (u.geoms if hasattr(u,'geoms') else [u])]
  return out
def pack(A,tol,amin):
  R=[]
  for g,h,b in join(A):
    if g.area<amin:continue
    s=g.simplify(tol)
    if s.is_empty or s.geom_type!='Polygon':continue
    a=s.area
    if h==5 and b==0:h=15 if a>6000 else 11 if a>2500 else 8 if a>900 else 5        # nobody mapped the height: guess from the size
    pts=list(s.exterior.coords)[:-1]
    if s.exterior.is_ccw:pts=pts[::-1]
    e=min(dem(*pts[i]) for i in range(0,len(pts),max(1,len(pts)//4)))
    r=[round(h*10),round(b*10),round(e*10)];px=py=0
    for X,Y in pts:X,Y=round(X*5),round(Y*5);r+=[X-px,Y-py];px,py=X,Y
    R.append(r)
  return R
N=pack(near,.4,20);Fz=pack(far,1.5,60)
o={'o':O,'near':N,'far':Fz};s=json.dumps(o,separators=(',',':'));print(len(N),len(Fz),len(s),len(gzip.compress(s.encode())))
open(OUT+'/buildings.json','w').write(s)
hs=sorted((r[0]/10 for r in Fz),reverse=True)[:6];print(hs)
# one roof photo of the whole box from the tiles already made
D=OUT+'/16';xs=sorted(map(int,os.listdir(D)));ys=sorted(int(f[:-5]) for f in os.listdir(f'{D}/{xs[0]}'))
im=Image.new('RGB',(512*len(xs),512*len(ys)))
for i,x in enumerate(xs):
  for j,y in enumerate(ys):im.paste(Image.open(f'{D}/{x}/{y}.webp'),(i*512,j*512))
print(im.size,'tiles',xs[0],xs[-1],ys[0],ys[-1]);k=min(1,4096/max(im.size))
im=im.resize((int(im.size[0]*k),int(im.size[1]*k)),Image.LANCZOS);im.save(OUT+'/roofs.webp',quality=60,method=6);print(im.size,os.path.getsize(OUT+'/roofs.webp')//1024,'KB')
