"""Publish real scores only after trusted evaluation and serialization complete."""
import json
import os
from pathlib import Path


def run_and_publish(report_path, reward_path, operation):
    report_path, reward_path = Path(report_path), Path(reward_path)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    reward_path.parent.mkdir(parents=True, exist_ok=True)
    pending = reward_path.with_name(reward_path.name + ".pending")
    # A previous score must never survive an import, trusted computation or I/O fault.
    reward_path.unlink(missing_ok=True)
    pending.unlink(missing_ok=True)
    try:
        report = operation()
        if not isinstance(report, dict) or type(report.get("all_passed")) is not bool:
            raise RuntimeError("trusted replay returned no Boolean score")
        payload = json.dumps(report, allow_nan=False, indent=2) + "\n"
        report_path.write_text(payload, encoding="utf-8")
        pending.write_text("1\n" if report["all_passed"] else "0\n", encoding="ascii")
        os.replace(pending, reward_path)
        return report
    except Exception as exc:
        reward_path.unlink(missing_ok=True)
        pending.unlink(missing_ok=True)
        diagnostic = {"status": "VerificationFault", "reward": None,
                      "all_passed": None, "error_type": type(exc).__name__,
                      "error": str(exc)[:500]}
        report_path.write_text(json.dumps(diagnostic, allow_nan=False, indent=2) + "\n", encoding="utf-8")
        raise
