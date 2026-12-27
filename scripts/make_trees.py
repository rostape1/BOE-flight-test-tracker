"""Trees around Boeing Field (bfi/trees.bin) and measured building heights (written into bfi/buildings.json), from the
2021 King County laser survey: USGS 3DEP, WA_KingCo_1_2021, public domain, read from the public usgs-lidar-public bucket.
A laser pulse goes through leaves and gives several echoes, and only one from a roof: that is how trees are told apart.
Run after make_buildings.py (about 270 MB of downloads, 2 minutes). Needs laspy, lazrs, numpy, scipy, Pillow, shapely, mapbox-vector-tile.
Usage: python3 scripts/make_trees.py CACHE_DIR
trees.bin: 8 bytes a tree, little endian: x and y in 0.1 m from the north-west corner, ground height in 0.1 m,
height in 0.25 m, then crown radius in 0.25 m (lower 6 bits) and 128 for a conifer (a guess from the crown's shape)."""
import sys,os,json,math,io,struct,urllib.request
from concurrent.futures import ThreadPoolExecutor,ProcessPoolExecutor
import numpy as np
OUT=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'bfi')
S='https://s3-us-west-2.amazonaws.com/usgs-lidar-public/WA_KingCo_1_2021/'
O=(-122.302,47.53);BOX=(-122.32178,47.50978,-122.27783,47.55429);K=111320;mx=K*math.cos(math.radians(O[1]));R=20037508.342789
X0,Y0=(BOX[0]-O[0])*mx,-(BOX[3]-O[1])*K;W,H=int((BOX[2]-BOX[0])*mx)+1,int((BOX[3]-BOX[1])*K)+1;DEPTH=9
def get(u,t=5):
  for i in range(t):
    try:return urllib.request.urlopen(u,timeout=40).read()
    except Exception as e:err=e
  raise err
def blocks():                                             # the survey's blocks over our box, down to about 1 m between points
  d=json.loads(get(S+'ept.json'));b=d['bounds'];w=b[3]-b[0];M=lambda lo,la:(lo*R/180,math.log(math.tan((90+la)*math.pi/360))*6378137)
  (x0,y0),(x1,y1)=M(*BOX[:2]),M(*BOX[2:]);out=[];todo=['0-0-0-0']
  def hit(k):
    D,x,y,_=map(int,k.split('-'));s=w/2**D;return D<=DEPTH and b[0]+x*s<x1 and b[0]+x*s+s>x0 and b[1]+y*s<y1 and b[1]+y*s+s>y0
  with ThreadPoolExecutor(12) as p:
    while todo:
      nxt=[]
      for k0,h in zip(todo,p.map(lambda k:json.loads(get(S+f'ept-hierarchy/{k}.json')),todo)):
        for k,v in h.items():
          if hit(k):(nxt if v==-1 else out).append(k) if v else None
      todo=[k for k in nxt if k not in out]
  return sorted(set(out))
def grid(ks):                                             # per square metre: highest point, lowest ground point, points, points with several echoes
  import laspy
  top=np.full(W*H,-99,'f4');gr=np.full(W*H,999,'f4');n=np.zeros(W*H,'u2');mr=np.zeros(W*H,'u2')
  for k in ks:
    l=laspy.read(io.BytesIO(get(S+f'ept-data/{k}.laz')));c=np.asarray(l.classification);z=np.asarray(l.z).astype('f4')
    x=((np.asarray(l.x)/R*180-O[0])*mx-X0).astype(int);y=(-(np.degrees(2*np.arctan(np.exp(np.asarray(l.y)/6378137))-math.pi/2)-O[1])*K-Y0).astype(int)
    ok=(x>=0)&(x<W)&(y>=0)&(y<H)&(c!=7)&(c!=18)&(z>-5)&(z<220);q=(y*W+x)[ok];z=z[ok];g=c[ok]==2
    np.maximum.at(top,q,z);np.minimum.at(gr,q[g],z[g]);np.add.at(n,q,1);np.add.at(mr,q[np.asarray(l.number_of_returns)[ok]>1],1)
  return top,gr,n,mr
