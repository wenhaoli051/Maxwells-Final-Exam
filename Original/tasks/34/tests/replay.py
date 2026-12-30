import argparse,json,sys,math,time
from pathlib import Path
PRIVATE_SEEDS=(96240, 96241, 96243, 96245)
def evaluate(bench,call,seeds):
 rows=[];start=time.monotonic()
 for i,seed in enumerate(seeds):
  public,truth=bench.make_case(seed);row={'case':i+1,'passed':False};stage='first_call'
  try:
   output=call(public)
   if not isinstance(output,dict):raise bench.SubmittedAnswerError('JSON reply must be an object')
   if public['stage']!='reconstruct':
    stage='design_contract';bench.validate_plan(output,public)
    stage='trusted_measurement';data=bench.measure(output,truth,public)
    stage='reconstruct';output=call(data)
   if not isinstance(output,dict):raise bench.SubmittedAnswerError('JSON reply must be an object')
   stage='score';result=bench.score(output,truth,public)
  except bench.SubmittedAnswerError as e:
   if stage=='trusted_measurement':raise RuntimeError('Trusted instrument fault') from e
   row.update(failed_stage=stage,error=str(e)[:240])
  else:
   if type(result.get('passed')) is not bool:raise RuntimeError('Trusted score contract')
   json.dumps(result,allow_nan=False);row.update(result)
  rows.append(row)
 return {'all_passed':all(x['passed'] for x in rows),'case_count':len(rows),'passed_cases':sum(x['passed'] for x in rows),'cases':rows,'wall_seconds':time.monotonic()-start}
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--submission', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--reward', type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from grading_status import run_and_publish

    def operation():
        global bench, sandbox_run
        import bench
        import sandbox_run
        try:
            with sandbox_run.session(args.submission) as child:
                return evaluate(bench, child, PRIVATE_SEEDS)
        except sandbox_run.SubmissionError as exc:
            return {'all_passed': False, 'case_count': len(PRIVATE_SEEDS),
                    'passed_cases': 0, 'cases': [], 'error': str(exc)[:240]}

    run_and_publish(args.report, args.reward, operation)


if __name__ == '__main__':
    main()
