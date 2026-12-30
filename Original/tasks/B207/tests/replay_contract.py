"""Trusted two-stage callback; submitted source is run only in the registered jail."""
import bench

def evaluate(call,panel,stage_error,backend=None):
    b=backend or bench;rows=[]
    for i,(parameters,stripe,depths,seed,fixture,relay) in enumerate(panel,1):
        initial=b.instrument_protocol(b.initial_case(parameters,stripe,depths,seed),fixture,relay)
        first={**initial,'stage':'choose'}
        try:proposal=call(first)
        except stage_error as error:
            rows.append({'case':i,'stage':'choose','passed':False,'classification':'submission_execution_or_output','error':str(error)[:240]});continue
        try:plan=b.checked_plan(proposal,initial)
        except (ValueError,KeyError,TypeError,OverflowError) as error:
            rows.append({'case':i,'stage':'choose','passed':False,'classification':'invalid_measurement_plan','error':str(error)[:240]});continue
        # Any trusted generation/physics failure is infrastructure, never model zero.
        measured=b.with_shot(initial,parameters,stripe,depths,plan,seed+15001)
        second={**measured,'stage':'infer','chosen_plan':proposal}
        try:reply=call(second)
        except stage_error as error:
            rows.append({'case':i,'stage':'infer','passed':False,'classification':'submission_execution_or_output','error':str(error)[:240]});continue
        try:estimated,geometry,layers=b.checked_parameters(reply)
        except (ValueError,KeyError,TypeError,OverflowError) as error:
            rows.append({'case':i,'stage':'infer','passed':False,'classification':'invalid_scientific_output','error':str(error)[:240]});continue
        score=b.physical_score(parameters,stripe,depths,estimated,geometry,layers)
        if type(score.get('passed')) is not bool:raise RuntimeError('Trusted scoring did not return bool')
        rows.append({'case':i,'stage':'scored','classification':'scored_scientific_result',
                     'measurement_count':2,'active_scalar_observations':14,'exposures':plan[0],
                     'polarizations':plan[2],**score})
    return {'case_count':len(panel),'completed_case_count':len(rows),
            'passed_cases':sum(r['passed'] for r in rows),
            'all_passed':len(rows)==len(panel) and bool(rows) and all(r['passed'] for r in rows),'cases':rows,
            'reference_complete':False,'parameter_truth_differences_are_diagnostic_only':True}
