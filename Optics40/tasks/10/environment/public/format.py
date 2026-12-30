"""Format/file checks only. No geometry generation, CAD, PDE, topology or scoring."""
import argparse, hashlib, json, math
from pathlib import Path
HERE=Path(__file__).resolve().parent

def read(path):
    def unique(items):
        d=dict(items)
        if len(d)!=len(items): raise ValueError('duplicate JSON field')
        return d
    def number(s):
        v=float(s)
        if not math.isfinite(v): raise ValueError('nonfinite number')
        return v
    return json.loads(path.read_text(encoding='utf8'),object_pairs_hook=unique,parse_float=number,
        parse_constant=lambda s: (_ for _ in ()).throw(ValueError('nonfinite constant')))

def safe(root,relative):
    p=Path(relative)
    if p.is_absolute() or '..' in p.parts or not p.parts: raise ValueError('unsafe relative path')
    f=root/p
    if any((root/Path(*p.parts[:i])).is_symlink() for i in range(1,len(p.parts)+1)): raise ValueError('links not accepted')
    f.resolve(strict=True).relative_to(root)
    if not f.is_file(): raise ValueError('not a regular file: '+relative)
    return f

def check(root):
    import jsonschema
    design_file=safe(root,'design.json'); d=read(design_file)
    jsonschema.Draft202012Validator(read(HERE/'design.schema.json')).validate(d)
    optical=d['optical']; lead_rows=optical['leads']; ids=[v['id']for v in lead_rows]
    if len(ids)!=len(set(ids)): raise ValueError('duplicate lead ID')
    if {(r['channel'],r['boundary_side']) for r in lead_rows}!={(c,s)for c in ('bus','resonator')for s in ('x_minus','x_plus')}: raise ValueError('declare the four physical uniform leads')
    if d['operating_point']['carrier_mode_id']==d['operating_point']['auxiliary_mode_id']: raise ValueError('carrier and auxiliary must be different mode IDs')
    if {m['id']for m in d['modes']}!={'A','B'}: raise ValueError('declare two distinct neutral mode IDs')
    if abs(d['acoustic']['signed_q_rad_per_um'])<.12: raise ValueError('signed acoustic q outside public input bounds')
    for region in optical['regions']:
        if region['z_interval_um'][0]>=region['z_interval_um'][1]: raise ValueError('region height interval must be ordered')
    for lead in lead_rows:
        if lead['uniform_x_interval_um'][0]>=lead['uniform_x_interval_um'][1]: raise ValueError('uniform lead interval must be ordered')
    cuts=[optical['bus_incident_cut'],optical['bus_transmitted_cut'],*optical['resonator_output_cuts']]
    if len({c['id']for c in cuts})!=len(cuts): raise ValueError('duplicate observation-cut ID')
    if len({tuple(c['center_um'])for c in optical['resonator_output_cuts']})!=4: raise ValueError('four distinct readout cuts required')
    if any(c['lead_id']not in ids for c in cuts): raise ValueError('cut refers to an undeclared lead')
    lead_map={l['id']:l for l in lead_rows}
    if any(lead_map[c['lead_id']]['channel']!='bus' for c in (optical['bus_incident_cut'],optical['bus_transmitted_cut'])): raise ValueError('bus cuts must reference bus leads')
    rr=optical['resonator_output_cuts']
    if len({c['lead_id']for c in rr})!=1 or lead_map[rr[0]['lead_id']]['channel']!='resonator': raise ValueError('four resonator cuts must share one physical uniform resonator output lead')
    if any(c['size_yz_um']!=[2.4,2.0] for c in cuts):raise ValueError('full standardized cut aperture is 2.4 by 2.0 um; center is your declaration')
    if optical['source']['incident_lead_id']not in ids or lead_map[optical['source']['incident_lead_id']]['channel']!='bus':raise ValueError('source must identify a bus lead')
    if d['acoustic']['reference_lead_id']not in ids or lead_map[d['acoustic']['reference_lead_id']]['channel']!='resonator':raise ValueError('elastic reference must identify a resonator lead')
    pending=[]
    for m in d['modes']:
        if any(m[k]is None for k in ('beta_rad_per_um','field_evidence_path','field_sha256')):pending.append('mode '+m['id']+' identification incomplete')
        else:
            f=safe(root,m['field_evidence_path'])
            if hashlib.sha256(f.read_bytes()).hexdigest()!=m['field_sha256']: raise ValueError('mode field SHA mismatch')
    for name in ('observations.json','report.md','evidence_index.json'):
        if not(root/name).is_file():pending.append(name+' missing')
    index=root/'evidence_index.json'
    if index.is_file():
        e=read(index);jsonschema.Draft202012Validator(read(HERE/'evidence.schema.json')).validate(e)
        if e['design_sha256']!=hashlib.sha256(design_file.read_bytes()).hexdigest():raise ValueError('evidence index bound to another design')
        for row in e['files']:
            if hashlib.sha256(safe(root,row['path']).read_bytes()).hexdigest()!=row['sha256']:raise ValueError('evidence SHA mismatch: '+row['path'])
    return {'status':'partial'if pending else'files_ready_for_review','pending':pending,
        'physics_checked':False,'software_execution_authenticated':False,'scientific_score':None}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=Path.cwd());a=p.parse_args()
    try:result=check(a.root.resolve());code=0
    except Exception as e:result={'status':'invalid_format','reason':str(e)[:400],'physics_checked':False};code=2
    print(json.dumps(result,ensure_ascii=False,allow_nan=False));return code
if __name__=='__main__':raise SystemExit(main())
