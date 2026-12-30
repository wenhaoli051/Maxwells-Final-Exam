"""Execute source only in the registered jail; score with dense held optics."""
import argparse,json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bench

def evaluate(call,rows,stage_error,backend=None):
    b=backend or bench;results=[]
    for index,row in enumerate(rows,1):
        measured=b.measured_case(row)
        try:reply=call(measured)
        except stage_error as error:
            results.append({'case':index,'passed':False,'classification':'submission_execution_or_output','error':str(error)[:240]});continue
        try:estimated=b.checked_parameters(reply)
        except (ValueError,KeyError,TypeError,OverflowError) as error:
            results.append({'case':index,'passed':False,'classification':'invalid_scientific_output','error':str(error)[:240]});continue
        result=b.score(row['parameters'],estimated)
        if type(result.get('passed')) is not bool:raise RuntimeError('Trusted score must returnbool')
        results.append({'case':index,'classification':'scored_scientific_result',**result})
    return {'case_count':len(rows),'completed_case_count':len(results),'passed_cases':sum(r['passed'] for r in results),
      'all_passed':len(results)==len(rows) and bool(results) and all(r['passed'] for r in results),'cases':results,
      'reference_complete':False,'global_and_noisy_inverse_qualified':False}

def main():
    import sandbox_run
    p=argparse.ArgumentParser();p.add_argument('--submission',type=Path,required=True);p.add_argument('--report',type=Path,required=True);p.add_argument('--reward',type=Path,required=True)
    args=p.parse_args();start=time.monotonic();rows=bench.cases()
    try:
        with sandbox_run.session(args.submission) as call:report=evaluate(call,rows,sandbox_run.SubmissionError)
    except sandbox_run.SubmissionError as error:
        report={'case_count':len(rows),'completed_case_count':0,'passed_cases':0,'all_passed':False,'cases':[],'classification':'submission_artifact','error':str(error)[:240]}
    except Exception as error:
        report={'case_count':len(rows),'all_passed':False,'cases':[],'classification':'infrastructure_or_trusted_verifier_error',
          'valid_for_scientific_statistics':False,'error_type':type(error).__name__,'error':str(error)[:240],'wall_seconds':time.monotonic()-start}
        args.report.parent.mkdir(parents=True,exist_ok=True);args.report.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf-8')
        raise
    report['wall_seconds']=time.monotonic()-start;report['scientific_version']='rp06-two-complex-sheets-dev-20261121'
    args.report.parent.mkdir(parents=True,exist_ok=True);args.report.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    args.reward.write_text('1\n' if report['all_passed'] else '0\n',encoding='utf-8')

if __name__=='__main__':main()
