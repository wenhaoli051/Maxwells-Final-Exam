"""Read the Kekulé winding from the actual silica thicknesses."""

import math

import numpy as np


def aperture_sites(polygons,basis):
    array=[np.asarray(h,float) for h in polygons]
    centers=np.array([p.mean(axis=0) for p in array])
    lattice_origin=centers[np.argmin(np.linalg.norm(centers,axis=1))]
    native=np.linalg.solve(np.asarray(basis,float).T,(centers-lattice_origin).T).T
    indices=np.rint(native).astype(int)
    nominal=np.linalg.norm((native-indices)@np.asarray(basis,float),axis=1)
    if np.max(nominal)>.18 or len(np.unique(indices,axis=0))!=len(array):
        raise ValueError('Cannot identify holes and connecting silica struts on one triangular basis')
    return {tuple(k):(p,c) for k,p,c in zip(indices,array,centers,strict=True)}


def strut(p,q):
    aperture,center=p
    neighbor,forward=q
    separation=forward-center
    span=np.linalg.norm(separation)
    tangent=separation/span
    return float(np.min(neighbor@tangent)-np.max(aperture@tangent)),span,tangent


def triangle_bank(sites):
    output=[]
    for i,j in sites:
        neighbors=((i+1,j),(i,j+1))
        if not all(key in sites for key in neighbors):
            continue
        points=(sites[i,j],*(sites[key] for key in neighbors))
        centroid=np.mean([point[1] for point in points],axis=0)
        moment=0j
        thickness=[]
        for left,right in zip(points,points[1:]+points[:1],strict=True):
            width,span,d=strut(left,right)
            if width<=0 or not .76<span<1.24:
                raise ValueError('Actual neighboring holes do not define separated silica struts')
            outward=complex(d[1],-d[0])
            moment+=2./3*width*outward
            thickness.append(width)
        output.append((i,j,centroid,moment,thickness))
    return output


def curve(bank,radius,half_window,hand):
    rows=[(math.atan2(*center[::-1]),z*np.exp(-hand*2j*np.pi*(i+2*j)/3),widths)
          for i,j,center,z,widths in bank if abs(np.linalg.norm(center)-radius)<half_window]
    if len(rows)<18:
        raise ValueError('The selected annular readout contains too few complete silica triangles')
    angles,cvalues,widths=zip(*sorted(rows,key=lambda row:row[0]))
    angles=np.asarray(angles)
    c=np.asarray(cvalues)
    strength=np.abs(c)
    if min(strength)<1e-6:
        return {'harmonics':{},'resolved':False,'samples':len(c),'average_modulation':float(np.mean(strength))}
    phase=c/strength
    increments=np.angle(np.roll(phase,-1)*phase.conj())
    harmonics={str(i):float(abs(np.mean(phase*np.exp(-1j*i*angles)))) for i in (-2,-1,0,1,2)}
    return {'resolved':True,'samples':len(c),'winding':int(round(float(np.sum(increments)/(2*np.pi)))),
            'max_phase_step':float(np.max(np.abs(increments))),
            'mean_total_strut_width':float(np.mean(np.sum(widths,axis=1))),
            'average_modulation':float(np.mean(strength)),'harmonics':harmonics}


def measure(polygons,basis,core,outer):
    cells=triangle_bank(aperture_sites(polygons,basis))
    radius=.5*(core+min(outer-2.,8.))
    result={}
    for hand in (-1,1):
        result[str(hand)]=curve(cells,radius,.60,hand)
    return {'annulus_radius_a':radius,'band_half_width_a':.60,'tested_handedness':result,
            'triangle_count':len(cells)}


def strongest(record):
    eligible=[r for r in record['tested_handedness'].values() if r['resolved']]
    if not eligible:
        return None
    return max(eligible,key=lambda v:max(v['harmonics'].values()))
