"""Run each supplied historical hand-in in a separate isolated original verifier."""
from pathlib import Path
import sys,os,shutil,hashlib,time,subprocess as sp,json,tempfile,uuid,tomllib,argparse
def need(cond,msg):
 if not cond:raise RuntimeError(msg)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def score(q,src,dest,root,image):
 mode=json.loads((root/'native.json').read_bytes())[q]['route']
 g=mode=='mounted'
 task=root/'tasks'/q
 cfg=tomllib.loads((task/'task.toml').read_text())
 name='o40r4-'+uuid.uuid4().hex[:16]
 ident=sp.check_output(['docker','image','inspect','--format','{{.Id}}',image],text=True).strip()
 need(ident.startswith('sha256:') and (not image.startswith('sha256:') or image==ident),'Image not as requested')
 dest.mkdir(parents=True,exist_ok=False)
 os.chmod(dest,0o700)
 logs=dest/'verifier';logs.mkdir();logs.chmod(0o777)
 need(src.is_dir() and src.resolve()==src and not src.is_symlink(),'No ordinary submission directory')
 files=sorted(src.rglob('*'))
 need(all(not p.is_symlink() and (p.is_file() or p.is_dir()) for p in files),'Unsafe entry')
 if not g:need((src/'solve.py').is_file(),'Missing solve.py')
 meta=dict(id=q,image=ident,files={p.relative_to(src).as_posix():sha(p)for p in files if p.is_file()},reward=None,status='pending')
 cpu='8' if g else '1'
 mem='16384m' if g else '4096m'
 cmd=['docker','run','--rm','--pull=never','--network=none','--name',name,'--workdir','/tests','--user','0:0','--cpus',cpu,'--memory',mem,'--memory-swap',mem,'--pids-limit','512','--read-only','--security-opt','no-new-privileges','--tmpfs','/tmp:rw,nosuid,nodev,size=1024m,mode=1777','-e','HOME=/tmp','-e','OPENBLAS_NUM_THREADS=1','-e','OMP_NUM_THREADS=1','-e','MKL_NUM_THREADS=1','-e','PYTHONDONTWRITEBYTECODE=1']
 def mount(host,path,rw=False):
  need(host.exists() and not any(c in str(host) for c in ',\r\n"'),'Unsupported path')
  cmd.extend(['--mount','type=bind,src='+str(host)+',dst='+path+('' if rw else ',readonly')])
 mount(logs,'/logs/verifier',True)
 mount(src,'/app/submission' if g else '/app/output')
 if g:
  cmd+=['--cap-drop','ALL','--cap-add','DAC_OVERRIDE']
  mount(task/'environment/public','/app/public')
  tm=dest/'checks'
  shutil.copytree(task/'tests',tm)
  (tm/'public').symlink_to('/app/public',target_is_directory=True)
  mount(tm,'/tests')
  launch='set -eu; export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1; '+(tm/'test.sh').read_text().strip().splitlines()[-1]
 else:
  cmd+=['--tmpfs','/opt/replay-root/work:rw,nosuid,nodev,noexec,size=32m,mode=0711']
  tests=task/'tests';mount(tests,'/tests')
  marker='.optics-v1-verifier' if mode=='optics' else '.rp01-verifier'
  need((tests/marker).is_file(),'Missing verifier marker')
  launch='exec /bin/sh /tests/test.sh'
 cmd+=['--entrypoint','/bin/sh',ident,'-c',launch]
 t=time.time()
 with (dest/'stdout.log').open('wb')as log:
  try:r=sp.run(cmd,stdout=log,stderr=sp.STDOUT,timeout=int(cfg['verifier']['timeout_sec'])+40)
  except sp.TimeoutExpired:
   sp.run(['docker','stop','--time','3',name],capture_output=True,timeout=40)
   raise
 meta.update(exit=r.returncode,seconds=round(time.time()-t,2))
 f=logs/'reward.txt'
 if r.returncode==0 and f.is_file() and not f.is_symlink() and f.read_text().strip() in ('0','0.0','1','1.0'):
  meta.update(reward=int(float(f.read_text())),status='graded',reward_sha256=sha(f))
 else:meta.update(status='no_valid_verdict')
 (dest/'result.json').write_text(json.dumps(meta))
 return meta
if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('question')
 parser.add_argument('--submission',type=Path,required=True)
 parser.add_argument('--out',type=Path,required=True)
 parser.add_argument('--image')
 args=parser.parse_args()
 root=Path(__file__).resolve().parent
 rec=json.loads((root/'native.json').read_text())[args.question]
 im=args.image or rec['image']
 need(im and not im.startswith('-'),'Build the verifier image first')
 data=score(args.question,args.submission.absolute(),args.out.absolute(),root,im)
 print(json.dumps({k:data[k]for k in ['id','image','reward','status','seconds']}))
 sys.exit(0 if data['status']=='graded' else 2)

