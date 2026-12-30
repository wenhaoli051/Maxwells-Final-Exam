"""Organizer-owned geometry/material inputs. Never imports participant code."""
import hashlib,json,math
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
M=json.loads((HERE/'materials.json').read_bytes());PROTOCOL=json.loads((HERE/'protocol.json').read_bytes())
C0=299792.458

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,d):Path(p).parent.mkdir(parents=True,exist_ok=True);Path(p).write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')
def inside(p,poly):
 x,y=p;hit=False
 for a,b in zip(poly,poly[1:]+poly[:1]):
  if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:hit=not hit
 return hit

def material_at(p,regions,box=None):
 if box is not None and not(box[0]<p[0]<box[1] and box[2]<p[1]<box[3]):return 'outside'
 mat='air'
 for r in regions:
  if inside(p,r['polygon_yz_um']):mat=r['material']
 return mat

def split_edges(regions,box,extra=()):
 """Planar straight-line arrangement; classify actual Boolean interfaces on both sides."""
 polygons=[r['polygon_yz_um']for r in regions]+[[[box[0],box[2]],[box[1],box[2]],[box[1],box[3]],[box[0],box[3]]]]
 edges=[]
 for poly in polygons:
  for a,b in zip(poly,poly[1:]+poly[:1]):
   a=np.array(a,float);b=np.array(b,float)
   if np.linalg.norm(b-a)>1e-12:edges.append((a,b))
 if len(edges)>4096:raise ValueError('cross-section edge arrangement exceeds bounded verifier representation')
 edges.extend((np.asarray(a,float),np.asarray(b,float)) for a,b in extra)
 pieces={}
 for a,b in edges:
  v=b-a;vv=float(v@v);ts=[0.,1.]
  for c,d in edges:
   w=d-c;cross=lambda x,y:x[0]*y[1]-x[1]*y[0]
   det=cross(v,w)
   if abs(det)>1e-14:
    t=cross(c-a,w)/det;s=cross(c-a,v)/det
    if -1e-11<=t<=1+1e-11 and -1e-11<=s<=1+1e-11:ts.append(float(np.clip(t,0,1)))
   elif abs(cross(c-a,v))<1e-11:
    for x in(c,d):
     t=float((x-a)@v/vv)
     if -1e-11<=t<=1+1e-11:ts.append(float(np.clip(t,0,1)))
  ts=sorted(set(round(t,12)for t in ts))
  for l,h in zip(ts[:-1],ts[1:]):
   x=a+l*v;y=a+h*v
   if np.linalg.norm(y-x)<1e-10:continue
   key=tuple(sorted((tuple(np.round(x,11)),tuple(np.round(y,11)))))
   pieces[key]=(x,y)
 answer=[]
 for x,y in pieces.values():
  t=y-x;n=np.array([-t[1],t[0]])/np.linalg.norm(t);mid=(x+y)/2;eps=min(1e-7,np.linalg.norm(t)*1e-4)
  left=material_at(mid+eps*n,regions,box);right=material_at(mid-eps*n,regions,box)
  if left!=right:answer.append((x,y,left,right))
 return answer

def mesh_section(regions,box,step,elastic=False,drive=None):
 if not elastic:
  canonical=canonical_mode_section(regions,box,step)
  if canonical is not None:return canonical
 from netgen.geom2d import SplineGeometry
 import ngsolve as ng
 g=SplineGeometry();points={};domains={'lithium_niobate':1,'oxide':2,'air':0 if elastic else 3,'outside':0}
 def point(x):
  key=tuple(np.round(x,10))
  if key not in points:points[key]=g.AppendPoint(*key)
  return points[key]
 for a,b,l,r in split_edges(regions,box, [] if drive is None else [drive]):
  ld,rd=domains[l],domains[r]
  if ld==rd:continue
  label='interface'
  if not ld or not rd:
   mid=(a+b)/2
   label='fixed'if elastic and(abs(mid[0]-box[0])<1e-8 or abs(mid[0]-box[1])<1e-8 or abs(mid[1]-box[2])<1e-8)else'surface'
   if not elastic:label='wall'
   if elastic and drive is not None:
    p,q=np.asarray(drive,float);u=q-p
    dist=abs(np.cross(u,mid-p))/np.linalg.norm(u)
    t=float((mid-p)@u/(u@u))
    # Integrate a finite segment by exact geometric splitting where available plus a support mask.
    if dist<1e-8 and -1e-8<=t<=1+1e-8:label='drive'
  g.Append(['line',point(a),point(b)],leftdomain=ld,rightdomain=rd,bc=label)
 for name,idx in domains.items():
  if idx:
   g.SetMaterial(idx,name)
   g.SetDomainMaxH(idx,step*(.74 if elastic and idx==1 else 1.5 if not elastic and idx==2 else 1.65 if not elastic and idx==3 else 1.))
 return ng.Mesh(g.GenerateMesh(maxh=step if elastic else 1.65*step))

