"""One actual isolated design stage per specimen;independent physical scoring."""
import argparse,json,sys,time
from pathlib import Path

def evaluate(bench,run,stage_error=ValueError):
 start=time.monotonic();cases=[];calls=0;rows=bench.private_cases()
 for i,row in enumerate(rows,1):
  request,private=bench.make_case(row)
  try:response=run(request);calls+=1;result=bench.score(request,private,response)
  except(stage_error,ValueError,TypeError,OverflowError)as error:
   cases.append({'case':i,'passed':False,'classification':'submission_output','error':str(error)[:240]});continue
  cases.append({'case':i,'classification':'scored_scientific_result','program_design_executed':True,**result})
 count=len(rows);passed=sum(x['passed']for x in cases)
 return {'case_count':count,'completed_case_count':len(cases),'passed_cases':passed,'all_passed':len(cases)==count and count==4 and passed==count,
  'cases':cases,'wall_seconds':time.monotonic()-start,'design_reply_count':calls,'scientific_version':bench.SCIENTIFIC_VERSION,
  'scoring_version':bench.SCORING_VERSION,'calibration_scope':bench.CALIBRATION_SCOPE,
  'reference_complete':False,'control_feasibility_proven_for_full_case_set':False,
  'replay_stages':'one design per specimen;240seconds each;fixed two-input transfer'}

def main():
 p=argparse.ArgumentParser();p.add_argument('--submission',type=Path,required=True);p.add_argument('--report',type=Path,required=True);p.add_argument('--reward',type=Path,required=True);a=p.parse_args()
 sys.path.insert(0,str(Path(__file__).resolve().parent));import bench,sandbox_run;start=time.monotonic()
 try:
  with sandbox_run.session(a.submission)as run:report=evaluate(bench,run,sandbox_run.SubmissionError)
 except sandbox_run.SubmissionError as error:
  report={'case_count':4,'completed_case_count':0,'passed_cases':0,'all_passed':False,'cases':[],
   'classification':'submission_artifact','error':str(error)[:240],'wall_seconds':time.monotonic()-start}
 except Exception as error:
  report={'case_count':4,'all_passed':False,'cases':[],'classification':'infrastructure_or_trusted_verifier_error',
   'valid_for_scientific_statistics':False,'error_type':type(error).__name__,'error':str(error)[:240],'wall_seconds':time.monotonic()-start}
  a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf8');raise
 a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf8')
 a.reward.write_text('1\n'if report['all_passed']else'0\n',encoding='ascii')
if __name__=='__main__':main()
