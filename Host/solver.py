"""Issue local solver evidence while the agent is running. Never run a submission on the host.

The command, solver identity, output names and evidence fields are per-task constants.
Only the final candidate (plus the study for task 16) crosses into a fresh solver container.
"""
from pathlib import Path
import hashlib
import json
import os
import re
import selectors
import shlex
import subprocess as sp
import tempfile
import threading
import time
import uuid

PLANS = json.loads(Path(__file__).with_name("solver_plans.json").read_bytes())
ORIGIN = "local_solver_service"
SCHEMA = "photonics-required-solver-use-v1"
INPUT_MAX = 16 * 1024**2
OUTPUT_MAX = 512 * 1024**2
HEX = re.compile("[0-9a-f]{64}")


def need(test, detail):
    if not test:
        raise ValueError(detail)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, row):
    raw = (json.dumps(row, ensure_ascii=True, allow_nan=False, sort_keys=True) + "\n").encode()
    with path.open("xb") as f:
        os.fchmod(f.fileno(), 0o600)
        f.write(raw)
    return sha(raw)


# Runs in the agent environment only. Neither paths nor process options come
# from the agent. Stream the bounded, untrusted design bytes without parsing.
READ = r"""
import os, sys, stat
dirfd = os.open('/app/submission', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
limit = int(sys.argv[1])
for name in sys.argv[2:]:
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY, dir_fd=dirfd)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 0 < info.st_size <= limit:
            sys.exit(3)
        data = stream.read(info.st_size + 1)
        if len(data) != info.st_size:
            sys.exit(4)
    sys.stdout.buffer.write(len(data).to_bytes(8, 'big') + data)
"""


# Runs in a disposable, isolated solver environment. No hand-in tree, user's
# scripts, host filesystem, verifier data or solver receipts are mounted.
WORKER = r"""
from pathlib import Path
import hashlib, json, shutil, subprocess, sys
name, script, package, outputs, inputs = sys.argv[1:6]
lab = Path('/app/public')
answer = Path('/app/submission')
def sha(data):
    return hashlib.sha256(data).hexdigest()
checks = {p.name:sha(p.read_bytes()) for p in lab.iterdir() if p.suffix in ('.py', '.json')}
if sha(json.dumps(checks, sort_keys=True).encode()) != package:
    sys.exit('Public simulator package changed')
files = json.loads(inputs)
for file, digest in files.items():
    size = int.from_bytes(sys.stdin.buffer.read(8), 'big')
    if not 0 < size <= 16*1024**2:
        sys.exit('Bad input size')
    block = sys.stdin.buffer.read(size)
    if sha(block) != digest:
        sys.exit('Bad input digest')
    (answer/file).write_bytes(block)
    (answer/file).chmod(0o400)
if sys.stdin.buffer.read(1):
    sys.exit('Extra input')
p = subprocess.run([sys.executable, '-I', '-B', str(lab/script)],
                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
if p.returncode:
    print(json.dumps({'exit':p.returncode,'detail':(p.stderr or p.stdout)[-1800:].decode('utf8','replace')}))
    sys.exit(0)
for file, digest in files.items():
    if sha((answer/file).read_bytes()) != digest:
        sys.exit('Changed input')
rows = []
for line in p.stdout.splitlines():
    if line.lstrip().startswith(b'{') and b'"candidate_sha256"' in line:
        rows.append(json.loads(line))
if len(rows) != 1 or rows[0].get('candidate_sha256') != files[name]:
    sys.exit('Expected one measurement bound to the input')
v = rows[0]
if 'study.json' in files and v.get('study_sha256') != files['study.json']:
    sys.exit('Changed fibre study')
if v.get('solver') == 'Maxwell-Bloch':
    if (sha((lab/'maxwell_bloch.cpp').read_bytes()) != v['solver_version']
            or sha(Path('/usr/local/bin/maxwell-bloch').read_bytes()) != v['binary_sha256']):
        sys.exit('Time-domain solver identity mismatch')
paths = [answer/p for p in json.loads(outputs)]
if any(p.resolve() != p or not p.is_file() or p.stat().st_nlink != 1 for p in paths):
    sys.exit('Invalid output')
sizes = [p.stat().st_size for p in paths]
header = json.dumps({'exit':0,'result':v,'sizes':sizes}, allow_nan=False).encode()
stream = sys.stdout.buffer
stream.write(header + b'\n')
for p in paths:
    with p.open('rb') as f:
        shutil.copyfileobj(f, stream, 1 << 20)
"""


