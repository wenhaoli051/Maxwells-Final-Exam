"""Real periodic, fixed-beta vector Meep in the chosen rectangular supercell."""

import meep as mp
import numpy as np


def band_probe(section,reduced,beta,window,resolution):
    vectors,polygons=section
    axes=np.asarray(vectors,float)
    nominal=np.linalg.norm(axes,axis=1)
    orthogonal=axes/nominal[:,None]
    if abs(orthogonal[0]@orthogonal[1])>1e-7:
        raise ValueError('Supply the orthogonal representation of the repeated cladding')
    islands=[]
    ext=np.asarray([2*round(.5*x*resolution)/resolution for x in nominal])
    scale=ext/nominal
    if np.max(abs(scale-1))>.025:
        raise ValueError('Submitted cladding dimensions cannot be represented on the protected even Yee grid')
    for shape in polygons:
        xy=(np.asarray(shape)@orthogonal.T)*scale
        for i in (-1,0,1):
            for j in (-1,0,1):
                p=xy+np.array([i,j])*ext
                if np.all(np.min(p,axis=0)<=ext/2) and np.all(np.max(p,axis=0)>=-ext/2):
                    islands.append(mp.Prism([mp.Vector3(*q) for q in p],height=mp.inf,material=mp.air))
    source=[]
    monitors={}
    ff=sum(window)/2
    k=mp.Vector3(*list(np.asarray(reduced)/ext),beta)
    bloch_phase=np.exp(1j*np.pi*sum(reduced))
    for comp,x,y,amplitude in (('Ex',-.74/3,-.36/np.sqrt(3),1.),
                                ('Ey',-1.08/3,-.52/np.sqrt(3),.89j),
                                ('Ez',-.61/3,-.64/np.sqrt(3),.53-.17j),
                                ('Hx',-1.16/3,-.28/np.sqrt(3),.34+.32j)):
        field=getattr(mp,comp)
        here=mp.Vector3(x*ext[0],y*ext[1])
        other=here+mp.Vector3(*(ext/2))
        temporal=mp.GaussianSource(ff,fwidth=.055)
        source.extend((mp.Source(temporal,field,center=here,amplitude=amplitude),
                       mp.Source(temporal,field,center=other,amplitude=amplitude*bloch_phase)))
        monitors[comp]=[mp.Harminv(field,p,ff,.050) for p in (here,other)]
    sim=mp.Simulation(cell_size=mp.Vector3(*ext),geometry=islands,default_material=mp.Medium(epsilon=2.10),
                      sources=source,k_point=k,kz_2d='complex',force_complex_fields=True,
                      dimensions=2,resolution=resolution,eps_averaging=True)
    try:
        sim.run(*(mp.after_sources(probe) for pair in monitors.values() for probe in pair),
                until_after_sources=1100.)
    finally:
        sim.reset_meep()
    groups=[]
    modes=[]
    for label,(left,right) in monitors.items():
        for a in left.modes:
            if right.modes:
                b=min(right.modes,key=lambda pole:abs(a.freq-pole.freq))
                pairs=np.array([a.freq,b.freq,a.decay,b.decay,abs(a.err),abs(b.err),
                                abs(a.amp),abs(b.amp)])
                if not np.isfinite(pairs).all() or max(abs(pairs[2:4]))>4e-4:
                    continue
                mismatch=abs(b.amp-a.amp*bloch_phase)/max(.5*(abs(a.amp)+abs(b.amp)),1e-30)
                if abs(a.freq-b.freq)<7e-5 and max(pairs[4:6])<2e-4 and mismatch<.25:
                    modes.append((float(.5*(a.freq+b.freq)),label,float(mismatch)))
    for row in sorted(modes):
        if not groups or row[0]-groups[-1][0][0]>8e-5:
            groups.append([])
        groups[-1].append(row)
    frequencies=[float(np.mean([row[0] for row in c])) for c in groups if len({row[1] for row in c})>=2]
    pair=min(zip(frequencies[:-1],frequencies[1:],strict=True),
             key=lambda p:abs(p[0]-window[0])+abs(p[1]-window[1]),default=None)
    if pair and (max(abs(p-q) for p,q in zip(pair,window,strict=True))>.0019
                 or not .001< pair[1]-pair[0]<.012):
        pair=None
    return {'beta':beta,'resolution':resolution,'reduced_k':reduced,'cell_scales':scale.tolist(),
            'resolved_candidates':frequencies,'bracket':pair,'translation_paired_probe_groups':groups}