def main():
  from scipy import ndimage as nd
  from PIL import Image,ImageDraw
  C=sys.argv[1];os.makedirs(C,exist_ok=True);f=os.path.join(C,'laser.npz')
  if not os.path.exists(f):
    ks=blocks();print(len(ks),'blocks');T=None;N=os.cpu_count()*2
    with ProcessPoolExecutor(N) as p:
      for a in p.map(grid,[ks[i::N] for i in range(N)]):T=a if T is None else (np.maximum(T[0],a[0]),np.minimum(T[1],a[1]),T[2]+a[2],T[3]+a[3])
    np.savez(f,top=T[0],gr=T[1],n=T[2],mr=T[3])
  z=np.load(f);top,gr,n,mr=[z[k].reshape(H,W) for k in('top','gr','n','mr')]
  fill=lambda a,bad:a[tuple(nd.distance_transform_edt(bad,return_distances=False,return_indices=True))]
  ground=nd.gaussian_filter(fill(gr,gr>500),1.5);hi=fill(top,top<-50);med=nd.median_filter(hi,3);hi=np.where(hi>med+12,med,hi);tall=np.clip(hi-ground,0,150)
  d=json.load(open(OUT+'/buildings.json'));im=Image.new('I',(W,H),0);D=ImageDraw.Draw(im);area=[]
  for k,r in enumerate(d['near']):
    x=y=0;P=[]
    for j in range(3,len(r),2):x+=r[j];y+=r[j+1];P.append((x/5-X0,y/5-Y0))
    D.polygon(P,fill=k+1);area.append(abs(sum(P[i-1][0]*P[i][1]-P[i][0]*P[i-1][1] for i in range(len(P))))/2)
  bid=np.array(im);leafy=nd.uniform_filter(mr.astype('f4'),5)/np.maximum(nd.uniform_filter(n.astype('f4'),5),.05)
  # buildings: the middle height of the roof; for a small house, of its sloping roof, so the walls end lower
  roof=np.where((nd.grey_erosion(bid,3)==nd.grey_dilation(bid,3))&(leafy<.35),bid,0);m=nd.median(tall,roof,range(1,len(area)+1));c=np.bincount(roof.ravel(),minlength=len(area)+1)[1:];k=0
  for r,h,a,q in zip(d['near'],m,area,c):
    if q<9 or q<.25*a or h<2.2 or r[1]:continue                                    # hidden under trees, gone or new since 2021, or a part up in the air: keep the map's height
    if h<=9 and a<350:h=max(2.4,h-min(2.6,.17*math.sqrt(a))/2)
    r[0]=round(h*10);k+=1
  open(OUT+'/buildings.json','w').write(json.dumps(d,separators=(',',':')));print('buildings measured:',k,'of',len(area))
  # trees: a top is the highest point within a distance that grows with its height; the crown is what lies nearest to it
  veg=nd.binary_opening((tall>3)&(leafy>.3)&~nd.binary_dilation(bid>0));s=nd.gaussian_filter(np.where(veg,tall,0),1.);peak=np.zeros_like(veg)
  for lo,up,r in((3,8,2),(8,14,3),(14,22,3),(22,32,4),(32,70,5)):
    y,x=np.ogrid[-r:r+1,-r:r+1];peak|=(s==nd.maximum_filter(s,footprint=x*x+y*y<=r*r+.5))&(s>=lo)&(s<up)&veg
  lab,k=nd.label(peak);ys,xs=np.round(np.array(nd.center_of_mass(peak,lab,range(1,k+1))).T).astype(int)
  mk=np.ones((H,W),bool);idx=np.zeros((H,W),int);mk[ys,xs]=0;idx[ys,xs]=np.arange(k);dist,(iy,ix)=nd.distance_transform_edt(mk,return_indices=True);own=idx[iy,ix]
  h=nd.maximum_filter(tall,3)[ys,xs];ok=veg&(dist<8)&(tall>.35*h[own]);A=np.bincount(own[ok],minlength=k);rad=np.clip(np.sqrt(A/np.pi)*1.12,1.3,8)
  ring=ok&(dist>1.5)&(dist<3.6);drop=1-np.bincount(own[ring],weights=tall[ring],minlength=k)/np.maximum(np.bincount(own[ring],minlength=k),1)/h
  keep=(h>3.5)&(h<65)&(A>=np.where(h>8,8,4));fir=(drop>.24)&(h/rad>3.1)&(h>7)
  # not trees: light masts and tail fins, tall and thin and standing alone, and whatever stands on the airfield itself
  P=np.c_[xs,ys]
  from scipy.spatial import cKDTree
  alone=cKDTree(P[keep]).query(P,2)[0][:,1]>8;keep&=~(alone&(h>9)&(rad<3.4)&(h/rad>3.2))
  a,b=[((q[0]-O[0])*mx-X0,-(q[1]-O[1])*K-Y0) for q in((-122.311383574,47.540562940),(-122.291247431,47.516748819))];L=math.hypot(b[0]-a[0],b[1]-a[1])
  u=((xs-a[0])*(b[0]-a[0])+(ys-a[1])*(b[1]-a[1]))/L;v=((ys-a[1])*(b[0]-a[0])-(xs-a[0])*(b[1]-a[1]))/L
  keep&=~((u>-400)&(u<3300)&(((v>-140)&(v<150))|((v>=150)&(v<330)&(rad<4)&(h/rad>1.5)&((u<1250)|(u>3050)))|((v>=150)&(v<190)&(rad<4))|((v<=-140)&(v>-200)&(rad<4)&(u<2800))));print('left',keep.sum())
  sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));from tiles_dem import dem
  out=b''.join(struct.pack('<HHHBB',int(x*10+5),int(y*10+5),max(0,round(dem(C,(x+X0)/mx+O[0],O[1]-(y+Y0)/K)*10)),min(255,round(a*4)),min(63,round(b*4))|(128 if t else 0))
    for x,y,a,b,t in zip(xs[keep],ys[keep],h[keep],rad[keep],fir[keep]))
  open(OUT+'/trees.bin','wb').write(out);print('trees:',len(out)//8,'conifers',int((fir&keep).sum()),len(out)//1024,'KB')
if __name__=='__main__':main()