# Executed unprivileged inside the agent. Publish only server-enumerated
# outputs via sibling files. Never traverse links or edit existing inodes.
PUBLISH = r"""
import hashlib, json, os, stat, sys, uuid
outputs = json.loads(sys.argv[1])
base = os.open('/app/submission', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
for path, size, hx in outputs:
    fd = os.dup(base)
    *parents, name = path.split('/')
    for parent in parents:
        try:
            os.mkdir(parent, mode=0o755, dir_fd=fd)
        except FileExistsError:
            pass
        child = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
        os.close(fd)
        fd = child
    tmp = '.optics-'+uuid.uuid4().hex
    h = hashlib.sha256()
    try:
        dst = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o644, dir_fd=fd)
        with os.fdopen(dst,'wb') as f:
            while size:
                chunk = sys.stdin.buffer.read(min(size,1<<20))
                if not chunk:
                    sys.exit('Truncated measurement')
                size -= len(chunk)
                f.write(chunk)
                h.update(chunk)
        if h.hexdigest() != hx:
            sys.exit('Measurement transport changed')
        os.replace(tmp, name, src_dir_fd=fd, dst_dir_fd=fd)
    finally:
        try:
            os.unlink(tmp, dir_fd=fd)
        except FileNotFoundError:
            pass
        os.close(fd)
if sys.stdin.buffer.read(1):
    sys.exit('Unexpected measurement bytes')
"""


def _capture(command, stdin, stream, limit, seconds, name=None):
    """Read a bounded stream. Do not build a second in-memory copy of field data."""
    with tempfile.TemporaryFile() as err:
        p = sp.Popen(command, stdin=stdin, stdout=sp.PIPE, stderr=err)
        try:
            until = time.monotonic() + seconds
            with p.stdout, selectors.DefaultSelector() as poll:
                poll.register(p.stdout, selectors.EVENT_READ)
                while True:
                    left = until - time.monotonic()
                    if left <= 0 or not poll.select(left):
                        raise TimeoutError("Solver transport deadline")
                    block = os.read(p.stdout.fileno(), 65536)
                    if not block:
                        break
                    need(stream.tell() + len(block) <= limit, 'Output exceeds transport limit')
                    stream.write(block)
            rc = p.wait(timeout=10)
            if rc:
                err.seek(max(0, err.tell() - 1500))
                detail = err.read(1500).decode("utf-8", "replace")
                raise RuntimeError(f'Container command failed ({rc}): {detail}')
        except BaseException:
            p.kill()
            p.wait(timeout=15)
            if name:
                sp.run(['docker','rm','-f',name],capture_output=True, timeout=30)
            raise