def refractive(w):
 d=M['dispersion'];ref=1.556
 def s(l,p):return math.sqrt(1+sum(a*l*l/(l*l-b)for a,b in p))
 return {k:n+s(w,d[key])-s(ref,d[key])for k,n,key in [('ordinary',2.211,'ordinary_AB_pairs'),('extraordinary',2.138,'extraordinary_AB_pairs'),('oxide',1.444,'oxide_AB_pairs')]}
def eps_material(w):
 n=refractive(w)
 return {'air':(1.,1.,1.),'oxide':(n['oxide']**2,)*3,'lithium_niobate':(n['ordinary']**2,n['extraordinary']**2,n['ordinary']**2)}
def lead(design,id):return next(x for x in design['optical']['leads']if x['id']==id)


def canonical_mode_section(regions,box,step):
 """Numerical canonicalization of any Boolean-equivalent uniform rectangular rib stack.
 No author size, branch parity or operating point is inspected. Other sections use the
 general planar arrangement. This preserves the prior mesh protocol where applicable.
 """
 from netgen.geom2d import SplineGeometry
 import ngsolve as ng
 from metrology import core_geometry
 c=core_geometry(regions);h=round(c['uniform_film_top_um'],12);top=round(c['LN_top_um'],12);w=round(c['raised_core_width_um'],12);center=round(c['raised_core_centroid_y_um'],12)
 if h<=0 or top<=h or w<=0:return None
 half=(box[1]-box[0])/2;z0,zp=box[2],box[3]
 if abs(center)>1e-11:return None # General translated/noncanonical sections remain on the general path.
 expected=[{'material':'oxide','polygon_yz_um':[[box[0],z0],[box[1],z0],[box[1],0],[box[0],0]]},{'material':'lithium_niobate','polygon_yz_um':[[box[0],0],[box[1],0],[box[1],h],[box[0],h]]},{'material':'lithium_niobate','polygon_yz_um':[[-w/2,h],[w/2,h],[w/2,top],[-w/2,top]]}]
 def signature(rr):
  groups={}
  for a,b,l,r in split_edges(rr,box):
   if np.linalg.norm(a-b)<1e-9:continue
   if abs(a[0]-b[0])<1e-8:axis=0;constant=(a[0]+b[0])/2;left,right=(l,r)if b[1]>a[1]else(r,l);lo,hi=sorted((a[1],b[1]))
   elif abs(a[1]-b[1])<1e-8:axis=1;constant=(a[1]+b[1])/2;left,right=(l,r)if b[0]>a[0]else(r,l);lo,hi=sorted((a[0],b[0]))
   else:return None
   key=(axis,round(float(constant),8),left,right);groups.setdefault(key,[]).append((float(lo),float(hi)))
  answer=[]
  for key,intervals in groups.items():
   merged=[]
   for lo,hi in sorted(intervals):
    if merged and lo<=merged[-1][1]+1e-8:merged[-1]=(merged[-1][0],max(hi,merged[-1][1]))
    else:merged.append((lo,hi))
   answer.extend((key,round(lo,8),round(hi,8))for lo,hi in merged)
  return sorted(answer)
 if signature(regions)!=signature(expected):return None
 g=SplineGeometry();b=half;v=w/2
 points=((-b,z0),(b,z0),(b,0),(b,h),(b,zp),(-b,zp),(-b,h),(-b,0),(v,h),(v,top),(-v,top),(-v,h))
 for y,z in points:g.AppendPoint(float(y),float(z))
 for a,b,l in((0,1,2),(1,2,2),(2,3,1),(3,4,3),(4,5,3),(5,6,3),(6,7,1),(7,0,2)):g.Append(['line',a,b],leftdomain=l,rightdomain=0,bc='wall')
 g.Append(['line',7,2],leftdomain=1,rightdomain=2,bc='lnoi_box')
 for a,b in zip((3,8,9,10,11,6),(8,9,10,11,6)):g.Append(['line',a,b],leftdomain=1,rightdomain=3,bc='lnoi_air')
 for idx,name,factor in((1,'lithium_niobate',1),(2,'oxide',1.5),(3,'air',1.65)):g.SetMaterial(idx,name);g.SetDomainMaxH(idx,factor*step)
 return ng.Mesh(g.GenerateMesh(maxh=1.65*step))
