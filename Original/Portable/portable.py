"""Portable R2 replay only. No claim of historical image equivalence. Never execute a submitted file on the host."""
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

BASE=Path(__file__).resolve().parents[1]/'Photonics31'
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
    need(not [m for m in mismatch if m not in ('QUESTION.zh.json','SPEC.md') or not (public/m).is_file()],'Public input changed: '+str(mismatch))
    if v['external_runtime']:
        need(os.name=='posix','The original camera/observation capture requires a Linux Docker host')
        need(not mismatch,'Special camera public inputs differ')
    return mismatch

def inspect(image):
    need(bool(re.fullmatch('[0-9a-zA-Z][0-9a-zA-Z.@:/_-]*',image)),'Invalid image name')
    r=sp.run(['docker','image','inspect',image,'--format','{{.Id}}'],text=True,capture_output=True,timeout=20)
    need(r.returncode==0 and re.fullmatch(r'sha256:[a-f0-9]{64}',r.stdout.strip()),'Not found in local Docker: '+image)
    return r.stdout.strip()

def load_host(q,name,work):
    spec=importlib.util.spec_from_file_location('trusted_replay',work/'host'/q/(name+'.py'))
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def proof_data(args,q,v,src,public,work,image):
    bundle=work/'proof_inputs'
    bundle.mkdir(mode=0o755);bundle.chmod(0o755)
    if v['external_runtime']:
        need(image!=OPTICS and inspect(image)==image,'Missing portable image')
        stopped=work/'artifacts/submission'
        rows=freeze(src,stopped,plain=True)
        receipt=bundle/'q14-stopped-snapshot.json'
        dump(receipt,dict(snapshot_origin='offline-replay-of-frozen-input',host_artifact_path=str(stopped),artifact_entries=rows,post_collection_agent_state=dict(Running=False)))
        if q=='New04':
            host=load_host(q,'camera_replay_host',work)
            host.PUBLIC=public
            host.IMAGE=image
            result=host.prepare_host(work,receipt)
            shutil.copyfile(result,bundle/'new04-camera-grade.json')
        else:
            host=load_host(q,'replay_host',work)
            host.PUBLIC=public
            host.IMAGE=image
            host.replay(stopped,work/'host'/q/'private/new08_observations',BASE.parents[0]/'tasks'/q/'tests/private/blind_manifest.json',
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
    logs.mkdir(mode=0o755);logs.chmod(0o755)
    (logs/'verifier').mkdir(mode=0o755)
    (logs/'verifier').chmod(0o777)
    binds=[(src,'/app/submission','readonly'),(public,'/app/public','readonly'),(tests,'/input-tests','readonly'),(bundle,'/inputs','readonly'),(logs,'/logs','')]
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
         '--tmpfs',('/tmp:rw,exec,nosuid,nodev,size=2048m,mode=1777' if q=='New10' else '/tmp:rw,nosuid,nodev,size=2048m,mode=1777'),'--tmpfs','/run:rw,nosuid,nodev,size=256m,mode=0700',
         '--shm-size','512m','--tmpfs','/tests:rw,nosuid,nodev,size=512m,mode=0755','--workdir','/app','-e','HOME=/tmp','-e','PYTHONDONTWRITEBYTECODE=1','-e','OMP_NUM_THREADS=1','-e','OPENBLAS_NUM_THREADS=1','-e','MKL_NUM_THREADS=1']
    # Q01's trusted verifier temporarily owns the dedicated log directory and
    # returns the output files to the host caller. All inputs remain read-only.
    if q=='Q01':
        cmd+=['--cap-add','CHOWN']
    if q in ('Q27','Q30','Q35') and os.environ.get('OPTICS40_CPUSET'):
        cpus=os.environ['OPTICS40_CPUSET']
        need(re.fullmatch(r'[0-9]+(?:,[0-9]+){5}',cpus) and len(set(map(int,cpus.split(','))))==6,'Choose six distinct logical CPU numbers')
        cmd+=['--cpuset-cpus',cpus]
    for f,target,mode in binds:
        cmd+=['--mount','type=bind,src='+str(f)+',dst='+target+(','+mode if mode else '')]
    cmd.extend(['--entrypoint','/bin/sh',image,'-ec',
         'umask 022; cp -R /input-tests/. /tests/; find /tests -type d -exec chmod 755 {} +; find /tests -type f -exec chmod 644 {} +; '
         'umask 077; cp -R /inputs/. /run/; find /run -type f -exec chmod 600 {} +; '
         'test "$(id -u):$(id -g)" = "0:0"; '
         'for f in $(find /run -type f); do test "$(stat -c %u:%g:%a "$f")" = "0:0:600"; test -r "$f"; done; '
         'umask 022; exec /bin/sh '+entry])
    try:
        with (out/'stdout.txt').open('xb')as stdout,(out/'stderr.txt').open('xb')as stderr:
            if args.live_trial:
                if q=='Q01':cmd[cmd.index('--pids-limit')+1]='4096'
                import snapshot
                status=snapshot.live_verify(args,q,cmd,src,bundle,image,v['timeout'],stdout,stderr)
            else:
                status=sp.run(cmd,stdin=sp.DEVNULL,stdout=stdout,stderr=stderr,timeout=v['timeout']).returncode
    except sp.TimeoutExpired:
        if not args.live_trial:sp.run(['docker','rm','-f',name],timeout=30,capture_output=True)
        raise
    score=logs/'verifier/reward.txt'
    if status==0 and score.is_file() and not score.is_symlink():
        x=float(score.read_text().strip())
        if x in (0,1):return status,int(x)
    return status,None


