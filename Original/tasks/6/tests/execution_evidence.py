"""Data-only reader for host-authenticated execution metadata; no ninth science gate."""
import re
from pathlib import PurePosixPath
HEX = re.compile(r"[0-9a-f]{64}")
class AttestationFault(ValueError):
    """Trusted metadata chain is inconsistent; not a student's physics failure."""
def canonical(name):
    if not isinstance(name,str) or not name:return False
    p=PurePosixPath(name)
    return bool(not p.is_absolute() and str(p)==name
                and ".." not in p.parts and "." not in p.parts and "\\" not in name)
def validate(record, *, entries, snapshot_sha256, trial_name, layout_sha256, layout_path):
    if (not isinstance(record,dict) or record.get("schema")!="student-execution-attestation-v1"
            or record.get("stopped_snapshot_sha256")!=snapshot_sha256
            or record.get("trial_name")!=trial_name):
        raise AttestationFault("Execution attestation does not bind this stopped trial")
    status=record.get("status")
    if status not in ("recorded","not_recorded","only_nonmatching_records"):
        raise AttestationFault("Unknown authenticated execution status")
    selected=record.get("selected_execution")
    executions=record.get("executions")
    if not isinstance(executions,list) or len(executions)>4096:
        raise AttestationFault("Invalid authenticated execution inventory")
    result={"status":status,"receipt_schema":record["schema"],
            "execution_count":len(executions),"method_review_status":"review_pending",
            "successful_numerical_solution_inferred":False,"additional_scientific_gate":False,
            "matches_assessed_geometry":record.get("geometry_sha256")==layout_sha256,
            "assessed_geometry_path":layout_path,"attested_geometry_path":record.get("geometry_path")}
    if status!="recorded":
        if selected is not None:
            raise AttestationFault("Unrecorded execution cannot select a successful binding")
        result.update(execution_record_status="not_recorded" if status=="not_recorded" else "nonmatching",
                      submission_protocol_status="not_recorded" if status=="not_recorded" else "fail")
        return result
    if not isinstance(selected,dict) or selected.get("schema")!="student-execution-final-binding-v1":
        raise AttestationFault("Recorded execution has no recognized final binding")
    if selected.get("stopped_snapshot_sha256")!=snapshot_sha256 or selected.get("all_main_processes_stopped")is not True:
        raise AttestationFault("Selected execution is not bound to the complete stopped snapshot")
    sources=selected.get("source_files")
    outputs=selected.get("output_files")
    if not isinstance(sources,dict) or not sources or not isinstance(outputs,list) or not outputs:
        raise AttestationFault("Recorded execution lacks bound source or output files")
    for name,expected in sources.items():
        row=entries.get(name,{})
        if (not canonical(name) or not isinstance(expected,str) or not HEX.fullmatch(expected)
                or row.get("kind")!="file" or row.get("sha256")!=expected or row.get("nlink")!=1):
            raise AttestationFault("Selected source bytes differ from stopped inventory")
    for item in outputs:
        if not isinstance(item,dict):raise AttestationFault("Invalid execution output member")
        name=item.get("path");expected=item.get("sha256");row=entries.get(name,{})
        if (not canonical(name) or not isinstance(expected,str) or not HEX.fullmatch(expected)
                or row.get("kind")!="file" or row.get("sha256")!=expected or row.get("nlink")!=1
                or row.get("bytes")!=item.get("bytes")):
            raise AttestationFault("Selected output bytes differ from stopped inventory")
    result.update(execution_id=selected.get("execution_id"),stage_receipt_sha256=selected.get("stage_receipt_sha256"),
                  execution_record_status=selected.get("execution_record_status"),
                  submission_protocol_status=selected.get("submission_protocol_status"),
                  execution_exit_code=selected.get("execution_exit_code"),source_files=sources,
                  output_file_count=len(outputs),same_final_geometry=selected.get("same_final_geometry"),
                  same_final_sources=selected.get("same_final_sources"))
    if (selected.get("geometry_sha256")!=layout_sha256 or selected.get("same_final_geometry")is not True
            or selected.get("same_final_sources")is not True):
        # A legitimate later edit/recovered candidate is method evidence mismatch, not infra failure.
        result.update(matches_assessed_geometry=False,submission_protocol_status="fail")
    return result
