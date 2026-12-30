"""Trace and classify zeros of a regular sampled complex scalar field."""

from itertools import combinations

import numpy as np
from scipy.ndimage import map_coordinates


VERTEX=np.array([[0,0,0],[0,0,1],[0,1,0],[0,1,1],[1,0,0],[1,0,1],[1,1,0],[1,1,1]])
TETRA=((0,1,3,7),(0,1,5,7),(0,2,3,7),(0,2,6,7),(0,4,5,7),(0,4,6,7))
FACES=tuple(combinations(range(4),3))


def zero_graph(field):
    # An affine zero line crosses matching triangles on neighboring tetrahedra.
    slices = np.stack([field[k:k+field.shape[0]-1,j:j+field.shape[1]-1,i:i+field.shape[2]-1]
                       for k,j,i in VERTEX],axis=0)
    viable=(slices.real.min(axis=0)<=0)&(slices.real.max(axis=0)>=0)
    viable&=(slices.imag.min(axis=0)<=0)&(slices.imag.max(axis=0)>=0)
    graph, position = {}, {}
    internal = 0
    for z,y,x in np.argwhere(viable):
        origin=np.array([z,y,x])
        vertex=VERTEX+origin
        index=np.ravel_multi_index(vertex.T,field.shape)
        values=slices[:,z,y,x]
        for tet in TETRA:
            tet=np.asarray(tet)
            g = values[tet]
            if np.min(g.real)>0 or np.max(g.real)<0 or np.min(g.imag)>0 or np.max(g.imag)<0:
                continue
            hits=[]
            for ia,ib,ic in FACES:
                face=tet[[ia,ib,ic]]
                key=tuple(sorted(index[face].tolist()))
                if key not in position:
                    a,b,c=values[face]
                    denominator=(b-a).real*(c-a).imag-(b-a).imag*(c-a).real
                    if abs(denominator)<1e-24:
                        continue
                    u=(-a.real*(c-a).imag+a.imag*(c-a).real)/denominator
                    v=(-(b-a).real*a.imag+(b-a).imag*a.real)/denominator
                    if min(u,v,1-u-v)<-1e-10:
                        continue
                    position[key]=(1-u-v)*vertex[face[0]]+u*vertex[face[1]]+v*vertex[face[2]]
                hits.append(key)
            if len(hits)==2:
                a,b=hits
                graph.setdefault(a,set()).add(b)
                graph.setdefault(b,set()).add(a)
            elif len(hits)>2:
                internal+=1
    lines=[]
    seen=set()
    ordering=sorted(graph,key=lambda k:(len(graph[k])!=1,k))
    for start in ordering:
        if start in seen:
            continue
        key=start
        path=[]
        while key is not None and key not in seen:
            path.append(key)
            seen.add(key)
            available=graph[key]-seen
            key=min(available) if available else None
        closed=(len(path)>2 and start in graph[path[-1]] and all(len(graph[v])==2 for v in path))
        lines.append((closed,np.array([position[v] for v in path])))
    return lines, internal+sum(len(n)>2 for n in graph.values())


def resample(line, n=120):
    closed = np.vstack((line,line[0]))
    length = np.r_[0,np.cumsum(np.linalg.norm(np.diff(closed,axis=0),axis=1))]
    sites=np.arange(n)*length[-1]/n
    return np.stack([np.interp(sites,length,one) for one in closed.T],axis=1)


def determinant(diagram):
    """Fox presentation from the underpasses of a regular knot diagram at t=-1."""
    if not diagram:
        return 1
    n=len(diagram)
    under=sorted(a for a,b in diagram)
    matrix=np.zeros((n,n), dtype=int)
    for row,(low,high) in enumerate(diagram):
        i=np.searchsorted(under,low)
        over=(np.searchsorted(under,high)-1)%n
        matrix[row,over]+=2
        matrix[row,(i-1)%n]-=1
        matrix[row,i]-=1
    return int(round(abs(np.linalg.det(matrix[:-1,:-1])))) if n>1 else 1


