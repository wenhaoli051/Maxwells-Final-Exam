"""Independent vector Maxwell replay for a compact finite silica–air section."""

from netgen.geom2d import SplineGeometry
import ngsolve as ng
import numpy as np
from scipy.sparse.linalg import ArpackNoConvergence, LinearOperator, eigs


def geometry_mesh(polygons,material_radius,step,pml_width,pml_stretch):
    geom=SplineGeometry()
    for hole in polygons:
        ids=[geom.AppendPoint(x,y) for x,y in hole]
        for first,last in zip(ids,ids[1:]+ids[:1],strict=True):
            geom.Append(['line',first,last],leftdomain=1,rightdomain=2,bc='dielectric')
    geom.AddCircle((0.,0.),material_radius,leftdomain=2,rightdomain=3,bc='pml_interface')
    geom.AddCircle((0.,0.),material_radius+pml_width,leftdomain=3,rightdomain=0,bc='outside')
    for i,material,multiplier in ((1,'air',1.18),(2,'silica',1.),(3,'pml',1.36)):
        geom.SetMaterial(i,material)
        geom.SetDomainMaxH(i,step*multiplier)
    msh=ng.Mesh(geom.GenerateMesh(maxh=step*1.36))
    msh.Curve(2)
    msh.SetPML(ng.pml.Radial(rad=material_radius,alpha=1j*pml_stretch,origin=(0.,0.)),'pml')
    return msh


def curl_fixed_beta(t,z,k):
    grad=ng.grad(z)
    return (grad[1]-1j*k*t[1],1j*k*t[0]-grad[0],ng.curl(t))


def inverse_modes(V,S,B,select,shift):
    sparse=S.Inverse(V.FreeDofs(),inverse='umfpack')
    x=B.CreateColVector()
    rhs=B.CreateRowVector()
    out=B.CreateColVector()
    count=0

    def transform(v):
        nonlocal count
        count+=1
        a=x.FV().NumPy()
        a[:]=0.
        a[select]=v
        rhs.data=B*x
        out.data=sparse*rhs
        return out.FV().NumPy()[select].copy()

    dims=int(select.sum())
    operator=LinearOperator((dims,dims),matvec=transform,dtype=complex)
    rng=np.random.default_rng(9028)
    initial=rng.normal(size=dims)+1j*rng.normal(size=dims)
    try:
        eig,vec=eigs(operator,k=12,ncv=42,maxiter=180,v0=initial,which='LM',tol=3e-10)
        status=True
    except ArpackNoConvergence as err:
        eig,vec=err.eigenvalues,err.eigenvectors
        status=False
    if not len(eig):
        raise RuntimeError('Native shift-invert found no resolved test subspace')
    return shift+1/eig,vec,status,count


def six_fields(u,uz,beta,freq,grid):
    e=np.column_stack([np.asarray(t(grid)) for t in (u[0],u[1],uz)])
    h=np.column_stack([np.asarray(t(grid)) for t in curl_fixed_beta(u,uz,beta)])/(2j*np.pi*freq)
    combined=np.column_stack((e,h))
    if not np.isfinite(combined).all():
        raise ValueError('Invalid field from verified eigenvector')
    return combined


def modes(polygons,beta,frequency_window,radius,core,step=.195,pml_width=1.30,pml_stretch=1.10):
    low,high=frequency_window
    if not 1.2<low<high<2.2 or high-low>.030:
        raise ValueError('A bounded targeted real frequency window is required')
    physical_radius=radius+.5
    mesh=geometry_mesh(polygons,physical_radius,step,pml_width,pml_stretch)
    W=ng.HCurl(mesh,order=2,complex=True,dirichlet='outside')
    Z=ng.H1(mesh,order=3,complex=True,dirichlet='outside')
    V=ng.FESpace([W,Z])
    (E,Az),(F,Bz)=V.TnT()
    k=2*np.pi*beta
    cu,cv=curl_fixed_beta(E,Az,k),curl_fixed_beta(F,Bz,-k)
    product=sum(a*b for a,b in zip(cu,cv,strict=True))
    epsilon=mesh.MaterialCF({'air':1.,'silica':2.10,'pml':2.10})
    mass=epsilon*(E[0]*F[0]+E[1]*F[1]+Az*Bz)
    A=ng.BilinearForm(product*ng.dx)
    B=ng.BilinearForm(mass*ng.dx)
    shift=(2*np.pi*(.5*(low+high)-.00035j))**2
    S=ng.BilinearForm((product-shift*mass)*ng.dx)
    active=np.asarray(list(V.FreeDofs()),bool)
    points=np.linspace(-physical_radius+.13,physical_radius-.13,291)
    x,y=np.meshgrid(points,points,indexing='ij')
    radial=np.hypot(x,y)
    selected=radial<physical_radius-.14
    grid=mesh(x[selected],y[selected])
    local=radial[selected]
    eps=np.asarray(epsilon(grid)).reshape(-1)
    eps_map=np.zeros(x.shape)
    eps_map[selected]=eps
    indices=[]
    field_bank=[]
    with ng.TaskManager():
        A.Assemble()
        B.Assemble()
        S.Assemble()
        eigenvalues,vectors,complete,budget=inverse_modes(V,S.mat,B.mat,active,shift)
        left=A.mat.CreateRowVector()
        right=B.mat.CreateRowVector()
        state=ng.GridFunction(V)
        for j,eig in enumerate(eigenvalues):
            state.vec.FV().NumPy()[active]=vectors[:,j]
            left.data=A.mat*state.vec
            right.data=B.mat*state.vec
            l=left.FV().NumPy()[active]
            r=eig*right.FV().NumPy()[active]
            error=float(np.linalg.norm(l-r)/max(np.linalg.norm(l)+np.linalg.norm(r),1e-35))
            f=np.sqrt(eig)/(2*np.pi)
            row={'frequency':[float(f.real),float(f.imag)],'algebraic_residual':error,
                 'inside_sampled_frequency_window':bool(low<f.real<high),'array_index':None}
            if error<2e-6 and f.imag<0 and 1.2<f.real<2.2:
                field=six_fields(*state.components,k,f,grid)
                energy=eps*np.sum(abs(field[:,:3])**2,axis=-1)+np.sum(abs(field[:,3:])**2,axis=-1)
                energy_total=float(np.sum(energy))
                flux=.5*np.real(field[:,0]*field[:,4].conj()-field[:,1]*field[:,3].conj())
                if not energy_total>0:
                    raise RuntimeError('Eigenvector has no physical electromagnetic energy')
                row.update(core_energy_fraction=float(energy[local<core].sum()/energy_total),
                           outer_energy_fraction=float(energy[local>radius-1.7].sum()/energy_total),
                           forward_relative_speed_proxy=float(4*flux.sum()/energy_total),
                           time_domain_quality_factor=float(-f.real/(2*f.imag)))
                if row['core_energy_fraction']>.25:
                    array=np.zeros(x.shape+(6,),complex)
                    array[selected]=field/np.sqrt(energy_total)
                    row['array_index']=len(field_bank)
                    field_bank.append(array)
            indices.append(row)
    return {'beta':beta,'measured_window':[low,high],'dofs':V.ndof,'elements':mesh.ne,
            'pml':[physical_radius,pml_width,pml_stretch],'mesh_step':step,'arpack_complete':complete,
            'shift_inverse_matvecs':budget,'poles':indices}, {
                'x':points,'y':points,'mask':selected,'epsilon':eps_map,'field_bank':np.asarray(field_bank)}
