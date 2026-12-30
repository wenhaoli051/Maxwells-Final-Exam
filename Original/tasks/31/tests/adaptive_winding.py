"""Resolve outgoing sideband determinant contours with adaptive phase sampling."""

import numpy as np
from scipy.optimize import root

from nonlinear_outgoing_cw_r1 import C, COHERENT
from qw_projected_time_preflight_r1 import DEPHASE, NP


def xy(value):
    return [float(value.real),float(value.imag)]


def increments(a,b):
    return float(np.angle(b*np.conj(a)))


def denominators(model,lower,upper,radius):
    """Use the registered material analyticity bound with the actual contour radius."""
    gap = DEPHASE-radius
    e = abs(model.e)
    derivative = abs(model.wn)@model.m.states
    margin = lower-4.*COHERENT**2/(NP*gap)*e**2*derivative
    if gap<=0. or min(margin)<=0.:
        return {'passed':False}
    driving = COHERENT/NP*(2.*COHERENT/gap*(abs(model.w)@model.m.states)*e+abs(model.z))
    polarized = 2./gap*(abs(model.wn)@abs(model.m.chi))
    k = (model.center+np.hypot(radius,upper))/C
    n = np.sqrt(max(model.epsilon)+abs(model.m.anchor)+2./gap*sum(abs(model.m.chi)))
    dx = model.dx/2.
    amplitude = (abs(model.cw_at_left[:,0])+dx*model.center/C*abs(model.cw_at_left[:,1]))*np.exp(
        abs(model.cw_index.imag)*model.center/C*dx)
    feedback = float(max(k*k*dx*dx*np.exp(k*n*dx)*polarized*amplitude*driving/margin))
    return {'passed':feedback<1.,'min_local_carrier_margin':float(min(margin)),
            'max_feedback_inf_norm':feedback,'minimum_polarization_denominator':gap}


def winding(evaluate,box,start_nodes,deepest_nodes):
    xlo,xhi,ylo,yhi = box
    corners = np.array([xlo+1j*ylo,xhi+1j*ylo,xhi+1j*yhi,xlo+1j*yhi])
    nodes = [z for a,b in zip(corners,np.roll(corners,-1),strict=True) for z in np.linspace(a,b,start_nodes,endpoint=False)]
    refined = []
    def refine(a,b,da,db,edge_fraction):
        midpoint = (a+b)*.5
        dm = evaluate(midpoint)
        halves = increments(da,dm),increments(dm,db)
        full = increments(da,db)
        needs_more = (max(*(abs(x) for x in halves),abs(full))>.42 or abs(sum(halves)-full)>.01
                      or abs(dm)<.81*min(abs(da),abs(db)) or min(abs(da),abs(db),abs(dm))<.005)
        if needs_more and edge_fraction>1./deepest_nodes:
            refine(a,midpoint,da,dm,.5*edge_fraction)
            refine(midpoint,b,dm,db,.5*edge_fraction)
        else:
            refined.extend(((a,da),(midpoint,dm)))
    for a,b in zip(nodes,nodes[1:]+nodes[:1],strict=True):
        refine(a,b,evaluate(a),evaluate(b),1./start_nodes)
    phases = [increments(a[1],b[1]) for a,b in zip(refined,refined[1:]+refined[:1],strict=True)]
    number = sum(phases)/(2*np.pi)
    peak = max(abs(x) for x in phases)
    delta = min(abs(x[1]) for x in refined)
    guesses = sorted(refined,key=lambda x:abs(x[1]))
    roots = []
    for p,value in guesses:
        if all(abs(p-t)>.08 for t in roots):
            roots.append(p)
        if len(roots)>=12:
            break
    return {'count': round(number),'max_step_rad':peak,'min_abs_determinant':float(delta),
            'boundary_min_z':xy(guesses[0][0]),'num_real_boundary_evaluations':len(refined),
            'equivalent_adaptive_nodes_per_edge':deepest_nodes,
            'valid':bool(abs(number-round(number))<1.e-8 and round(number)>=0 and peak<1.35 and delta>1.e-5)},roots


def in_box(pole,box):
    xlo,xhi,ylo,yhi = box
    return xlo<pole.real<xhi and ylo<pole.imag<yhi


def find_more(model,evaluate,mobile,box,found,guesses,maximum):
    old = [complex(*x['pole_real_imag']) for x in found]
    xlo,xhi,ylo,yhi = box
    fallback = [complex(x,y) for y in np.linspace(ylo+.2,yhi-.2,13) for x in (-2.8,-1.5,0.,1.5,2.8)]
    accepted = []
    seeds = []
    def residual(vector):
        z = complex(*vector)
        if not np.isfinite(vector).all() or not in_box(z,(xlo-1.,xhi+1.,ylo-1.,yhi+1.)):
            return (1.,1.)
        answer = evaluate(z)
        return answer.real,answer.imag
    for seed in (*guesses,*fallback):
        if len(accepted)>=maximum:
            break
        fit = root(residual,xy(seed),method='hybr',options={'xtol':2.e-9,'maxfev':85})
        pole = complex(*fit.x)
        err = float(np.linalg.norm(residual(fit.x)))
        seeds.append({'initial':xy(seed),'pole':xy(pole) if np.isfinite(fit.x).all() else None,'residual':err})
        if err>=2.e-8 or not in_box(pole,box) or any(abs(pole-v)<.001 for v in (*old,*accepted)):
            continue
        matrix,margin = model.propagate(pole,mobile)
        if min(np.linalg.svd(matrix,compute_uv=False))<5.e-7 and (margin is None or margin>1.e-8):
            accepted.append(pole)
    return accepted,seeds


