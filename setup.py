"""Install an offline Optics40 release in an existing Linux Harbor environment."""
from pathlib import Path
import argparse,json,os,platform,shutil,subprocess as sp,sys,tempfile
ROOT=Path(__file__).resolve().parent
PY=sys.executable
def require(ok,message):
    if not ok:raise SystemExit(message)
def call(*args):
    sp.run([PY,*(['-E','-s'] if args[0]=='Optics40/lab.py' else ['-I']),'-B',*map(str,args)],check=True,cwd=ROOT)
def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime',type=Path,help='Optional path to the unchanged public R2 scientific runtime')
    parser.add_argument('--all',action='store_true',help='Build and check all 40 solve and grade environments now')
    parser.add_argument('--test-out',type=Path,help='Keep the controlled self-test in a new external directory')
    args=parser.parse_args()
    require(platform.system()=='Linux' and platform.machine()=='x86_64' and sys.version_info>=(3,12),'Use Linux x86_64 and Python 3.12')
    for tool in ['harbor','docker']:require(shutil.which(tool),'Missing '+tool)
    version=sp.check_output(['harbor','--version'],text=True).strip()
    require('0.24.0' in version, 'This kit requires the standard Harbor 0.24.0 installation. Detected '+version)
    sp.run(['docker','info','--format','{{.ServerVersion}}'],check=True)
    sp.run(['docker','compose','version'],check=True)
    call('grade.py','--check')
    call('Optics40/lab.py','check')
    if args.test_out is not None:
        lexical=Path(os.path.abspath(args.test_out))
        require(args.test_out.resolve()==lexical and not args.test_out.is_symlink(),'Specify an unlinked new directory')
        args.test_out=lexical
        require(not args.test_out.exists() and not args.test_out.resolve().is_relative_to(ROOT),'Specify a new directory outside this kit')
    name='Optics40_Public_Runtime_R2.tar'
    pack=args.runtime.resolve() if args.runtime else next((p for p in [ROOT.parent/name,ROOT/name]if p.is_file()),None)
    require(pack and pack.is_file(),'Please supply the runtime using --runtime PATH')
    call('Optics40/install.py',pack)
    if args.all:
        call('Optics40/lab.py','smoke','all','--jobs','2')
        call('grade.py','all','--prepare')
    def test(out):
        print('Testing the full live path with an intentionally weak lens for task 12. The expected reward is 0.',flush=True)
        call('run.py','12','--agent','optics_hooks:LensCheck','--out',out)
        status=json.loads((out/'status.json').read_bytes())
        r=json.loads((out/'score/logs/verifier/grading.json').read_bytes())
        require(status.get('complete') and status.get('record_check')=='verified' and status.get('reward')==0 and
                status['calls']==1 and r['required_solver_pass'] and r['required_solver_receipts']==1 and
                r['physics_reward']==0 and not status.get('exception'),'The end-to-end self-test did not match expectations')
        print('PASS: trusted Optiland measurement, stopped hand-in, independent scientific grade, Harbor return and evidence audit.')
    if args.test_out:test(args.test_out)
    else:
        with tempfile.TemporaryDirectory(prefix='optics40-check-')as d:test(Path(d)/'check')
if __name__=='__main__':main()

