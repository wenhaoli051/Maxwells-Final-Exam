"""Independent numerical grading of the actual two-stage submitted program."""
import argparse,json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bench
from replay_contract import evaluate

def main():
    import sandbox_run
    p=argparse.ArgumentParser();p.add_argument('--submission',type=Path,required=True)
    p.add_argument('--report',type=Path,required=True);p.add_argument('--reward',type=Path,required=True)
    args=p.parse_args();start=time.monotonic()
    try:
        with sandbox_run.session(args.submission) as call:
            report=evaluate(call,bench.PRIVATE_PANEL,sandbox_run.SubmissionError)
    except sandbox_run.SubmissionError as error:
        report={'case_count':len(bench.PRIVATE_PANEL),'completed_case_count':0,'passed_cases':0,
                'all_passed':False,'cases':[],'classification':'submission_artifact','error':str(error)[:240]}
    except Exception as error:
        report={'case_count':len(bench.PRIVATE_PANEL),'completed_case_count':0,
                'all_passed':False,'cases':[],'classification':'infrastructure_or_trusted_verifier_error',
                'valid_for_scientific_statistics':False,'error_type':type(error).__name__,'error':str(error)[:240],
                'wall_seconds':time.monotonic()-start}
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
        raise
    report['wall_seconds']=time.monotonic()-start
    report['scientific_version']='b207-depth-twisted-stress-dev-20261121'
    args.report.parent.mkdir(parents=True,exist_ok=True)
    args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    args.reward.write_text('1\n' if report['all_passed'] else '0\n',encoding='utf-8')

if __name__=='__main__':main()
