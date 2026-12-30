"""Generic vector-RCWA utilities. Geometry and resonance seeds are caller inputs."""

import json

import numpy as np
from scipy.linalg import solve
from scipy.optimize import least_squares


def cplx(value):
    return np.stack([value.real, value.imag], axis=-1).tolist()


def put(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def pol(f,kx,ky):
 phi=np.arctan2(ky,kx) if kx*kx+ky*ky else 0.
 ct=np.sqrt(1-(kx*kx+ky*ky)/(f*f)+0j)
 return np.array([[-np.sin(phi),ct*np.cos(phi)],[np.cos(phi),ct*np.sin(phi)]])


def root_complex(e,seed,kx,ky,budget,kind="pole",polarization=0):
 history=[];real0=complex(seed).real
 def fun(x):
  z=complex(*x);T,R=e.zero_order(z,kx,ky,budget);P=pol(z,kx,ky);T=solve(P,T@P)
  v=T[polarization,polarization] if kind=="zero" else (
      1/np.linalg.det(T) if kind=="det_pole" else 1/T[polarization,polarization])
  history.append([x[0],x[1],float(abs(v))]);return [v.real,v.imag]
 limits=([real0-.0015,-.002],[real0+.0015,.002]) if kind=="zero" else ([real0-.0015,-.003],[real0+.0015,-1e-8])
 initial=[complex(seed).real,complex(seed).imag]
 opt=least_squares(fun,initial,bounds=limits,max_nfev=18,xtol=1e-10,ftol=1e-10,gtol=1e-10)
 return complex(*opt.x),{"root":opt.x.tolist(),"residual":float(np.linalg.norm(opt.fun)),
      "optimizer_success":bool(opt.success),"active_bounds":opt.active_mask.tolist(),"history":history}


def gamma_fields(e,f,budget):
 budget.tick();air=e.modes(f,0,0,1.);slab=e.modes(f,0,0);back=e.modes(f,0,0,e.g["epsilon"])
 blocks=[e.interface(air,slab),e.propagate(slab[0],e.g["thickness"]),
   e.interface(slab,air),e.propagate(air[0],e.g["spacer"]),
   e.interface(air,back),e.propagate(back[0],e.g["backing"]),e.interface(back,air)]
 suffix=blocks[-1]
 for block in blocks[-2:1:-1]:suffix=e.cascade(block,suffix)
 prefix=blocks[0];D=blocks[1];n=2*e.N
 def at_boundary(left,right):
  inc=np.zeros((n,2),complex);inc[[e.zero,e.zero+e.N]]=np.eye(2)
  forward=solve(np.eye(n)-left[n:,n:]@right[:n,:n],left[n:,:n]@inc)
  return forward,right[:n,:n]@forward
 after_prop=e.cascade(prefix,D);fp,bottom_back=at_boundary(after_prop,suffix)
 full_suffix=e.cascade(D,suffix);top_forward,bt=at_boundary(prefix,full_suffix)
 E=slab[1][:2*e.N];H=slab[1][2*e.N:];q=slab[0]
 z=np.linspace(0,e.g["thickness"],7);data=[]
 Kx=np.diag(2*np.pi*e.orders[:,0]);Ky=np.diag(2*np.pi*e.orders[:,1])
 for zz in z:
  ap=np.exp(1j*q*zz)[:,None]*top_forward
  am=np.exp(1j*q*(e.g["thickness"]-zz))[:,None]*bottom_back
  Et=E@(ap+am);Ht=H@(ap-am)
  Ez=e.inverse@(Ky@Ht[:e.N]-Kx@Ht[e.N:])/(2*np.pi*f)
  data.append(np.stack([Et[:e.N],Et[e.N:],Ez],axis=0))
 return z,np.stack(data)


def actual_image(e,f,alpha,budget,out):
 N=32;coord=np.arange(N)/N-.5;X,Y=np.meshgrid(coord,coord)
 image=((abs(X)<.23)&(abs(Y)<.15)).astype(float)+.7*((X*X+Y*Y<.12**2)).astype(float)
 F=np.fft.fft2(image);orders=np.rint(np.fft.fftfreq(N)*N).astype(int)
 actual=np.zeros((2,N,N),complex);ideal=np.zeros_like(actual);limited=np.zeros_like(F)
 records=[]
 for iy,my in enumerate(orders):
  for ix,mx in enumerate(orders):
   if mx*mx+my*my>16:continue
   kx=.006*mx/4;ky=.006*my/4
   r=e.scattering(f,kx,ky,budget);P=pol(f,kx,ky);inc=np.array([F[iy,ix],0j])
   sp=np.linalg.solve(P,inc);actual[:,iy,ix]=P@r["T"]@sp
   ideal[:,iy,ix]=P@np.diag(alpha)@sp*(kx*kx+ky*ky);limited[iy,ix]=F[iy,ix]
   records.append({"kx":kx,"ky":ky,"T":cplx(r["T"])})
 Ein=np.fft.ifft2(limited);Eout=np.fft.ifft2(actual,axes=(-2,-1));Eideal=np.fft.ifft2(ideal,axes=(-2,-1))
 np.savez_compressed(out/"actual_vector_image.npz",input_Ex=Ein,output_E=Eout,ideal_vector_E=Eideal,
    actual_output_spectrum=actual,ideal_output_spectrum=ideal,kappa_step=.006/4)
 put(out/"image_jones_samples.json",records)
 return {"complex_vector_relative_error":float(np.linalg.norm(Eout-Eideal)/np.linalg.norm(Eideal)),
    "computed_fourier_points":len(records),"polarization":"fixed Cartesian Ex input, vector Ex/Ey output",
    "synthesis":"actual complex Jones matrices, no square-root intensity substitution"}


