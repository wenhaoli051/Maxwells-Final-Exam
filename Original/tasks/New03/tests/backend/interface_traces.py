"""One-sided electromagnetic traces at a flat anisotropic interface."""

import numpy as np
from scipy.interpolate import RegularGridInterpolator


def interface_traces(y,z,e,yline,zline,axis,sign):
    distinct=0 if axis==2 else 1
    normal,tangent=(y,z) if distinct==0 else (z,y)
    value=(yline,zline)[distinct]
    if not np.all(value==value[0]):
        raise ValueError('Interface monitor is not flat')
    dist=sign*(normal-value[0])
    targets=(yline,zline)[1-distinct]
    def trace(side):
        valid=np.flatnonzero(side*dist>1e-10)
        nearest=valid[np.argsort(abs(dist[valid]))[:2]]
        if len(nearest)!=2:
            raise ValueError('Source grid lacks samples in the adjacent medium')
        i,j=nearest
        m,n=np.take(e,i,axis=distinct),np.take(e,j,axis=distinct)
        projected=m+(n-m)*((value[0]-normal[i])/(normal[j]-normal[i]))
        method=RegularGridInterpolator((tangent,),projected,bounds_error=True)
        return method(targets[:,None])
    return trace(-1),trace(1)
