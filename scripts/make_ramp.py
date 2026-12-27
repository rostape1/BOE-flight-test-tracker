"""Parked planes and ground vehicles at Boeing Field (bfi/ramp.json), as the 2021 King County laser survey found them (see make_trees.py,
run it first with the same CACHE_DIR). Planes: a plan-view outline of a small jet airliner and of a business jet is matched at every place,
size and direction. Usage: python3 scripts/make_ramp.py CACHE_DIR
Places are in runway metres, u along 14R from its threshold and v to the right of it; directions in degrees from +v towards +u (nose first).
planes: [u, v, direction, size, 1 for the business jet]; a size of 1 is 39 m long, or 20 m. cars: [u, v, direction of the long side, length, width, height]"""
import sys,os,json,math
import numpy as np
from scipy import ndimage as nd
from scipy.fft import rfft2,irfft2,next_fast_len
from PIL import Image,ImageDraw
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from make_trees import OUT,X0,Y0,W as GW,H as GH,O,K,mx
U0,U1,V0,V1=-260,3250,-345,640
A,B=[((q[0]-O[0])*mx-X0,-(q[1]-O[1])*K-Y0) for q in((-122.31138357431706,47.540562939611746),(-122.29124743067223,47.516748818981554))]
L=math.hypot(B[0]-A[0],B[1]-A[1]);l=((B[0]-A[0])/L,(B[1]-A[1])/L)
def outline(biz,s,deg):                                   # plan view seen from above, one pixel a metre
  n=int((30 if biz else 66)*s)//2*2+1;k=6;im=Image.new('L',(n*k,n*k));D=ImageDraw.Draw(im);c,q=math.cos(math.radians(deg)),math.sin(math.radians(deg))
  P=lambda p:D.polygon([(((x*c+z*q)*s+n/2)*k,((-x*q+z*c)*s+n/2)*k) for x,z in p],fill=255)
  if biz:P([(-1.1,8),(0,10),(1.1,8),(1.1,-6),(.3,-9.7),(-.3,-9.7),(-1.1,-6)]);S=[[(.8,.8),(8.4,-3.4),(8.4,-4.5),(.8,-2.7)],[(.2,-8),(3,-9.4),(3,-10.3),(.2,-9.8)],[(1.1,-4),(2.4,-4),(2.4,-7),(1.1,-7)]]
  else:P([(-1.9,16),(0,20),(1.9,16),(1.9,-10),(.5,-19.5),(-.5,-19.5),(-1.9,-10)]);S=[[(1.4,5.2),(17.4,-5.8),(17.4,-7.5),(1.4,-2.2)],[(.5,-14.7),(7,-18.8),(7,-20.2),(.5,-18.3)],[(4,6),(6.1,6),(6.1,1),(4,1)]]
  for p in S:P(p);P([(-x,z) for x,z in p])
  return np.asarray(im.resize((n,n),Image.BOX),'f4')/255
