"""Independent anisotropic elastic solves on explicit material polygons."""
import argparse,json,time
from pathlib import Path
import numpy as np
import ngsolve as ng
from common import M,sha,save,mesh_section,material_at,split_edges,lead

def strain(u,q):
 ux,uy,uz=u;dx,dy,dz=ng.grad(ux),ng.grad(uy),ng.grad(uz)
 return(dx[1],1j*q*uy,dz[0],1j*q*uz+dy[0],dz[1]+dx[0],dy[1]+1j*q*ux)
def sample(mesh,cf,coords):return np.asarray([complex(cf(mesh(float(y),float(z))))for y,z in coords])
def solve(d,q,step,out):
 ac=d['acoustic'];regions=ac['cross_section_regions'];ln=[r for r in regions if r['material']=='lithium_niobate'];top=max(p[1]for r in ln for p in r['polygon_yz_um']);box=(-3.4,3.4,-2.,top)
 drive=np.asarray(ac['driven_boundary_segment_yz_um']);mesh=mesh_section(regions,box,step,True,drive)
 space=ng.H1(mesh,order=2,complex=True,dirichlet='fixed');V=ng.FESpace([space]*3);u,v=V.TnT();a,b=strain(u,q),strain(v,q)
 force=ng.LinearForm(V);force+=ac['traction_GPa']*ng.Conj(v[0])*ng.ds(definedon=mesh.Boundaries('drive'))
 op=ng.BilinearForm(V);omega=2*np.pi*ac['frequency_GHz'];density=sum(i*ng.Conj(j)for i,j in zip(u,v))
 for key in ('lithium_niobate','oxide'):
  C=np.asarray(M[key]['stiffness_crystal_GPa']if key=='lithium_niobate'else M[key]['stiffness_GPa']);rho=M[key]['density']
  contraction=sum(C[i,j]*a[j]*ng.Conj(b[i])for i,j in zip(*np.nonzero(C)))
  op+=(contraction-omega**2*(1+1j/110)*rho*density)*ng.dx(definedon=mesh.Materials(key))
 state=ng.GridFunction(V)
 with ng.TaskManager():op.Assemble();force.Assemble();state.vec.data=op.mat.Inverse(V.FreeDofs(),inverse='umfpack')*force.vec
 work=ng.Integrate(ac['traction_GPa']*ng.Conj(state.components[0]),mesh,ng.BND,definedon=mesh.Boundaries('drive'))
 mass=sum(M[k]['density']*ng.Integrate(sum(t*ng.Conj(t)for t in state.components),mesh,definedon=mesh.Materials(k)).real for k in ('lithium_niobate','oxide'))
 power=-.5*omega*work.imag;loss=.5*omega**3*mass/110
 residual=force.vec.CreateVector();residual.data=force.vec-op.mat*state.vec;free=np.asarray(list(V.FreeDofs()),bool)
 # General declared-section volume, without an old ridge/parity/mask assumption.
 y=np.linspace(box[0]+5e-5,box[1]-5e-5,201);z=np.linspace(min(p[1]for r in ln for p in r['polygon_yz_um'])+5e-5,top-5e-5,101)
 yy,zz=np.meshgrid(y,z,indexing='ij');mask=np.array([material_at(p,regions,box)=='lithium_niobate'for p in zip(yy.ravel(),zz.ravel())]).reshape(yy.shape)
 coords=np.column_stack((yy[mask],zz[mask]));S=np.zeros(mask.shape+(6,),complex);U=np.zeros(mask.shape+(3,),complex)
 for i,cf in enumerate(strain(state.components,q)):S[...,i][mask]=sample(mesh,cf,coords)
 for i,cf in enumerate(state.components):U[...,i][mask]=sample(mesh,cf,coords)
 arrays={'y_um':y,'z_um':z,'ln_mask':mask,'strain_engineering':S,'displacement_crystal':U}
 boundaries=[]
 for a,b,l,r in split_edges(regions,box):
  if 'lithium_niobate'not in(l,r)or l==r:continue
  t=b-a;length=float(np.linalg.norm(t));normal=np.array([-t[1],t[0]])/length
  if l=='lithium_niobate':normal=-normal
  mid=(a+b)/2
  outside=material_at(mid+1e-6*normal,lead(d,ac['reference_lead_id'])['cross_section_regions'])
  if outside not in('air','oxide'):continue
  # Open midpoint quadrature avoids corner singular values; full and 0.045um-trimmed ledgers saved.
  count=max(8,int(np.ceil(length/.02)));tau=(np.arange(count)+.5)/count;points=a+tau[:,None]*t
  inside_points=points-5e-5*normal
  values=np.column_stack([sample(mesh,cf,inside_points)for cf in state.components])
  global_u=values[:,[1,2,0]];n3=np.array([0,normal[0],normal[1]])
  j=len(boundaries);arrays.update({f'interface{j}_yz_um':points,f'interface{j}_normal_global':np.broadcast_to(n3,(count,3)),f'interface{j}_normal_displacement_um':global_u@n3,f'interface{j}_weights_um':np.full(count,length/count),f'interface{j}_corner_distance_um':np.minimum(tau,1-tau)*length})
  boundaries.append({'index':j,'outside':outside,'length_um':length})
 np.savez_compressed(out,**arrays)
 return {'signed_q':q,'frequency_GHz':ac['frequency_GHz'],'applied_traction_GPa':ac['traction_GPa'],'ndof':V.ndof,'elements':mesh.ne,'input_work':float(power),'distributed_loss':float(loss),'energy_residual':float(abs(power-loss)/max(abs(power),abs(loss),1e-35)),'linear_residual':float(np.linalg.norm(residual.FV().NumPy()[free])/max(np.linalg.norm(force.vec.FV().NumPy()[free]),1e-35)),'interfaces':boundaries,'raw_sha256':sha(out),'whole_saved_LN_strain_peak':float(np.linalg.norm(S,axis=-1).max()),'scope':'Actual declared section; full and corner-trimmed interface ledgers retained.'}
def run(path,out):
 d=json.loads(path.read_bytes());out.mkdir(exist_ok=False,parents=True);ng.SetNumThreads(8);rows={};start=time.monotonic()
 for name,s,step in [('nominal',1,.09),('q_reversed',-1,.09),('refined',1,.065)]:rows[name]=solve(d,s*d['acoustic']['signed_q_rad_per_um'],step,out/(name+'.npz'))
 save(out/'elastic_summary.json',{'design_sha256':sha(path),'software':'NGSolve','version':ng.__version__,'cases':rows,'seconds':time.monotonic()-start})
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('design',type=Path);p.add_argument('output',type=Path);a=p.parse_args();run(a.design,a.output)
