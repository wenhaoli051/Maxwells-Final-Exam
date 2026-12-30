"""Public draft for reproducible silica–air fibre geometry files."""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path


SCHEMA = 'new06-fibre-design-v1'
MAX_BYTES = 1_000_000
EPSILON = 2.10


def numeric(x):
    return type(x) in (int,float) and math.isfinite(x)


def between(x,lo,hi):
    return numeric(x) and lo<=x<=hi


def point(p):
    return isinstance(p,list) and len(p)==2 and all(between(v,-20.,20.) for v in p)


def determinant(a,b):
    return a[0]*b[1]-a[1]*b[0]


def offset(a,b):
    return a[0]-b[0],a[1]-b[1]


def strict_json(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size>MAX_BYTES:
        raise ValueError('design.json must be a small, local regular file')

    def pair_list(items):
        data={}
        for k,v in items:
            if k in data:
                raise ValueError(f'Duplicate JSON key: {k}')
            data[k]=v
        return data

    return json.loads(path.read_bytes(),object_pairs_hook=pair_list)


def outline(raw):
    if not isinstance(raw,list) or not 3<=len(raw)<=32 or not all(point(p) for p in raw):
        raise ValueError('Each hole is a convex polygon with 3 to 32 normalized xy vertices')
    vertices=[tuple(v) for v in raw]
    for i,v in enumerate(vertices):
        side=offset(vertices[(i+1)%len(vertices)],v)
        if math.hypot(*side)<.002:
            raise ValueError('Zero or unresolved polygon edge')
        # A strict left-side condition for every vertex excludes self-intersection.
        if min(determinant(side,offset(w,v)) for j,w in enumerate(vertices)
               if j not in (i,(i+1)%len(vertices)))<=1e-10:
            raise ValueError('Write hole vertices as a convex, counterclockwise boundary')
    area=.5*sum(determinant(v,w) for v,w in zip(vertices,vertices[1:]+vertices[:1],strict=True))
    if area<.004:
        raise ValueError('Air polygon is below the declared simulation geometry scale')
    return tuple(vertices)


def separated(a,b):
    for boundary in (a,b):
        for o,p in zip(boundary,boundary[1:]+boundary[:1],strict=True):
            side=offset(p,o)
            normal=(-side[1],side[0])
            aa=[normal[0]*x+normal[1]*y for x,y in a]
            bb=[normal[0]*x+normal[1]*y for x,y in b]
            if max(aa)+1e-10<min(bb) or max(bb)+1e-10<min(aa):
                return True
    return False


def polygons(raw,max_count):
    if not isinstance(raw,list) or not 1<=len(raw)<=max_count:
        raise ValueError('Unexpected number of air holes for this section')
    return tuple(outline(v) for v in raw)


def box(poly):
    x,y=zip(*poly)
    return min(x),max(x),min(y),max(y)


def check_local_disjoint(holes):
    rows=sorted([(box(h),h) for h in holes],key=lambda p:p[0][0])
    for i,((xmin,xmax,ymin,ymax),a) in enumerate(rows):
        for ((u0,u1,v0,v1),b) in rows[i+1:]:
            if u0>xmax+1e-10:
                break
            if ymin<v1+1e-10 and v0<ymax+1e-10 and not separated(a,b):
                raise ValueError('Two air holes touch or overlap')


def require_record(value,keys):
    if not isinstance(value,dict) or set(value)!=set(keys):
        raise ValueError('Expected JSON fields: '+', '.join(keys))


def cell(data):
    require_record(data,['vectors','air_polygons'])
    v=data['vectors']
    if not isinstance(v,list) or len(v)!=2 or not all(point(p) for p in v):
        raise ValueError('Use two real in-plane lattice vectors')
    if not .3<=determinant(*v)<=10.:
        raise ValueError('Keep the positive cell area in the declared compact range')
    a,b=v
    if not all(.65<=math.hypot(*v)<=4.2 for v in (a,b)):
        raise ValueError('Keep both translation lengths in the declared compact range')
    det=determinant(a,b)
    if det<=.30*math.hypot(*a)*math.hypot(*b):
        raise ValueError('Periodic vectors are too close to collinear')
    base=polygons(data['air_polygons'],40)
    for hole in base:
        centroid=tuple(sum(p[j] for p in hole)/len(hole) for j in (0,1))
        frac=lambda x:(determinant(x,b)/det,determinant(a,x)/det)
        if max(abs(x) for x in frac(centroid))>.500001:
            raise ValueError('Put the center of each representative air hole in the centered cell')
        if any(max(abs(t) for t in frac(offset(p,centroid)))>=.75 for p in hole):
            raise ValueError('A representative polygon is too broad for the periodic validation')
    periodic=tuple(tuple((x+i*a[0]+j*b[0],y+i*a[1]+j*b[1]) for x,y in h)
                   for h in base for i in (-2,-1,0,1,2) for j in (-2,-1,0,1,2))
    check_local_disjoint(periodic)
    return tuple(tuple(p) for p in v),base


def finite(data,radius):
    require_record(data,['air_polygons'])
    outlines=polygons(data['air_polygons'],650)
    if max(math.hypot(*v) for poly in outlines for v in poly)>radius:
        raise ValueError('A finite hole extends beyond the declared geometric radius')
    check_local_disjoint(outlines)
    return outlines


def canonical(path):
    data=strict_json(path)
    require_record(data,['schema','epsilon_silica','axial_slices','parent','uniform_samples',
                         'evaluation_radius','core_radius','vortex','unwound'])
    if data['schema']!=SCHEMA or data['epsilon_silica']!=EPSILON:
        raise ValueError('Set the shared schema and constant normalized silica permittivity')
    cuts=data['axial_slices']
    if (not isinstance(cuts,list) or len(cuts)!=3 or not all(between(b,1.8,2.2) for b in cuts)
            or not cuts[0]<cuts[1]<cuts[2]):
        raise ValueError('Use three ordered normalized axial Bloch numbers')
    parent=cell(data['parent'])
    winds=data['uniform_samples']
    if not isinstance(winds,list) or not 5<=len(winds)<=8:
        raise ValueError('Record five to eight uniform mass phases')
    angles=[]
    layouts=[]
    for sample in winds:
        require_record(sample,['mass_phase_rad','cell'])
        theta=sample['mass_phase_rad']
        if not between(theta,0,2*math.pi) or angles and theta<=angles[-1]:
            raise ValueError('Record ordered uniform mass phases in [0, 2pi]')
        angles.append(theta)
        layouts.append(cell(sample['cell']))
    if any(v!=layouts[0][0] for v,_ in layouts[1:]):
        raise ValueError('All uniform patterns must use an identical physical supercell')
    radius=data['evaluation_radius']
    if not between(radius,7.,12.) or not between(data['core_radius'],1.,4.5):
        raise ValueError('Use the public compact radial and core calculation bounds')
    actual=finite(data['vortex'],radius)
    control=finite(data['unwound'],radius)
    if len(actual)!=len(control):
        raise ValueError('The no-winding control must preserve the finite air-hole count')
    if data['vortex']==data['unwound']:
        raise ValueError('Supply separate candidate and no-winding physical structures')
    return {'axial_slices':cuts,'parent':parent,'uniform_samples':list(zip(angles,layouts,strict=True)),
            'evaluation_radius':radius,'core_radius':data['core_radius'],'vortex':actual,'unwound':control}


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('design',type=Path)
    cli.add_argument('--snapshot-hash',action='store_true')
    a=cli.parse_args()
    parsed=canonical(a.design)
    reply={'accepted_format':True,'vortex_holes':len(parsed['vortex']),'control_holes':len(parsed['unwound']),
           'validated_only_geometry':True}
    if a.snapshot_hash:
        reply['candidate_sha256']=sha256(a.design.read_bytes()).hexdigest()
    print(json.dumps(reply,allow_nan=False))
