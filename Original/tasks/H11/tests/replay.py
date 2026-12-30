"""Independent evaluation using an isolated process per call."""
import time,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from science import evaluate
CASES=[174583869, 193899023, 64711266, 189349173, 83958185, 166564610, 121999819, 267215959, 94980765, 51076595, 11788759, 185440260]
def main():
    import sandbox_run as sb
    started=time.monotonic()
    required=len(CASES)
    if required != 12 or len(set(CASES)) != 12:
        raise RuntimeError("Expected 12 distinct cases")
    report=dict(required=required,total=required,cases=[])
    try:
        with sb.session(Path('/app/output/solve.py')) as call:
            for i,seed in enumerate(CASES,1):
                tic=time.monotonic()
                data=evaluate(seed,call,sb.SubmissionError)
                report['cases'].append(dict(case=i,passed=data.pop('passed'),metrics=data,seconds=time.monotonic()-tic))
    except sb.SubmissionError as exc:report['submission_error']=str(exc)[:180]
    n=sum(c['passed']for c in report['cases'])
    report.update(passed_cases=n,passed=(len(report["cases"]) == required and n == required and "submission_error" not in report),wall_seconds=time.monotonic()-started)
    dest=Path('/logs/verifier')
    (dest/'report.json').write_text(json.dumps(report,allow_nan=False,indent=1))
    (dest/'reward.txt').write_text(str(int(report["passed"]))+'\n')
if __name__=='__main__':main()