SOURCES={'em':'145311be68346b8777d2e7d1177db5e9cf6c54b7a31fb4cbd9d18a0724c2100a',
         'lens':'a9a456795281b7a9572189dd520e2d9b2941cb89b196ea4ea4134f109cb77950'}

def recipe(q):
    f='lens' if q=='Q14' else 'em'
    mode='tenq' if q in ('Q05','Q08','Q09','Q10') else q.lower() if q in ('Q01','New03') else f
    if q in ('Q33','Q34'):mode='maxwell-bloch'
    source=SOURCES[f]
    ref='optics40-public/'+f+':r2-'+source[:12]
    prefix='/opt/q14/bin' if f=='lens' else '/opt/em-suite/bin'
    path=prefix+':/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin'
    lines=['FROM '+ref,'USER 0:0','WORKDIR /app',
           'ENV PATH="'+path+'" HOME=/tmp LANG=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl']
    if f=='lens':
        lines+=['ENV NUMBA_NUM_THREADS=1 NUMBA_CACHE_DIR=/tmp/q14-numba QT_QPA_PLATFORM=offscreen refractiveindexinfodb=/opt/q14/share/refractiveindex-info',
                'RUN /opt/q14/bin/python -I -B -c "import scipy,numpy,rayoptics; from rayoptics.raytr.raytrace import trace_raw"']
    else:
        lines+=['RUN /opt/em-suite/bin/em-fem-python -I -B -c "import numpy,scipy" && test -x /opt/em-suite/bin/em-fdtd-python']
    if mode=='tenq':
        lines+=['RUN mkdir -p /opt/tenq/bin && printf \'%s\\n\' \'#!/bin/sh\' \'exec /opt/em-suite/bin/em-fem-python "$@"\' > /opt/tenq/bin/python && chmod 755 /opt/tenq/bin/python && ln -sf python /opt/tenq/bin/python3',
                'ENV PATH="/opt/tenq/bin:'+path+'"']
    if mode=='q01':
        lines+=['RUN ln -sf /opt/em-suite/bin/em-fem-python /usr/local/bin/q01-python && /usr/local/bin/q01-python -B -c "import numpy,scipy,ngsolve"']
    if mode=='new03':
        lines+=['RUN command -v mpiexec && /opt/em-suite/bin/em-fem-python -B -c "import ngsolve,jsonschema; from jsonschema import Draft202012Validator" && /opt/em-suite/bin/em-fdtd-python -B -c "import meep"']
    if mode=='maxwell-bloch':
        lines+=['COPY maxwell_bloch.cpp /tmp/maxwell_bloch.cpp',
                'RUN g++ -std=c++17 -O3 -DNDEBUG /tmp/maxwell_bloch.cpp -o /usr/local/bin/maxwell-bloch && rm /tmp/maxwell_bloch.cpp',
                'LABEL optics40.maxwell="ee0f5cc0082b139f8b199e584757985c9bbf5a190b42af49aad084aeeb3b2114"']
    digest=hashlib.sha256(('\n'.join(lines)+'\n').encode()).hexdigest()
    lines.append('LABEL optics40.portable="'+digest+'"')
    tag='optics40-local/special-'+mode+':r4-'+digest[:16]
    return source,ref,tag,digest,'\n'.join(lines)+'\n'

def metadata(ref):
    obj=json.loads(sp.check_output(['docker','image','inspect',ref],timeout=30))[0]
    need(obj['Os']=='linux' and obj['Architecture']=='amd64' and obj['RootFS']['Layers'],'Expected a Linux amd64 image')
    return obj

def prepare(q,result):
    source,ref,tag,digest,build=recipe(q)
    base=metadata(ref)
    need((base['Config'].get('Labels')or{}).get('optics40.source')==source,'Unexpected R2 base fingerprint; run the public installer first')
    import fcntl,tempfile
    with Path(__file__).open('rb') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        existing=sp.run(['docker','image','inspect',tag],capture_output=True,timeout=30)
        if existing.returncode:
            with tempfile.TemporaryDirectory()as ctx:
                if q in ('Q33','Q34'):
                    source_file=BASE.parent/'tasks'/q/'environment/public/maxwell_bloch.cpp'
                    need(sha(source_file)=='ee0f5cc0082b139f8b199e584757985c9bbf5a190b42af49aad084aeeb3b2114','Unexpected Maxwell-Bloch source')
                    shutil.copyfile(source_file,Path(ctx)/'maxwell_bloch.cpp')
                r=sp.run(['docker','build','--network=none','--pull=false','--quiet','-t',tag,'-f','-',ctx],input=build,text=True,capture_output=True,timeout=600)
                need(r.returncode==0,'Local image build failed: '+r.stderr[-450:])
    image=inspect(tag)
    obj=metadata(image)
    layers=base['RootFS']['Layers']
    need(obj['RootFS']['Layers'][:len(layers)]==layers and (obj['Config'].get('Labels')or{}).get('optics40.portable')==digest,'Local image ancestry mismatch')
    need(image!=OPTICS and image not in PROFILES[q]['ids'],'Use historical entrypoint for an official image')
    result.update(base=base['Id'],source_sha256=source,recipe_sha256=digest,image=image,tag=tag)
    return image

