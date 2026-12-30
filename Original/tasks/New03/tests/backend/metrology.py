"""Fixed relative retained-window definition plus separately recorded full-domain comparison."""
import numpy as np
from common import split_edges,material_at

def core_geometry(regions):
 ln=[r for r in regions if r['material']=='lithium_niobate'];points=np.array([p for r in ln for p in r['polygon_yz_um']]);top=float(points[:,1].max());low=float(points[:,1].min())
 # Objective uniform-film baseline: LN connected to substrate at the two fixed outer section walls.
 def film(y):
  zs=sorted(set([0.,*points[:,1]]));last=0.
  for a,b in zip(zs[:-1],zs[1:]):
   if a>=-1e-12 and material_at((y,(a+b)/2),regions)=='lithium_niobate' and abs(a-last)<1e-8:last=b
  return last
 baseline=min(film(-3.399999),film(3.399999));box=(-3.4,3.4,baseline,top+.1)
 boundary=[]
 for a,b,l,r in split_edges(regions,box):
  if(l=='lithium_niobate')==(r=='lithium_niobate'):continue
  boundary.append((a,b)if l=='lithium_niobate'else(b,a))
 area=sum(np.cross(a,b)for a,b in boundary)/2
 centroid=sum((a+b)*np.cross(a,b)for a,b in boundary)/(6*area)if abs(area)>1e-14 else np.array([0.,(top+low)/2])
 xs=[p[0]for e in boundary for p in e];width=max(xs)-min(xs)if xs else 6.8
 return {'raised_core_centroid_y_um':float(centroid[0]),'raised_core_width_um':float(width),'uniform_film_top_um':baseline,'LN_top_um':top,'volume_halfwidth_um':min(2.,width/2+.42),'primary_interface_halfwidth_um':1.43,'corner_trim_um':.045,'core_area_um2':float(area)}
