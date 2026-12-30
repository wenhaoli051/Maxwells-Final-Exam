"""Author evaluation and figures for the Q31 link, using real matrix products."""

import json
from pathlib import Path

import numpy as np

from link_physics import Channel, integer_group_transports


METHODS = ("ab","self")
SCENARIOS = ("weak","moderate")
CASES = ((-0.63,"moderate",8219),(.47,"weak",3079))
PERIODS_CHALLENGE = 7
COUNT_CHALLENGE = 48


def finite_realization(channel, method, design):
    diagnostics = []
    for x,s,seed in CASES:
        draws = channel.realizations(seed,COUNT_CHALLENGE,PERIODS_CHALLENGE)
        args = method,design,s
        u,du = channel.cascade(*args,x,PERIODS_CHALLENGE,draws)
        sample = channel.metrics(u,du)
        step = 2e-7
        plus = channel.cascade(*args,x+step,PERIODS_CHALLENGE,draws)[0]
        minus = channel.cascade(*args,x-step,PERIODS_CHALLENGE,draws)[0]
        fd = (plus-minus)/(2*channel.omega*step)
        defect = np.linalg.norm(du-fd)/np.linalg.norm(du)
        diagnostics.append({"variance_ps2":sample["variance"],"q95_width_ps":sample["q95_width"],
                            "first_delays_ps":sample["eigenvalues"][0].tolist(),
                            "relative_derivative_error":float(defect)})
    return diagnostics


def moments_grid(channel, method, design, independent_errors=False):
    p = channel.spec
    return np.asarray([[[[channel.moments(method,design,s,x,k,error,shared_independent=independent_errors)[0]
                           for error in p["analytical_noise_cases"]] for k in p["analytical_periods"]]
                         for x in p["analytical_x"]] for s in SCENARIOS])


def widths(channel, method, design, positions, realizations, periods, chromatic=True, reversed_permuter=False):
    vals = []
    for s in SCENARIOS:
        local = []
        for x in positions:
            u,du = channel.cascade(method,design,s,x,periods,realizations[s],chromatic=chromatic,
                                   reversed_permuter=reversed_permuter)
            local.append(channel.metrics(u,du)["q95_width"])
        vals.append(local)
    return np.asarray(vals)






