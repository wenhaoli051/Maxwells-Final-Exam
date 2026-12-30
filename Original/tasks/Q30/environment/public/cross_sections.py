"""NGSolve transverse supermodes and forward mode matching for the fused three-core taper."""

from dataclasses import dataclass
import numpy as np

from lantern_geometry import CENTERS, END, EPSILON_ANISOTROPY, N_BG, N_JACKET, R_JACKET, endpoint_trial_fields


@dataclass
class Slice:
    ratio: float
    beta: np.ndarray
    functions: np.ndarray
    ndof: int
    elements: int


def build(s,design,*,box=22.,h=.8,order=3):
    from netgen.geom2d import SplineGeometry
    import ngsolve as ng

    g=SplineGeometry()
    pts=[g.AppendPoint(x,y) for x,y in [(-box,-box),(box,-box),(box,box),(-box,box)]]
    for q in range(4):
        g.Append(["line",pts[q],pts[(q+1)%4]],leftdomain=1,rightdomain=0,bc="outer")
    phi=np.arange(48)*2*np.pi/48
    a=R_JACKET*(1+EPSILON_ANISOTROPY)*s
    b=R_JACKET*(1-EPSILON_ANISOTROPY)*s
    pos=np.column_stack([a*np.cos(phi),b*np.sin(phi)])
    tangent=np.column_stack([-a*np.sin(phi),b*np.cos(phi)])
    boundary=[g.AppendPoint(float(x),float(y)) for x,y in pos]
    for i in range(len(boundary)):
        j=(i+1)%len(boundary)
        offset=np.linalg.solve(np.column_stack((tangent[i],-tangent[j])),pos[j]-pos[i])[0]
        x,y=pos[i]+offset*tangent[i]
        center=g.AppendPoint(float(x),float(y))
        g.Append(["spline3",boundary[i],center,boundary[j]],leftdomain=2,rightdomain=1)
    for label,(cx,cy),r in zip(range(3,6),CENTERS,design.radii,strict=True):
        g.AddCircle((float(cx*s),float(cy*s)),r*s,leftdomain=label,rightdomain=2)
        g.SetDomainMaxH(label,min(h,.72*s*r))
    for label,name in enumerate(("exterior","jacket","core0","core1","core2"),1):
        g.SetMaterial(label,name)
    g.SetDomainMaxH(1,1.6*h)
    g.SetDomainMaxH(2,h)
    mesh=ng.Mesh(g.GenerateMesh(maxh=1.6*h))
    mesh.Curve(order)
    return mesh


def setup_grid(box,count):
    dx=2*box/(count+1)
    extent=(np.arange(count)+1)*dx-box
    xx,yy=np.meshgrid(extent,extent,indexing="ij")
    return {"x":xx,"y":yy,"dx":dx,"count":count,"box":box}


def ortho(arr):
    mm=arr.conj().T@arr
    va,q=np.linalg.eigh(mm)
    if np.min(va)<1e-4:
        raise RuntimeError("Insufficient common-grid resolution of the sampled mode basis.")
    return arr@((q/np.sqrt(va))@q.conj().T)


def solve_slice(ratio,design,wl,grid,*,h=.8,order=3,retained=12,threads=4):
    import ngsolve as ng

    if not END-1e-9<=ratio<=1.+1e-9:
        raise ValueError("Cross section outside inverse taper range.")
    ng.SetNumThreads(threads)
    mesh=build(ratio,design,box=grid["box"],h=h,order=order)
    from scipy import sparse
    from scipy.sparse.linalg import eigsh, splu, LinearOperator

    fes=ng.H1(mesh,order=order,complex=False,dirichlet="outer")
    a,b=fes.TnT()
    nref=max(design.indices)+.001
    k=2*np.pi/wl
    n2=mesh.MaterialCF({"exterior":N_BG**2,"jacket":N_JACKET**2,**{f"core{i}":n*n for i,n in enumerate(design.indices)}})
    x=ng.BilinearForm(ng.grad(a)*ng.grad(b)*ng.dx+(k*k*(nref*nref-n2))*a*b*ng.dx,symmetric=False)
    y=ng.BilinearForm(a*b*ng.dx,symmetric=False)
    with ng.TaskManager():
        x.Assemble()
        y.Assemble()

    freedom=fes.FreeDofs()
    active=np.flatnonzero(np.array([bool(freedom[i]) for i in range(fes.ndof)]))
    def convert(matrix):
        rows,cols,data=matrix.COO()
        raw=sparse.coo_matrix((np.asarray(data), (np.asarray(rows),np.asarray(cols))),
                              shape=(fes.ndof,fes.ndof)).tocsc()
        error=sparse.linalg.norm(raw-raw.T)/sparse.linalg.norm(raw)
        if error>2e-12:
            raise RuntimeError(f"NGSolve bilinear form is not symmetric at assembly: {error}")
        return raw[active,:][:,active].tocsc()

    stiffness=convert(x.mat)
    mass=convert(y.mat)
    shifted=splu(stiffness)
    inv=LinearOperator(stiffness.shape,matvec=shifted.solve)
    val,eig=eigsh(stiffness,k=retained,M=mass,sigma=0.,which="LM",OPinv=inv,tol=1e-9,
                  v0=np.random.default_rng(723).normal(size=len(active)))
    error=np.max([np.linalg.norm(stiffness@eig[:,j]-lam*(mass@eig[:,j]))/
                  max(np.linalg.norm(lam*(mass@eig[:,j])),1e-25)
                  for j,lam in enumerate(val)])
    if len(val)!=retained or error>5e-7:
        raise RuntimeError(f"Transverse generalized Hermitian solve returned an unresolved mode: {error}.")
    betas=np.sqrt(k*k*nref*nref-val)
    order=np.argsort(-betas)
    pts=mesh(grid["x"].ravel(),grid["y"].ravel())
    u=ng.GridFunction(fes)
    coefficients=u.vec.FV().NumPy()
    fields=[]
    for label in order:
        coefficients[:]=0.
        coefficients[active]=eig[:,label]
        fields.append(np.asarray(u(pts)).reshape(-1)*grid["dx"])
    out=np.column_stack(fields)
    if not np.isfinite(out).all():
        raise RuntimeError("Nonfinite FEM cross-section sample")
    return Slice(ratio,betas[order],ortho(out),int(fes.ndof),int(mesh.ne))


