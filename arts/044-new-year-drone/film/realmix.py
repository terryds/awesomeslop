"""'Really there' sound for the drone film: real public-domain recordings on the picture's clock (score.py / show.SHELLS)."""
import sys,wave,numpy as np
import music as M
from scipy.signal import butter,sosfiltfilt,fftconvolve,find_peaks,resample_poly
SR=44100;D=33.0;N=int(SR*D);R='/home/exedev/scratch/044-sound/' if len(sys.argv)<3 else sys.argv[2]
rng=np.random.default_rng(7)
def load(f,a=0,b=None):
    w=wave.open(R+f);w.setpos(int(a*SR));n=w.getnframes()-int(a*SR) if b is None else int((b-a)*SR)
    return np.frombuffer(w.readframes(n),'<i2').reshape(-1,2).T/32768
def flt(x,lo,hi):
    return sosfiltfilt(butter(2,[lo,hi],'band',fs=SR,output='sos'),x,axis=-1)
def env(*p): return np.interp(np.arange(N)/SR,[q[0] for q in p],[q[1] for q in p])
rms=lambda x:np.sqrt((x**2).mean())+1e-9
def add(o,x,t,g=1.):
    i=int(t*SR);n=min(x.shape[1],N-i)
    if n>0:o[:,i:i+n]+=g*x[:,:n]
