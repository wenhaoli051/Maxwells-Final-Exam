"""Draft isolated grader for a Meep-calibrated active-ridge design."""

from hashlib import sha256
import json
from pathlib import Path
import shutil
import stat
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

import numpy as np


TESTS = Path(__file__).resolve().parent
PUBLIC = Path("/app/public")
sys.path.insert(0, str(TESTS))
sys.path.insert(1, str(PUBLIC))

from physics import PUMPS, gates, geometry_data, modes, qualified_geometry, windows
from active_array_study import RELAX, far_matrix
from simulate import mp, registered_calibration
from validate import InvalidProposal, active_file, file_hash, parse, read, read_theory, validate


ROOT = Path("/app/submission")
LOGS = Path("/logs/verifier")
PROOF = Path("/run/photonics-required-solver-use.json")
BOOK = TESTS / "private" / "acceptance.json"
BOOK_SHA = "ba7d3770e1a3afaa4da74fe76852ff20a8471004ea530354b7630d465c20ceeb"
HEX = frozenset("0123456789abcdef")


def protected(root, meta):
    record = PROOF.lstat()
    if not stat.S_ISREG(record.st_mode) or record.st_uid != 0 or stat.S_IMODE(record.st_mode) != 0o600:
        raise RuntimeError("Protected solver record has invalid permissions")
    proof = read(PROOF)
    design = file_hash(root / "design.json")
    attempt = proof.get("attempt", {})
    rows = proof.get("receipts")
    if (proof.get("schema") != "photonics-required-solver-use-v1"
            or proof.get("candidate_sha256") != design or attempt.get("geometry_sha256") != design
            or not isinstance(rows, list) or len(rows) > 128):
        raise RuntimeError("Protected solver record is not bound to the stopped design")
    if not rows and attempt["status"] in ("failure", "diagnose_nonzero"):
        raise RuntimeError("Authoritative Meep tool failed during a registered solve")
    expected = {"candidate_sha256": design, "solver": "Meep", "version": mp.__version__,
                "metadata_sha256": file_hash(root / "meep" / "metadata.json"),
                "raw_members_sha256": meta["raw_members_sha256"]}
    count = sum(isinstance(row, dict) and row.get("origin") in ("codex_cli_mcp", "oracle_control")
                and isinstance(row.get("receipt_sha256"), str) and len(row["receipt_sha256"]) == 64
                and set(row["receipt_sha256"]) <= HEX and all(row.get(k) == v for k, v in expected.items())
                for row in rows)
    return bool(attempt["status"] == "complete" and count), count


def trust_cold(root):
    with TemporaryDirectory(prefix="new09-rebuild-") as temporary:
        trust = Path(temporary)
        shutil.copyfile(root / "design.json", trust / "design.json")
        cold = trust / "meep"
        cold.mkdir()
        registered_calibration(trust, cold)
        return read(cold / "metadata.json")["physical_readout"]


def pole_agreement(measured, submitted):
    try:
        for name, row in measured.items():
            number = 1 if "single" in name else 2
            p, _ = modes(row, number)
            q, _ = modes(submitted[name], number)
            if not np.allclose(p,q,rtol=0.,atol=3.e-6):
                return False
    except (ValueError, KeyError, TypeError, IndexError):
        return False
    return True


def carrier_balance(time, field, carrier, pump):
    keep=time>=.82*time[-1]
    t=time[keep]
    n=carrier[keep]
    pump_rate=pump-n*(1+abs(field[keep,:5])**2)
    delta=RELAX*np.trapz(pump_rate,t,axis=0)-(n[-1]-n[0])
    normalized=float(np.max(abs(delta))/(RELAX*pump*(t[-1]-t[0])))
    return normalized, bool(np.min(carrier)>=-1e-7 and np.max(carrier)<=pump+1e-7)


