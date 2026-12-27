"""Ground height in metres from the same terrain tiles the map uses (AWS terrain tiles, zoom 14)."""
import math,io,os,urllib.request
from PIL import Image
T={}
def dem(cache,lon,lat):
  m=2**14;x=(lon+180)/360*m;y=(1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*m;k=(int(x),int(y))
  if k not in T:
    f=os.path.join(cache,f'd_{k[0]}_{k[1]}.png')
    if not os.path.exists(f):open(f,'wb').write(urllib.request.urlopen(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/14/{k[0]}/{k[1]}.png',timeout=40).read())
    T[k]=Image.open(f).convert('RGB').load()
  r,g,b=T[k][int((x%1)*256),int((y%1)*256)];return r*256+g+b/256-32768
