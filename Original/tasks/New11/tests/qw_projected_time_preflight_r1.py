"""Short causal Maxwell–QW time evolution checked against independent complex poles."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import time

import numpy as np
from scipy.constants import speed_of_light,elementary_charge,epsilon_0,hbar,Boltzmann
from scipy.linalg import expm
from scipy.special import expit,roots_legendre

from constant_flux_cold_basis_audit_r1 import digest,LENGTH
from quantum_well_sheet_model import (CARRIER_RECOMBINATION,DIPOLE,ELECTRON_EFFECTIVE_MASS,GAP_EV,
                                       HOLE_EFFECTIVE_MASS,POLARIZATION_DEPHASING,REDUCED_MASS)
from qw_linear_current_audit_r1 import OMEGA_REFERENCE, integration,dielectric
from qw_longitudinal_onset_r1 import T_EFFECTIVE


C = speed_of_light*1.e-6
EP = 1.e6
NP = 1.e16
RULE = "31_near_band_1p2_eV"
STEPS = (.00040,.00020)
TIME = 1.6
T0 = 300.
REFERENCE = OMEGA_REFERENCE*1.e-12
RELAX = CARRIER_RECOMBINATION*1.e-12
DEPHASE = POLARIZATION_DEPHASING*1.e-12
COHERENT = DIPOLE*EP/hbar*1.e-12
















