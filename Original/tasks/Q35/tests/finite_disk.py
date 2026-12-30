"""Open Maxwell resonances with NGSolve, radial PML, contour radiation and Husimi analysis."""

from dataclasses import asdict

import numpy as np

from disk_geometry import Disk


def geometry(disk, *, start, outer, h, segments=112):
    from netgen.geom2d import SplineGeometry

    disk.validate()
    if start<1.85 or outer-start<.32:
        raise ValueError("PML must leave space for two full circles in physical air")
    g=SplineGeometry()
    phi=np.linspace(0,2*np.pi,segments,endpoint=False)
    points,tangents,_,_=disk.contour(phi)
    edge=[g.AppendPoint(float(x),float(y)) for x,y in points]
    for i in range(segments):
        nxt=(i+1)%segments
        offset=np.linalg.solve(np.column_stack((tangents[i],-tangents[nxt])),points[nxt]-points[i])[0]
        x,y=points[i]+offset*tangents[i]
        mid=g.AppendPoint(float(x),float(y))
        g.Append(["spline3",edge[i],mid,edge[nxt]],leftdomain=1,rightdomain=2,bc="dielectric")
    g.AddCircle((0,0),start,leftdomain=2,rightdomain=3,bc="pml_start")
    g.AddCircle((0,0),outer,leftdomain=3,rightdomain=0,bc="outer")
    for domain,name,maxh in [(1,"disk",h),(2,"air",1.9*h),(3,"pml",2.2*h)]:
        g.SetMaterial(domain,name)
        g.SetDomainMaxH(domain,maxh)
    return g


def sample(mesh,cf,points):
    xy=np.array(points,float).reshape(-1,2)
    mp=mesh(xy[:,0],xy[:,1])
    out=np.array(cf(mp))
    if len(out)!=len(xy) or not np.isfinite(out).all():
        raise RuntimeError("Nonfinite or incomplete finite-element sample")
    return out


def angular_radiation(k,position,normal,values,derivative,directions):
    posdot=directions@position.T
    kernel=np.exp(-1j*k*posdot)
    amplitude=np.sum(kernel*(derivative+1j*k*(directions@normal.T)*values),axis=1)
    power=abs(amplitude)**2
    return power/power.sum()


def far_field(mesh,field,k,radii=(1.59,1.75),angle_bins=144,quadrature=720):
    import ngsolve as ngs

    a=np.arange(quadrature)*2*np.pi/quadrature
    radial=np.stack((np.cos(a),np.sin(a)),axis=-1)
    theta=(np.arange(angle_bins)+.5)*2*np.pi/angle_bins
    dirs=np.stack((np.cos(theta),np.sin(theta)),axis=-1)
    power=[]
    for radius in radii:
        point=radius*radial
        v=sample(mesh,field,point).reshape(-1)
        g=sample(mesh,ngs.Grad(field),point).reshape(-1,2)
        power.append(angular_radiation(k,point,radial,v,np.sum(g*radial,axis=-1),dirs))
    return theta,np.asarray(power)


def husimi(disk,mesh,field,k, *, s_bins=96,p_bins=96,boundary_n=512,offset=.007):
    import ngsolve as ngs

    center=(np.arange(s_bins)+.5)/s_bins
    boundary=(np.arange(boundary_n)+.5)/boundary_n
    p=2*(np.arange(p_bins)+.5)/p_bins-1
    length=disk.arc_mesh[1][-1]
    delta=(((boundary-center[:,None])+.5)%1-.5)*length
    points,_,normal,_=disk.contour(disk.phi_from_s(boundary))
    xyz=points-offset*normal
    field_sample=sample(mesh,field,xyz).reshape(-1)
    gradient=sample(mesh,ngs.Grad(field),xyz).reshape(-1,2)
    normal_sample=np.sum(gradient*normal,axis=1)
    momentum=disk.n*k.real
    sigma=np.sqrt(1/momentum)
    w=np.exp(-delta**2/(2*sigma*sigma))
    coherent=w[None,:,:]*np.exp(-1j*momentum*p[:,None,None]*delta[None,:,:])
    # At the inside contour the outward-going branch has d_n u = +i k_in cos(chi) u.
    longitudinal=np.sqrt(np.maximum(1-p*p,.05))
    incoming_to_boundary=.5*(field_sample+normal_sample/(1j*momentum*longitudinal[:,None]))
    h=abs(np.einsum("psb,pb->sp",coherent,incoming_to_boundary))**2
    return h/h.sum(),p


