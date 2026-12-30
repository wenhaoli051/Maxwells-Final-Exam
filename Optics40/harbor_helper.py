"""Check the installed Harbor build context before binding an offline helper tag."""
import hashlib,json,inspect
from harbor.environments.docker.docker import DockerEnvironment as D,ensure_docker_image_built
from importlib.metadata import version
from pathlib import Path
expected={
'Dockerfile':'a2385dd6b3eee6e04c49b467df84ed2a273fd402a9cdd404a64fb535e9b26ff7',
'entrypoint.sh':'2e225ed745eb5976f93afd52d91c844b954b5f6f45373fb70c4c509e36d1e069',
'gost.yaml':'78c18e58efbc7c8e226cb311e2a4cf3863d5a2f3e54b3bf15a0ea4b885345290',
'allowlist.txt':'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
'bin/network-policy':'ff1cacfb95e17cda3668f389176ae54e5e4139cff12ee54b4d745722ad0ff0b2'}
p=D._EGRESS_CONTROL_SIDECAR_CONTEXT_PATH
files={q.relative_to(p).as_posix():hashlib.sha256(q.read_bytes()).hexdigest()for q in p.rglob('*') if q.is_file()}
if version('harbor')!='0.24.0' or expected!=files:raise SystemExit('This installation needs the standard Harbor 0.24.0 Docker helper context. Use a separate environment.')
m=inspect.getmodule(ensure_docker_image_built)
h=m.docker_build_context_hash(context=p,dockerfile_path=p/'Dockerfile',build_args={},platform='linux/amd64')
print(m._compute_image_name(D._EGRESS_CONTROL_SIDECAR_DOCKER_NAME,h))

