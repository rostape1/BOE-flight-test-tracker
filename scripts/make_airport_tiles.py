"""Aerial photo tiles for Boeing Field (bfi/15..17), from the USGS NAIP image service (public domain).
Only needed again when newer photos come out. Needs Pillow. Run from the repo: python3 scripts/make_airport_tiles.py CACHE_DIR
The server is slow and often answers 504: just run it again, finished pieces are kept in CACHE_DIR."""
import sys,os
OUT=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'bfi')
os.makedirs(sys.argv[1],exist_ok=True);os.chdir(sys.argv[1])
# ---- 1. download
import math,os,sys,urllib.request,concurrent.futures as cf
Z=18;n=2**Z
def tx(lon):return int((lon+180)/360*n)
def ty(la):r=math.radians(la);return int((1-math.asinh(math.tan(r))/math.pi)/2*n)
X0,X1=tx(-122.326)//8*8,tx(-122.281)//8*8+8;Y0,Y1=ty(47.556)//8*8,ty(47.503)//8*8+8
W=2*math.pi*6378137
def one(a):
  x,y=a;f=f'c_{x}_{y}.jpg'
  if os.path.exists(f):return
  b=[x/n*W-W/2,W/2-(y+8)/n*W,(x+8)/n*W-W/2,W/2-y/n*W]
  u='https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPImagery/ImageServer/exportImage?bbox='+','.join(f'{v:.3f}' for v in b)+'&bboxSR=3857&imageSR=3857&size=2048,2048&format=jpg&compressionQuality=92&interpolation=RSP_BilinearInterpolation&f=image'
  for k in range(12):
    try:
      d=urllib.request.urlopen(u,timeout=150).read()
      if d[:2]==b'\xff\xd8':open(f,'wb').write(d);print(f,len(d),flush=True);return
      print(f,d[:150])
    except Exception as e:print(f,e,flush=True)
L=[(x,y) for x in range(X0,X1,8) for y in range(Y0,Y1,8)];print(len(L),X0,X1,Y0,Y1,flush=True)
with cf.ThreadPoolExecutor(2) as p:list(p.map(one,L))

# ---- 2. cut
# cuts the downloaded NAIP photos into 512 px map tiles, z15-17, for the airport only
import math,os,sys
from PIL import Image
O=OUT;n=2**17
tx=lambda lon,k=n:int((lon+180)/360*k)
def ty(la,k=n):return int((1-math.asinh(math.tan(math.radians(la)))/math.pi)/2*k)
C={}
def chunk(x,y):
  if (x,y) not in C:C[x,y]=Image.open(f'c_{x}_{y}.jpg').convert('RGB')
  return C[x,y]
def t17(x,y):                   # 512 px: a 2x2 block of z18 tiles
  X,Y=2*x,2*y;cx,cy=X//8*8,Y//8*8;a,b=(X-cx)*256,(Y-cy)*256
  return chunk(cx,cy).crop((a,b,a+512,b+512))
B=(-122.3196,47.512,-122.2865,47.549);tot=0;nf=0
x0,x1=tx(B[0])//4*4,tx(B[2])//4*4+3;y0,y1=ty(B[3])//4*4,ty(B[1])//4*4+3
L={(x,y):t17(x,y) for x in range(x0,x1+1) for y in range(y0,y1+1)}
for z in (17,16,15):
  for (x,y),im in L.items():
    d=f'{O}/{z}/{x}';os.makedirs(d,exist_ok=True);im.save(f'{d}/{y}.webp',quality=62,method=6);tot+=os.path.getsize(f'{d}/{y}.webp');nf+=1
  M={}
  for x,y in {(x//2,y//2) for x,y in L}:
    if all((2*x+i,2*y+j) in L for i in(0,1) for j in(0,1)):
      m=Image.new('RGB',(1024,1024));[m.paste(L[2*x+i,2*y+j],(i*512,j*512)) for i in(0,1) for j in(0,1)];M[x,y]=m.resize((512,512),Image.LANCZOS)
  L=M
lon=lambda x:x/n*360-180;lat=lambda y:math.degrees(math.atan(math.sinh(math.pi*(1-2*y/n))))
print(nf,'files',tot//1024,'KB bounds',[round(v,5) for v in(lon(x0),lat(y1+1),lon(x1+1),lat(y0))])
