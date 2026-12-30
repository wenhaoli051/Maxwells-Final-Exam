"""Independent evaluation using an isolated process per call."""
import time,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from science import evaluate
CASES=[1057815135, 852954647, 882250104, 999098749, 351006057, 1057815134, 852954646, 351006056, 226451661, 999098748, 226451660, 882250105]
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