def modes(disk,*,h=.075,order=4,start=1.96,outer=2.63,alpha=1.15,shifts=(25.9,26.2),
          n_eigen=8,n_threads=4,angle_bins=144,include_husimi=True,include_near=False):
    import ngsolve as ngs

    ngs.SetNumThreads(n_threads)
    mesh=ngs.Mesh(geometry(disk,start=start,outer=outer,h=h).GenerateMesh(maxh=2.2*h))
    mesh.Curve(order)
    mesh.SetPML(ngs.pml.Radial(rad=start,alpha=1j*alpha,origin=(0,0)),"pml")
    fes=ngs.H1(mesh,order=order,complex=True,dirichlet="outer")
    u,v=fes.TnT()
    derivative=disk.n**-2 if disk.polar=="TE" else 1.
    mass=1. if disk.polar=="TE" else disk.n**2
    a=ngs.BilinearForm(derivative*ngs.grad(u)*ngs.grad(v)*ngs.dx("disk")
                      +ngs.grad(u)*ngs.grad(v)*ngs.dx("air|pml"))
    b=ngs.BilinearForm(mass*u*v*ngs.dx("disk")+u*v*ngs.dx("air|pml"))
    fields=ngs.GridFunction(fes,multidim=n_eigen)
    one=ngs.GridFunction(fes)
    candidates=[]
    with ngs.TaskManager():
        a.Assemble()
        b.Assemble()
        for shift in shifts:
            eigenvalues=ngs.ArnoldiSolver(a.mat,b.mat,fes.FreeDofs(),list(fields.vecs),shift=float(shift)**2)
            for index,k2 in enumerate(eigenvalues):
                k=np.sqrt(complex(k2))
                if k.real<=0 or k.imag>=0 or abs(k.imag)>1:
                    continue
                if any(abs(c["k"]-k)<4e-7 for c in candidates):
                    continue
                one.vec.data=fields.vecs[index]
                energy=ngs.Conj(one)*one
                inner=float(ngs.Integrate(energy,mesh,definedon=mesh.Materials("disk")).real)
                outer_energy=float(ngs.Integrate(energy,mesh,definedon=mesh.Materials("air")).real)
                localization=inner/(inner+outer_energy)
                if localization<.25 or inner<=0:
                    continue
                theta,far=far_field(mesh,one,k,angle_bins=angle_bins)
                residual=a.mat.CreateColVector()
                residual.data=a.mat*one.vec-k2*b.mat*one.vec
                freedofs=np.asarray(list(fes.FreeDofs()),bool)
                eqerror=float(np.linalg.norm(residual.FV().NumPy()[freedofs])/max(abs(k2)*np.linalg.norm(one.vec.FV().NumPy()),1e-30))
                signature_angles=np.arange(192)*2*np.pi/192
                signature_pos=disk.contour(signature_angles)[0]*.935
                sig=sample(mesh,one,signature_pos).reshape(-1)
                sig=sig/np.linalg.norm(sig)
                candidate={"k":k,"Q":float(-k.real/(2*k.imag)),"localization":localization,
                           "eigen_residual":eqerror,"theta":theta,"far":far,"signature":sig}
                if include_husimi:
                    candidate["husimi"],candidate["p"]=husimi(disk,mesh,one,k)
                if include_near:
                    axes=np.linspace(-1.6,1.6,225)
                    xg,yg=np.meshgrid(axes,axes)
                    mask=(xg*xg+yg*yg)<min(start-.06,1.84)**2
                    near=np.zeros(xg.shape)
                    near[mask]=abs(sample(mesh,one,np.stack((xg[mask],yg[mask]),axis=1)).reshape(-1))**2
                    candidate["near"],candidate["near_axes"]=near/near.max(),axes
                candidates.append(candidate)
    return {
        "structure":asdict(disk),"mesh":{"h":h,"order":order,"start":start,"outer":outer,"alpha":alpha,
        "ndof":fes.ndof,"elements":mesh.ne},"version":str(ngs.__version__),
        "candidates":sorted(candidates,key=lambda item:item["k"].real),
    }


def circle_root(n,polar,azimuth,guess):
    """Independent exact continuity equation for the circular reference."""
    from scipy.optimize import root
    from scipy.special import jv,jvp,hankel1,h1vp

    def characteristic(k):
        j=jv(azimuth,n*k)
        h=hankel1(azimuth,k)
        a=1/n if polar=="TE" else n
        return a*jvp(azimuth,n*k)*h-j*h1vp(azimuth,k)

    def equation(x):
        f=characteristic(complex(*x))
        return [f.real,f.imag]

    solved=root(equation,[guess.real,guess.imag],tol=1e-11)
    exact=complex(*solved.x)
    relative=abs(characteristic(exact))/(abs(jv(azimuth,n*exact)*h1vp(azimuth,exact))+1e-300)
    if relative>1e-7 or abs(exact-guess)>.5 or exact.imag>=0:
        raise RuntimeError("The stated initial point did not locate the requested circular resonance")
    return exact