def _summarize_outputs(plan, measurement, stream, sizes):
    summary = []
    for name, size in zip(plan['files'], sizes, strict=True):
        need(type(size) is int and 0 < size <= OUTPUT_MAX, 'Invalid measurement size')
        h = hashlib.sha256()
        count = size
        while count:
            chunk = stream.read(min(count, 1<<20))
            need(chunk, 'Truncated measurement')
            count -= len(chunk)
            h.update(chunk)
        summary.append([name, size, h.hexdigest()])
    need(not stream.read(1), 'Unexpected measurement bytes')
    table = {path:h for path, size, h in summary}
    if 'metadata_sha256' in measurement:
        meta, *arrays = plan['files']
        need(table[meta] == measurement['metadata_sha256'], 'Wrong measurement metadata')
        files = {Path(k).name:table[k] for k in arrays}
        raw = measurement['raw_members_sha256']
        need(files == raw or {Path(k).stem:v for k,v in files.items()} == raw, 'Wrong raw field manifest')
    if plan['solver'] == 'Maxwell-Bloch':
        hashes = {k.removeprefix('cases/'):h for k,h in table.items()
                  if plan['schema'].startswith('q34-') or not k.endswith('/receipt.json')}
        hx = sha(json.dumps(hashes, sort_keys=True, separators=(',',':')).encode())
        need(hashes == measurement['files'] and hx == measurement['raw_manifest_sha256'],
             'Maxwell-Bloch manifest mismatch')
    if plan['artifact'] == 'layout.npy':
        need(measurement['files'] == table and measurement['raw_manifest_sha256'] == table['meep_calibration.npz'],
             'Wrong calibration measurements')
    return summary


def _receipt(plan, design, record, digest):
    m = record['result']
    need(record['origin'] == ORIGIN and m['candidate_sha256'] == design and
         m['solver'] == plan['solver'] and m['schema'] == plan['schema'] and
         m['solver_version'] == plan['version'] and
         all(m.get(key) is not None for key in plan['outputs']), 'Unbound scientific measurement')
    row = dict(origin=ORIGIN, solver=m['solver'], version=m['solver_version'],
               candidate_sha256=design, receipt_sha256=digest)
    if m.get("contract_sha256"):
        row["contract_sha256"] = m["contract_sha256"]
    for key in plan.get("proof_fields", []):
        need(key not in row and key in m and len(json.dumps(m[key], allow_nan=False)) <= 16384,
             'Invalid physical evidence field')
        row[key] = m[key]
    return row


def _solver_cmd(plan, image, inputs, name):
    python, flag, flag2, driver = shlex.split(plan['command'])
    need((flag,flag2) == ('-I','-B') and re.fullmatch('/app/public/[A-Za-z0-9_.-]+[.]py', driver),
         'Unexpected tool entry')
    args = ['docker','run','--rm','--name',name,'--pull=never','--network=none','--read-only',
            '--security-opt','no-new-privileges=true','--user','65534:65534','--cap-drop=ALL',
            '--pids-limit','512','--cpus','8','--memory','16g','--memory-swap','16g',
            '--tmpfs','/tmp:rw,nosuid,nodev,size=2048m,mode=1777',
            '--tmpfs','/app/submission:rw,nosuid,nodev,noexec,size=1024m,mode=1777',
            '-w','/app/submission','-i','--entrypoint',python]
    if plan['solver'] in ('NGSolve','SciPy-SuperLU') and os.getenv('OPTICS40_CPUSET'):
        cpus = os.environ['OPTICS40_CPUSET']
        need(re.fullmatch(r'[0-9]+(?:,[0-9]+){5}',cpus) and len(set(map(int,cpus.split(',')))) == 6,
             'Choose six distinct CPU numbers')
        args += ['--cpuset-cpus',cpus]
    args += [image,'-I','-B','-c',WORKER,plan['artifact'],Path(driver).name,plan['package_sha256'],
             json.dumps(plan['files']),json.dumps(inputs)]
    return args


def _status(plan, attempts):
    if 'complete' in attempts:
        return 'complete'
    status = attempts[-1] if attempts else 'not_requested'
    if status in ('requested','failure'):
        return 'failure'
    if status in ('deadline_limited','diagnose_nonzero'):
        return status
    if status == 'invalid_candidate' and plan.get('record_invalid_candidate'):
        return status
    return 'not_requested'


