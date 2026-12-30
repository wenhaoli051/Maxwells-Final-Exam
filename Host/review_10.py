"""Task 10 host-only method review. An evaluator must independently author the decision."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys

def load_operator():
    path=Path(__file__).resolve().parents[1]/'Original/Photonics31/collect_proofs.py'
    spec=importlib.util.spec_from_file_location('host_evidence_reader',path)
    reader=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    return reader

def check(ok,reason):
    if not ok:
        raise ValueError(reason)

def review_inputs(trial,reader):
    trial=reader.host_dir(trial)
    def load(name):
        return reader.read_regular(trial/name,host=True)
    snapshot,s=load('trusted_submission_snapshot.json')
    start,a=load('trusted_verifier_start.json')
    proof,r=load('trusted_student_execution_final.json')
    _,opened=load('trusted_project_open.json')
    digest=reader.digest
    check(opened.get('schema')=='project-open-v1' and opened.get('question')=='10'
          and opened['resources']['id']==s['container_id'] and opened['resources']['image']==s['actual_image_id'],
          'Need the original task 10 project trial')
    check(trial.name==opened['trial_name']==s['trial_name']==r['trial_name']
          and s['schema']=='q14-stopped-snapshot-v1' and s['artifact_source']=='/app/submission'
          and s['state_after']['Running'] is False and s['post_collection_agent_state']['Running'] is False
          and r['schema']=='student-execution-attestation-v1'
          and a['schema']=='q14-verifier-start-v1'
          and a['snapshot_sha256']==r['stopped_snapshot_sha256']==digest(snapshot)
          and a['snapshot_hook_sha256']==s['snapshot_hook_sha256']
          and a['student_execution_final_sha256']==digest(proof),
          'Wrong trial, incomplete stop or changed proof')
    files=reader.check_inventory(reader.answer_root(trial),s)
    pick=r['selected_execution']
    check(r['status']=='recorded' and pick and pick in r['executions']
          and pick['same_final_geometry'] is True and pick['same_final_sources'] is True
          and pick['submission_protocol_status']=='pass'
          and pick['stopped_snapshot_sha256']==digest(snapshot)
          and pick['geometry_sha256']==r['geometry_sha256']==files['design.json']
          and r['geometry_path']=='design.json','No recorded final task 10 execution to adjudicate')
    identity=pick['execution_id']
    check(re.fullmatch('[0-9a-f]{32}',identity),'Invalid execution ID')
    folder=reader.host_dir(trial/'trusted_student_execution'/identity)
    stage,record=reader.read_regular(folder/'stage_receipt.json',host=True)
    check(digest(stage)==pick['stage_receipt_sha256'] and record['execution_id']==identity
          and record['source_files']==pick['source_files']
          and record['geometry']==dict(path='design.json',sha256=files['design.json']),
          'Execution stage does not match frozen design or code')
    evidence={'stage_receipt.json':digest(stage),'design.json':files['design.json']}
    for name,h in pick['source_files'].items():
        check(files.get(name)==h,'Changed source file')
        evidence['source/'+name]=h
    for item in pick['output_files']:
        check(files.get(item['path'])==item['sha256'],'Changed output file')
    evidence['output_inventory']=digest(json.dumps(pick['output_files'],sort_keys=True,separators=(',',':')).encode())
    return dict(schema='new03-method-adjudication-v1',trial_name=trial.name,
                execution_id=identity,stopped_snapshot_sha256=digest(snapshot),
                execution_final_sha256=digest(proof),geometry_sha256=files['design.json'],
                source_files=pick['source_files'],stage_receipt_sha256=digest(stage),
                scientific_grade_assigned_by_method_review=False,evidence_sha256=evidence,
                status='review_pending',required_Meep_and_NGSolve_calculations=None,
                reviewer='',findings=[]), {
        'q14-stopped-snapshot.json':snapshot,
        'q14-verifier-start.json':start,
        'student-execution-final.json':proof}

def validate(value,template):
    editable={'status','required_Meep_and_NGSolve_calculations','reviewer','findings'}
    check(isinstance(value,dict) and set(value)==set(template),'Review fields differ')
    check(all(value[k]==v and type(value[k]) is type(v) for k,v in template.items() if k not in editable),
          'Execution binding changed')
    check(value['status'] in ('pass','fail')
          and value['required_Meep_and_NGSolve_calculations'] is (value['status']=='pass'),
          'Independent pass or fail with a matching boolean required')
    check(isinstance(value['reviewer'],str) and value['reviewer'].strip(),'Reviewer required')
    check(isinstance(value['findings'],list) and value['findings']
          and all(isinstance(x,str) and x.strip() for x in value['findings']),
          'Describe actual Meep and NGSolve evidence and findings')
    return value

def write_file(path,raw):
    with path.open('xb') as f:
        f.write(raw)
    check(hashlib.sha256(path.read_bytes()).digest()==hashlib.sha256(raw).digest(),'Copy changed')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trial',type=Path,required=True,help='Your private, stopped task 10 trial')
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--draft',type=Path,help='New, private draft JSON outside the trial')
    group.add_argument('--decision',type=Path,help='Independent reviewer-authored decision JSON')
    parser.add_argument('--out',type=Path,help='New external proof directory, required with --decision')
    a=parser.parse_args()
    if bool(a.out)!=bool(a.decision):
        parser.error('Use --out only with --decision')
    if sys.platform!='linux':
        parser.error('Use a Linux evaluation host')
    reader=load_operator()
    os.umask(0o077)
    try:
        trial=reader.host_dir(a.trial)
        root=(a.draft or a.out).absolute()
        reader.host_dir(root.parent)
        check(not root.is_relative_to(trial) and not root.exists() and not root.is_symlink(),
              'Choose a new path outside the trial')
        template,records=review_inputs(trial,reader)
        if a.draft:
            write_file(root,(json.dumps(template,indent=2,allow_nan=False)+'\n').encode())
            print('Pending review. Inspect frozen sources, the execution stage and actual outputs independently.')
            return
        decision=a.decision.absolute()
        reader.host_dir(decision.parent)
        check(not decision.is_relative_to(trial),'Do not take the decision from the trial')
        raw,value=reader.read_regular(decision,host=True)
        check(len(raw)<=1024**2,'Decision exceeds 1 MiB')
        validate(value,template)
        root.mkdir(mode=0o700)
        for name,buf in records.items():
            write_file(root/name,buf)
        write_file(root/'new03-method-adjudication.json',raw)
        print('Bound independent review and stopped evidence copied. Use grade.py for scientific scoring.')
    except (OSError,ValueError,KeyError,TypeError,AttributeError,RecursionError,reader.InvalidEvidence) as exc:
        print('No method decision exported:',str(exc),file=sys.stderr)
        return 2

if __name__=='__main__':
    sys.exit(main())

