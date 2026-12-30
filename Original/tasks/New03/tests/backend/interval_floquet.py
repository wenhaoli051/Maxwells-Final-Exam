"""Outward interval enclosure of the conditional three-channel circuit."""

from itertools import product
import math
import time

import numpy as np


def outward(lo,hi):
    return math.nextafter(lo,-math.inf),math.nextafter(hi,math.inf)


def add(a,b):
    return outward(a[0]+b[0],a[1]+b[1])


def neg(a):
    return -a[1],-a[0]


def mul(a,b):
    terms=[v*w for v in a for w in b]
    return outward(min(terms),max(terms))


def div(a,b):
    if b[0]<=0:
        raise ValueError('Positive denominator bound required')
    return mul(a,outward(1/b[1],1/b[0]))


def square(a):
    ends=(a[0]**2,a[1]**2); lower=min(ends) if a[0]*a[1]>0 else 0.
    return outward(lower,max(ends))


def mod2(a):
    return add(square(a[0]),square(a[1]))


def inv(a):
    term=mod2(a)
    return div(a[0],term),div(neg(a[1]),term)


def positive_subbox(box, g, rf, matched, sigma=-1):
    ke,ko,laser,mismatch=box
    co=mul(add(ko,(.39,.39)),(.5,.5)); ce=mul(add(ke,(.10,.10)),(.5,.5))
    lower=(ce,add(add(mismatch,((sigma+1)*rf,)*2),neg(laser)))
    upper=(ce,add(add(mismatch,((sigma-1)*rf,)*2),neg(laser)))
    den=(co,neg(laser)); side=(0.,0.)
    for q,coupling in zip((lower,upper),g,strict=True):
        c=inv(q)
        weight=add(square((coupling.real,coupling.real)),square((coupling.imag,coupling.imag)))
        den=tuple(add(a,mul(weight,b)) for a,b in zip(den,c,strict=True))
        side=add(side,div(weight,mod2(q)))
    invden=inv(den)
    parent=mod2((add((1.,1.),neg(mul(ko,invden[0]))),neg(mul(ko,invden[1]))))
    side=div(mul(side,mul(ko,ke)),mod2(den))
    ratio=math.inf if parent[0]<=0 else side[1]/parent[0]
    return (parent,ratio,parent[0]>=.70 and ratio<=.03 if matched else parent[1]<=.12)


def certify(domain,couplings,rf,depth_limit=16,sigma=-1):
    pending=[(domain,0)]; leads=[]; failed=None
    width=[b-a for a,b in domain]
    while pending:
        box,depth=pending.pop()
        pieces=[positive_subbox(box,g,rf,k in (0,2),sigma=sigma) for k,g in enumerate(couplings)]
        if all(x[2] for x in pieces):
            leads.append([min(pieces[k][0][0] for k in (0,2)),max(pieces[k][0][1] for k in (1,3)),
                          max(pieces[k][1] for k in (0,2))])
            continue
        if depth>=depth_limit:
            failed=box
            break
        axis=max(range(len(box)),key=lambda i:(box[i][1]-box[i][0])/max(width[i],1e-20))
        a,b=box[axis]; split=(a+b)*.5
        left=list(box);right=list(box);left[axis]=(a,split);right[axis]=(split,b)
        pending.extend(((tuple(right),depth+1),(tuple(left),depth+1)))
    return {'certified':failed is None,'all_subboxes_accepted':len(leads),
            'undetermined_subbox':failed,
            'worst_bound':{'matched_power_lower':min(x[0] for x in leads),'reverse_power_upper':max(x[1] for x in leads),
                           'sideband_to_carrier_upper':max(x[2] for x in leads)} if failed is None else None}