def configure_local_camera(tests,image,result):
    need(image!=OPTICS and re.fullmatch('sha256:[a-f0-9]{64}',image),'Invalid replay image')
    module=tests/'native_grade.py'
    data=module.read_bytes()
    anchor=('IMAGE="'+OPTICS+'"').encode()
    need(data.count(anchor)==1 and data.count(OPTICS.encode())==1,'Camera binding changed')
    result.update(historical_camera_image=OPTICS,replay_camera_image=image,original_grader_sha256=sha(module))
    module.write_bytes(data.replace(anchor,('IMAGE="'+image+'"').encode()))
    result.update(bound_grader_sha256=sha(module),binding_change='IMAGE only, private temporary copy')
    need(module.read_bytes().replace(image.encode(),OPTICS.encode())==data,'Unexpected camera grader diff')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('id',choices=sorted(PROFILES))
    p.add_argument('--submission',type=Path)
    p.add_argument('--out',type=Path)
    p.add_argument('--live-trial',type=Path,help='New trusted host trial. Set only by the live operator before the first verification')
    p.add_argument('--proofs',type=Path,help='Trusted evidence from the actual stopped run. Never use participant-provided evidence.')
    p.add_argument('--prepare',action='store_true',help='Check the public base and prepare the offline image only')
    args=p.parse_args()
    args.python=None
    if not args.prepare and (not args.submission or not args.out):p.error('Specify --prepare or both --submission and --out')
    q=args.id
    v=PROFILES[q]
    if args.live_trial:
        need(not args.prepare and v['required'] and args.proofs and args.submission.resolve()==args.live_trial.resolve()/'artifacts/submission','Invalid live verification')
        v={**v,'required':[n for n in v['required'] if n!='q14-verifier-start.json']}
    result=dict(id=q,environment='portable-r2',reward=None,exit=None,expected_images=v['ids'],official_image=False,
                official=False,required=v['required'],optional=v['optional'],status='not_run')
    out=None
    try:
        tests=safe(BASE.parent/'tasks'/q/'tests')
        public=safe(BASE.parent/'tasks'/q/'environment/public')
        result['public_changes']=integrity(q,tests,public,v)
        if args.prepare:
            prepare(q,result)
            result.update(status='image_prepared')
        else:
            src=safe(args.submission)
            workspace=args.out.resolve()
            need(not workspace.is_relative_to(src) and not workspace.is_relative_to(BASE.parent),'Use a fresh external workspace')
            if args.proofs:need(not workspace.is_relative_to(safe(args.proofs)),'Keep evidence separate')
            workspace.mkdir(mode=0o700,parents=True,exist_ok=False)
            out=safe(workspace)
            missing=[k for k in v['required'] if not args.proofs or not (args.proofs/k).is_file()]
            if missing:
                result.update(status='missing_receipts',missing=missing)
            else:
                image=prepare(q,result)
                freeze(tests,out/'tests')
                freeze(public,out/'public')
                tests=out/'tests'
                public=out/'public'
                if v['external_runtime']:
                    configure_local_camera(tests,image,result)
                    freeze(BASE/q,out/'host'/q)
                else:
                    frozen=out/'artifacts/submission'
                    rows=freeze(src,frozen)
                    dump(out/'inventory.json',rows)
                    src=frozen
                # Output root is 0700. Only the staged read-only inputs in it
                # must be readable by isolated Docker UIDs, even under umask 077.
                saved=os.umask(0o022)
                try:src,bundle=proof_data(args,q,v,src,public,out,image)
                finally:os.umask(saved)
                if v['required']:
                    sys.path.insert(0,str(BASE.parents[1]/'Host'))
                    import snapshot
                    if q in snapshot.SOLVER:
                        import solver
                        solver.bind_local(tests,bundle,result)
                    if q=='Q01':
                        import project
                        project.bind_q01(tests,bundle,result)
                result['exit'],result['reward']=execute(args,q,v,src,tests,public,bundle,out,image)
                result['proof_digests']={x.relative_to(bundle).as_posix():sha(x) for x in bundle.rglob('*') if x.is_file()}
                result['status']='graded_portable' if result['reward'] is not None else 'no_valid_verdict'
    except Exception as ex:
        result.update(status='blocked',reason=type(ex).__name__+': '+str(ex)[:600])
    if out is not None:dump(out/'result.json',result)
    print(json.dumps(result,ensure_ascii=False))
    return 0 if result['reward'] is not None or result['status']=='image_prepared' else 2
if __name__=='__main__':raise SystemExit(main())
