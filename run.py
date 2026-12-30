"""Start a trusted Harbor solve, stop the container and grade independently."""
from pathlib import Path
import argparse,contextlib,datetime,json,os,shutil,socketserver,subprocess as sp,sys,tempfile,threading,time,traceback,uuid
ROOT=Path(__file__).resolve().parent
LAB=ROOT/'Optics40'
HOST=ROOT/'Host'
sys.path[:0]=[str(HOST),str(LAB),str(ROOT)]
import grade,lab,snapshot

def add_terminal(work, mounts):
    """Stage the same packaged Debian tmux for the two bases without it."""
    source='optics40-public/numerics:r2-281d1ed8fea7'
    specs=[
        ('/usr/bin/tmux','5bd318bdd7c565c7c4fe034c59c1f1f1363e9b8bd498eeb6132862cda0c0409f'),
        ('/usr/lib/x86_64-linux-gnu/libutempter.so.0','048277be657fad11ffa9fd9209cd20b0fbe222f2c790af57014f92aa820ed06e'),
        ('/usr/lib/x86_64-linux-gnu/libevent_core-2.1.so.7','62ef2b9108270573f45b92c84b59ab897e29b71e2c22b2e3e5dcef07fb141430')]
    container=docker('create','--pull=never','--network','none','--read-only','--cap-drop','ALL',source,'true')
    try:
        for remote,sha in specs:
            p=work/Path(remote).name
            docker('cp','-L',container+':'+remote,str(p))
            need(p.is_file() and not p.is_symlink() and grade.digest(p)==sha,'Unexpected terminal dependency: '+remote)
            p.chmod(0o555 if remote=='/usr/bin/tmux' else 0o444)
            mounts.append((p,remote))
    finally:
        docker('rm',container)



def need(ok,msg):
    if not ok:raise ValueError(msg)
