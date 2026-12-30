"""Read the wider genuinely discovered onset spectrum about the same saved bright states."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import time

import numpy as np

from outgoing_carrier_sidebands_r2 import TangentSideband
from outgoing_carrier_sidebands_r1 import solve_near
from nonlinear_outgoing_cw_r1 import C, COHERENT, digest
from qw_projected_time_preflight_r1 import DEPHASE, NP


ORIGIN_SHA = '4612c10291269cd7a76dfec34b5597a8a7e8f5afff9fe57181d572d164e05c37'
FIVE_SHA = '37b86cfba443bf1ba5ffb709d7769a1c33cb4ae591edf06b4037cb99c0b2955c'
ALIASES = {'uniform':'uniform','trial_profile':'modulated'}


def union_rectangles(nominations):
    values = []
    for center in sorted(nominations):
        lower,upper = center-4.,center+4.
        if values and lower<=values[-1][1]:
            values[-1][1] = upper
        else:
            values.append([lower,upper])
    return values










