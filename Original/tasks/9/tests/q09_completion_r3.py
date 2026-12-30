"""Q09 bounded completion of r2 diagnostics, preserving its partial evidence."""
import argparse,hashlib,json,platform,time
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
from scipy.sparse.linalg import eigs
from q09_pec_dtn import Junction,Budget,write
from q09_validate_modes_r2 import eigpole,jsoncopy

def deembed(J,k,S):
    qh,_=J.longitudinal(complex(k))
    # All four straight leads have equal declared length; move reference planes to mouths.
    return np.exp(-2j*qh[0]*J.g["lead"]/J.h)*S
