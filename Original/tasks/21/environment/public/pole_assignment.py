"""Assign measured native FDTD poles to fine-mesh guided modes."""

from itertools import product
from math import asin, pi, sin


LONGITUDINAL_BLOCH = 2.055
COURANT = .50
ADMISSION = 4.5e-4


def predicted(continuous_frequency, resolution):
    """Leading Yee dispersion at fixed longitudinal Bloch wave number."""
    dt=COURANT/resolution
    x=pi*LONGITUDINAL_BLOCH/resolution
    return asin(pi*dt*continuous_frequency*sin(x)/x)/(pi*dt)


def assign(continuum, measured, resolution):
    expected=[predicted(f,resolution) for f in continuum]
    allowed=[[j for j,row in enumerate(measured)
              if abs(row["f"]-expected_f)<=ADMISSION
              and abs(complex(*row["err"])) <= ADMISSION/4
              and row["amplitude"]>0.]
             for expected_f in expected]
    usable=[choice for choice in product(*allowed)
            if len(set(choice))==len(choice)
            and all(measured[b]["f"]>measured[a]["f"] for a,b in zip(choice[:-1],choice[1:]))]
    if len(usable)!=1:
        return [],{"resolved":False,"admissible_ordered_assignments":len(usable),"predicted":expected}
    chosen=[measured[j] for j in usable[0]]
    return chosen,{"resolved":True,"predicted":expected,
                   "measured":[row["f"] for row in chosen],
                   "residual":[row["f"]-f for row,f in zip(chosen,expected,strict=True)]}
