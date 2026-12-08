import numpy as np, wave, os
from scipy.signal import lfilter, butter
D=os.path.dirname(os.path.abspath(__file__))
SR=44100; DUR=63.0; N=int(SR*DUR)
L=np.zeros(N); R=np.zeros(N)
rng=np.random.default_rng(3)
def add(sig,t,gain=1.0,pan=0.0):
    i=int(t*SR); j=min(N,i+len(sig)); s=sig[:j-i]*gain
    L[i:j]+=s*(1-pan)*0.9+s*0.1; R[i:j]+=s*(1+pan)*0.9+s*0.1
def env(n,a=0.005,r=0.05):
    e=np.ones(n); na=max(1,int(a*SR)); nr=max(1,int(r*SR))
    e[:na]=np.linspace(0,1,na); e[-nr:]*=np.linspace(1,0,nr); return e
def lp(x,fc,order=2): b,a=butter(order,fc/(SR/2)); return lfilter(b,a,x)
def bp(x,lo,hi): b,a=butter(2,[lo/(SR/2),hi/(SR/2)],btype='band'); return lfilter(b,a,x)
def tt(d): return np.arange(int(d*SR))/SR
def mtof(m): return 440*2**((m-69)/12)
def marimba(f,d=0.6):
    t=tt(d); s=np.sin(2*np.pi*f*t)*np.exp(-t*6)+0.25*np.sin(2*np.pi*f*4*t)*np.exp(-t*25)+0.1*np.sin(2*np.pi*f*10*t)*np.exp(-t*60)
    return s*env(len(t),0.002,0.05)
def bass(f,d=0.5):
    t=tt(d); s=np.sin(2*np.pi*f*t)+0.3*np.sin(2*np.pi*2*f*t); return s*np.exp(-t*3)*env(len(t),0.01,0.08)

# ---------- music ----------
BPM=104; beat=60/BPM
prog_happy=[(48,[60,64,67]),(45,[57,60,64]),(41,[53,57,60]),(43,[55,59,62])]
prog_sad=[(45,[57,60,64]),(41,[53,57,60]),(48,[55,60,64]),(43,[55,59,62])]
mel_a=[72,74,76,79, 76,74,72,None, 69,72,74,76, 74,None,72,None]   # 8th-note feel on beats/2
mel_b=[79,81,79,76, 74,76,72,None, 72,74,76,74, 72,71,72,None]
def music(t0,t1,prog,mels,vol,octave=0,slow=1.0):
    b=beat*slow; t=t0; bar=0
    while t<t1-0.01:
        root,ch=prog[bar%4]
        add(bass(mtof(root+octave),b*1.8),t,0.32*vol)
        for k in range(4):
            if t+k*b<t1: add(marimba(mtof(ch[k%3]+octave),0.4),t+k*b+b/2,0.10*vol,pan=-0.3)
        mel=mels[bar%len(mels)]
        for k in range(8):
            n=mel[(k+ (bar%2)*8)%16]
            if n is not None and t+k*b/2<t1: add(marimba(mtof(n+octave),0.55),t+k*b/2,0.22*vol,pan=0.25)
        t+=4*b; bar+=1
music(0.0,21.4,prog_happy,[mel_a,mel_b],1.0)
music(21.4,28.0,prog_happy,[mel_b],0.7,octave=-5)          # funny, lower
music(28.0,50.0,prog_happy,[mel_a,mel_b],0.65,octave=-12)  # sneaky low version
music(50.0,57.0,prog_sad,[mel_a],0.7,slow=1.35)
music(57.0,62.5,prog_happy,[mel_b],1.0)

# ---------- sfx ----------
def fart(d,f0=85,strength=1.0,rise=0.0):
    t=tt(d); f=f0*(1+rise*t/d)+12*np.sin(2*np.pi*7*t)+8*rng.standard_normal(len(t)).cumsum()/np.sqrt(len(t))*30
    ph=2*np.pi*np.cumsum(f)/SR
    saw=2*((ph/(2*np.pi))%1)-1
    flap=0.6+0.4*np.sign(np.sin(2*np.pi*(f*0.5)*t))
    s=lp(saw*flap,900)+0.25*lp(rng.standard_normal(len(t)),600)
    e=env(len(t),0.02,min(0.15,d/3))*(1-0.4*t/d)
    return np.tanh(s*e*2.0)*strength*0.55
