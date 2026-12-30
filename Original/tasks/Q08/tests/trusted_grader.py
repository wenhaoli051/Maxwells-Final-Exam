"""Trusted grader boundary. Only runner-owned adapters and calibration may grade.
Submission data is declarative. Student programs are never imported or executed.
"""
import argparse,hashlib,json,math,platform,sys
from pathlib import Path
class SubmissionError(Exception):pass
def pairs(entries):
 out={}
 for k,v in entries:
  if k in out:raise SubmissionError("duplicate_json_key:"+k)
  out[k]=v
 return out
def load(path,limit=4*1024*1024):
 p=Path(path)
 if not p.exists():raise SubmissionError("missing_file:"+p.name)
 if p.is_symlink() or not p.is_file():raise SubmissionError("not_regular_file")
 if p.stat().st_size>limit:raise SubmissionError("file_size_limit")
 try:return json.loads(p.read_text(encoding="utf-8-sig"),object_pairs_hook=pairs,
   parse_constant=lambda _:(_ for _ in ()).throw(SubmissionError("nonfinite_json")))
 except (UnicodeError,json.JSONDecodeError) as e:raise SubmissionError("invalid_json") from e
def validate(v,s,path="$"):
 if "const" in s and v!=s["const"]:raise SubmissionError(path+":constant")
 t=s.get("type")
 if t=="object":
  if not isinstance(v,dict):raise SubmissionError(path+":object")
  if any(k not in v for k in s.get("required",[])):raise SubmissionError(path+":missing_required")
  if s.get("additionalProperties") is False and set(v)-set(s.get("properties",{})):raise SubmissionError(path+":unknown_key")
  for k,x in v.items():
   if k in s.get("properties",{}):validate(x,s["properties"][k],path+"."+k)
 elif t=="array":
  if not isinstance(v,list):raise SubmissionError(path+":array")
  if not s.get("minItems",0)<=len(v)<=s.get("maxItems",100000):raise SubmissionError(path+":array_length")
  for i,x in enumerate(v):validate(x,s["items"],path+"[%d]"%i)
 elif t=="number":
  if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v):raise SubmissionError(path+":finite_number")
  if not s.get("minimum",-math.inf)<=v<=s.get("maximum",math.inf):raise SubmissionError(path+":range")
 elif t=="string":
  if not isinstance(v,str) or not s.get("minLength",0)<=len(v)<=s.get("maxLength",100000):raise SubmissionError(path+":string")
def evidence_files(d,base):
 base=base.resolve();seen={};total=0
 for key,name in d["evidence"].items():
  p=Path(name)
  if p.is_absolute() or ":" in name or ".." in p.parts:raise SubmissionError("unsafe_evidence_path:"+key)
  full=base/p
  if full.is_symlink():raise SubmissionError("symlink_evidence:"+key)
  resolved=full.resolve()
  if base!=resolved and base not in resolved.parents:raise SubmissionError("evidence_escape")
  if not resolved.is_file():raise SubmissionError("missing_evidence:"+key)
  size=resolved.stat().st_size;total+=size
  if not 0<size<=16*1024*1024 or total>64*1024*1024:raise SubmissionError("evidence_size_limit")
  seen[key]={"path":str(resolved),"bytes":size,"sha256":hashlib.sha256(resolved.read_bytes()).hexdigest()}
 return seen
def scalar(measurement,key):
 value=measurement
 for part in key.split("."):value=value[part]
 if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):raise ValueError("nonfinite_metric:"+key)
 return value
def main():
 p=argparse.ArgumentParser();p.add_argument("--submission",required=True);p.add_argument("--calibration",required=True)
 p.add_argument("--out",required=True);p.add_argument("--trusted-history")
 p.add_argument("--diagnostic",action="store_true");p.add_argument("--check-contract-only",action="store_true")
 a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=False)
 result={"grader_version":"1.0","status":"author_grader_incomplete","passed":False,"score":None}
 metadata_error_types=()
 try:
  subpath=Path(a.submission);d=load(subpath)
  if d=={} or d is None:result.update(status="empty_submission");return finish(out,result,1)
  private=Path(__file__).resolve().parent;schema=load(private/"submission.schema.json")
  validate(d,schema);files=evidence_files(d,subpath.parent)
  result.update(question=d["question"],submission_sha256=hashlib.sha256(subpath.read_bytes()).hexdigest(),evidence=files)
  if a.check_contract_only:result.update(status="contract_valid_only");return finish(out,result,0)
  cal=load(a.calibration)
  if cal.get("question")!=d["question"]:raise ValueError("calibration_question_mismatch")
  if not cal.get("released",False) and not a.diagnostic:
   result.update(status="author_calibration_unreleased");return finish(out,result,3)
  if platform.system()!="Linux":raise ValueError("physics_is_server_only")
  # The module below lives beside this private grader, never inside submission/.
  adapter=private/"trusted_measurements.py"
  if not adapter.is_file():result.update(status="author_grader_incomplete",reason="trusted_measurement_adapter_pending");return finish(out,result,3)
  sys.path.insert(0,str(private))
  from trusted_measurements import measure,InvalidSubmission
  metadata_error_types=(InvalidSubmission,)
  measured=measure(d,files,out,cal);result["measurements"]=measured
  gates=measured.get("verified_gates",{})
  if a.trusted_history:
   # Provenance verification is delegated to the runner-owned history adapter;
   # student-provided timestamps never establish order.
   from trusted_measurements import verify_history
   gates.update(verify_history(load(a.trusted_history,32*1024*1024),files))
  missing=[x for x in cal.get("required_numeric_gates",cal.get("required_gates",[])) if gates.get(x) is not True]
  result["unverified_numeric_gates"]=missing
  result["manual_scientific_review"]=[{"dimension":x,"evidence_verified":gates.get(x) is True,"verdict":"pending"} for x in cal.get("manual_scientific_review",[])]
  result["score_scope"]="automatic_numeric_only"
  result["overall_scientific_verdict"]="pending_manual_review"
  tests=[]
  for rule in cal.get("thresholds",[]):
   val=scalar(measured,rule["metric"]);op=rule["operator"];target=rule["value"]
   if op=="max":ok=bool(val<=target)
   elif op=="min":ok=bool(val>=target)
   else:raise ValueError("bad_calibration_operator")
   tests.append({"metric":rule["metric"],"value":val,"operator":op,"limit":target,"passed":ok})
  result["checks"]=tests
  if not cal.get("released",False):result.update(status="author_calibration_unreleased")
  elif missing:result.update(status="physics_rejected",reason="required_evidence_not_verified")
  elif not tests:result.update(status="author_grader_incomplete",reason="no_calibrated_functional_checks")
  elif all(x["passed"] for x in tests):result.update(status="numeric_pass",passed=True,score=1.0)
  else:result.update(status="physics_rejected")
  return finish(out,result,0 if result["passed"] else 1)
 except metadata_error_types as e:
  result.update(status="invalid_submission",passed=False,score=0.0,error_type=type(e).__name__,reason=str(e));return finish(out,result,1)
 except SubmissionError as e:
  result.update(status="invalid_submission",reason=str(e));return finish(out,result,1)
 except Exception as e:
  result.update(status="invalid_submission" if str(e).startswith("artifact_error:") else "VerificationFault",error_type=type(e).__name__,reason=str(e))
  return finish(out,result,2)
def finish(out,result,code):
 (out/"grade.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
 print(json.dumps({"status":result["status"],"passed":result["passed"],"score":result["score"]}))
 return code
if __name__=="__main__":sys.exit(main())