ir=rng.normal(size=(2,int(1.6*SR)))*np.exp(-np.arange(int(1.6*SR))/(.35*SR));ir=flt(ir,150,4000);ir/=np.sqrt((ir**2).sum(1,keepdims=True))
wet=lambda x:np.stack([fftconvolve(c,i)[:x.shape[1]] for c,i in zip(x,ir)])
S={}
# 1 the real midnight: a balcony in Colchester; its midnight (92 s) is the picture's 16.0
c=load('aporee_42478_48444__0.wav',76,109);c=flt(c,70,9000)
pre,post=rms(c[:,:15*SR]),rms(c[:,18*SR:28*SR])
S['night']=c/pre*.016*env((0,0),(.8,.35),(5,.7),(12,1),(15.3,1),(15.55,.05),(15.95,.05),(16,0),(33,0))
S['midnight']=c/post*.075*env((0,0),(15.97,0),(16.03,.9),(18,1),(26,1),(28.5,.7),(31.2,.05),(32,0),(33,0))
# 2 a cheer going up, far below
ch=load('custom-crowd-cheering-applause-sound-effect-1__0.wav');ch=flt(ch,250,3200);ch=ch*.5+wet(ch)*.8;ch=ch/rms(ch)
q=np.zeros((2,N));add(q,ch,16.05);S["cheer"]=q*.038*env((0,0),(16.05,0),(16.7,1),(20,.8),(22,1),(24,.6),(27,.25),(30,0),(33,0))
# 3 real bangs, one per shell in the picture, a little late like sound is
L=load('aporee_51775_59140__0.wav');m=np.abs(flt(L.mean(0),50,2500));h=441
e=m[:len(m)//h*h].reshape(-1,h).max(1);pk,_=find_peaks(e,distance=60,prominence=np.percentile(e,97)*.6)
pk=sorted(pk,key=lambda p:-(e[p]/(np.median(e[max(0,p-40):p-4])+1e-3)))[:14]
bang=[]
for p in pk:
    a=max(p*h-int(.02*SR),0);y=L[:,a:a+int(1.7*SR)].copy();k=np.arange(y.shape[1])/SR
    y*=np.clip(k/.004,0,1)*np.exp(-np.maximum(k-.25,0)/.45);bang.append(y/np.abs(y).max())
print('bangs',len(bang),[round(p*h/SR,1) for p in pk])
b=np.zeros((2,N));ts=np.array([s[0] for s in M.SHELLS])
for i,(t,x,sp,kind) in enumerate(M.SHELLS):
    if not 0<=t<31: continue
    size=min(max((sp-30)/65,0),1);near=(abs(ts-t)<.6).sum();y=bang[int(rng.integers(len(bang)))]
    r=2**rng.uniform(-.25-.35*size,.1);idx=np.arange(0,y.shape[1]-1,r);y=np.stack([np.interp(idx,np.arange(y.shape[1]),z) for z in y])
    pan=.5+x/300*.8;y=y*np.array([[np.cos(pan*np.pi/2)],[np.sin(pan*np.pi/2)]])*1.4
    add(b,y,t+.22+.12*rng.random(),(.45+.75*size)*near**-.35)
S['bangs']=(b*.8+wet(b)*.35)*env((0,1),(28,1),(30.5,.1),(31.5,0),(33,0))
# 4 propellers: near, then lost in the swarm, back at the end; cut dead at T_OFF
t=np.arange(N)/SR;sp=np.clip((t-.45)/1.1,0,1)**.6;prop=np.zeros((2,N))
for j,(d,ph) in enumerate(((1,0),(1.017,2),(.991,4),(1.031,1))):
    # a real motor never holds its speed: each one hunts a little on its own (slow noise), and the blades chop the air
    dr=np.interp(t,np.arange(0,D+.26,.25),np.cumsum(rng.normal(0,.004,int(D/.25)+2)));dr-=np.linspace(dr[0],dr[-1],N)
    fl=np.interp(t,np.arange(0,D+.06,.05),rng.normal(0,1,int(D/.05)+2))
    f=(35+75*sp)*d*(1+dr+.006*np.sin(2*np.pi*(.6+.17*j)*t+ph)+.002*fl);w=2*np.pi*np.cumsum(f)/SR
    tone=sum(a*np.sin(k*w+ph*k) for k,a in((1,.3),(2,1),(3,.25),(4,.45),(6,.2),(8,.08)))*(1+.25*fl)
    air=flt(rng.normal(size=N),400,6500)*(.5+.5*np.clip(np.sin(2*w),-.2,1))*(1+.3*fl);y=tone*.2+air*1.15;pan=.25+.17*j
    prop+=y*np.array([[np.cos(pan*np.pi/2)],[np.sin(pan*np.pi/2)]])
S['prop']=prop/rms(prop)*.05*env((0,0),(.45,0),(1.5,1),(4,.8),(7,.45),(11,.3),(14,.1),(15.5,0),(28.3,0),(30,.75),(31.96,.75),(31.99,0),(33,0))
# 5 drones going past the ears, with Doppler and pan
fly=np.zeros((2,N))
import show
PASS=show.passes();print('passes',[(round(a,2),round(b,2),round(c)) for a,b,c,_ in PASS])
for T,side,vp,dn in PASS:
    # a drone that really goes past the lens in the picture: on its side, at its speed, as near as it comes
    n=int(1.6*SR);k=np.arange(n)/SR-.8;v=float(np.clip(vp,9,30));z=max(dn,.9)*1.8;r=np.sqrt((v*k)**2+z*z)
    if abs(side)<.25: side=.3*rng.choice([-1,1])
    jit=np.interp(k,np.linspace(-.8,.8,33),rng.normal(0,.006,33))
    f=rng.uniform(150,215)*(1-np.gradient(r,1/SR)/343)*(1+jit);w=2*np.pi*np.cumsum(f)/SR
    y=(sum(a*np.sin(q*w) for q,a in((1,1),(2,.6),(3,.25),(4,.25),(6,.08)))*.2+flt(rng.normal(size=n),350,7000)*(.6+.4*np.clip(np.sin(2*w),-.2,1))*1.3)*(z/r)**1.5/z*np.hanning(n)**.3
    p=.5+np.clip(.42*side+.12*np.sign(side)*np.clip(v*k/6,-1,1),-.48,.48);add(fly,y*np.stack([np.cos(p*np.pi/2),np.sin(p*np.pi/2)]),T-.8,.32)
S['fly']=fly*env((0,1),(15.2,1),(15.6,0),(33,0))
# wind
wi=flt(rng.normal(size=(2,N)),90,700);S['wind']=wi/rms(wi)*.02*env((0,.25),(4,.5),(8,.8),(13,1.6),(15.4,1.8),(15.6,.1),(16.2,.3),(30,.3),(32,.25),(33,.25))
# 6 somebody's old piano: one verse of Auld Lang Syne, 16.6 -> 32
P=load('quietpiano.wav',0,15.6).mean(0);k=np.arange(len(P))/SR
wob=.0016*np.sin(2*np.pi*.55*k)+.0004*np.sin(2*np.pi*5.3*k);P=np.interp(k+wob,k,P)
P=flt(P,140,4200);P=np.stack([P,np.roll(P,int(.009*SR))]);P=P/rms(P);P=P*.8+wet(P)*.4
q=np.zeros((2,N));add(q,P,16.5);S['piano']=q*(.055 if len(sys.argv)<2 or sys.argv[1]!='nopiano' else 0)*env((0,1),(31,1),(32,.0),(33,0))
cl=np.zeros((2,N));M.put(cl,M.relay(rng),M.T_SNAP,.4,.5);M.put(cl,M.relay(rng,2100.),M.T_OFF,.35,.5);S['click']=cl
mix=sum(S.values());mix=np.tanh(mix*1.5)/1.5
g=.72/np.abs(mix).max();print('gain',round(g,2));mix*=min(g,1.8)
print('bang peak',np.abs(S['bangs']).max().round(2));L_=20*np.log10(np.abs(mix).max());print('peak dB',round(L_,1))
for k,v in S.items(): print(k.ljust(9),[int(20*np.log10(rms(v[:,a*SR:(a+3)*SR]))) if rms(v[:,a*SR:(a+3)*SR])>1e-4 else '.' for a in range(0,33,3)])
print('MIX'.ljust(9),[int(20*np.log10(rms(mix[:,a*SR:(a+3)*SR]))) for a in range(0,33,3)])
w=wave.open('/home/exedev/scratch/044-work/realmix.wav','wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes((mix.T*32767).astype('<i2').tobytes())
