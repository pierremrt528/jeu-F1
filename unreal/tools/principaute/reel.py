"""Circuit de Principauté : vrai tracé (reel_mc.json, lon/lat) -> points.json, à la place de design.py/points.py.
Rayon mini 14 m (braquage de la voiture), altitudes et murs repris du tracé dessiné (repères de virage),
placé au mieux sur l'ancien tracé pour garder le port et le décor (deco.py)."""
import json, math, numpy as np
from design import trace
KMAX=1/15.0          # rayon mini 15 m sur l'axe (le ré-échantillonnage du jeu l'arrondit à ~14)
SRC=json.load(open('reel_mc.json'))
ll=np.array(SRC['lonlat']); lat0=math.radians(ll[0,1])
mlat=111132.95-559.85*math.cos(2*lat0); mlon=111412.84*math.cos(lat0)-93.5*math.cos(3*lat0)
P=np.c_[-(ll[:,0]-ll[0,0])*mlon,(ll[:,1]-ll[0,1])*mlat]      # x = -est, z = nord
if np.allclose(P[0],P[-1]): P=P[:-1]
def catmull(P,step=1.0):
    n=len(P); out=[]
    for i in range(n):
        p0,p1,p2,p3=P[(i-1)%n],P[i],P[(i+1)%n],P[(i+2)%n]
        tj=lambda ti,a,b: ti+max(1e-6,np.linalg.norm(b-a))**0.5
        t0=0;t1=tj(t0,p0,p1);t2=tj(t1,p1,p2);t3=tj(t2,p2,p3)
        for t in np.linspace(t1,t2,max(2,int(np.linalg.norm(p2-p1)/0.25)),endpoint=False):
            A1=(t1-t)/(t1-t0)*p0+(t-t0)/(t1-t0)*p1; A2=(t2-t)/(t2-t1)*p1+(t-t1)/(t2-t1)*p2; A3=(t3-t)/(t3-t2)*p2+(t-t2)/(t3-t2)*p3
            B1=(t2-t)/(t2-t0)*A1+(t-t0)/(t2-t0)*A2; B2=(t3-t)/(t3-t1)*A2+(t-t1)/(t3-t1)*A3
            out.append((t2-t)/(t2-t1)*B1+(t-t1)/(t2-t1)*B2)
    Q=np.vstack([out,out[:1]]); d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(Q,axis=0),axis=1))]
    s=np.arange(0,d[-1],step)
    return np.c_[np.interp(s,d,Q[:,0]),np.interp(s,d,Q[:,1])]
Q=catmull(P); n=len(Q)
# courbure (rad/m), lissée puis bornée : l'excès d'un virage trop serré est étalé sur ses voisins (même angle total)
d=np.roll(Q,-1,0)-Q; h=np.arctan2(d[:,0],d[:,1])
k=(np.roll(h,-1)-h+math.pi)%(2*math.pi)-math.pi
g=np.exp(-0.5*(np.arange(-9,10)/3.0)**2); g/=g.sum()
k=np.real(np.fft.ifft(np.fft.fft(k)*np.fft.fft(np.r_[g[9:],np.zeros(n-19),g[:9]])))
for it in range(20000):
    ex=np.sign(k)*np.maximum(0,np.abs(k)-KMAX)
    if np.abs(ex).max()<1e-6: break
    k-=ex; k+=0.5*(np.roll(ex,1)+np.roll(ex,-1))
hh=h[0]+np.r_[0,np.cumsum(k)[:-1]]
X=np.cumsum(np.r_[0,np.sin(hh[:-1]+k[:-1]/2)]); Z=np.cumsum(np.r_[0,np.cos(hh[:-1]+k[:-1]/2)])
ex_=X[-1]+math.sin(hh[-1])-X[0]; ez_=Z[-1]+math.cos(hh[-1])-Z[0]
f=np.arange(n)/n; X-=ex_*f; Z-=ez_*f
print('fermeture corrigée',round(ex_,2),round(ez_,2),'tour',round(math.degrees(k.sum()),1))
SC=SRC['length']/n; X*=SC; Z*=SC; L=n*SC
# repères (début de chaque segment du tracé dessiné), en m sur le vrai tracé (avant mise à l'échelle)
RAW={'Casino':3295,'Mirabeau':214,'Épingle':348,'Mirabeau bas':430,'Portier':515,'Tunnel':676,'Chicane':1188,'Quai':1267,
     'Tabac':1472,'Piscine':1624,'Piscine 2':1791,'Rascasse':1998,'Noghès':2077,'Sainte-Dévote':2627,'Beau Rivage':2740,'Massenet':3102}