class Solver:
    def __init__(self, question, trial, cid, image_id, deadline):
        self.question = question
        self.plan = PLANS[question]
        self.trial = Path(trial).absolute()
        self.dest = self.trial/'trusted_required_solver_use.json'
        self.cid = cid
        self.image = image_id
        self.deadline = float(deadline)
        self.lock = threading.Lock()
        self.closed = False
        self.attempts = []
        self.accepted = []
        need(re.fullmatch(r'[a-f0-9]{12,64}',cid) and re.fullmatch(r'sha256:[a-f0-9]{64}',image_id),
             'Use immutable Docker container and image IDs')
        need(not self.dest.exists() and self.trial.is_dir() and not self.trial.is_symlink(), 'Need a fresh trial')
        self.folder = self.trial/'trusted_science_tools'
        self.folder.mkdir(mode=0o700)
        (self.folder/'attempts').mkdir(mode=0o700)

    def _exec(self, code, *args, stdin=False):
        return ['docker','exec',*(['-i'] if stdin else []),'--user','65534:65534','--workdir','/app',self.cid,
                '/usr/local/bin/optics-python','-I','-B','-c',code,*args]

    def _read(self, stream):
        names = [self.plan['artifact']]
        if self.question == '16':
            names.append('study.json')
        _capture(self._exec(READ,str(INPUT_MAX),*names), sp.DEVNULL,stream,(INPUT_MAX+8)*len(names),15)
        stream.seek(0)
        inputs = {}
        for name in names:
            n = int.from_bytes(stream.read(8),'big')
            need(0 < n <= INPUT_MAX, 'Bad candidate size')
            b = stream.read(n)
            need(len(b) == n, 'Truncated candidate')
            inputs[name] = sha(b)
        need(not stream.read(1), 'Unexpected candidate input')
        stream.seek(0)
        return inputs

    def _record(self, inputs, state, **fields):
        row = dict(geometry_sha256=inputs[self.plan['artifact']],status=state,inputs=inputs,
                   utc_epoch=time.time(),**fields)
        save(self.folder/'attempts'/f'{time.monotonic_ns()}.json',row)
        self.attempts.append(row)

    def run(self):
        with self.lock:
            need(not self.closed, 'Trial already stopped')
            if self.deadline-time.time() < 35:
                return {'status':'save_window'}
            with tempfile.TemporaryFile(buffering=0) as inp, tempfile.TemporaryFile(buffering=0) as out:
                try:
                    inputs = self._read(inp)
                except (RuntimeError,ValueError) as e:
                    return {'status':'missing_candidate','file':self.plan['artifact'],
                            'detail':str(e)[-650:]}
                remain = int(self.deadline-time.time()) - 20
                if remain < 15:
                    return {'status':'save_window'}
                limit = min(remain,self.plan['timeout_sec'])
                limited = remain < self.plan['timeout_sec'] and self.plan.get('record_deadline_limited',False)
                design = inputs[self.plan['artifact']]
                self._record(inputs,'requested')
                name = 'optics40-science-' + uuid.uuid4().hex
                started = time.time()
                try:
                    cmd = _solver_cmd(self.plan,self.image,inputs,name)
                    _capture(cmd,inp,out,OUTPUT_MAX,limit,name)
                    out.seek(0)
                    header = out.readline(2*1024**2)
                    need(header.endswith(b'\n'), 'Missing solver response')
                    result = json.loads(header)
                    if result['exit']:
                        known = self.plan.get('invalid_candidate_exit')
                        state = ('diagnose_nonzero' if known is None else
                                 'invalid_candidate' if result['exit']==known else 'failure')
                        self._record(inputs,state,exit=result['exit'],detail=result['detail'])
                        return {'status':'simulation_failed','exit_code':result['exit'],'detail':result['detail']}
                    m = result['result']
                    if self.question=='16':
                        need(m['execution_mode']=='fresh_structure_solve' and m['study_sha256']==inputs['study.json'],
                             'Fresh study required for task 16')
                    outputs = _summarize_outputs(self.plan,m,out,result['sizes'])
                    record = dict(origin=ORIGIN,question=self.question,solver_image=self.image,
                                  source_container=self.cid,inputs=inputs,outputs=outputs,
                                  start_epoch=started,end_epoch=time.time(),result=m)
                    _receipt(self.plan,design,record,None)
                    with tempfile.TemporaryFile() as reread:
                        if self._read(reread)!=inputs:
                            self._record(inputs,'invalid_candidate')
                            return {'status':'candidate_changed'}
                    if outputs:
                        out.seek(len(header))
                        cmd = self._exec(PUBLISH,json.dumps(outputs),stdin=True)
                        with tempfile.TemporaryFile() as note:
                            _capture(cmd,out,note,2048,min(90,max(1,int(self.deadline-time.time()))))
                    path = self.folder/f'{time.monotonic_ns()}.json'
                    digest = save(path,record)
                    self.accepted.append((path,digest))
                    self._record(inputs,'complete',receipt_sha256=digest)
                    return {**m,'status':'simulated'}
                except Exception as e:
                    state = ('deadline_limited' if limited and time.time()-started >= limit-1 else 'failure')
                    self._record(inputs,state,detail=str(e)[:1100])
                    return {'status':'simulation_failed','reason':state,'detail':str(e)[:1100]}

    def finalize(self, snapshot_path):
        with self.lock:
            need(not self.closed, 'Duplicate finalization')
            self.closed = True
            snap = json.loads(Path(snapshot_path).read_bytes())
            need(snap['schema']=='q14-stopped-snapshot-v1' and snap['inventory_complete'] is True and
                 snap['post_collection_agent_state']['Running'] is False,'A stopped host snapshot is required')
            rows = snap['artifact_entries']
            need(sha(json.dumps(rows,sort_keys=True,separators=(',',':')).encode())==snap['artifact_tree_sha256'],
                 'Frozen inventory mismatch')
            files = {r['path']:r['sha256'] for r in rows if r['kind']=='file'}
            design = files.get(self.plan['artifact'])
            if design is not None:
                need(HEX.fullmatch(design), 'Invalid frozen candidate digest')
            attempts = [r['status'] for r in self.attempts if r['geometry_sha256']==design]
            matching = []
            for path,digest in self.accepted:
                raw = path.read_bytes()
                need(sha(raw)==digest, 'Host receipt changed')
                r = json.loads(raw)
                if r['inputs'][self.plan['artifact']] != design:
                    continue
                if any(files.get(k)!=h for k,h in r['inputs'].items()):
                    continue
                matching.append(_receipt(self.plan,design,r,digest))
            # The original verifiers check the generated field files themselves.
            proof = dict(schema=SCHEMA,candidate_sha256=design,receipts=matching,
                         attempt={'geometry_sha256':design,'status':_status(self.plan,attempts)})
            save(self.dest,proof)
            return proof


