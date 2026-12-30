"""Process only data artifacts in the independent verifier. Never import student code."""
import os,sys,json,subprocess,pathlib,zipfile
P=pathlib.Path
s=P('/app/submission')
dst=P('/logs/verifier')
def grade():
    if not s.is_dir() or not any(s.iterdir()):return dict(score=0,error='missing hand-in')
    for f in s.rglob('*'):
        if f.is_symlink() or not (f.is_dir() or f.is_file()):return dict(score=0,error='invalid file')
        if f.suffix=='.npz':
            try:
                with zipfile.ZipFile(f) as z:
                    if any(d.flag_bits&1 for d in z.infolist()) or len(z.filelist)>4000 or sum(d.file_size for d in z.infolist())>2**31 or len(set(z.namelist()))!=len(z.filelist):
                        return dict(score=0,error='invalid archive')
            except (zipfile.BadZipFile,OSError):return dict(score=0,error='unreadable archive')
    result=subprocess.run([sys.executable,'-B','private/'+sys.argv[1],str(s)],capture_output=True,text=True)
    (dst/'stdout.txt').write_text(result.stdout)
    (dst/'stderr.txt').write_text(result.stderr)
    if result.returncode:raise RuntimeError('Verifier fault, no valid zero or one')
    for line in reversed(result.stdout.splitlines()):
        if line.startswith('{'):
            q=json.loads(line)
            assert q['score'] in (0,1)
            return q
    raise RuntimeError('missing grade')
q=grade()
(dst/'physics.json').write_text(json.dumps(q,ensure_ascii=False,indent=2))
(dst/'reward.txt').write_text(str(int(q['score']))+'\n')
print('Numerical reward',q['score'])