def validate_model_claims(root, h, w, g, main_f, book, physics):
    submitted, first, second = read_theory(root / "theory.json")
    rel_h = np.linalg.norm(submitted-h) / np.linalg.norm(h)
    first_error = abs(first-physics["first_threshold"])
    expected_second = physics["second_threshold"]
    second_matches = ((second is None and expected_second is None)
                      or (second is not None and expected_second is not None
                          and abs(second-expected_second)<=book["max_threshold_abs_error"]))
    _,vectors=np.linalg.eigh(h[:5,:5])
    v=np.abs(vectors[:,0])
    template={"plain":far_matrix(w[:5],g[:4],main_f),
              "partner":far_matrix(w,g,main_f)}
    template["detuned"]=template["partner"]
    farfield_errors=[]
    carrier_errors=[]
    carrier_bounded=True
    valid_window_metrics=True
    for key, truth in physics["heldout_dynamics"].items():
        name,pump,seed=key.split("_")
        filename=root / active_file(name,int(pump[-1]),int(seed[-1]))
        angle,aperture=template[name]
        with np.load(filename,allow_pickle=False) as raw:
            t,a=raw["time"],raw["field"]
            n=raw["carrier"]
            measured=windows(t,a,v,aperture,angle)
            late=t>=.82*t[-1]
            intensity=np.mean(abs(a[late]@aperture)**2,axis=0)
            intensity=np.interp(raw["angle_rad"],angle,intensity)
            farfield_errors.append(float(np.linalg.norm(intensity-raw["mean_farfield"])
                                         / max(np.linalg.norm(intensity),1e-25)))
        if name=="partner":
            balance,bounded=carrier_balance(t,a,n,PUMPS[int(pump[-1])-1])
            carrier_errors.append(balance)
            carrier_bounded &= bounded
            valid_window_metrics &= all(abs(m["ground_mean"]-r["ground_mean"])<=book["max_ground_readout_error"]
                                       and abs(m["main_power"]-r["main_power"])<=book["max_main_power_abs_error"]
                                       for m,r in zip(measured,truth,strict=True))
    return {"student_hamiltonian_matches_physical_coupling":bool(rel_h<=book["max_hamiltonian_relative_error"]),
            "student_linear_thresholds_match":bool(first_error<=book["max_threshold_abs_error"] and second_matches),
            "student_partner_dynamics_matches":bool(valid_window_metrics),
            "submitted_carriers_follow_late_balance":carrier_bounded and max(carrier_errors)<=book["max_carrier_balance_error"],
            "reported_farfield_integrates_saved_profile":max(farfield_errors)<=book["max_farfield_relative_error"]},{
            "theoretical_hamiltonian_relative_error":float(rel_h), "first_threshold_error":float(first_error),
            "max_late_carrier_balance_residual":max(carrier_errors),
            "max_farfield_relative_error":max(farfield_errors)}


def evaluate(root, book):
    try:
        submitted = validate(root)
        design = parse(root / "design.json")
    except (InvalidProposal, OSError, TypeError, ValueError, IndexError, KeyError, BadZipFile, EOFError) as exc:
        return {"status":"graded", "reward":0, "physics_reward":None,
                "gates":{"submission_protocol":False}, "details":{"submission_error":str(exc)}}
    measured = trust_cold(root)
    # Pure physical branch rejection follows successful independent Meep execution.
    try:
        h,_,w,g,main_f,_,_=geometry_data(*design,measured)
    except ValueError as exc:
        return {"status":"graded", "reward":0, "physics_reward":0,
                "gates":{"submission_protocol":True, "resolved_fundamental_branches":False},
                "details":{"measured_calibration_error":str(exc)}}
    submitted_cold = submitted["physical_readout"]
    matches = pole_agreement(measured,submitted_cold)
    report = qualified_geometry(design,measured,book)
    numeric = gates(report,book)
    claim_gates, claim_errors = validate_model_claims(root,h,w,g,main_f,book,report)
    proof,count = protected(root,submitted)
    result = {**numeric,**claim_gates,"registered_poles_match_rebuild":matches}
    return {"status":"graded","reward":int(all(result.values()) and proof),
            "physics_reward":int(all(result.values())),
            "gates":{"submission_protocol":True,**result,"protected_meep":proof},
            "protected_meep_receipts":count,"details":{**report,**claim_errors}}


def main():
    LOGS.mkdir(parents=True,exist_ok=True)
    exit_status = 0
    try:
        if BOOK_SHA is None or not BOOK.is_file() or sha256(BOOK.read_bytes()).hexdigest()!=BOOK_SHA:
            raise RuntimeError("Scientific acceptance is unsealed")
        report=evaluate(ROOT,read(BOOK))
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, IndexError, AssertionError) as error:
        report={"status":"VerificationFault","reward":None,"reason":str(error)}
        exit_status=2
    reward=LOGS / "reward.txt"
    if report["reward"] is None:
        reward.unlink(missing_ok=True)
    else:
        reward.write_text(str(report["reward"])+"\n",encoding="utf-8")
    (LOGS / "diagnostics.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    return exit_status


if __name__ == "__main__":
    raise SystemExit(main())
