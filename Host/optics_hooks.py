"""Adapters loaded by Harbor on the evaluator host, never by the candidate."""
import asyncio, json, os
from harbor.agents.base import BaseAgent
from harbor.verifier.base import BaseVerifier
from harbor.models.verifier.result import VerifierResult

async def _ask(command):
    reader,writer=await asyncio.open_unix_connection(os.environ['OPTICS40_HOST_CONTROL'])
    try:
        writer.write((command+'\n').encode('ascii'))
        await writer.drain()
        response=json.loads(await reader.readline())
        if not response['ok']:raise RuntimeError('Host service failed: '+response['error'])
        return response['result']
    finally:
        writer.close()
        await writer.wait_closed()

class ShellProgram(BaseAgent):
    @staticmethod
    def name():return 'optics40-script'
    def version(self):return '5'
    async def setup(self,environment):
        await _ask('ready')
    async def run(self,instruction,environment,context):
        data=await _ask('script')
        if data.get('exit')!=0:
            raise RuntimeError('Script exit '+str(data.get('exit'))+'; see script.log')

class Scientific(BaseVerifier):
    async def verify(self):
        v=await _ask('verify')
        if v.get('reward') not in (0,1):raise RuntimeError('No scientific verdict; check status.json and grade.log')
        return VerifierResult(rewards={'reward':int(v['reward'])})

class LensCheck(BaseAgent):
    """Local-only example of a Harbor agent running a deliberately weak lens design for task 15."""
    @staticmethod
    def name():return 'optics40-lens-check'
    def version(self):return '5'
    async def setup(self,environment):
        await _ask('ready')
    async def run(self,instruction,environment,context):
        from pathlib import Path
        script=Path(__file__).with_name('trace_smoke.sh').read_text(encoding='utf8')
        response=await environment.exec(command="bash -s <<'OPTICS_TEST'\n"+script+"\nOPTICS_TEST",user='65534',timeout_sec=180)
        if response.return_code:raise RuntimeError('Optiland smoke test failed')

