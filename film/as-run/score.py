"""The score. Seven notes, one for each kind of sure; every rung of the ladder adds a voice."""
import numpy as np,wave,film
from scipy.signal import butter,sosfilt,fftconvolve
SR=48000; TOT=film.TOTAL; N=int(SR*(TOT+1)); S0={s['n']:s['t0'] for s in film.SHOTS}; rng=np.random.default_rng(7)
f=lambda m:440*2**((m-69)/12); mix=np.zeros((N,2),np.float32); wet=np.zeros((N,2),np.float32)
def put(x,t,g,pan=0,w=.4):
    i=int(t*SR); 
    if i>=N or i<0: return
    x=x[:N-i].astype(np.float32)*g; l,r=np.cos((pan+1)*np.pi/4),np.sin((pan+1)*np.pi/4); s=np.stack([x*l,x*r],1); mix[i:i+len(x)]+=s*(1-w*.4); wet[i:i+len(x)]+=s*w
C={}
def memo(fn):
    def g(*a): 
        k=(fn.__name__,)+a
        if k not in C: C[k]=fn(*a)
        return C[k]
    return g
def env(n,a,d): t=np.arange(n)/SR; return np.minimum(1,t/a)*np.exp(-t/d)
@memo
def pluck(m,d=1.4):
    n=int(SR*d*2.2); t=np.arange(n)/SR; w=2*np.pi*f(m)*t; return (np.sin(w)+.35*np.sin(2*w)*np.exp(-t*4)+.16*np.sin(3*w)*np.exp(-t*7)+.05*np.sin(5*w)*np.exp(-t*12))*env(n,.004,d*.5)
@memo
def bell(m,d=2.6):
    n=int(SR*d*2); t=np.arange(n)/SR; w=2*np.pi*f(m)*t; return (np.sin(w+.9*np.sin(3.5*w)*np.exp(-t*5))+.4*np.sin(2.0*w)*np.exp(-t*2))*env(n,.003,d*.45)
@memo
def pad(m,d):
    n=int(SR*(d+2.2)); t=np.arange(n)/SR; x=sum(((2*((f(m)*k_*t+ph)%1)-1)) for k_,ph in((1.0,0),(1.004,.3),(.9965,.7))); x=sosfilt(butter(2,min(1500,f(m)*3.2),fs=SR,output='sos'),x); a=np.minimum(1,t/1.6)*np.minimum(1,np.maximum(0,(d+2.2-t)/2.2)); return x*a*.33
@memo
def bass(m,d):
    n=int(SR*d); t=np.arange(n)/SR; w=2*np.pi*f(m)*t; return (np.sin(w)+.22*np.sin(2*w)+.08*np.sin(3*w))*np.minimum(1,t/.02)*np.exp(-t/1.6)*np.minimum(1,(d-t)/.1)
@memo
def kick():
    n=int(SR*.45); t=np.arange(n)/SR; return np.sin(2*np.pi*(46*t+34*.05*(1-np.exp(-t/.05))))*np.exp(-t/.13)
@memo
def tick():
    n=int(SR*.06); return sosfilt(butter(2,[5200,11000],'band',fs=SR,output='sos'),np.random.default_rng(3).standard_normal(n))*np.exp(-np.arange(n)/SR/.012)
@memo
def bow(m,d):
    n=int(SR*d); t=np.arange(n)/SR; w=2*np.pi*f(m)*t+.012*f(m)/5*np.sin(2*np.pi*5*t)*np.minimum(1,t/.8); x=sum(np.sin(k*w)/k**1.5 for k in range(1,9)); return x*np.minimum(1,t/.35)*np.minimum(1,np.maximum(0,(d-t)/.5))
BPM=75; B=60/BPM; BAR=4*B
CH=[(38,[62,65,69,76]),(34,[62,65,70,77]),(41,[60,65,69,76]),(36,[60,64,67,74]),(43,[58,62,65,70]),(34,[58,62,65,74]),(38,[57,62,65,72]),(45,[57,61,64,71])]
CM=[(38,[62,66,69,76]),(43,[59,62,66,74]),(35,[59,62,66,73]),(45,[57,61,64,71])]
SEVEN=[62,64,69,71,74,76,81]
end=S0['end_a']; fly=S0['fly_a']; st=[S0['grammar'],S0['meaning'],S0['solid'],S0['order_a'],S0['motion_a'],S0['solver_a'],S0['world_a'],S0['diagonal']]
quiet=[(S0['order_q'],S0['order_b']),(S0['floaters'],S0['fly_a']),(S0['heur'],end)]
def level(t):
    if t<S0['title']: return 0
    v=sum(t>=x for x in st[:7]); 
    for a,b in quiet:
        if a<=t<b: v=min(v,3)
    if t>=S0['sources']: v=1
    return v