def response(data,gs,rf,sigma=-1):
    ke,ko,x,d=data.T
    goal=[]
    for a,b in gs:
        low=.5*(ke+.10)-1j*(x-d-(sigma+1)*rf)
        high=.5*(ke+.10)-1j*(x-d-(sigma-1)*rf)
        den=.5*(ko+.39)-1j*x+abs(a)**2/low+abs(b)**2/high
        guided=np.sqrt(ko)/den
        carrier=abs(1.-np.sqrt(ko)*guided)**2
        side=ke*abs(guided)**2*((abs(a)/abs(low))**2+(abs(b)/abs(high))**2)
        internal=.39*abs(guided)**2+.10*abs(guided)**2*((abs(a)/abs(low))**2+(abs(b)/abs(high))**2)
        closure=float(np.max(abs(1.-carrier-side-internal)))
        goal.append((carrier,side/np.maximum(carrier,1e-30),closure))
    low=np.minimum(goal[0][0],goal[2][0]);up=np.maximum(goal[1][0],goal[3][0]);s=np.maximum(goal[0][1],goal[2][1]);
    margin=np.min(np.column_stack(((low-.70)/.30,(.12-up)/.12,(.03-s)/.03)),axis=1)
    return low,up,s,margin,max(t[2] for t in goal)


def check_box(box,gs,rf,sigma=-1):
    nums=np.array(list(product(*(np.linspace(*axis,3) for axis in box))))
    a,b,c,margin,err=response(nums,gs,rf,sigma=sigma)
    j=int(np.argmin(margin))
    return {'tested_explicit_box_corners_and_interiors':len(nums),
            'some_true_point_fails':bool(margin[j]<0.),'lowest_scaled_margin':float(margin[j]),
            'worst_actual_point':nums[j].tolist(),'matched_power':float(a[j]),'reverse_power':float(b[j]),
            'sideband_ratio':float(c[j]),'action_balance_residual':err}


def certificate(domain,gs,rf,*,deadline,sigma=-1):
    widths=np.array([b-a for a,b in domain]); q=[(domain,0)]; laws=[]; uncertain=None; why=None
    while q:
        box,depth=q.pop()
        chunks=[positive_subbox(box,g,rf,k in (0,2),sigma=sigma) for k,g in enumerate(gs)]
        if all(x[2] for x in chunks):
            laws.append([min(chunks[k][0][0] for k in (0,2)),max(chunks[k][0][1] for k in (1,3)),max(chunks[k][1] for k in (0,2))])
            continue
        if depth>=24 or time.monotonic()>deadline:
            uncertain=box;why='bounded_interval_subdivision_ended';break
        # Prioritize subdivision of the axes that most tighten the undecided functional, using
        # its actual interval widths and only outward numerical operations in the child boxes.
        widths_now=np.array([hi-lo for lo,hi in box]); axes=np.argsort(widths_now/widths)[-2:]
        options=[]
        for axis in axes:
            a,b=box[axis];mid=(a+b)/2
            left=list(box);right=list(box);left[axis]=(a,mid);right[axis]=(mid,b)
            c=(tuple(left),tuple(right)); score=0.
            for cand in c:
                for i,g in enumerate(gs):
                    p,r,_=positive_subbox(cand,g,rf,i in (0,2),sigma=sigma)
                    violation=max((.70-p[0])/.30,(r-.03)/.03) if i in (0,2) else (p[1]-.12)/.12
                    score=max(score,violation)
            options.append((score,c))
        _,children=min(options,key=lambda p:p[0]); q.extend((k,depth+1) for k in reversed(children))
    numbers=None
    if uncertain is None:
        numbers={'matched_carrier_lower':min(x[0] for x in laws),'reverse_carrier_upper':max(x[1] for x in laws),
                 'matched_sideband_ratio_upper':max(x[2] for x in laws)}
    return {'all_parameter_subboxes_certified':uncertain is None,'separate_certified_subboxes':len(laws),
            'outward_enclosure':numbers,'undetermined_subbox':uncertain,'remaining_reason':why,
            'direct_probe_of_uncertified_box':None if uncertain is None else check_box(uncertain,gs,rf,sigma=sigma)}
