# prep.py - builds the animation rig cards (rig/) out of the approved cut-outs (cut/). No image generation.
from PIL import Image, ImageDraw, ImageFilter
import numpy as np, json, shutil
from scipy import ndimage as nd
rng=np.random.default_rng(4); info={}
L=lambda n:np.asarray(Image.open(f"cut/{n}.png").convert("RGBA")).astype(float)
def S(n,a):
    a=np.clip(a,0,255).astype("uint8"); m=a[...,3]>8
    if not m.all():                                  # bleed colour under transparent pixels: no dark fringes
        i=nd.distance_transform_edt(~m,return_distances=False,return_indices=True); a[...,:3]=a[...,:3][i[0],i[1]]
    Image.fromarray(a).save(f"rig/{n}.png"); info[n]=[a.shape[1],a.shape[0]]
def poly(shape,pts,blur=1):
    im=Image.new("L",(shape[1],shape[0])); ImageDraw.Draw(im).polygon([tuple(p) for p in pts],fill=255)
    return np.asarray(im.filter(ImageFilter.GaussianBlur(blur))).astype(float)/255
for n in "laptop lamp books plant pens shadow glow cat_front cat_side bg desk mug".split(): 
    shutil.copy(f"cut/{n}.png",f"rig/{n}.png"); info[n]=list(Image.open(f"cut/{n}.png").size)

# heads: cut the neck off just under the chin outline, the body's own neck shows instead (no seam)
chin={}
for n in("h_tired","h_blink","h_happy"):
    a=L(n); lum=a[...,:3].mean(2); X=[];Y=[]
    for x in range(222,268,2):
        y=440
        while lum[y,x]>95: y-=1
        X.append(x);Y.append(y)
    c=np.polyfit(X,Y,2); xs=np.arange(a.shape[1]); cy=np.polyval(c,xs)+2.5; print(n,"chin",max(Y),c)
    yy=np.arange(a.shape[0])[:,None]; cut=np.clip(yy-cy[None],0,1)*((xs>=199)&(xs<=296))[None]*(yy>402)
    cut[436:,150:330]=1
    if n=="h_tired": skin=a[402:414,235:268,:3].mean((0,1))
    a[...,3]*=1-cut; chin[n]=float(max(Y)); S(n,a)

# body: neck runs up behind the face, skin tone matched to the face
a=L("body"); up=130; b=np.zeros((a.shape[0]+up,a.shape[1],4)); b[up:]=a
src=a[34:62]; n=src.shape[0]; col=slice(380,512)
avg=a[28:44,col].mean(0); tex=a[36:62,410:480,:3].mean((1,2)); tex=tex/tex.mean()
for y in range(up+26):
    row=avg.copy(); row[:,:3]*=tex[abs(y%50-25)]
    row[:,3]=np.where((np.arange(380,512)>=383)&(np.arange(380,512)<=508),255,0); b[y,col]=row
r,g,bl=b[...,0],b[...,1],b[...,2]; sk=np.clip((r-g-45)/25,0,1)*np.clip((r-190)/30,0,1)
base=b[up+60:up+110,410:480,:3].mean((0,1)); print("skin body/face",base,skin)
b[...,:3]*=1+sk[...,None]*(np.array([1,1,1])*(skin/base)-1)
S("body",b); info["body_up"]=up
# chin shadow, a separate soft-edged tone that travels with the head
q=np.zeros((60,130,4)); yy,xx=np.mgrid[0:60,0:130]; q[...,:3]=(150,62,60)
q[...,3]=95*np.clip(1.5*(26+16*(1-((xx-65)/62)**2)-yy)/2,0,1)*np.clip((57-abs(xx-65))/16,0,1); S("chinshade",q)

# shock pose: longer torso so its cut edge never shows
a=L("shock"); a=np.vstack([a[:962],a[890:962][::-1],a[890:962]]); S("shock",a)

# cat push: body and arm as separate cards
a=L("cat_push"); H,W=a.shape[:2]
P=[(0,196),(50,196),(62,229),(100,220),(146,213),(185,210),(212,217),(212,300),(185,314),(150,307.5),(100,306),(0,306)]
m=poly((H,W),P,.8); arm=a.copy(); arm[...,3]*=m
xx=np.arange(W)[None]; yy=np.arange(H)[:,None]; arm[...,3]*=np.clip((206-xx)/22,0,1)
S("arm",arm)
bd=a.copy(); xs=np.arange(W)
for (x0,x1,y0,y1) in((150,184,206,226),(154,184,297,313)):      # paint the arm's outline stubs out of the chest
    bd[y0:y1,x0:x1]=a[y0+(30 if y0<250 else -34):y1+(30 if y0<250 else -34),x0:x1]
er=poly((H,W),[(0,190),(55,190),(62,226),(100,214),(149,212),(145,240),(142,275),(143,306),(100,312),(0,312)],.6); bd[...,3]*=1-er
im=Image.fromarray(np.clip(bd,0,255).astype("uint8")); d=ImageDraw.Draw(im); d.line([(153,226),(149,245),(146,275),(146,308)],fill=(48,24,34,255),width=4)
S("cat_push",np.asarray(im).astype(float))

