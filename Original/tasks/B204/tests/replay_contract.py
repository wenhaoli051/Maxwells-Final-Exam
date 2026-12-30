"""Freshchoose/pumpCLI invocations;trusted errors are not sciencezero."""
import time
def evaluate(call,bench,stage_error):
    rows=[]
    for case in bench.RECORDS:
        index=case['case_index'];request=bench.choose_request(case)
        stage_start=time.monotonic()
        try:reply=call(request)
        except stage_error as error:
            rows.append({'case':index,'stage':'choose','passed':False,'classification':'submission_execution_or_output','choose_wall_seconds':time.monotonic()-stage_start,'error':str(error)[:240]});continue
        choose_seconds=time.monotonic()-stage_start
        try:probe=bench.checked_probe(reply)
        except (ValueError,TypeError,KeyError,OverflowError)as error:
            rows.append({'case':index,'stage':'choose','passed':False,'classification':'invalid_probe_response','choose_wall_seconds':choose_seconds,'error':str(error)[:240]});continue
        second=bench.pump_request(case,probe)  # trusted source,live dynamicquery
        stage_start=time.monotonic()
        try:reply=call(second)
        except stage_error as error:
            rows.append({'case':index,'stage':'pump','passed':False,'classification':'submission_execution_or_output','choose_wall_seconds':choose_seconds,'pump_wall_seconds':time.monotonic()-stage_start,'error':str(error)[:240]});continue
        pump_seconds=time.monotonic()-stage_start
        try:c=bench.checked_coefficient(reply)
        except (ValueError,TypeError,KeyError,OverflowError)as error:
            rows.append({'case':index,'stage':'pump','passed':False,'classification':'invalid_pump_response','choose_wall_seconds':choose_seconds,'pump_wall_seconds':pump_seconds,'error':str(error)[:240]});continue
        try:score=bench.physical_score(case,c)
        except bench.SubmissionOutputError as error:
            rows.append({'case':index,'stage':'pump','passed':False,'classification':'invalid_pump_response','choose_wall_seconds':choose_seconds,'pump_wall_seconds':pump_seconds,'error':str(error)[:240]});continue
        # TrustedPeakUnresolved/TrustedInput/Numerics propagate to top-level;
        # they are NOT caught as learner errors and never assignedreward0.
        rows.append({'case':index,'stage':'scored','locked_probe':probe,'choose_wall_seconds':choose_seconds,'pump_wall_seconds':pump_seconds,**score})
    return {'case_count':3,'completed_case_count':len(rows),'passed_cases':sum(row['passed']for row in rows),
        'all_passed':len(rows)==3 and all(row['passed']for row in rows),'cases':rows,
        'reference_complete':False,'live_probe_queries':dict(bench.COUNTS.counters),'scientific_version':bench.VERSION}