nb=int(TOT/BAR)+1
for b in range(nb):
    t=b*BAR; L=level(t); maj=t>=end-2 or S0['title']<=t<S0['words']; r,c=(CM[b%4] if maj else CH[b%8]); 
    if t>TOT-9: r,c=CM[0]
    if t>TOT-4: break
    for i,m in enumerate(c): put(pad(m-(12 if i==0 else 0),BAR),t,.05 if t>S0['title'] else .035,(-.6,.6,-.25,.3)[i],.5)
    if t<S0['title']: put(bass(r,BAR),t,.10,0,.1); continue
    arp=[c[0],c[2],c[1],c[3],c[2],c[1],c[3],c[2]]
    if L>=1: [put(pluck(arp[k]),t+k*B/2,.060*(1 if k%4==0 else .7),-.35,.5) for k in(range(0,8,2) if L<4 else range(8))]
    if L>=2: [put(pluck(c[j]+12,1.),t+(k+.5)*B,.026,.5,.6) for k,j in((0,1),(1,3),(2,2),(3,0)) if (b+k)%3]
    if L>=3: put(bass(r,BAR*.98),t,.17,0,.05); put(bass(r,B),t+2.5*B,.10,0,.05)
    if L>=4: [put(pluck(arp[(k*3+b)%8]+12,.5),t+k*B/4,.018*(1.3 if k%4==2 else .8),.25*np.sin(k),.5) for k in range(16)]
    if L>=5 and b%2==0: put(bell(c[3]+12),t+B*1.5,.022,.6,.8); put(bell(c[1]+24),t+B*3.25,.014,-.6,.8)
    if L>=6: [put(kick(),t+k*B,.20 if k in(0,2) else .0,0,.05) for k in(0,2)]; [put(tick(),t+(k+.5)*B,.03,.3*(-1)**k,.2) for k in range(4)]
    if t>=fly and t<S0['heur'] and L>=6: put(kick(),t+3.5*B,.12,0,.05); [put(tick(),t+(k*.25)*B,.014,.4*(-1)**k,.2) for k in range(16)]
    if L>=7 and b%2==0: 
        for m,o,d in((c[2]-12,0,2.4),(c[3]-12,2.5,1.4),(c[1],4,2.6),(c[0],6.5,1.4)): put(bow(m,d*B+.4),t+o*B,.028,-.15,.6)
# the seven notes: title, each rung, the end
for i,m in enumerate(SEVEN): put(bell(m+12),S0['title']+1.6+i*.28,.07,(i-3)/5,.8); put(bell(m+12),end+1+i*.45,.07,(i-3)/5,.8)
for k in range(7):
    for i in range(k+1): put(bell(SEVEN[i]+12,1.8),st[k]+.3+i*.16,.045,(i-3)/5,.8)
# faults: a low second against the key. seven of them in the opening
low=lambda t,g:(put(pluck(39,2.),t,g,-.1,.6),put(pluck(51,2.),t,g*.5,.2,.6))
for i in range(7): low(S0['open_b']+1.6+i*.75,.07+.008*i)
for n,u in(('grammar',6.2),('meaning',9.2),('solid',8.6),('order_b',7.6),('order_b',36.5),('motion_a',16.2),('solver_a',16.5),('world_b',8.7),('swarm',32.1),('floaters',7.6),('crossing',11.1)): low(S0[n]+u,.12)
ir=rng.standard_normal((int(SR*3.2),2)).astype(np.float32)*np.exp(-np.arange(int(SR*3.2))/SR/.75)[:,None]; ir=sosfilt(butter(1,[250,5000],'band',fs=SR,output='sos'),ir,axis=0); ir/=np.sqrt((ir**2).sum(0))
out=mix+.55*np.stack([fftconvolve(wet[:,i],ir[:,i])[:N] for i in(0,1)],1)
tt=np.arange(N)/SR; out*=(np.minimum(1,tt/1.5)*np.clip((TOT-.3-tt)/4,0,1))[:,None]
out=sosfilt(butter(1,28,'high',fs=SR,output='sos'),out,axis=0); g=.80/np.percentile(np.abs(out),99.97); out=np.tanh(out*g*.9)/.9*.85; out=out[:int(TOT*SR)]
print('peak',np.abs(out).max(),'rms by minute',[round(float(20*np.log10(np.sqrt((out[i*60*SR:(i+1)*60*SR]**2).mean()))),1) for i in range(17)])
w=wave.open('out/score.wav','wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out*32767).astype('<i2').tobytes()); w.close()