# tipped mug and its pour
a=L("mug_tip"); H,W=a.shape[:2]
pp=[(0,240),(270,240),(335,284),(372,268),(420,247),(466,240),(464,300),(452,350),(434,392),(372,404),(335,440),(330,470),(0,553)]
pour=a.copy(); br=(a[...,0]-a[...,2]>-5)&(a[...,:3].mean(2)<165); pour[...,3]*=poly((H,W),pp,1)*nd.gaussian_filter(nd.binary_opening(nd.binary_closing(br,iterations=2),iterations=1).astype(float),.6)
S("pour",pour)
er=poly((H,W),[(0,0),(330,0),(330,200),(336,285),(341,330),(352,370),(366,404),(345,440),(330,553),(0,553)],.6); a[...,3]*=1-er; S("mugside",a)

# splash (without its purple stain) + separate drops
a=L("splash"); t=np.clip((a[...,2]-a[...,1]*.62-2)/14,0,1)*(a[...,3]>0); lum=a[...,:3].mean(2)
br=np.stack([lum*1.62,lum*.92,lum*.46],2); st=(np.arange(a.shape[1])[None]<190)&(np.arange(a.shape[0])[:,None]<330)
w=(t*st*(lum>38))[...,None]; a[...,:3]=a[...,:3]*(1-w)+br*w
lab,n=nd.label(a[...,3]>70); sz=nd.sum(np.ones_like(lab),lab,range(1,n+1)); o=np.argsort(sz)[::-1]; g=nd.grey_dilation(lab,size=5)
main=a.copy(); main[...,3]*=(g==o[0]+1)|(lab==o[0]+1); S("splash",main)
for k in range(1,9):
    i=o[k]+1; s=nd.find_objects((g==i).astype(int))[0]; c=a[s].copy(); c[...,3]*=(g[s]==i); c=np.pad(c,((3,3),(3,3),(0,0))); S(f"drop{k}",c); print("drop",k,c.shape)

# puddle, hand-wobbled blob in the coffee colours
def blob(n,w,h,seed,parts):
    r=np.random.default_rng(seed); th=np.linspace(0,2*np.pi,160,endpoint=False); f=sum(r.uniform(-1,1)*.13/k**.5*np.sin(k*th+r.uniform(0,6)) for k in range(2,parts))
    im=Image.new("RGBA",(w*2,h*2)); d=ImageDraw.Draw(im)
    def ring(s,ox=0,oy=0): return [(w+ox+w*.78*s*(1+q)*np.cos(t),h+oy+h*.78*s*(1+q)*np.sin(t)) for t,q in zip(th,f)]
    d.polygon(ring(1),fill=(50,24,30,255)); d.polygon(ring(.955),fill=(128,66,34,255)); d.polygon(ring(.8,-w*.03,h*.05),fill=(102,48,30,255))
    d.arc((w*.5,h*.45,w*1.3,h*1.4),190,262,fill=(214,140,72,255),width=max(4,w//50)); im=im.resize((w,h),3)
    a=np.asarray(im).astype(float); a[...,:3]+=nd.gaussian_filter(rng.normal(0,16,(h,w)),1.2)[...,None]; S(n,a)
blob("puddle",900,460,7,8); blob("splat",160,90,3,6)

# foreground copies: recoloured, darker, slightly out of focus
def fg(n,src,mul,blur,perm=None,flip=False):
    a=L(src); a=np.pad(a,((14,0),(14,14),(0,0)))
    if perm: a[...,:3]=a[...,perm]
    a[...,:3]*=mul; m=a[...,3:]/255; p=np.dstack([a[...,:3]*m,a[...,3:]]); p=nd.gaussian_filter(p,(blur,blur,0)); p[...,:3]/=np.maximum(p[...,3:]/255,1e-3)
    S(n,p[:,::-1] if flip else p)
fg("fg_plant","plant",(.5,.5,.62),1.6,flip=True); fg("fg_books","books",(.72,.5,.5),1.6,perm=[2,1,0],flip=True)

# rain: window mask + tileable streaks
W,H=1536,1024; m=Image.new("L",(W,H)); d=ImageDraw.Draw(m)
for x0,x1 in((503,752),(786,1048)):
    for y0,y1 in((32,176),(210,424),(454,738)): d.rectangle((x0,y0,x1,y1),fill=255)
m=m.filter(ImageFilter.GaussianBlur(2)); Image.merge("RGBA",(m,m,m,Image.new("L",(W,H),255))).save("rig/winmask.png")
r=np.random.default_rng(9); im=Image.new("RGBA",(1024,1024),(150,190,205,0)); d=ImageDraw.Draw(im)
for _ in range(120):
    x=r.uniform(8,1016); y=r.uniform(0,1024); l=r.uniform(25,85); al=int(r.uniform(90,200)); w=r.choice([2,2,3])
    for o in(-1024,0): d.line([(x,y+o),(x-l*.1,y+o+l)],fill=(150,190,205,al),width=int(w)); d.ellipse((x-l*.1-w,y+o+l-w*2,x-l*.1+w,y+o+l+w*2),fill=(165,205,215,al))
im.save("rig/rain.png")
info["chin"]=chin; json.dump(info,open("rig/info.json","w"))
fs=["h_tired","h_blink","h_happy","body","shock","cat_push","arm","mugside","pour","splash","puddle","fg_plant","fg_books","chinshade"]+[f"drop{k}" for k in range(1,9)]
o=Image.new("RGB",(1900,1000),(90,200,160));X=Y=0
for f in fs:
    i=Image.open(f"rig/{f}.png"); i.thumbnail((310,310)); 
    if X+i.width>1900:X=0;Y+=325
    o.paste(i,(X,Y),i);X+=i.width+8
o.save("rig_sheet.png")
