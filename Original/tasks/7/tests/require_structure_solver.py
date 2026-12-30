"""Combine the actual physics reward with the trusted solver-use requirement."""

import hashlib
import json
import os
from pathlib import Path
import stat
import sys


proof_path = Path('/run/photonics-required-solver-use.json')
logs = Path('/logs/verifier')


def write(path, value):
    temp = path.with_suffix('.pending')
    temp.write_text(value, encoding='utf-8')
    temp.chmod(0o644)
    os.replace(temp, path)


def main(artifact, grade_name, solver, version):
    grade = logs / grade_name
    reward_path = logs / 'reward.txt'
    record = json.loads(grade.read_bytes())
    physics_reward = int(reward_path.read_text().strip())
    if physics_reward not in (0, 1):
        raise ValueError('Expected binary physics reward')
    try:
        info = proof_path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o600:
            raise ValueError('Invalid protected evidence metadata')
        proof = json.loads(proof_path.read_bytes())
        if proof['schema'] != 'photonics-required-solver-use-v1':
            raise ValueError('Invalid protected evidence schema')
        digest = proof['candidate_sha256']
        if digest and hashlib.sha256((Path('/app/submission') / artifact).read_bytes()).hexdigest() != digest:
            raise ValueError('Submission differs from snapshot')
        matches = [row for row in proof['receipts'] if digest and row['candidate_sha256'] == digest
                   and row['solver'] == solver and row['version'] == version]
    except (OSError, ValueError, TypeError, KeyError) as error:
        reward_path.unlink(missing_ok=True)
        record.update(status='VerificationFault', reward=None, physics_reward=physics_reward, reason=type(error).__name__)
        write(grade, json.dumps(record, indent=2) + '\n')
        return 2
    record.update(physics_reward=physics_reward, required_solver=solver, required_solver_pass=bool(matches),
                  required_solver_receipts=len(matches), reward=int(physics_reward == 1 and bool(matches)))
    if physics_reward == 1 and not matches:
        record['status'] = 'required_solver_missing'
    write(grade, json.dumps(record, indent=2) + '\n')
    write(reward_path, str(record['reward']) + '\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:]))