def diagram_for(line, normal):
    ref=np.eye(3)[np.argmin(abs(normal))]
    a=np.cross(normal,ref)
    a/=np.linalg.norm(a)
    b=np.cross(normal,a)
    xy=line@np.array([a,b]).T
    depth=line@normal
    end=np.roll(xy,-1,axis=0)
    step=end-xy
    i,j=np.triu_indices(len(line),k=2)
    keep=(j-i)<len(line)-1
    i,j=i[keep],j[keep]
    left,right=step[i],step[j]
    delta=xy[j]-xy[i]
    cross=lambda p,q:p[:,0]*q[:,1]-p[:,1]*q[:,0]
    div=cross(left,right)
    okay=abs(div)>1e-11
    u=np.divide(cross(delta,right),div,out=np.zeros_like(div),where=okay)
    v=np.divide(cross(delta,left),div,out=np.zeros_like(div),where=okay)
    hit=okay&(u>1e-6)&(u<1-1e-6)&(v>1e-6)&(v<1-1e-6)
    i,j,u,v=i[hit],j[hit],u[hit],v[hit]
    z1=depth[i]+u*(depth[(i+1)%len(line)]-depth[i])
    z2=depth[j]+v*(depth[(j+1)%len(line)]-depth[j])
    if np.min(abs(z1-z2),initial=np.inf)<3e-3:
        return None
    return [(float(ii+uu),float(jj+vv)) if aa<bb else (float(jj+vv),float(ii+uu))
            for ii,jj,uu,vv,aa,bb in zip(i,j,u,v,z1,z2,strict=True)]


def classify(line):
    line=resample(line)
    if len(line)<8:
        raise ValueError("insufficient closed-curve sample")
    rng=np.random.default_rng(16191)
    directions=rng.normal(size=(56,3))
    found=[]
    for direction in directions:
        diagram=diagram_for(line,direction/np.linalg.norm(direction))
        if diagram is not None and len(diagram)<=20:
            found.append((len(diagram),determinant(diagram)))
    if not found:
        return {"minimum_crossings":None,"determinants":[],"trefoil":False}
    determinants=sorted({int(k) for _,k in found})
    return {"minimum_crossings":int(min(n for n,k in found)),"determinants":determinants,
            "trefoil":min(n for n,k in found)==3 and determinants==[3]}


def winding(field, index_curve):
    values=[]
    circle=np.arange(24)*2*np.pi/24
    for i in np.linspace(0,len(index_curve),24,endpoint=False).astype(int):
        tangent=index_curve[(i+3)%len(index_curve)]-index_curve[(i-3)%len(index_curve)]
        tangent/=np.linalg.norm(tangent)
        normal=np.cross(tangent,np.eye(3)[np.argmin(abs(tangent))])
        normal/=np.linalg.norm(normal)
        binormal=np.cross(tangent,normal)
        points=index_curve[i]+1.45*(np.cos(circle)[:,None]*normal+np.sin(circle)[:,None]*binormal)
        numbers=map_coordinates(field.real,points.T,order=1)+1j*map_coordinates(field.imag,points.T,order=1)
        delta=np.angle(np.roll(numbers,-1)*np.conj(numbers))
        values.append(int(round(np.sum(delta)/(2*np.pi))))
    return values


def analyze(field, axes):
    loops, ambiguity = zero_graph(field)
    candidate = []
    noncandidate=[]
    for closed,path in loops:
        if len(path)<7:
            continue
        scaled=np.array([np.interp(path[:,i],np.arange(len(axis)),axis) for i,axis in enumerate(axes)]).T
        distance=min(float(np.min(scaled[:,i]-axis[0])) for i,axis in enumerate(axes))
        distance=min(distance,min(float(np.min(axis[-1]-scaled[:,i])) for i,axis in enumerate(axes)))
        if closed and distance>.055 and len(path)>20:
            topology=classify(scaled)
        else:
            topology={"trefoil":False}
        if topology["trefoil"]:
            wind=winding(field,path)
            candidate.append((scaled,distance,topology,wind))
        else:
            noncandidate.append(scaled)
    if len(candidate)!=1:
        return {"trefoil":False,"trefoil_count":len(candidate),"components":len(loops),"ambiguities":ambiguity},None
    path,distance,diagram,wind=candidate[0]
    separation=min((float(np.min(np.linalg.norm(path[:,None,:]-q[None,:,:],axis=2)))
                    for q in noncandidate),default=999.)
    return {**diagram,"trefoil_count":1,"nearest_boundary":distance,"nearest_other_component":separation,
            "components":len(loops),"ambiguities":ambiguity,"winding":wind,
            "qualified":distance>.075 and separation>.11 and abs(sum(wind))>=22 and ambiguity==0},path
