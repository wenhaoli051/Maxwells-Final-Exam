"""Install only the four clean scientific bases + Harbor networking helpers. No API calls."""
import argparse, hashlib, json, os, platform, shutil, subprocess as sp, tarfile, tempfile
from pathlib import Path
BASE=Path(__file__).resolve().parent
def require(ok,message):
    if not ok: raise SystemExit(message)
def inspect(ref):
    r=sp.run(['docker','image','inspect',ref],capture_output=True,text=True)
    if r.returncode==0:return json.loads(r.stdout)[0]
    require('no such' in r.stderr.lower() or 'not found' in r.stderr.lower(),r.stderr)
    return None
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def tag(name,sha):return 'optics40-public/'+name+':r2-'+sha[:12]
# This code is embedded into the R5 installer.
def helper_tree(image):
    """Inspect a never-started container, without extracting any file onto the host."""
    import re
    image_id=image['Id']
    require(re.fullmatch(r'sha256:[0-9a-f]{64}',image_id) and not image['Config'].get('Volumes'),'Unexpected helper metadata')
    cid=sp.check_output(['docker','create','--network=none','--entrypoint=/bin/true',image_id],text=True).strip()
    require(re.fullmatch('[0-9a-f]{64}',cid),'Unrecognized container ID')
    tree={}
    modes={'opt/egress-sidecar/gost.yaml','opt/egress-sidecar/allowlist.txt'}
    try:
        with sp.Popen(['docker','export',cid],stdout=sp.PIPE) as proc:
            with tarfile.open(fileobj=proc.stdout,mode='r|') as stream:
                for entry in stream:
                    n=entry.name
                    require(n not in tree,'Duplicate path in helper')
                    mode=entry.mode
                    if n in modes:
                        require(entry.isfile() and mode in (0o600,0o640,0o644) and entry.uid==entry.gid==0,'Unexpected access on helper configuration')
                        mode=0o600
                    sha=hashlib.file_digest(stream.extractfile(entry),'sha256').hexdigest() if entry.isfile() else None
                    attrs={k:v for k,v in entry.pax_headers.items() if k not in ('atime','mtime','ctime')}
                    tree[n]=(mode,entry.uid,entry.gid,entry.type,entry.linkname,entry.devmajor,entry.devminor,attrs,sha)
            while proc.stdout.read(1024*1024):
                pass
            require(proc.wait()==0,'Could not read Docker helper')
        require(modes.issubset(tree),'Missing helper files')
        return tree
    finally:
        sp.run(['docker','rm',cid],check=True,stdout=sp.DEVNULL)
def check_local_helper(tag,allowed,data):
    current=inspect(tag)
    ref=inspect(allowed[0])
    require(current and ref and current['Os']==ref['Os']=='linux' and current['Architecture']==ref['Architecture']=='amd64'
            and current['Config']==ref['Config'] and ref['RootFS']['Layers']==data['helpers'][allowed[0]],'Conflicting Harbor helper. Use an isolated Docker context.')
    if current['RootFS']['Layers'] not in [data['helpers'][x] for x in allowed]:
        require(helper_tree(current)==helper_tree(ref),'Different local helper build. Use an isolated Docker context.')
        require(inspect(tag)['Id']==current['Id'],'Helper changed during validation')
        print('Matched locally built helper by configuration and full filesystem, allowing only read-mode variations for two static config files.')


def decoder():
    import sys
    if shutil.which("zstd"): return [shutil.which("zstd")]
    exe=[sys.executable,"-I","-B",str(BASE/"zstd_stream.py")]
    result=sp.run(exe+["--check"])
    require(result.returncode==0,"Install the standard zstd command or the system libzstd.so.1 library")
    return exe
def helper_tag():
    import re,sys
    executable=Path(shutil.which('harbor')).resolve()
    py=Path(os.environ.get('HARBOR_PYTHON',executable.parent/'python'))
    if not py.is_file():py=Path(sys.executable)
    tag=sp.check_output([py,'-I','-B',BASE/'harbor_helper.py'],text=True).strip()
    require(re.fullmatch(r'harbor-prebuilt:harbor-docker-egress-control-sidecar--[0-9a-f]{16}',tag),'Unrecognized Harbor image tag')
    return tag
def bind_helper(data,tag):
    allowed=[key for key in data['helpers'] if key.startswith('harbor-prebuilt:')]
    present=inspect(tag)
    if present is None:sp.run(['docker','image','tag',allowed[0],tag],check=True)
    check_local_helper(tag,allowed,data)
    print('Checked installed Harbor Docker helper:',tag)
def install(pack):
    os.umask(0o077)
    require(platform.system()=='Linux' and platform.machine()=='x86_64','Use Linux x86_64')
    for tool in ('docker','harbor'): require(shutil.which(tool), 'Missing command: '+tool)
    sp.run(['docker','compose','version'],check=True)
    sp.run(['harbor','--version'],check=True)
    helper=helper_tag()
    decode=decoder()
    data=json.loads((BASE/'runtime.json').read_bytes())
    require(pack.is_file() and pack.stat().st_size==data['archive']['size'] and digest(pack)==data['archive']['sha256'],'Wrong or incomplete archive')
    def needed():
        missing=[]
        for name,meta in data['files'].items():
            if name=='helpers.tar.zst':
                for ref,layers in data['helpers'].items():
                    item=inspect(ref)
                    if not item:
                        if name not in missing:missing.append(name)
                    else:require(item['RootFS']['Layers']==layers,'Use a separate Docker context. Image conflict: '+ref)
            else:
                h=meta['sha256'];ref=tag(name.split('.')[0],h);item=inspect(ref)
                if not item:missing.append(name)
                else:require(item['Os']=='linux' and item['Architecture']=='amd64' and (item['Config'].get('Labels') or {}).get('optics40.source')==h,'Image conflict: '+ref)
        return missing
    missing=needed()
    with tarfile.open(pack,mode='r:') as z:
        require(sorted(z.getnames())==sorted(data['files']),'Archive inventory mismatch')
        for name in missing:
            print('Loading',name,flush=True)
            i=z.getmember(name);meta=data['files'][name];h=meta['sha256']
            require(i.isfile() and i.size==meta['size'],'Unexpected size: '+name)
            with tempfile.TemporaryDirectory()as tmp:
                src=Path(tmp)/name
                with z.extractfile(i) as a,src.open('xb')as b:shutil.copyfileobj(a,b,2**20)
                require(digest(src)==h,'Corrupt '+name)
                if name=='helpers.tar.zst':cmd=['docker','image','load','--quiet']
                else:
                    cmd=['docker','image','import','--platform','linux/amd64','--change','LABEL optics40.source='+h,'--change','CMD ["sleep","infinity"]','-',tag(name.split('.')[0],h)]
                with sp.Popen(decode+['-dc',str(src)],stdout=sp.PIPE)as dec:
                    sp.run(cmd,stdin=dec.stdout,check=True)
                    require(dec.wait()==0,'Decompression failed')
    require(not needed(),'Missing images after install')
    bind_helper(data,helper)
    print('Public scientific bases and Harbor helper images ready. No model called.')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('pack',type=Path)
    install(p.parse_args().pack)