def input_output_ports(design,first,last,wl,grid):
    from scipy.optimize import linear_sum_assignment

    a,b=endpoint_trial_fields(design,grid["x"],grid["y"])
    a,b=(ortho(q.reshape(-1,3)*grid["dx"]) for q in (a,b))
    q1=np.argsort(-first.beta)[:3]
    s1=first.functions[:,q1]
    v=s1.conj().T@a
    rr,cc=linear_sum_assignment(-abs(v.T)**2)
    if not np.array_equal(rr,np.arange(3)):
        raise RuntimeError("Input Hungarian assignment indices failed.")
    b1=np.zeros((len(first.beta),3),complex)
    b1[q1[cc],rr]=v[cc,rr]/np.maximum(abs(v[cc,rr]),1e-15)
    q2=np.flatnonzero(last.beta>2*np.pi/wl*N_BG)
    # Two isolated LP11 combinations use a common laboratory-axis analyser at the final plane.
    if len(q2)<3:
        return {"input":b1,"output":None,"guided_end":len(q2),
                "input_purity":abs(v[cc,rr])**2}
    s2=last.functions[:,q2[:3]]
    w=s2.conj().T@b
    uu,sv,vv=np.linalg.svd(w)
    b2=np.zeros((len(last.beta),3),complex)
    b2[q2[:3],:]=uu@vv
    return {"input":b1,"output":b2,"input_purity":abs(v[cc,rr])**2,
            "guided_end":len(q2),"output_basis_overlap":sv}


def propagate(design,wl,length,bank,grid):
    from scipy.optimize import linear_sum_assignment

    port=input_output_ports(design,bank[0],bank[-1],wl,grid)
    amplitudes=port["input"]
    spline=[]
    profile=[]
    remaining=[]
    zz=length*np.linspace(0,1,len(bank))
    g=2*np.pi/wl*N_JACKET
    for left,right,z0,z1 in zip(bank[:-1],bank[1:],zz[:-1],zz[1:],strict=True):
        h=z1-z0
        cross=right.functions.conj().T@left.functions
        left_phase=np.exp(.5j*(left.beta-g)*h)
        right_phase=np.exp(.5j*(right.beta-g)*h)
        amplitudes=right_phase[:,None]*(cross@(left_phase[:,None]*amplitudes))
        remaining.append(np.sum(abs(amplitudes)**2,axis=0))
        spline.append(float(np.min(np.linalg.svd(cross[:3,:3],compute_uv=False))))
        guided_count=int(np.count_nonzero(right.beta>2*np.pi/wl*N_BG))
        pick=min(max(guided_count,3),len(right.beta)-1)
        profile.append({"ratio":right.ratio,"guided_count_among_retained":guided_count,
                        "gap_to_next_neff":float((right.beta[pick-1]-right.beta[pick])/(2*np.pi/wl))})
    matrix=None if port["output"] is None else port["output"].conj().T@amplitudes
    return {"T":matrix,"ports":port,"remaining":np.array(remaining),"three_branch_overlap_min":spline,
            "profile":profile}


def transfer_stats(T):
    if T is None:
        return None
    singular=np.linalg.svd(T,full_matrices=True)
    _,s,vh=singular
    p=abs(T)**2
    _,assignment=__import__("scipy.optimize",fromlist=["linear_sum_assignment"]).linear_sum_assignment(-p.T)
    result={"P":p,"assignment":assignment,"launch_power":p.sum(axis=0),
            "individual_selective_power":p[assignment,np.arange(3)],
            "min_singular_power":float(s[-1]**2),"max_singular_power":float(s[0]**2),
            "mdl_db":float(20*np.log10(s[0]/max(s[-1],1e-15))),
            "worst_state":vh[-1].conj()}
    return result
