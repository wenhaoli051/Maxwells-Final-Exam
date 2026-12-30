"""Public Harbor laboratory. No hidden tests, official scores, remote services or keys."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import subprocess as sp, json, sys, os, hashlib, argparse, tempfile, shutil, uuid
from install import inspect, require, digest
BASE=Path(__file__).resolve().parent
TASKS=json.loads((BASE/'inputs.json').read_bytes())
def check():
    lines=(BASE/'SHA256SUMS').read_text(encoding='utf-8').splitlines()
    for line in lines:
        h,n=line.split('  ',1)
        f=BASE/n
        require(f.is_relative_to(BASE) and f.resolve()==f and f.is_file() and digest(f)==h,'Changed or missing file: '+n)
    require(len(TASKS)==40 and len(set(r['number'] for r in TASKS.values()))==40,'Need 40 questions')
    for q,r in TASKS.items():
        for n,h in r['files'].items():
            require(n.startswith('tasks/'+q+'/') and digest(BASE/n)==h,'Input mismatch: '+n)
    print('Verified',len(lines),'files and 40 public tasks')
def build(q):
    r=TASKS[q]; im=r['image']
    base=inspect(r['base'])
    data=json.loads((BASE/'runtime.json').read_bytes())
    k=r['base'].split('/')[1].split(':')[0]+'.tar.zst'
    require(base and (base['Config'].get('Labels')or{}).get('optics40.source')==data['files'][k]['sha256'],'Run install.py for '+r['base'])
    d=BASE/'tasks'/q/'environment'
    files={str(f.relative_to(BASE).as_posix())for f in d.rglob('*') if f.is_file()}
    expected={k for k in r['files'] if '/environment/' in k}|{str((d/'Dockerfile').relative_to(BASE).as_posix())}
    require(files==expected and not any(f.is_symlink() for f in d.rglob('*')),'Unexpected files in build context: '+q)
    if not inspect(im):
        b=sp.run(['docker','build','--network=none','--pull=false','-q','-t',im,str(d)],stdout=sp.PIPE,stderr=sp.STDOUT,text=True)
        if b.returncode:raise RuntimeError(b.stdout[-1650:])
    meta=inspect(im)
    require((meta['Config'].get('Labels')or{}).get('optics40.build')==r['build'],'Conflicting local tag '+im)
    return im
def container(q,cmd):
    return ['docker',*cmd,'--network','none','--pull=never','--cap-drop','ALL','--security-opt','no-new-privileges','--pids-limit','1024','--user','65534:65534','--cpus','8','--memory','16g','--memory-swap','16g']
def smoke(q):
    r=TASKS[q];im=build(q)
    code=['import numpy as np, scipy, os, pathlib, shutil',
          'assert np.allclose(np.linalg.solve([[2.,0.],[0.,3.]],[4.,9.]),[2.,3.])',
          'assert os.geteuid()==65534',
          'root=pathlib.Path('+repr(r['input_dst'])+')',
          'assert root.is_dir() and any(root.rglob("*")) and not os.access(root,os.W_OK)',
          'assert os.access('+repr(r['output'])+',os.W_OK)',
          'assert not any(pathlib.Path(p).exists()for p in ("/tests","/solution","/app/tests","/app/solution"))']
    if 'Meep' in r['tools'] and q not in ('Q01','New03'):code.append('import meep')
    if 'NGSolve' in r['tools'] and q!='New06':code.append('import ngsolve,netgen')
    if q in ('Q01','New03'):code+=['import subprocess','subprocess.run(["/opt/em-suite/bin/em-fdtd-python","-B","-c","import meep"],check=True)']
    if q=='New06':code+=['import subprocess','subprocess.run(["/opt/em-suite/bin/em-fem-python","-B","-c","import ngsolve"],check=True)']
    if q=='New03':code+=['import jsonschema']
    if q in ('Q14','G14'):code+=['import optiland,rayoptics']
    if q in ('Q33','Q34'):code+=['assert shutil.which("maxwell-bloch")']
    if q=='Q01':code+=['assert shutil.which("q01-python") and shutil.which("em-mpb")']
    if q=='Q16':code+=['assert shutil.which("em-s4")']
    if q=='New10':code+=['assert shutil.which("g++")']
    if q=='B207':code+=['import optics_math,collection_tools']
    if q=='B204':code+=['import public_io']
    if q=='RP06':code+=['import sheet_forward']
    code+=['print("PUBLIC_RUNTIME_READY")']
    p=sp.run(container(q,['run','--rm'])+[im,'optics-python','-B','-c','\n'.join(code)],stdout=sp.PIPE,stderr=sp.STDOUT,text=True)
    if p.returncode or 'PUBLIC_RUNTIME_READY' not in p.stdout:raise RuntimeError(p.stdout[-1100:])
    print(q,'tools ready',flush=True)
def run_script(q,program,output):
    """Run a local shell program without network access. Export its submission as an untrusted tar."""
    require(program.is_file() and not program.is_symlink(),'Expected a regular shell script')
    require(not output.exists(),'Choose a new .tar file')
    r=TASKS[q];im=build(q)
    cid=sp.check_output(container(q,['create','-i'])+[im,'timeout','10800','/bin/bash','-s'],text=True).strip()
    try:
        with program.open('rb')as f:
            result=sp.run(['docker','start','-a','-i',cid],stdin=f)
        state=json.loads(sp.check_output(['docker','inspect',cid]))[0]['State']
        if state['Running']:raise RuntimeError('Submission still active')
        with output.open('xb')as f:sp.run(['docker','cp',cid+':'+r['output']+'/.','-'],check=True,stdout=f)
        print(json.dumps(dict(task=q,exit_code=state['ExitCode'],submission_tar=str(output),scientific_score=None)))
        if result.returncode or state['ExitCode']:raise SystemExit(state['ExitCode'] or result.returncode)
    finally:sp.run(['docker','rm','-f',cid],stdout=sp.DEVNULL,check=False)
def run_harbor(q,out,demo):
    build(q)
    name=('demo-' if demo else 'public-')+q.lower()+'-'+uuid.uuid4().hex[:10]
    out.mkdir(mode=0o700,parents=True,exist_ok=True)
    c=['harbor','trial','start','--path',str(BASE/'tasks'/q),'--trials-dir',str(out),'--trial-name',name,'--agent','optics40_example:DemoAgent' if demo else 'nop','--env','docker','--no-force-build','--delete']
    env=os.environ.copy()
    env['PYTHONPATH']=str(BASE)+os.pathsep+env['PYTHONPATH'] if env.get('PYTHONPATH') else str(BASE)
    r=sp.run(c,env=env,stdout=sp.PIPE,stderr=sp.STDOUT,text=True,errors='replace')
    path=out/name/'result.json'
    if r.returncode or not path.is_file():raise RuntimeError(r.stdout[-1100:])
    v=json.loads(path.read_bytes())
    scores=(v.get('verifier_result')or{}).get('rewards')or{}
    if v.get('exception_info') or scores.get('submission_present')!=int(demo):raise RuntimeError(str(path)+' '+r.stdout[-800:])
    if demo:
        files=list((path.parent/'artifacts').rglob('example.json'))
        require(len(files)==1 and json.loads(files[0].read_bytes())['sample_only'] is True,'No demo submission artifact')
    print(q,'Harbor demo verified' if demo else 'Harbor empty submission verified',path,flush=True)
def main():
    os.umask(0o077)
    os.environ.update(HARBOR_DISABLE_TELEMETRY='1',HARBOR_TELEMETRY='0',LITELLM_LOCAL_MODEL_COST_MAP='True')
    p=argparse.ArgumentParser(description=__doc__)
    a=p.add_subparsers(dest='op',required=True)
    a.add_parser('check')
    for op in ('build','smoke','nop','demo'):
        sub=a.add_parser(op)
        sub.add_argument('question',choices=[*TASKS,'all'])
        sub.add_argument('--jobs',type=int,choices=range(1,9),default=1)
        if op in ('demo','nop'):sub.add_argument('--out',type=Path,required=True)
    sub=a.add_parser('run');sub.add_argument('question',choices=list(TASKS));sub.add_argument('--script',type=Path,required=True);sub.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    check()
    if args.op=='check':return
    if args.op=='run':return run_script(args.question,args.script,args.out)
    def work(q):
        try:
            if args.op in ('demo','nop'):run_harbor(q,args.out.resolve(),args.op=='demo')
            elif args.op=='smoke':smoke(q)
            else:print(q,build(q),flush=True)
            return True
        except (Exception,SystemExit)as e:
            print(q,'ERROR',str(e),file=sys.stderr,flush=True)
            return False
    ids=list(TASKS)if args.question=='all' else [args.question]
    with ThreadPoolExecutor(max_workers=args.jobs)as pool:ok=sum(pool.map(work,ids))
    print(args.op,ok,'/',len(ids),'OK. Scientific scores were not calculated.')
    if ok!=len(ids):raise SystemExit(1)
if __name__=='__main__':main()

