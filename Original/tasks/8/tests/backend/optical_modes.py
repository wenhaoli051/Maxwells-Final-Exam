"""Independent full-vector mode bank for arbitrary declared uniform cross-section polygons."""
import numpy as np
import ngsolve as ng
from common import mesh_section,eps_material

def modes(regions,half,step,wavelength,samples,centers=()):
 allp=np.array([p for r in regions for p in r['polygon_yz_um']]);ln=np.array([p for r in regions if r['material']=='lithium_niobate'for p in r['polygon_yz_um']]);bottom=min(-2.15,float(ln[:,1].min())-.7);top=max(1.48,float(ln[:,1].max())+.7)
 # The declared oxide bottom is the substrate computational cut, not an air gap.
 probe_y=np.linspace(-half+1e-6,half-1e-6,9)
 from common import material_at
 minimum=min(p[1]for r in regions for p in r['polygon_yz_um'])
 if minimum>bottom and all(material_at((float(y),minimum+1e-6),regions)=='oxide'for y in probe_y):
  regions=[{'id':'substrate_continuation','material':'oxide','polygon_yz_um':[[-half,bottom],[half,bottom],[half,minimum],[-half,minimum]]},*regions]
 mesh=mesh_section(regions,(-half,half,bottom,top),step)
 xy=ng.HCurl(mesh,order=1,complex=True,dirichlet='wall');scalar=ng.H1(mesh,order=2,complex=True,dirichlet='wall');V=ng.FESpace([xy,scalar]);(Et,u),(Vt,v)=V.TnT();k0=2*np.pi/wavelength;eps=eps_material(wavelength)
 ex=mesh.MaterialCF({k:e[0]for k,e in eps.items()});ey=mesh.MaterialCF({k:e[1]for k,e in eps.items()});ez=mesh.MaterialCF({k:e[2]for k,e in eps.items()})
 A=ng.BilinearForm((k0*k0*(ey*Et[0]*Vt[0]+ez*Et[1]*Vt[1])-ng.curl(Et)*ng.curl(Vt))*ng.dx)
 ga=ng.grad(u)-Et;gb=ng.grad(v)-Vt;B=ng.BilinearForm((ga[0]*gb[0]+ga[1]*gb[1]-k0*k0*ex*u*v)*ng.dx)
 states=ng.GridFunction(V,multidim=8);current=ng.GridFunction(V);active=np.asarray(list(V.FreeDofs()),bool);rows=[];fields=[];accepted=[]
 with ng.TaskManager():
  A.Assemble();B.Assemble()
  shifts=sorted(set([1.55,1.77,1.99,2.14,*[b/k0 for b in centers]]))
  for center in shifts:
   eigen=ng.ArnoldiSolver(A.mat,B.mat,V.FreeDofs(),list(states.vecs),shift=(center*k0)**2)
   for n,i,lam in sorted((float(np.sqrt(complex(x)).real/k0),i,x)for i,x in enumerate(eigen)if abs(complex(x).imag)<1e-5 and complex(x).real>0):
    if not 1.444<n<max(eps['lithium_niobate'])**.5 or any(abs(n-u)<2e-6 for u in accepted):continue
    current.vec.data=states.vecs[i];beta=k0*n;Et0,u0=current.components;du=ng.grad(u0);E=[1j*beta*u0,Et0[0],Et0[1]];H=[-1j*ng.curl(Et0)/k0,(beta/k0)*(du[1]-Et0[1]),(beta/k0)*(Et0[0]-du[0])]
    power=.5*ng.Integrate(E[1]*ng.Conj(H[2])-E[2]*ng.Conj(H[1]),mesh).real
    if not np.isfinite(power)or power<=0:continue
    residual=A.CreateVector() if hasattr(A,'CreateVector')else current.vec.CreateVector();av=current.vec.CreateVector();bv=current.vec.CreateVector();av.data=A.mat*current.vec;bv.data=B.mat*current.vec
    err=float(np.linalg.norm((av.FV().NumPy()-complex(lam)*bv.FV().NumPy())[active])/max(np.linalg.norm(av.FV().NumPy()[active])+abs(complex(lam))*np.linalg.norm(bv.FV().NumPy()[active]),1e-35))
    if err>1e-7:continue
    arrays={}
    for key,(y,z)in samples.items():
     yy,zz=np.meshgrid(y,z,indexing='ij');grid=mesh(yy.ravel(),zz.ravel());raw=np.stack([np.asarray(c(grid)).reshape(yy.shape)for c in(*E,*H)])/np.sqrt(power)
     if not np.isfinite(raw).all():raise ValueError('mode sampling nonfinite')
     arrays[key]=raw
    accepted.append(n);rows.append({'effective_index':n,'beta_rad_per_um':beta,'solver_residual':err,'forward_power_normalization':1.});fields.append(arrays)
 order=np.argsort([-r['beta_rad_per_um']for r in rows]);return {'records':[rows[i]for i in order],'ndof':V.ndof,'elements':mesh.ne,'mesh_maxh':step,'halfwidth':half},[fields[i]for i in order]

def choose(bank,fields,targets,previous=None,key='overlap_grid'):
 from itertools import permutations
 if len(bank['records'])<len(targets):raise ValueError('fewer distinct independently resolved guided modes than chosen families')
 if previous is None:
  score=lambda pair:sum(abs(bank['records'][j]['beta_rad_per_um']-b)for j,b in zip(pair,targets))
 else:
  def score(pair):
   return -sum(abs(np.vdot(p,fields[j][key]))**2/max(np.vdot(p,p).real*np.vdot(fields[j][key],fields[j][key]).real,1e-35)for p,j in zip(previous,pair))
 picks=min(permutations(range(len(fields)),len(targets)),key=score)
 return [(bank['records'][i],fields[i])for i in picks]
