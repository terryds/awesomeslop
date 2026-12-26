# blender -b -P anim.py -- <outdir> <first> <last> [preview] [maxseconds]
# Cards are built once, then posed for every frame. Poses step on 2s, the camera moves every frame. Existing frames are skipped.
import bpy,sys,json,math,time,os
from mathutils import Vector,Matrix
from math import sin,cos,pi,radians as rad,exp
A=sys.argv[sys.argv.index("--")+1:]; out,F0,F1=A[0],int(A[1]),int(A[2]); PREV="preview" in A; LIMIT=float(A[-1]) if A[-1].isdigit() and len(A)>3 else 1e9
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),"rig",""); info=json.load(open(D+"info.json")); FPS=24; N=192
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
w=bpy.data.worlds.new("w"); sc.world=w; w.use_nodes=True; w.node_tree.nodes["Background"].inputs[0].default_value=(.02,.012,.025,1)
img=lambda n:bpy.data.images.load(D+n+".png",check_existing=True)
def mat(n,ext='CLIP',opacity=1,mask=None):
    m=bpy.data.materials.new(n); m.use_nodes=True; t=m.node_tree; t.nodes.clear(); nn=t.nodes.new; L=t.links.new
    tx=nn("ShaderNodeTexImage"); tx.image=img(n); tx.extension=ext; op=nn("ShaderNodeMath"); op.operation='MULTIPLY'; op.inputs[1].default_value=opacity
    e=nn("ShaderNodeEmission"); tr=nn("ShaderNodeBsdfTransparent"); mx=nn("ShaderNodeMixShader"); o=nn("ShaderNodeOutputMaterial")
    L(tx.outputs[0],e.inputs[0]); L(tx.outputs[1],op.inputs[0]); a=op.outputs[0]; mp=None
    if mask:      # scrolling texture seen through a static mask
        tc=nn("ShaderNodeTexCoord"); mp=nn("ShaderNodeMapping"); L(tc.outputs[2],mp.inputs[0]); L(mp.outputs[0],tx.inputs[0])
        mk=nn("ShaderNodeTexImage"); mk.image=img(mask); mk.image.colorspace_settings.name='Non-Color'; mk.extension='CLIP'
        k=nn("ShaderNodeMath"); k.operation='MULTIPLY'; L(a,k.inputs[0]); L(mk.outputs[0],k.inputs[1]); a=k.outputs[0]
    L(a,mx.inputs[0]); L(tr.outputs[0],mx.inputs[1]); L(e.outputs[0],mx.inputs[2]); L(mx.outputs[0],o.inputs[0]); m["map"]=mp.name if mp else ""; return m
C={}
def card(key,n,w,px=.5,pz=0,flat=False,h=None,pad=0,**k):
    """picture card with its origin at pivot (px, pz) as fractions of width / height from bottom left; pad = extra tiles on every side"""
    W,H=info.get(n) or img(n).size; h=h or w*H/W; x0,x1,y0,y1=[-px*w-pad*w,(1-px)*w+pad*w,-pz*h-pad*h,(1-pz)*h+pad*h]
    v=[(x0,y0,0),(x1,y0,0),(x1,y1,0),(x0,y1,0)] if flat else [(x0,0,y0),(x1,0,y0),(x1,0,y1),(x0,0,y1)]
    me=bpy.data.meshes.new(key); me.from_pydata(v,[],[(0,1,2,3)]); uv=me.uv_layers.new()
    for i,c in enumerate([(-pad,-pad),(1+pad,-pad),(1+pad,1+pad),(-pad,1+pad)]): uv.data[i].uv=c
    me.materials.append(mat(n,**k)); o=bpy.data.objects.new(key,me); sc.collection.objects.link(o); C[key]=o; return o
def put(key,x,y,z,rot=0,sx=1,sz=1,show=True):
    """rot in degrees, positive leans left on screen"""
    o=C[key]; flat=o.get("flat",0); o.location=(x,y,z); o.rotation_euler=(0,0,0) if flat else (0,-rad(rot),0)
    o.scale=(sx,sz,1) if flat else (sx,1,sz); o.hide_render=not show or abs(sx)<.004 or abs(sz)<.004
nsh=0
def shcard(key,w,d,op=.8,n="shadow"):
    global nsh; nsh+=1; o=card(key,n,w,.5,.5,flat=True,h=d,opacity=op); o["flat"]=1; o["z"]=.004+.0006*nsh; return o
def shad(key,x,y,s=1,show=True): put(key,x,y,C[key]["z"],0,s,s,show)

