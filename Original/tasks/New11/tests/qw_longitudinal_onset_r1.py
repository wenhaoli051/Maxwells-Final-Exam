"""Explicit full-overlap longitudinal QW idealization, onsets and passive controls."""

import argparse
import json
from pathlib import Path
import time

import numpy as np
from scipy.optimize import root

from constant_flux_cold_basis_audit_r1 import digest
from quantum_well_sheet_model import (CARRIER_RECOMBINATION, POLARIZATION_DEPHASING,
                                       steady_unsaturated_sheet_density, quasi_fermi_levels)
from qw_linear_current_audit_r1 import (K_EXTENT, OMEGA_PER_K, RESONATOR_UM, WAFER_QW_UM,
                                       dielectric, integration, onsets, residual)


T_EFFECTIVE = WAFER_QW_UM*1.e-6
LABELS = ("uniform","trial_profile")












