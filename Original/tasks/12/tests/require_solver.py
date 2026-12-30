"""AND a trusted, exact-prescription Optiland usage gate with the frozen score."""

import hashlib
import json
import os
from pathlib import Path
import stat


LOGS = Path("/logs/verifier")
EVIDENCE = Path("/run/photonics-required-solver-use.json")


def save(path, value):
    temp = path.with_name(path.name + ".pending")
    temp.write_text(value, encoding="utf-8")
    temp.chmod(0o644)
    os.replace(temp, path)


def main():
    grading = LOGS / "grading.json"
    reward_file = LOGS / "reward.txt"
    record = json.loads(grading.read_bytes())
    original = record["reward"]
    try:
        info = EVIDENCE.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o600:
            raise ValueError("untrusted host evidence metadata")
        payload = json.loads(EVIDENCE.read_bytes())
        if payload["schema"] != "photonics-required-solver-use-v1":
            raise ValueError("invalid host evidence schema")
        digest = payload["candidate_sha256"]
        if digest:
            actual = hashlib.sha256(Path("/app/submission/prescription.json").read_bytes()).hexdigest()
            if actual != digest:
                raise ValueError("trusted snapshot and scored candidate differ")
        if original == 1 and not payload['receipts'] and payload.get('attempt', {}).get('status') in ('failure', 'diagnose_nonzero'):
            raise ValueError('Required Optiland execution failed in the protected worker')
        observed = [item for item in payload["receipts"] if digest and item["candidate_sha256"] == digest
                    and item["solver"] == "Optiland" and item["version"] == "0.6.3"
                    and item["field_wavelength_combinations"] == 9]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        reward_file.unlink(missing_ok=True)
        record.update(status="VerificationFault", reason=type(exc).__name__, reward=None, physics_reward=original)
        save(grading, json.dumps(record, indent=2)+"\n")
        return 2
    requirement = bool(observed)
    record.update(physics_reward=original, required_solver="Optiland 0.6.3", required_solver_pass=requirement,
                  required_solver_receipts=len(observed), reward=int(original == 1 and requirement))
    if original == 1 and not requirement:
        record["status"] = "required_solver_missing"
    save(grading, json.dumps(record, indent=2)+"\n")
    save(reward_file, f"{record['reward']}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