# ---------- cards
card("bg","bg",14.5,ext='MIRROR',pad=.45); put("bg",.3,4.2,-1.9)
card("rain","rain",14.5,h=14.5*1024/1536,ext='REPEAT',mask="winmask",opacity=.62); put("rain",.3,4.17,-1.9)
card("desk","desk",8.4,.5,.5,flat=True,h=5.6,ext='MIRROR',pad=1)["flat"]=1
put("desk",0,-1.6-.0,0)
dm=C["desk"].data                                       # keep the back edge at y=1.2
for v in dm.vertices: v.co.y=min(v.co.y,2.8)
dm.uv_layers[0].data[2].uv=(2,1); dm.uv_layers[0].data[3].uv=(-1,1)
shcard("s_man",3.2,1.1); shcard("s_lap",2.3,.6); shcard("s_cat",1.7,.7); shcard("s_lamp",1.3,.6); shcard("s_books",1.4,.6); shcard("s_plant",1.1,.5); shcard("s_pens",.7,.35)
shcard("s_fgp",1.5,.7); shcard("s_fgb",1.7,.8)
shcard("glowdesk",3.6,2.4,n="glow")
pud=shcard("puddle",1.7,.95,1,n="puddle"); shcard("s_mug",.85,.36)
ND=8
for i in range(ND): shcard(f"s_d{i}",.22,.11); shcard(f"splat{i}",.17,.08,1,n="splat")
HW=1.85; HP=HW/455; BP=2.6/894; SW=3.6; SP=SW/965; CP=1.3/425; CHZ=1.79     # sizes per art pixel, chin height
UP=info["body_up"]; card("body","body",2.6,445/894,0)
for k in("h_tired","h_blink","h_happy"): W,H=info[k]; card(k,k,HW,247/W,1-info["chin"][k]/H)     # pivot = chin
card("chinshade","chinshade",130*HP*.62,.5,1)
W,H=info["shock"]; card("shock","shock",SW,485/W,(H-548)/H)                                    # pivot = chin
card("splash","splash",1.25,.47,.0)
card("laptop","laptop",1.75)
R=2.42                                                                                       # the cat's right hip
for k in("cat_front","cat_side","cat_push"): W=info[k][0]; card(k,k,W*CP,1-6/W,0)
W,H=info["arm"]; SHX,SHY=176,262; card("arm","arm",W*CP,SHX/W,1-SHY/H)
MW=.70; MP=MW/262; card("mug","mug",MW,16/262,7/254)                                          # pivot = lower left corner of the mug
TW=1.25; TP=TW/749; card("mugside","mugside",TW,535/749,1-460/553); card("pour","pour",TW,438/749,1-318/553)
card("lamp","lamp",1.75); card("glow","glow",2.0,opacity=.7)
card("books","books",1.35); card("plant","plant",1.2); card("pens","pens",.42); card("fg_plant","fg_plant",1.5); card("fg_books","fg_books",1.5)
for i in range(ND): n=f"drop{i+1}"; card(n,n,info[n][0]*.0036,.5,.5)
YM,YC,YL,YG=1.0,.52,.60,.48                                                                   # depth of man, cat, laptop, mug

# ---------- easing
cl=lambda u:max(0,min(1,u))
def ss(t,a,b): u=cl((t-a)/(b-a)); return u*u*u*(u*(6*u-15)+10)
def eo(t,a,b,p=2): return 1-(1-cl((t-a)/(b-a)))**p
def ei(t,a,b,p=2): return cl((t-a)/(b-a))**p
def key(t,*k):
    """eased track through (time,value) pairs"""
    v=k[0][1]
    for (a,x),(b,y) in zip(k,k[1:]):
        if t>=a: v=x+(y-x)*ss(t,a,b)
    return v
def spring(t,t0,freq,damp): return 0 if t<t0 else exp(-damp*(t-t0))*cos(2*pi*freq*(t-t0))

T_HAPPY,T_WHIP,T_PUSH,T_TIP,T_BACK,T_SPLASH=2.0,3.42,4.3,5.72,5.86,6.02
NUDGE=[(4.55,4.72,.055,5),(4.92,5.10,.075,8),(5.30,5.50,.085,12)]
SPLASHX=.52
DR=[(-3.0,2.3,-.12,0,1.5),(1.7,3.6,-.16,1,1.35),(-1.9,1.9,-.1,2,1.2),(.95,4.3,-.12,3,1.2),(-2.4,1.5,-.2,4,1.2),(2.7,2.7,-.18,5,1.3),(-1.2,2.4,-.3,6,1.5),(1.25,2.5,-.3,7,1.3)]