def chirp(f0,f1,d,shape='sin'):
    t=tt(d); f=np.linspace(f0,f1,len(t)); ph=2*np.pi*np.cumsum(f)/SR
    return np.sin(ph)*env(len(t),0.003,d*0.6)
def pop(): return chirp(420,980,0.09)*0.5
def gulp(): return chirp(320,110,0.18)*np.exp(-tt(0.18)*6)*0.9
def whoosh(d=0.8):
    n=rng.standard_normal(int(d*SR)); out=np.zeros_like(n); seg=1024
    for i in range(0,len(n),seg):
        fc=300+2500*np.sin(np.pi*i/len(n)); out[i:i+seg]=bp(n[max(0,i-2048):i+seg],fc*0.7,fc*1.3)[-len(n[i:i+seg]):]
    return out*np.sin(np.linspace(0,np.pi,len(n)))*0.6
def boing(d=0.7):
    t=tt(d); f=110+220*(1-np.exp(-t*8))+40*np.sin(2*np.pi*9*t)*np.exp(-t*3)
    return np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*3.5)*0.7
def zap(d=2.1):
    t=tt(d); sq=np.sign(np.sin(2*np.pi*(90+30*np.sin(2*np.pi*13*t))*t))*0.25
    crack=(rng.random(len(t))<0.004).astype(float); crack=lp(np.convolve(crack,rng.standard_normal(300),'same'),5000)
    return np.tanh((sq+crack*2)*env(len(t),0.01,0.2))*0.45
def chime():
    out=np.zeros(int(1.2*SR))
    for i,m in enumerate([72,76,79,84]):
        s=marimba(mtof(m),0.8); k=int(i*0.09*SR); out[k:k+len(s)]+=s[:len(out)-k]
    return out*0.5
def wahwah():
    out=np.zeros(int(2.6*SR))
    for i,m in enumerate([58,57,56,55]):
        d=0.5 if i<3 else 1.1; t=tt(d)
        f=mtof(m)*(1+0.012*np.sin(2*np.pi*5*t)*(i==3))
        ph=2*np.pi*np.cumsum(np.full(len(t),1.0)*f)/SR; saw=2*((ph/(2*np.pi))%1)-1
        s=lp(saw,900)*env(len(t),0.03,0.1); k=int(i*0.52*SR); out[k:k+len(s)]+=s[:len(out)-k]
    return out*0.35
def impact():
    t=tt(0.4); return (np.sin(2*np.pi*70*t)*np.exp(-t*10)+0.3*lp(rng.standard_normal(len(t)),2000)*np.exp(-t*20))*0.8
def sniff():
    out=np.zeros(int(0.8*SR))
    for k in (0,0.3):
        n=bp(rng.standard_normal(int(0.15*SR)),2000,6000)*np.sin(np.linspace(0,np.pi,int(0.15*SR)))*0.25; i=int(k*SR); out[i:i+len(n)]+=n
    return out

add(chime(),0.3)
for t0 in (4.6,7.3,9.9,12.3): add(pop(),t0,0.8)
add(boing(),14.6,0.9)
add(gulp(),18.9); add(gulp(),19.35)
add(impact(),21.8,0.5)
for (ft,st) in [(22.0,1.3),(23.6,0.6),(24.4,0.5),(24.8,0.5),(26.3,1.0)]:
    add(fart(0.35+0.7*st,f0=80+20*(1.3-st),strength=0.8+0.3*st,rise=0.2),ft)
add(fart(0.6,f0=170,strength=0.55,rise=0.5),30.8); add(fart(0.6,f0=160,strength=0.55,rise=0.5),35.5)
add(fart(0.9,f0=120,strength=0.75,rise=0.3),44.6)
add(sniff(),37.0,1.0)
add(impact(),38.7,0.7); add(whoosh(1.0),39.0,0.9,pan=-0.5)
add(zap(),45.7,0.9)
add(whoosh(1.0),48.0,0.8,pan=0.5)
add(wahwah(),50.6,1.0)
add(chime(),57.2,1.0)
for k in range(5): add(pop(),57.6+k*0.25,0.5)
for k in range(12): add(chirp(600,1200,0.05)*0.15, float(rng.uniform(1,60)))

m=np.stack([L,R],1)
m/= max(1e-6,np.abs(m).max())/0.89
fade=np.ones(N); nf=int(0.6*SR); fade[-nf:]=np.linspace(1,0,nf); m*=fade[:,None]
with wave.open(f'{D}/audio.wav','wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((m*32767).astype(np.int16).tobytes())
print('ok')