def read(p):return json.loads(p.read_bytes())
def write(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
def docker(*a):return sp.check_output(['docker',*a],timeout=60,text=True).strip()

class Trial:
    def __init__(self,a,work,im):
        self.q=q=a.task;self.a=a;self.out=a.out;self.im=im
        self.name='optic-'+q.lower()+'-'+uuid.uuid4().hex[:16]
        self.d=a.out/'sealed'/self.name;self.d.mkdir(mode=0o700,parents=True)
        self.job=a.out/'harbor'/self.name
        self.work=work;self.control=work/'host.sock';self.guest=work/'client'
        self.tool='run_student_code' if q in snapshot.PROJECT else 'simulate' if q in snapshot.SOLVER else ''
        self.profile=lab.TASKS[q];self.cid=None;self.session=None;self.lock=threading.RLock()
        self.stopping=threading.Event();self.once=False;self.calls=0;self.start=None
        self.label='org.optics40.run='+self.name
        self.setup()
    def setup(self):
        self.task=self.work/self.q
        shutil.copytree(LAB/'tasks'/self.q,self.task)
        p=self.task/'task.toml'
        p.write_text('\n'.join(s for s in p.read_text('utf8').splitlines() if not s.startswith('artifacts = '))+'\n',encoding='utf-8')
        self.guest.mkdir();self.guest.chmod(0o755)
        mounts=[]
        if self.a.agent=='terminus-2' and self.profile['base'].startswith(('optics40-public/em:', 'optics40-public/lens:')):
            add_terminal(self.work, mounts)
        if self.tool:
            with (self.task/'instruction.md').open('a',encoding='utf8') as f:
                f.write('\n\n## Local Harbor tool access\nThe trusted tool is available in the shell as '+self.tool+' (no arguments), or via the optional stdio MCP server optics-mcp. Use it on the saved candidate. A raw calculation does not record the required tool use. Follow the question requirements for inputs and outputs.\n')
            f=self.guest/'client.py'
            shutil.copyfile(HOST/'client.py',f);f.chmod(0o444)
            mounts.append((self.guest,'/opt/optics40'))
            for name,cmd in [(self.tool,self.tool),('optics-mcp','mcp '+self.tool)]:
                f=self.guest/name
                f.write_text('#!/bin/sh\nexec /usr/local/bin/optics-python -I -B /opt/optics40/client.py '+cmd+' "$@"\n',encoding='utf8')
                f.chmod(0o555)
                mounts.append((f,'/usr/local/bin/'+name))
        self.allowed={dst:str(p)for p,dst in mounts}
        opts={'labels':[self.label],'cap_drop':['ALL'],'security_opt':['no-new-privileges:true'],'pids_limit':4096,
              'memswap_limit':'16g','mem_limit':'16g','cpus':8.0,'network_mode':'none',
              'volumes':[{'type':'bind','source':str(p),'target':dst,'read_only':True}for p,dst in mounts]}
        write(self.task/'environment/docker-compose.yaml',{'services':{'main':opts}})
    def find(self):
        ids=docker('ps','-aq','--no-trunc','--filter','label='+self.label).split()
        if not ids:return None
        need(len(ids)==1,'Ambiguous solve container')
        return ids[0]
    def start_service(self):
        if self.cid:return self.cid
        cid=self.find()
        need(cid and len(cid)==64,'Missing Harbor solve container')
        x=json.loads(docker('inspect',cid))[0]
        h=x['HostConfig']
        need(x['Image']==self.im and x['State']['Running'],'Image or state mismatch')
        need(not h['Privileged'] and h['NetworkMode']=='none' and not h['CapAdd'] and 'ALL' in (h['CapDrop']or[]),'Unexpected privileges')
        need(h['NanoCpus']==8_000_000_000 and h['Memory']==h['MemorySwap']==16*1024**3 and h['PidsLimit']==4096,'Unexpected trial resources')
        need(any('no-new-privileges'in x for x in (h['SecurityOpt']or[])),'Unexpected privileges')
        for m in x['Mounts']:
            dst=m['Destination']
            if dst in ('/logs/agent','/logs/artifacts','/logs/verifier'):
                need(Path(m['Source']).resolve().is_relative_to(self.job),'Unexpected log source')
            else:
                need(m['Type']=='bind' and self.allowed.get(dst)==m['Source'] and not m['RW'],'Unexpected guest mount '+dst)
        self.start=time.time()
        self.deadline=min(self.start,datetime.datetime.fromisoformat(x['State']['StartedAt']).timestamp())+10800
        if self.tool:
            if self.q in snapshot.PROJECT:from project import Project as Session
            else:from solver import Solver as Session
            self.session=Session(self.q,self.d,cid,self.im,self.deadline)
        write(self.out/'solve.json',dict(task=self.q,trial=self.name,service=self.tool,container=cid,image=self.im,started_at=self.start,
            resources={k:h[k]for k in ('NanoCpus','Memory','MemorySwap','PidsLimit','NetworkMode')},mounts=sorted(m['Destination']for m in x['Mounts'])))
        self.cid=cid
        return cid
    def guest_call(self,cmd):
        need(self.tool and cmd==self.tool and not self.stopping.is_set(),'Not available')
        with self.lock:
            need(not self.stopping.is_set(),'Trial closed')
            self.start_service()
            need(time.time()<self.deadline,'Time limit reached')
            self.calls+=1
            data=self.session.run()
            with (self.out/'calls.jsonl').open('a',encoding='utf8')as f:
                f.write(json.dumps(dict(call=self.calls,tool=cmd,status=data.get('status'),time=time.time()))+'\n')
            return data
    def host_call(self,cmd):
        if cmd=='verify':
            self.stopping.set()
            with self.lock:
                need(not self.once,'Already verified')
                self.once=True
                return self.verify()
        with self.lock:cid=self.start_service()
        if cmd=='ready':return {}
        need(cmd=='script' and self.a.script,'No script')
        with self.a.script.open('rb') as f,(self.out/'script.log').open('xb') as log:
            ret=sp.run(['docker','exec','-i','-u','65534:65534',cid,'timeout','10800','/bin/bash','-s'],stdin=f,stdout=log,stderr=sp.STDOUT,timeout=10830)
        return {'exit':ret.returncode}
    def verify(self):
        q=self.q;d=self.d;out=self.out
        cid=self.start_service()
        docker('stop','-t','1',cid)
        snapshot.capture(q,d,cid,self.profile['output'])
        snap=d/'trusted_submission_snapshot.json'
        sub=d/'artifacts/submission'
        cmd=[sys.executable,'-I','-B',str(ROOT/'grade.py'),q,'--submission',str(sub),'--out',str(out/'score')]
        if self.tool:
            if q in snapshot.PROJECT:
                from project import finalize
                finalize(d,snap,q)
            else:
                receipt=self.session.finalize(snap)
                if not receipt['receipts'] and receipt['attempt']['status']=='failure':
                    raise RuntimeError('Tool failed before it could record the final candidate. Inspect the host attempts. No score assigned.')
            snapshot.stage(q,d,out/'proofs')
            cmd+=['--live-trial',str(d),'--proofs',str(out/'proofs')]
        with (out/'grade.log').open('xb')as log:
            r=sp.run(cmd,stdout=log,stderr=sp.STDOUT)
        result=out/'score/result.json'
        data=read(result) if result.exists() else {}
        value=data.get('reward') if r.returncode==0 else None
        status=dict(task=q,trial=self.name,calls=self.calls,grader_status=data.get('status'),reward=value,grade_exit=r.returncode)
        if q=='10':
            diag=out/'score/logs/verifier/diagnostics.json'
            if diag.is_file() and not diag.is_symlink() and read(diag).get('status')=='method_review_pending':
                status.update(grader_status='method_review_pending',review_instructions='Host/PROJECTS.md')
        write(out/'grading.json',status)
        return status
    def run(self):
        out=self.out; a=self.a
        env=dict(os.environ,HARBOR_DISABLE_TELEMETRY='1',HARBOR_TELEMETRY='0',LITELLM_LOCAL_MODEL_COST_MAP='True',PYTHONDONTWRITEBYTECODE='1',
                 OPTICS40_HOST_CONTROL=str(self.control),PYTHONPATH=str(HOST)+os.pathsep+os.environ.get('PYTHONPATH',''))
        cmd=['harbor','trial','start','--path',str(self.task),'--trials-dir',str(out/'harbor'),'--trial-name',self.name,
             '--env','docker','--no-force-build','--delete','--agent',a.agent if a.agent else 'optics_hooks:ShellProgram',
             '--verifier','optics_hooks:Scientific','--verifier-timeout',str(max(5400,grade.CUSTOM.get(self.q,{}).get('timeout',0)+600))]
        if a.model:cmd+=['--model',a.model]
        if a.agent=='terminus-2' and not any(k.startswith('record_terminal_session=') for k in a.agent_kwarg):
            cmd+=['--agent-kwarg','record_terminal_session=false']
        for arg in a.agent_kwarg:cmd+=['--agent-kwarg',arg]
        try:
            with contextlib.ExitStack()as stack, (out/'harbor.log').open('xb')as log:
                if self.tool:stack.enter_context(channel(self.guest/'request.sock',self.guest_call,True,out))
                stack.enter_context(channel(self.control,self.host_call,False,out))
                p=sp.run(cmd,cwd=self.work,env=env,stdout=log,stderr=sp.STDOUT)
        finally:
            self.stopping.set()
            cid=self.find()
            if cid and cid==self.cid:docker('rm','-f',cid)
        data=read(out/'grading.json')if (out/'grading.json').is_file()else dict(task=self.q,trial=self.name,calls=self.calls,reward=None)
        data['harbor_exit']=p.returncode
        if (self.job/'result.json').is_file():
            for n in ['result.json','config.json']:shutil.copyfile(self.job/n,self.d/n)
            trial=read(self.d/'result.json')
            data['exception']=(trial.get('exception_info')or{}).get('exception_type')
            data['harbor_reward']=((trial.get('verifier_result')or{}).get('rewards')or{}).get('reward')
        if self.tool and (data['reward'] is not None or data.get('grader_status')=='method_review_pending'):
            sys.path.insert(0,str(ROOT/'Original/Photonics31'))
            from collect_proofs import collect
            receipt=collect(self.q,self.d,out/'audited')
            need(all(grade.digest(out/'proofs'/n)==sha for n,sha in receipt['files'].items()),'Receipt changed')
            data['record_check']='verified'
        data['complete']=bool(data['reward'] in (0,1) and data.get('harbor_reward')==data['reward'])
        data['requires_attention']=bool(not data['complete'] or data.get('exception') or p.returncode)
        write(out/'status.json',data);print(json.dumps(data))
        return 0 if not data['requires_attention'] else 2

@contextlib.contextmanager
def channel(path,func,guest,out):
    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            try:
                self.connection.settimeout(12)
                name=self.rfile.readline(64)
                need(name.endswith(b'\n'),'Invalid request')
                obj=dict(ok=True,result=func(name[:-1].decode('ascii')))
                payload=json.dumps(obj,allow_nan=False).encode()
            except Exception as e:
                with (out/'service.log').open('a',encoding='utf8') as f:traceback.print_exc(file=f)
                payload=json.dumps(dict(ok=False,error='Host operation failed: '+type(e).__name__)).encode()
            try:self.wfile.write(payload+b'\n')
            except OSError:pass
    with socketserver.UnixStreamServer(str(path),Handler)as server:
        path.chmod(0o666 if guest else 0o600)
        t=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':0.15},daemon=True);t.start()
        try:yield
        finally:server.shutdown();t.join()

def main():
    os.umask(0o077)
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('task',choices=sorted(lab.TASKS,key=int))
    mode=ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--script',type=Path)
    mode.add_argument('--agent',help='Trusted host-side Harbor agent or module:Class')
    ap.add_argument('--model')
    ap.add_argument('--agent-kwarg',action='append',default=[])
    ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args()
    need(sys.platform=='linux' and sys.version_info>=(3,12),'Use Linux with Python 3.12 and Docker Engine')
    if a.script:
        need(not a.model and not a.agent_kwarg and a.script.is_file() and not a.script.is_symlink(),'Expected a regular Bash script')
        a.script=a.script.resolve()
    lexical=Path(os.path.abspath(a.out))
    need(a.out.resolve()==lexical and not a.out.is_symlink(),'Use a new external output path without symlinks')
    a.out=lexical
    need(a.out.resolve()==a.out and not a.out.is_relative_to(ROOT),'Use a new external output path without symlinks')
    grade.check()
    q=a.task
    im=docker('image','inspect',lab.build(q),'--format','{{.Id}}')
    sp.run([sys.executable,'-I','-B',str(ROOT/'grade.py'),q,'--prepare'],check=True)
    a.out.mkdir(mode=0o700,parents=True)
    with tempfile.TemporaryDirectory(prefix='o40-',dir='/tmp') as w:
        return Trial(a,Path(w),im).run()

if __name__=='__main__':sys.exit(main())

