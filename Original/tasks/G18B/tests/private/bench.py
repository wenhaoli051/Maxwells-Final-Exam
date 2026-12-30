"""Three independent laboratory links. No processor is synthesized here."""
from pathlib import Path
import numpy as np,itertools
root=Path(__file__).resolve().parent
pub=root.parent/'public'
pub.mkdir(exist_ok=True)
rng=np.random.default_rng(1986759)
def unitary():
    x=rng.normal(size=(4,4))+1j*rng.normal(size=(4,4))
    u,t=np.linalg.qr(x)
    return u@np.diag(np.sign(t.diagonal()))
P=list(np.eye(4,dtype=complex))
for i,j in itertools.combinations(range(4),2):
    for a in (1,1j):P.append((P[i]+a*P[j])/np.sqrt(2))
P=np.stack(P)
x=np.linspace(-1.,1.,17)
data=[];coeff=[];fac=[]
for _ in range(3):
    S,V=unitary(),unitary()
    A=np.stack([np.array([-.135,-.045,.045,.135])+rng.uniform(-.008,.008,4),
                rng.uniform(-.015,.015,4),rng.permutation([-5.8,-1.6,1.7,5.7])+rng.uniform(-.45,.45,4),
                rng.uniform(-1.5,1.5,4)],1)
    A-=A.mean(0)
    a,b,t,d=A.T
    z=x[:,None]
    D=np.exp(a+b*z+1j*z*(t+z*d/2))
    X=(S*D[:,None,:])@V.conj().T
    I=abs(P.conj()@X@P.T)**2
    data.append(I+1.5e-6*rng.standard_normal(I.shape))
    coeff.append(A);fac.append([S,V])
np.savez(pub/'bench.npz',states=P,x=x,power=data)
np.savez(root/'truth.npz',coeff=coeff,basis=fac)
