import numpy as np, show
ts=np.arange(0,33.0001,1/30)
C=[show.camera(t) for t in ts]
P=np.array([c[0] for c in C]); G=np.array([c[1] for c in C])
v=np.linalg.norm(np.diff(P,axis=0),axis=1)*30; a=np.abs(np.diff(v))*30
f=G-P; f/=np.linalg.norm(f,axis=1,keepdims=True)
w=np.degrees(np.arccos(np.clip((f[1:]*f[:-1]).sum(1),-1,1)))*30
hd=np.array([np.linalg.norm(show.hero_pos(t)-p) for t,p in zip(ts,P)])
for t0 in range(0,33):
    s=slice(t0*30,t0*30+30)
    print(t0,'v %.1f..%.1f m/s  amax %.0f  turn max %.0f deg/s  hero dist %.1f'%(v[s].min(),v[s].max(),a[s].max(),w[s].max(),hd[t0*30]))
mn=[]
for t in ts[::2]:
    p,ea,eb=show._raw(t); d=np.linalg.norm(p-show.camera(t)[0],axis=1); d[0]=9; d[ea<=0]=9
    mn.append(d.min())
mn=np.array(mn); print('closest raw approach to lens %.2f at %.2f; frames under 1 m: %d'%(mn.min(), ts[::2][mn.argmin()], (mn<1).sum()))