LINE=2417          # ligne d'arrivée : 210 m avant Sainte-Dévote
O=(LINE-100)%n     # origine = 100 m avant la ligne (comme le tracé dessiné)
roll=lambda a: np.roll(a,-O)
X,Z,K=roll(X),roll(Z),roll(k)
mk={nm:((v-O)%n)*SC for nm,v in RAW.items()}; mk['ligne']=0.0
# ancien tracé : abscisse de chaque repère, altitude et murs par segment
seg=[tuple(q) for q in json.load(open('seg.json'))]
p,_=trace(seg,0.5); Lo=p[-1][2]; st={}
for q in p: st.setdefault(q[3],q[2])
old={seg[i][6]:st[i] for i in st if seg[i][6]}
names=sorted(mk,key=lambda a:mk[a])
def to_old(s):
    for a,b in zip(names,names[1:]+names[:1]):
        sa,sb=mk[a],mk[b]+(L if mk[b]<=mk[a] else 0); oa,ob=old[a],old[b]+(Lo if old[b]<=old[a] else 0)
        if sa<=s<sb or sa<=s+L<sb:
            ss=s if s>=sa else s+L; return (oa+(ob-oa)*(ss-sa)/(sb-sa))%Lo
    return 0.0
segat=[0]*int(Lo*2+2)
for q in p: segat[int(q[2]*2)]=q[3]
for i in range(1,len(segat)):
    if segat[i]==0 and segat[i-1]: segat[i]=segat[i-1]
amarks=sorted((st[i],seg[i][3]) for i in st)+[(Lo,seg[0][3])]
def alt_old(s):
    for a,b in zip(amarks,amarks[1:]):
        if a[0]<=s<=b[0]: return a[1]+(b[1]-a[1])*(s-a[0])/max(1e-6,b[0]-a[0])
    return amarks[-1][1]
HALF=5.0
A=[];WLr=[];WRr=[]
for i in range(n):
    so=to_old(i*SC); sg=seg[segat[min(len(segat)-1,int(so*2))]]
    A.append(alt_old(so)); WLr.append(HALF+1.75+sg[4]); WRr.append(HALF+1.75+sg[5])
def sm(a,r):
    a=np.array(a); return np.real(np.fft.ifft(np.fft.fft(a)*np.fft.fft(np.r_[np.ones(r+1),np.zeros(len(a)-2*r-1),np.ones(r)]/(2*r+1))))
A=sm(sm(A,12),12); WLs=sm(WLr,8); WRs=sm(WRr,8); WLr=np.array(WLr); WRr=np.array(WRr)
WLs=np.where(WLr>WLs,np.maximum(WLs,np.minimum(WLr,WLs+3)),WLs); WRs=np.where(WRr>WRs,np.maximum(WRs,np.minimum(WRr,WRs+3)),WRs)
# placement : rotation + translation au plus près de l'ancien tracé (même repères), pour garder le port du décor
op=[];
for s in np.arange(0,L,4.0):
    so=to_old(s); q=p[min(len(p)-1,int(so*2))]; op.append((q[0],q[1]))
op=np.array(op); np_=np.c_[X[::int(round(4.0/SC))][:len(op)],Z[::int(round(4.0/SC))][:len(op)]]
m=min(len(op),len(np_)); op,np_=op[:m],np_[:m]
ca,cb=op.mean(0),np_.mean(0); H=(np_-cb).T@(op-ca); U,S_,Vt=np.linalg.svd(H); Rm=(U@Vt).T
if np.linalg.det(Rm)<0: Vt[1]*=-1; Rm=(U@Vt).T
fit=(Rm@(np_-cb).T).T+ca; print('écart moyen avec le tracé dessiné',round(float(np.sqrt(((fit-op)**2).sum(1).mean())),1),'m, rotation',round(math.degrees(math.atan2(Rm[1,0],Rm[0,0])),1))
XY=(Rm@(np.c_[X,Z]-cb).T).T+ca; X,Z=XY[:,0],XY[:,1]
pts=[]; s=0.0
while s<L-1.5:
    i=int(s/SC)%n; rr=1/max(1e-4,np.abs(K[[(i+j)%n for j in range(-6,7)]]).max())
    pts.append([round(float(X[i]),1),round(float(Z[i]),1),round(float(A[i]),2),round(float(WLs[i]),1),round(float(WRs[i]),1)])
    s+=max(2.5,min(8.0,rr*0.28))
at=lambda s:[round(float(X[int(s/SC)%n]),1),round(float(Z[int(s/SC)%n]),1)]
info={'start':at(100.0),'marks':{nm:at(v) for nm,v in mk.items()},'tunnel':[at(mk['Tunnel']+40),at(mk['Chicane']-190)],'len':round(L,1),'reel':SRC['source']}
json.dump({'points':pts,**info},open('points.json','w'))
print(len(pts),'points, long',round(L),'départ',info['start'],'tunnel',info['tunnel'],'alt',round(A.min(),1),round(A.max(),1),'rayon mini',round(1/np.abs(K).max(),1))
