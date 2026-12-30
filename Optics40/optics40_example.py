"""Deterministic Harbor test client. Writes a sample file and never calls a model."""
from pathlib import Path
import json
from harbor.agents.base import BaseAgent
class DemoAgent(BaseAgent):
    @staticmethod
    def name():return 'optics40-demo'
    def version(self):return '2.0'
    async def setup(self,environment):pass
    async def run(self,instruction,environment,context):
        if not instruction.strip():raise RuntimeError('Empty task instruction')
        script=Path(__file__).with_name('examples').joinpath('probe.sh').read_text(encoding='utf8')
        r=await environment.exec(command=script,user='65534',timeout_sec=120)
        if r.return_code:raise RuntimeError('Public exercise failed: '+str(r.stderr)[-500:])
        self.logs_dir.mkdir(parents=True,exist_ok=True)
        (self.logs_dir/'exercise.json').write_text(json.dumps(dict(demo=True,model_requests=0,scientific_score=None))+'\n')

