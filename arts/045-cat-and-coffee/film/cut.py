from PIL import Image
import numpy as np, json
from scipy import ndimage as nd
def key(f):
    im=Image.open(f"art/{f}.png"); a=np.asarray(im.convert("RGBA")).astype(float)
    print(f,im.mode,"min alpha",a[...,3].min())
    if a[...,3].min()<10: return a
    r,g,b=a[...,0],a[...,1],a[...,2]
    m=np.clip((np.minimum(r,b)-g-15)/190,0,1)      # magenta amount
    al=1-m; al=np.clip((al-.12)/.8,0,1)
    k=np.clip(m,0,.98)[...,None]
    rgb=(a[...,:3]-k*np.array([255,0,255]))/(1-k)  # un-mix the background
    ex=np.clip(np.minimum(rgb[...,0],rgb[...,2])-rgb[...,1]-40,0,None)*(m>.03)
    rgb[...,0]-=ex; rgb[...,2]-=ex
    return np.dstack([np.clip(rgb,0,255),al*255])
info={}
def split(f,names,rows,grow=6):
    a=key(f); m=a[...,3]>60
    lab,n=nd.label(nd.binary_dilation(m,iterations=grow)); sz=nd.sum(m,lab,range(1,n+1))
    ids=[i+1 for i in np.argsort(sz)[::-1][:len(names)]]; ob=nd.find_objects(lab)
    c={i:nd.center_of_mass(m,lab,i) for i in ids}
    ids.sort(key=lambda i:(int(c[i][0]//(a.shape[0]/rows)),c[i][1]))
    for i,nm in zip(ids,names):
        s=ob[i-1]; o=a[s].copy(); o[...,3]*=(lab[s]==i)
        im=Image.fromarray(o.astype("uint8")); im.save(f"cut/{nm}.png"); info[nm]=[*im.size,s[1].start,s[0].start]
split("body",["body"],1); split("shock",["shock"],1)
split("heads",["h_tired","h_blink","h_happy","h_horror"],2,2)
split("cat",["cat_front","cat_side","cat_push"],1)
split("props",["mug","laptop","lamp","plant","books","pens"],2)
split("fx",["splash","mug_tip"],1,12)
for f in("bg","desk"): Image.open(f"art/{f}.png").convert("RGB").save(f"cut/{f}.png")
# helper cards: soft shadow and warm glow
y,x=np.mgrid[-1:1:256j,-1:1:256j]; d=np.clip(1-np.hypot(x,y),0,1)
Image.fromarray(np.dstack([np.full_like(d,v) for v in(30,14,34)]+[255*.6*d**.8]).astype("uint8")).save("cut/shadow.png")
Image.fromarray(np.dstack([np.full_like(d,v) for v in(255,190,95)]+[255*.5*d**2]).astype("uint8")).save("cut/glow.png")
json.dump(info,open("cut/info.json","w")); print(info)
o=Image.new("RGB",(1600,1100),(90,150,160)); X=Y=0
for nm in info:
    im=Image.open(f"cut/{nm}.png"); im.thumbnail((310,350)); o.paste(im,(X,Y),im); X+=320
    if X>=1600: X=0;Y+=365
o.save("cut_sheet.png")