def bind_local(tests, bundle, result):
    """Accept the truthful local origin only in the verifier's isolated work copy."""
    q = result.get('id')
    if q not in PLANS:
        return
    tests,bundle = Path(tests),Path(bundle)
    proof = json.loads((bundle/'photonics-required-solver-use.json').read_bytes())
    local = [r.get('origin') == ORIGIN for r in proof['receipts']]
    if not any(local):
        return
    need(all(local) and proof['schema']==SCHEMA, 'Unexpected mixed solver provenance')
    plan = PLANS[q]
    result.update(solver_service=ORIGIN)
    if not plan['origin_replacements']:
        return
    path = tests/'grade.py'
    need(tests.name=='tests' and tests.parent==bundle.parent and path.resolve()==path.absolute()
         and path.is_file() and path.stat().st_nlink==1, 'Expected a private temporary verifier copy')
    initial = path.read_bytes()
    need(sha(initial)==plan['origin_binding_sha256'], 'Original origin check changed')
    pattern = rb"(\(['\"]codex_cli_mcp['\"], *['\"]oracle_control['\"])\)"
    replacement,n = re.subn(pattern,rb"\1,'local_solver_service')",initial)
    need(n==plan['origin_replacements'] and replacement.replace(b",'local_solver_service'", b'')==initial,
         'Unexpected verifier provenance patch')
    path.write_bytes(replacement)
    result.update(solver_origin_binding=dict(original_sha256=sha(initial),local_sha256=sha(replacement),
                                            added_origin=ORIGIN,count=n))