def main():
  z=np.load(os.path.join(sys.argv[1],'laser.npz'));top,gr,n,mr=[z[k].reshape(GH,GW) for k in('top','gr','n','mr')]
  fill=lambda a,bad:a[tuple(nd.distance_transform_edt(bad,return_distances=False,return_indices=True))]
  ground=nd.gaussian_filter(fill(gr,gr>500),1.5);hi=fill(top,top<-50);med=nd.median_filter(hi,3);tall=np.clip(np.where(hi>med+12,med,hi)-ground,0,150)
  im=Image.new('L',(GW,GH));D=ImageDraw.Draw(im)
  for r in json.load(open(OUT+'/buildings.json'))['near']:
    x=y=0;P=[]
    for j in range(3,len(r),2):x+=r[j];y+=r[j+1];P.append((x/5-X0,y/5-Y0))
    D.polygon(P,fill=1)
  U,V=np.meshgrid(np.arange(U0,U1),np.arange(V0,V1));at=[A[1]+U*l[1]+V*l[0],A[0]+U*l[0]-V*l[1]];g=lambda a,o=1:nd.map_coordinates(a.astype('f4'),at,order=o)
  house=g(np.array(im),0)>.5;h=np.where(nd.binary_erosion(house),0,g(tall));leafy=nd.uniform_filter(g(mr),5)/np.maximum(nd.uniform_filter(g(n),5),.05);H,W=h.shape
  sh=(next_fast_len(H+140),next_fast_len(W+140));F=rfft2(((h>1)&(h<22)).astype('f4'),sh,workers=4);best=np.zeros((2,H,W),'f4');who=np.zeros((2,H,W),'i2');T=[]
  corr=lambda k:np.roll(irfft2(F*np.conj(rfft2(k,sh,workers=4)),sh,workers=4),(k.shape[0]//2,)*2,(0,1))[:H,:W]
  for biz,sizes in((0,(.88,1,1.12,1.32,1.55,1.8)),(1,(.62,.78,1,1.2,1.42))):
    for s in sizes:
      for d in range(0,360,9 if biz else 6):               # how alike the outline and the ground around it are, -1 to 1
        t=outline(biz,s,d);w=nd.binary_dilation(t>.3,iterations=4).astype('f4');m=w.sum();t=(t-(t*w).sum()/m)*w;q=corr(w)/m
        r=corr(t)/np.sqrt(np.maximum(q-q*q,.02)*m*(t**2).sum());x=r>best[biz];best[biz][x]=r[x];who[biz][x]=len(T);T.append((biz,s,d))
  east=(V<-120)&(V>-295)&(U<2500);west=(V>120)&(V<260)&(U>1500);used=np.zeros((H,W),bool);planes=[]
  def take(biz,where,least):
    b=np.where(where&~used,best[biz],0)
    while True:
      y,x=divmod(int(b.argmax()),W)
      if b[y,x]<least:return
      _,s,d=T[who[biz][y,x]];t=outline(biz,s,d)>.5;r=t.shape[0]//2;b[max(0,y-2):y+3,max(0,x-2):x+3]=0
      if y<r or x<r or y+r>=H or x+r>=W or used[y,x]:continue
      a=(slice(y-r,y+r+1),slice(x-r,x+r+1));e=h[a][t];q=np.median(h[y-1:y+2,x-1:x+2])
      if not(1.1<q<4.6 and e.max()<9 and leafy[a][t].mean()<.5 and (e>.7).mean()>.62 if biz else 2.2<q<10.5 and e.max()<23 and leafy[a][t].mean()<.42):continue
      planes.append([x+U0,y+V0,d,s,biz]);R=int((7.5 if biz else 15)*s);used[a]|=nd.binary_dilation(t,iterations=3);k=(slice(max(0,y-R),y+R+1),slice(max(0,x-R),x+R+1));used[k]=1;b[k]=0
  take(0,U>-999,.6);take(0,(U<40)&(V>100)&(V<330),.5);take(1,east,.66);take(1,west,.69)
  # vehicles and carts: what else is a few metres big and 1.2 to 4.5 m high on the airport itself
  m=(h>.9)&(h<5)&~used&(leafy<.4)&(np.abs(V-15)>135)&(V>-300)&(V<335)&(U>-150)&(U<3200)&~((V<0)&(U>2500))&~((V<-215)&(U>2150))&~nd.binary_dilation(house,iterations=3);lab,k=nd.label(m);cars=[]
  for i,s in enumerate(nd.find_objects(lab)):
    y,x=np.nonzero(lab[s]==i+1)
    if not 5<=len(y)<=70:continue
    P=np.c_[x,y].astype(float);c=P.mean(0);w,v=np.linalg.eigh(np.cov((P-c).T)+np.eye(2)*1e-6);q=np.ptp((P-c)@v,axis=0)+.7;hh=float(np.percentile(h[s][y,x],75))
    if len(y)<.62*q[0]*q[1] or q[0]>4.6 or not 1.2<hh<4.5 or not 2.6<q[1]<20:continue
    cars.append([round(float(s[1].start+c[0]+U0),1),round(float(s[0].start+c[1]+V0),1),round(math.degrees(math.atan2(v[0,1],v[1,1])))%180,round(float(q[1]),1),round(float(q[0]),1),round(hh,1)])
  json.dump({'planes':planes,'cars':cars},open(OUT+'/ramp.json','w'),separators=(',',':'));print('airliners',sum(not p[4] for p in planes),'small',sum(p[4] for p in planes),'vehicles',len(cars))
  if len(sys.argv)>2:                                      # a picture to check by eye
    p=Image.fromarray(np.clip(np.stack([h*18]*3,-1),0,255).astype('u1'));D=ImageDraw.Draw(p)
    for u,v,d,s,b in planes:
      x,y,c,q,e,f=u-U0,v-V0,math.cos(math.radians(d)),math.sin(math.radians(d)),(10 if b else 20)*s,(8.4 if b else 17.4)*s;D.line([(x-q*e,y-c*e),(x+q*e,y+c*e)],fill=(80,255,80));D.line([(x-c*f,y+q*f),(x+c*f,y-q*f)],fill=(80,255,80));D.ellipse([x+q*e-2,y+c*e-2,x+q*e+2,y+c*e+2],fill=(255,0,255))
    for u,v,*_ in cars:D.ellipse([u-U0-1,v-V0-1,u-U0+1,v-V0+1],fill=(255,170,0))
    q=Image.new('RGB',(1760,1974));q.paste(p.crop((0,0,1760,985)),(0,0));q.paste(p.crop((1750,0,3510,985)),(0,989));q.save(sys.argv[2])
if __name__=='__main__':main()
