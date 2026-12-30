"""Optics40. Run a frozen hand-in through the original scientific verifier."""
from pathlib import Path, PurePosixPath
import argparse,hashlib,json,shutil,subprocess as sp,sys,tarfile,tempfile
ROOT=Path(__file__).resolve().parent
ORIG=ROOT/'Original'
LAB=ROOT/'Optics40'
def data(p):return json.loads(p.read_bytes())
def digest(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def check():
    lines=(ROOT/'SHA256SUMS').read_text(encoding='utf8').splitlines()
    expected=set()
    for l in lines:
        h,n=l.split('  ',1)
        p=ROOT/n
        require(p.is_relative_to(ROOT) and p.resolve()==p and p.is_file() and digest(p)==h,'Changed or missing: '+n)
        expected.add(n)
    for base in (ORIG,LAB/'tasks'):
        for p in base.rglob('*'):
            require(not p.is_symlink() and (p.is_dir() or p.relative_to(ROOT).as_posix() in expected),'Unexpected build input '+str(p))
    require(list(CASES)==[str(i) for i in range(1,41)] and all(row['number']==q for q,row in CASES.items()),'Invalid task numbering')
    require(len(CASES)==40 and len(NATIVE)==15 and len(CUSTOM)==25 and (set(CUSTOM)|set(NATIVE))==set(CASES),'Question manifest mismatch')
    for q in CASES:require((ORIG/'tasks'/q/'tests/test.sh').is_file(),'Missing verifier '+q)
    print('Verified 40 original test directories and',len(lines),'files',flush=True)
def unpack(src,dst):
    with tarfile.open(src,'r:*')as t:
        for entry in t:
            path=PurePosixPath(entry.name)
            require(not path.is_absolute() and '..' not in path.parts and '\\' not in entry.name and '\0' not in entry.name,'Invalid path')
            p=dst/path
            require(p.resolve().is_relative_to(dst),'Invalid path')
            if entry.isdir():
                p.mkdir(parents=True,exist_ok=True)
                continue
            require(entry.isfile() and not entry.issparse() and path.parts,'Only directories and regular files permitted')
            p.parent.mkdir(parents=True,exist_ok=True)
            with t.extractfile(entry)as r,p.open('xb')as w:shutil.copyfileobj(r,w)
def build_native(q):
    cfg=NATIVE[q]
    image=cfg['image']
    if cfg['route']=='mounted':
        sp.run([sys.executable,'-B',str(LAB/'lab.py'),'build',q],check=True)
        return image
    base=CASES[q]['base']
    info=json.loads(sp.check_output(['docker','image','inspect',base]))[0]
    key=base.split('/')[1].split(':')[0]+'.tar.zst'
    require((info['Config'].get('Labels')or{}).get('optics40.source')==data(LAB/'runtime.json')['files'][key]['sha256'],'Install the pinned runtime')
    ctx=ORIG/'tasks'/q/'tests'
    recipe=(ctx/'Dockerfile').read_text(encoding='utf8')
    require(recipe.startswith('FROM '),'Unexpected Dockerfile')
    recipe='FROM '+base+'\n'+recipe.partition('\n')[2]+'\nLABEL optics40.verifier="'+cfg['build']+'"\n'
    r=sp.run(['docker','image','inspect',image],capture_output=True)
    if r.returncode:
        sp.run(['docker','build','--network=none','--pull=false','-q','-f','-','-t',image,str(ctx)],input=recipe.encode(),check=True)
    im=json.loads(sp.check_output(['docker','image','inspect',image]))[0]
    require((im['Config'].get('Labels')or{}).get('optics40.verifier')==cfg['build'],'Verifier image label does not match')
    return im['Id']
def grade(q,a,src=None):
    cmd=[sys.executable,'-I','-B']
    if q in NATIVE:
        im=a.image or build_native(q)
        if a.prepare:return 0
        cmd+=[str(ORIG/'native_replay.py'),q,'--image',im]
    elif a.historical or a.image:
        require(not a.prepare,'Use --prepare with the portable runtime')
        cmd+=[str(ORIG/'Photonics31/replay.py'),q]
        if a.image:cmd+=['--image',a.image]
    else:
        cmd+=[str(ORIG/'Portable/portable.py'),q]
        if a.prepare:return sp.run(cmd+['--prepare']).returncode
    if a.live_trial:cmd+=['--live-trial',str(a.live_trial.resolve())]
    if a.proofs and q in CUSTOM:cmd+=['--proofs',str(a.proofs.resolve())]
    return sp.run(cmd+['--submission',str(src),'--out',str(a.out.resolve())]).returncode
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('question',nargs='?',choices=[*CASES,'all'])
    p.add_argument('--check',action='store_true')
    p.add_argument('--prepare',action='store_true')
    p.add_argument('--historical',action='store_true',help='Select archived Photonics images on an equipped host')
    p.add_argument('--image',help='Locally installed trusted verifier image, preferably a sha256 ID')
    p.add_argument('--submission',type=Path,help='Hand-in directory, lab.py tar or solve.py')
    p.add_argument('--out',type=Path,help='New external result directory')
    p.add_argument('--live-trial',type=Path,help='New trusted host trial. Set only by the live operator before the first verification')
    p.add_argument('--proofs',type=Path,help='Stopped trial evidence from the trusted host, outside the hand-in')
    a=p.parse_args()
    check()
    if a.check:return 0
    q=a.question
    if not q:p.error('Specify the question')
    if a.live_trial:
        require(not a.prepare and not a.historical and not a.image and a.proofs and CUSTOM.get(q,{}).get('required'),'Only use live trials with the local verifier and host evidence')
        require(a.live_trial.is_dir() and not a.live_trial.is_symlink(),'Invalid live trial directory')
        require(a.submission and a.submission.resolve()==a.live_trial.resolve()/'artifacts/submission','Expected the host-collected submission')
    if a.prepare:
        require(not any([a.historical,a.image,a.submission,a.out]),'Only question and --prepare are needed')
        for task in CASES if q=='all' else [q]:
            if grade(task,a)!=0:return 2
        return 0
    if not a.submission or not a.out or q=='all':p.error('Specify one question, --submission and --out')
    dest=a.out.resolve()
    require(not a.out.is_symlink() and not dest.exists() and not dest.is_relative_to(ROOT),'Choose a fresh directory outside the kit')
    src=a.submission.resolve(strict=True)
    require(not a.submission.is_symlink() and not dest.is_relative_to(src) and not ROOT.is_relative_to(src),'Invalid submission or output path')
    if a.proofs:
        pf=a.proofs.resolve(strict=True)
        require(pf.is_dir() and not a.proofs.is_symlink() and not pf.is_relative_to(src) and not src.is_relative_to(pf) and not dest.is_relative_to(pf),'Invalid trusted evidence directory')
    required=CUSTOM.get(q,{}).get('required',[])
    if a.live_trial:required=[x for x in required if x!='q14-verifier-start.json']
    if required:require(a.proofs and all((a.proofs/x).is_file() and not (a.proofs/x).is_symlink() for x in required),'Missing trusted host evidence. No score. Need '+', '.join(required))
    with tempfile.TemporaryDirectory()as name:
        tmp=Path(name).resolve()
        if src.is_file():
            if src.name=='solve.py' and CASES[q]['output']=='/app/output':shutil.copyfile(src,tmp/'solve.py')
            else:unpack(src,tmp)
            src=tmp
        require(src.is_dir() and any(p.is_file() for p in src.rglob('*')),'No frozen answer')
        for f in src.rglob('*'):
            require(not f.is_symlink() and (f.is_dir() or (f.is_file() and f.stat().st_nlink==1)),'Unsafe entry in hand-in')
        return grade(q,a,src)
CASES=data(LAB/'inputs.json')
NATIVE=data(ORIG/'native.json')
CUSTOM=data(ORIG/'Photonics31/tasks.json')
if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,RuntimeError,sp.CalledProcessError,OSError,tarfile.TarError)as e:
        print('No verdict:',str(e)[:500],file=sys.stderr)
        sys.exit(2)
