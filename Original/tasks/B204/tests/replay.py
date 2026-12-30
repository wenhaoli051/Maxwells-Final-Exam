"""Actualsource independentverifier. Failclosed onmissingfixture/trustedmath."""
import argparse,json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))

def main():
    p=argparse.ArgumentParser();p.add_argument('--submission',type=Path,required=True);p.add_argument('--report',type=Path,required=True);p.add_argument('--reward',type=Path,required=True);a=p.parse_args();start=time.monotonic()
    try:
        import sandbox_run,bench
        from replay_contract import evaluate
        try:
            with sandbox_run.session(a.submission)as call:report=evaluate(call,bench,sandbox_run.SubmissionError)
        except sandbox_run.SubmissionError as error:
            report={'case_count':3,'completed_case_count':0,'passed_cases':0,'all_passed':False,'cases':[],
                'classification':'submission_artifact','error':str(error)[:240]}
    except Exception as error:
        report={'case_count':3,'all_passed':False,'cases':[],'classification':'infrastructure_or_trusted_numeric_pending',
            'valid_for_scientific_statistics':False,'error_type':type(error).__name__,'error':str(error)[:240],
            'wall_seconds':time.monotonic()-start,'reference_complete':False}
        if isinstance(getattr(error,'evidence',None),dict):report['trusted_numeric_evidence']=error.evidence
        a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf8')
        # No rewardfile is written for a trusted failure or unresolved boundary.
        raise
    report['wall_seconds']=time.monotonic()-start;report['scientific_version']='B204-chi3-selective-material-intervention-v2-20261121'
    a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
    a.reward.write_text('1\n'if report['all_passed']else'0\n',encoding='utf8')

if __name__=='__main__':main()
