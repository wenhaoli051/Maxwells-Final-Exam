"""Offline replay for stopped submissions. Never execute a submitted file on the host."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess as sp
import sys
import uuid

BASE=Path(__file__).resolve().parent
PROFILES=json.loads((BASE/'tasks.json').read_bytes())
OPTICS='sha256:129de6966aa9d5da61b8203418f6dc1f4315e9a97573561980e5484b8466c724'

def need(ok,msg):
    if not ok:raise ValueError(msg)

def dump(dst,v):
    dst.write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')

def sha(src):
    with src.open('rb') as r:return hashlib.file_digest(r,'sha256').hexdigest()

def safe(d):
    need(d.is_dir() and not d.is_symlink(),'Need an ordinary directory')
    d=d.resolve()
    need(not any(c in str(d) for c in '\r\n,"'),'Unsupported bind path')
    return d

def freeze(src,dst,plain=False):
    dst.mkdir(mode=0o755,parents=True)
    dst.chmod(0o755)
    rows=[]
    for p in sorted(src.rglob('*')):
        rel=p.relative_to(src)
        need(not p.is_symlink() and p.resolve().is_relative_to(src),'Linked source not supported')
        if plain and len(rel.parts)>1:continue
        new=dst/rel
        if p.is_dir():
            if not plain:
                new.mkdir(mode=0o755);new.chmod(0o755)
            continue
        need(stat.S_ISREG(p.lstat().st_mode),'Nonregular source')
        with p.open('rb') as a,new.open('xb') as b:shutil.copyfileobj(a,b,1<<20)
        new.chmod(0o644)
        sig=sha(new)
        need(sig==sha(p),'Input changed during freeze')
        rows.append(dict(path=rel.as_posix(),kind='file',bytes=new.stat().st_size,sha256=sig))
    return rows

def integrity(q,tests,public,v):
    for rel,x in json.loads((BASE/'manifest.json').read_bytes()).items():
        f=BASE/rel
        need(f.resolve().is_relative_to(BASE) and not f.is_symlink() and sha(f)==x['sha256'],'Adapter source mismatch: '+rel)
    for root in (tests,public):
        for f in root.rglob('*'):
            need(not f.is_symlink() and f.resolve().is_relative_to(root) and (f.is_dir() or f.is_file()),'Unexpected link or special file')
    need(sha(tests/'test.sh')==v['test_sha256'],'Original test.sh mismatch')
    for k,s in v['overlays'].items():
        need(sha(tests/k)==s,'Historical verifier revision mismatch: '+k)
    need((tests/'test.sh').is_file() and len(list(tests.glob('*.py')))>0,'Verifier not installed')
    mismatch=[k for k,h in v['public_sha256'].items() if not (public/k).is_file() or sha(public/k)!=h]
    # The external public release normalizes several time strings from 1h to 3h.
    need(not [m for m in mismatch if m not in ('QUESTION.en.json','SPEC.md') or not (public/m).is_file()],'Public input changed: '+str(mismatch))
    if v['external_runtime']:
        need(os.name=='posix','The original camera/observation capture requires a Linux Docker host')
        need(not mismatch,'Special camera public inputs differ')
    return mismatch

def inspect(image):
    need(bool(re.fullmatch('[0-9a-zA-Z][0-9a-zA-Z.@:/_-]*',image)),'Invalid image name')
    r=sp.run(['docker','image','inspect',image,'--format','{{.Id}}'],text=True,capture_output=True,timeout=20)
    need(r.returncode==0 and re.fullmatch(r'sha256:[a-f0-9]{64}',r.stdout.strip()),'Not found in local Docker: '+image)
    return r.stdout.strip()

def load_host(q,name):
    spec=importlib.util.spec_from_file_location('trusted_replay',BASE/q/(name+'.py'))
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def proof_data(args,q,v,src,public,work):
    bundle=work/'proof_inputs'
    bundle.mkdir(mode=0o755)
    if v['external_runtime']:
        need(inspect(OPTICS)==OPTICS,'Missing original solver image')
        stopped=work/'artifacts/submission'
        rows=freeze(src,stopped,plain=True)
        receipt=bundle/'q14-stopped-snapshot.json'
        dump(receipt,dict(snapshot_origin='offline-replay-of-frozen-input',host_artifact_path=str(stopped),artifact_entries=rows,post_collection_agent_state=dict(Running=False)))
        if q=='13':
            host=load_host(q,'camera_replay_host')
            host.PUBLIC=public
            result=host.prepare_host(work,receipt)
            shutil.copyfile(result,bundle/'new04-camera-grade.json')
        else:
            host=load_host(q,'replay_host')
            host.PUBLIC=public
            host.replay(stopped,BASE/q/'private/new08_observations',BASE.parents[0]/'tasks'/q/'tests/private/blind_manifest.json',
                       bundle/'new08-replay',sha(receipt)[:24],receipt)
        src=stopped
    elif v['required']:
        need(args.proofs is not None,'Missing trusted solver receipts: '+', '.join(v['required']))
        trusted=safe(args.proofs)
        need(not trusted.is_relative_to(src) and not src.is_relative_to(trusted),'Keep proofs separate from submitted files')
        for name in v['required']+v['optional']:
            f=trusted/name
            if name in v['optional'] and not f.exists():continue
            need(f.is_file() and not f.is_symlink() and 0<f.stat().st_size<=64*1024*1024,'Missing or invalid trusted receipt: '+name)
            need(isinstance(json.loads(f.read_bytes()),dict),'Invalid receipt: '+name)
            shutil.copyfile(f,bundle/name)
    for p in bundle.rglob('*'):
        p.chmod(0o755 if p.is_dir() else 0o644)
    return src,bundle

def execute(args,q,v,src,tests,public,bundle,out,image):
    name='original-'+uuid.uuid4().hex
    logs=out/'logs'
    logs.mkdir(mode=0o755)
    (logs/'verifier').mkdir(mode=0o755)
    (logs/'verifier').chmod(0o777)
    binds=[(src,'/app/submission','readonly'),(public,'/app/public','readonly'),(tests,'/tests','readonly'),(bundle,'/inputs','readonly'),(logs,'/logs','')]
    entry='/tests/test.sh'
    if args.python:
        need(re.fullmatch(r'/[a-zA-Z0-9_./+-]+',args.python),'Interpreter must be an absolute container path')
        adapted=out/'launcher.sh'
        body=(tests/'test.sh').read_text(encoding='utf-8')
        body,n=re.subn(r'/(?:opt/em-suite/bin/em-(?:fdtd|fem)-python|opt/q14/bin/python|usr/local/bin/q01-python)',args.python,body)
        need(n>0,'No interpreter in this entrypoint')
        adapted.write_text(body,encoding='utf-8',newline='\n')
        adapted.chmod(0o644)
        binds.append((adapted,'/entry.sh','readonly'));entry='/entry.sh'
    mem=str(v['memory_mb'])+'m'
    cmd=['docker','run','--rm','--pull=never','--name',name,'--network','none','--read-only','--user','0:0','--cap-drop','ALL',
         '--security-opt','no-new-privileges','--cpus',str(v['cpus']),'--memory',mem,'--memory-swap',mem,'--pids-limit','512',
         '--tmpfs',('/tmp:rw,exec,nosuid,nodev,size=2048m,mode=1777' if q=='30' else '/tmp:rw,nosuid,nodev,size=2048m,mode=1777'),'--tmpfs','/run:rw,nosuid,nodev,size=256m,mode=0700',
         '--workdir','/app','-e','HOME=/tmp','-e','PYTHONDONTWRITEBYTECODE=1','-e','OMP_NUM_THREADS=1','-e','OPENBLAS_NUM_THREADS=1','-e','MKL_NUM_THREADS=1']
    for f,target,mode in binds:
        cmd+=['--mount','type=bind,src='+str(f)+',dst='+target+(','+mode if mode else '')]
    cmd.extend(['--entrypoint','/bin/sh',image,'-ec',
         'umask 077; cp -R /inputs/. /run/; find /run -type f -exec chmod 600 {} +; '
         'test "$(id -u):$(id -g)" = "0:0"; '
         'for f in $(find /run -type f); do test "$(stat -c %u:%g:%a "$f")" = "0:0:600"; test -r "$f"; done; '
         'umask 022; exec /bin/sh '+entry])
    try:
        with (out/'stdout.txt').open('xb')as stdout,(out/'stderr.txt').open('xb')as stderr:
            status=sp.run(cmd,stdin=sp.DEVNULL,stdout=stdout,stderr=stderr,timeout=v['timeout']).returncode
    except sp.TimeoutExpired:
        sp.run(['docker','rm','-f',name],timeout=30,capture_output=True)
        raise
    score=logs/'verifier/reward.txt'
    if status==0 and score.is_file() and not score.is_symlink():
        x=float(score.read_text().strip())
        if x in (0,1):return status,int(x)
    return status,None

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('id',choices=sorted(PROFILES,key=int))
    p.add_argument('--submission',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--tasks',type=Path,default=BASE.parent/'tasks',help='Root of the public task trees')
    p.add_argument('--proofs',type=Path,help='Trusted stopped-run evidence directory, never submitted by the candidate')
    p.add_argument('--image',help='Override verifier image on the local Docker engine. Recorded as a separate environment.')
    p.add_argument('--python',help='Optional alternative absolute interpreter path inside the verifier container')
    args=p.parse_args()
    q=args.id
    v=PROFILES[q]
    out=args.out.resolve()
    src=safe(args.submission)
    need(not out.is_relative_to(src) and not out.is_relative_to(BASE.parent),'Use an external workspace')
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    out=safe(out)
    result={'id':q,'reward':None,'exit':None,'expected_images':v['ids'],'official_image':False,'interpreter_override':args.python,'status':'not_run'}
    try:
        tests=safe(BASE.parent/'tasks'/q/'tests')
        public=safe(args.tasks/q/'environment/public')
        result['public_changes']=integrity(q,tests,public,v)
        image=inspect(args.image or v['image'])
        result.update(image=image,official_image=image in v['ids'])
        need(args.image or result['official_image'],'Historical image mismatch')
        if v['required'] and not args.proofs:raise ValueError('Missing trusted solver receipts: '+', '.join(v['required']))
        if not v['external_runtime']:
            frozen=out/'artifacts/submission'
            rows=freeze(src,frozen)
            dump(out/'inventory.json',rows)
            src=frozen
        src,bundle=proof_data(args,q,v,src,public,out)
        result['proof_digests']={x.relative_to(bundle).as_posix():sha(x)for x in bundle.rglob('*') if x.is_file()}
        result['exit'],result['reward']=execute(args,q,v,src,tests,public,bundle,out,image)
        result['status']='graded' if result['reward']!=None else 'no_valid_verdict'
    except Exception as ex:
        result.update(status='blocked',reason=type(ex).__name__+': '+str(ex)[:600])
    dump(out/'result.json',result)
    print(json.dumps(result,ensure_ascii=False))
    return 0 if result['reward'] is not None else 2
if __name__=='__main__':raise SystemExit(main())

