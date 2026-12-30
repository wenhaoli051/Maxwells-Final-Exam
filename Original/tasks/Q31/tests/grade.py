"""Q31 binary grader. Never execute code from the submission."""

import hashlib
import json
from pathlib import Path
import sys

import numpy as np

sys.path[:0] = ["/tests","/app/public"]
from author_qualify import HOLD_COUNT, HOLD_SEEDS, HOLD_X
from evaluate import METHODS, SCENARIOS, finite_realization, moments_grid, widths
from link_physics import Channel
from validate import load, SPEC, FOLDER


def grade(answer, spec, truth):
    engine = Channel(spec)
    checks = {}
    diagnostics = {}
    design = {"ab":answer["ab_fraction"],"self":answer["self_permutation"]}
    periods = spec["private_replay_periods"]
    draws = {s:engine.realizations(seed,HOLD_COUNT,periods) for s,seed in HOLD_SEEDS.items()}
    for method in METHODS:
        rows = np.asarray(answer["analytical_ps2"][method])
        variance = moments_grid(engine,method,design[method])
        checks[f"{method}/trace_variance_with_covariance"] = bool(np.allclose(rows,variance,rtol=.005,atol=.006))
        replay = finite_realization(engine,method,design[method])
        for i,(own,ref) in enumerate(zip(answer["challenges"][method],replay,strict=True)):
            fields = ("variance_ps2","q95_width_ps","first_delays_ps")
            for label in fields:
                checks[f"{method}/exact_challenge_{i}/{label}"] = bool(
                    np.allclose(own[label],ref[label],rtol=.004,atol=.012))
            checks[f"{method}/exact_challenge_{i}/derivative_convergence"] = (
                0 <= own["relative_derivative_error"] < 7e-6)
        held = widths(engine,method,design[method],HOLD_X,draws,periods)
        bench = np.asarray(truth["held_out_widths_ps"][method])
        worst, target = float(np.max(held)),float(np.max(bench))
        checks[f"{method}/held_out_worst_case_95th_percentile"] = worst<=1.075*target+.3
        diagnostics[method] = {"held_out_width_ps":held.tolist(),"worst_width_ps":worst,
                                 "author_worst_ps":target,"challenge_truth":replay,
                                 "expected_analytic_ps2":variance.tolist()}
    return int(all(checks.values())),checks,diagnostics


def main():
    qualification = json.loads(Path("/tests/qualification.json").read_text())
    if (not qualification["qualified"] or qualification["spec_sha256"]!=
        hashlib.sha256((FOLDER/"link_spec.json").read_bytes()).hexdigest()):
        raise RuntimeError("VerificationFault: tested qualification absent or stale")
    reply, problems = load(Path("/app/submission"))
    if problems:
        result, checks, diag = 0,{"submission_protocol":False},{}
    else:
        result, checks, diag = grade(reply,SPEC,qualification)
    folder = Path("/logs/verifier")
    folder.mkdir(parents=True,exist_ok=True)
    (folder/"reward.txt").write_text(str(result)+"\n")
    (folder/"diagnostics.json").write_text(json.dumps({
        "reward":result,"checks":checks,"diagnostics":diag,"submission_problems":problems},
        indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
