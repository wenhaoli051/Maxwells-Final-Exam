"""Cold outgoing Maxwell projection audit. No new Meep solve or active integration."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import time

import numpy as np
from scipy.sparse import diags
from scipy.sparse.linalg import eigs, spsolve


LENGTH = 10.
CELLS = (500, 1000)
MODE_COUNTS = (12, 20)
WAVENUMBERS = 2. * np.pi * np.linspace(1. / .866, 1. / .782, 121)
LABELS = ("uniform", "trial_profile")


def digest(source):
    return sha256(source.read_bytes()).hexdigest()