# ---------- poses (t is stepped on 2s)
def mug_state(t):
    x=.70; tilt=0                                      # x of the mug's lower left corner
    for a,b,dx,ti in NUDGE:
        x-=dx*ss(t,a,b); tilt+=ti*(ss(t,a,b)-.6*ss(t,b,b+.2))
    tilt+=18*ss(t,5.56,T_TIP)
    return x,tilt
def pose(t,f):
    # man
    sh=t>=T_SPLASH+.05; hp=T_HAPPY<=t; blink=.95<=t<1.12 or 1.86<=t<2.0 or 2.95<=t<3.04
    head="h_blink" if blink else "h_happy" if hp else "h_tired"
    dz=-.045*(1-cos(2*pi*t/1.25))/2-.05*ss(t,1.2,1.8); tilt=2.2*sin(2*pi*t/2.5+.4); sq=1; bs=1+.006*sin(2*pi*t/1.3)
    a=ss(t,1.72,1.95); dz-=.07*a; sq-=.10*a            # anticipation: sinks, eyes shut
    if hp:
        s=spring(t,T_HAPPY+.04,3.1,5.0); sq=1+.17*s; dz=.07*eo(t,T_HAPPY,T_HAPPY+.12)-.02+.09*s; tilt=5*eo(t,T_HAPPY,T_HAPPY+.3)+2.2*sin(2*pi*(t-2)/.9)
        dz+=.022*abs(sin(2*pi*(t-2.4)/.9))*ss(t,2.6,2.9); bs=1+.035*s+.008*sin(2*pi*t/.9)
    for k in("h_tired","h_blink","h_happy"): put(k,0,YM-.03,CHZ+dz,tilt,1/sq**.7,sq,show=k==head and not sh)
    put("chinshade",0,YM-.015,CHZ+dz+.045,tilt*.6,1,1,show=not sh)
    put("body",-.0,YM,-.02,0,1/bs**.5,bs,show=not sh); shad("s_man",0,.75)
    u=t-T_SPLASH-.05; s=spring(t,T_SPLASH+.05,3.4,5.5); amp=.05*exp(-3.2*max(u,0))+.007
    shx=amp*(1 if (f//2)%2 else -1); q=1-.0+(-.16 if u<.05 else .13*spring(t,T_SPLASH+.15,3.4,5.5))
    put("shock",shx,YM,CHZ+(-.10 if u<.05 else .09*spring(t,T_SPLASH+.15,3.4,5.5)),1.2*sin(2*pi*3.1*u)*exp(-2.5*max(u,0)),1/q**.6,q,show=sh)
    # laptop jumps a little when it is hit
    j=.035*abs(spring(t,T_SPLASH,4,7)) if t>T_SPLASH else 0; put("laptop",0,YL,j,0); shad("s_lap",0,YL-.1,1-j)
    # mug
    x,ti=mug_state(t); tipped=t>=T_TIP+.08; drag=0
    if T_TIP<=t: ti=ti+(62-ti)*ei(t,T_TIP,T_TIP+.1,1.3); 
    put("mug",x,YG,0,ti,show=not tipped)
    # tipped mug rocks to rest; body centre sits left of the old base
    r=spring(t,T_TIP+.08,2.6,4.5); tx=x-.02+.19*ss(t,T_TIP+.1,T_TIP+.42); rock=-14*r
    put("mugside",tx,YG,.0,rock,show=tipped)
    g=eo(t,T_TIP+.10,T_TIP+.42,2)*(1+.12*spring(t,T_TIP+.42,2.5,4)) if tipped else 0
    c=Matrix.Rotation(-rad(rock),3,'Y')@Vector(((438-535)*TP,0,(460-318)*TP))
    drain=1-.45*ss(t,6.9,7.9); put("pour",tx+c.x,YG-.004,c.z,rock*.6,max(g,.0),.66*g*(.88+.12*drain)*(1+.02*sin(2*pi*3*t)),show=tipped and g>.05)
    mc=x+.30 if not tipped else tx; shad("s_mug",mc,YG-.03,1+.12*tipped)
    gp=eo(t,T_TIP+.25,T_TIP+1.7,2.2); shad("puddle",tx-.66,YG-.27,1.0*gp,show=t>T_TIP+.25)
    # cat: same right hip for all three poses; only the push leans, a hair
    cat="cat_front" if t<2.6 or t>=T_BACK+.12 else "cat_push" if t>=T_PUSH else "cat_side"
    br=1+.006*sin(2*pi*t/1.7); lean=0
    if cat=="cat_push": lean=key(t,(T_PUSH,0),(T_PUSH+.2,1.0),(4.72,2),(5.1,3),(5.5,4.2),(T_TIP,5.5),(T_TIP+.12,3.5))
    for k in("cat_front","cat_side","cat_push"): put(k,R,YC,0,lean if k=="cat_push" else 0,1,br,show=k==cat)
    shad("s_cat",1.78,YC-.1)
    if cat=="cat_push":      # the arm is aimed so the paw always meets the rim of the mug
        S=Vector((R,0,0))+Matrix.Rotation(-rad(lean),3,'Y')@Vector((-(info["cat_push"][0]-6-SHX)*CP,0,(info["cat_push"][1]-SHY)*CP))
        G=Vector((x,0,0))+Matrix.Rotation(-rad(min(ti,34)),3,'Y')@Vector((.468,0,.575))
        for a,b,dx,_ in NUDGE: G.x+=.028*ss(t,b+.02,b+.14)*(1-ss(t,b+.14,b+.32)) if (b+.32)<5.6 else 0        # small lift-off between nudges
        reach=ss(t,T_PUSH-.05,T_PUSH+.2); G=G.lerp(S+Vector((-.30,0,-.16)),1-reach)
        p0=Vector(((13-SHX)*CP,0,(SHY-258)*CP)); d=G-S; an=math.degrees(math.atan2(-d.z,-d.x)-math.atan2(-p0.z,-p0.x)); u=d.normalized(); sl=d.length-p0.length
        st=1+max(0,sl-.10)/p0.length; sl2=d.length-p0.length*st
        put("arm",S.x+u.x*sl2,YG-.012,S.z+u.z*sl2,an,st,1); pose.paw=(round(sl,3),round(an,1))
    else: put("arm",0,0,0,show=False)
    # splash behind the laptop: stretch up, settle, sag, drop away
    u=t-T_SPLASH
    if 0<=u<1.25:
        z=eo(t,T_SPLASH-.03,T_SPLASH+.14,2)*(1+.30*spring(t,T_SPLASH+.13,2.3,5.5)) if u>.1 else .75*(u+.06)/.16
        z*=1-.13*ss(u,.35,.75); z*=1-ss(u,.68,1.12); k=ss(u,.62,1.1); put("splash",SPLASHX-.12*k,.74,.62-.25*k,-5,(1-.55*k)/max(z,.6)**.35,z*1.05)
    else: put("splash",0,0,0,show=False)
    # drops: thrown, stretched along their path, land as splats
    for i,(vx,vz,vy,di,sc_) in enumerate(DR):
        n=f"drop{di+1}"; u=t-T_SPLASH-.04; g=8.0; z0=1.25; T=(vz+math.sqrt(vz*vz+2*g*z0))/g; land=YL-.18-.09*i if i%2 else .1-.12*i/2; y0=.70
        X=lambda s:SPLASHX+vx*s*.62
        fly=0<=u<T; s=max(0,min(u,T)); z=z0+vz*s-g*s*s/2; y=y0+(land-y0)*ss(s,.45*T,.8*T); v=Vector((vx*.62,0,vz-g*s)); 
        natural={0:35,1:45,2:50,3:120,4:120,5:160,6:170,7:160}[di]
        ang=math.degrees(math.atan2(v.z,v.x)); st=1+min(.25,.05*v.length)
        put(n,X(s),y,z,ang-natural,sc_*.95,sc_*.95,show=fly); k=cl(1.1-z/1.6) if fly else 0; shad(f"s_d{i}",X(s),y,k*sc_,show=fly and abs(X(s))<4)
        put(f"splat{i}",X(T),land,C[f"splat{i}"]["z"],0,*(2*[sc_*(eo(u,T,T+.12))]),show=u>=T)
    # props
    put("lamp",2.65,1.25,0); put("glow",2.05,1.2,.8); put("glowdesk",2.0,.3,.0035); shad("s_lamp",2.75,1.2)
    put("books",-1.55,-.5,0); shad("s_books",-1.55,-.55); put("plant",-1.75,.5,0,.8*sin(2*pi*t/2.6)); shad("s_plant",-1.75,.45); put("pens",1.70,-.95,0); shad("s_pens",1.70,-1.0)
    fg=t<2.6; put("fg_plant",-1.08,-5.05,0,1.0*sin(2*pi*t/2.2),show=fg); shad("s_fgp",-1.08,-5.1,show=fg); put("fg_books",.86,-4.55,0,show=fg); shad("s_fgb",.86,-4.62,show=fg)
    m=C["rain"].data.materials[0]; m.node_tree.nodes[m["map"]].inputs[1].default_value=(.07*t,.62*t,0); m.node_tree.nodes[m["map"]].inputs[3].default_value=(2.2,1.5,1)

# ---------- camera: four always-moving shots, cross-eased (whips are just very short cross-eases)
def mix(a,b,u): return [p+(q-p)*u for p,q in zip(a,b)]
#            x     y    z     at x  y   z    lens roll
def shotA(t): return mix((-.42,-7.7,1.02,.10,.6,.98,31,1.6),(-.06,-4.45,1.42,.02,.8,1.46,32,0),1-(1-cl(t/2.5))**1.9)
def shotB(t): return mix((.05,-3.05,1.72,0,1,1.93,35,.4),(.14,-2.40,1.80,.0,1,2.0,36,-1.6),(t-2.2)/1.4)
def shotC(t): return mix((1.02,-2.60,.86,1.28,.5,.76,38,.5),(.80,-2.46,.80,1.03,.5,.75,33,4.5),(t-3.6)/2.2)
def shotE(t): return mix((.55,-4.6,.92,.60,.8,1.40,31,-4),(.58,-3.72,1.04,.69,.8,1.42,31,-1.4),1-(1-cl((t-5.9)/2.4))**1.25)
def camera(t):
    c=shotA(t); c=mix(c,shotB(t),ss(t,1.9,2.62)*1.0+.05*sin(pi*cl((t-2.35)/.5)))
    c=mix(c,shotC(t),ss(t,T_WHIP-.05,T_WHIP+.32)); c=mix(c,shotE(t),ss(t,T_BACK-.05,T_BACK+.30))
    c[0]+=.012*sin(1.9*t); c[2]+=.010*sin(2.6*t+1); c[7]+=.25*sin(1.4*t)
    if t>T_SPLASH: k=.035*exp(-5*(t-T_SPLASH)); c[3]+=k*sin(47*t); c[5]+=k*cos(39*t)
    q=(Vector(c[3:6])-Vector(c[:3])).to_track_quat('-Z','Y').to_matrix().to_4x4()
    return Matrix.Translation(c[:3])@q@Matrix.Rotation(rad(c[7]),4,'Z'),c[6]
cam=bpy.data.objects.new("cam",bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera=cam; cam.rotation_mode='QUATERNION'
cam.data.sensor_fit='VERTICAL'; cam.data.sensor_height=36; cam.data.clip_start=.05; last=None; speed={}
for f in range(0,N+2):
    M,l=camera((f-1)/FPS); cam.location=M.translation; q=M.to_quaternion()
    if last and q.dot(last)<0: q.negate()
    speed[f]=(q.rotation_difference(last).angle if last else 0); last=q.copy(); cam.rotation_quaternion=q; cam.data.lens=l
    cam.keyframe_insert("location",frame=f); cam.keyframe_insert("rotation_quaternion",frame=f); cam.data.keyframe_insert("lens",frame=f)

r=sc.render; r.engine='CYCLES'; c=sc.cycles; c.device='CPU'; c.use_denoising=False; c.max_bounces=1; c.transparent_max_bounces=40; r.use_persistent_data=True
c.pixel_filter_type='BLACKMAN_HARRIS'; r.threads_mode='FIXED'; r.threads=2; r.fps=FPS; r.motion_blur_shutter=.7
r.resolution_x,r.resolution_y=(270,480) if PREV else (1080,1920); sc.view_settings.view_transform='Standard'
r.image_settings.file_format='PNG'; r.image_settings.color_mode='RGB'; r.image_settings.compression=30
t0=time.time(); left=0
ONLY=[int(x) for x in os.environ.get("ONLY","").split(",") if x]
for f in ONLY or range(F0,F1+1):
    p=f"{out}/{f:04d}.png"
    if os.path.exists(p) and os.path.getsize(p)>1000: continue
    if time.time()-t0>LIMIT: left+=1; continue
    sc.frame_set(f); pose((f-1)//2*2/FPS,f-1)
    ang=max(speed[f],speed.get(f+1,0)); blur=ang>rad(1.1); r.use_motion_blur=blur; c.samples=(6 if not blur else 24) if PREV else (12 if not blur else 48)
    r.filepath=out+"/tmp.png"; t1=time.time(); bpy.ops.render.render(write_still=True); os.replace(out+"/tmp.png",p)
    print("FRAME",f,"blur" if blur else "",round(time.time()-t1,1),"s paw",getattr(pose,"paw",None),flush=True)
print("LEFT",left)
