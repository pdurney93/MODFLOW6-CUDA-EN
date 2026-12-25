"""Reproduce listing and budget acceptance with controlled solver outputs.

This tests verification logic only. It never runs MODFLOW, PEST, or a GPU.
On unfixed code, forward.verify and pest_cuda accept cases they should reject.
"""
from pathlib import Path
from types import ModuleType
import json
import os
import runpy
import sys
import tempfile

REPO = Path(__file__).resolve().parents[1]
APP = REPO / 'app'
sys.path.insert(0, str(APP))

for name in ('win32event', 'win32api'):
    sys.modules.setdefault(name, ModuleType(name))
metrics = ModuleType('tune_metrics')
metrics.Meter = object
metrics.MIB = 2 ** 20
metrics.memory = lambda: (0, 0, 0)
metrics.times = lambda: (0, 0)
sys.modules['tune_metrics'] = metrics

from forward import verify

FAILURE_TEXT = ('Normal termination of simulation.\n'
                '****FAILED TO MEET SOLVER CONVERGENCE CRITERIA IN TIME STEP 1****\n'
                'PERCENT DISCREPANCY = 42.5\n')


def forward_case():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        work = root / 'model'
        work.mkdir()
        (work / 'mfsim.lst').write_text(FAILURE_TEXT)
        (work / 'flow.lst').write_text(FAILURE_TEXT)
        (work / 'water.csv').write_text('PERCENT_DIFFERENCE\n42.5\n')
        manifest = dict(models=[dict(name='FLOW', listing='flow.lst', budgetcsv='water.csv',
                                    oc={}, save=[], kind='GWF6')], inputs=[])
        info = dict(mode='cpu')
        try:
            verify(root, manifest, info)
        except Exception as exc:
            return dict(accepted=False, exception=str(exc))
        return dict(accepted=True, status=info['status'], message=info['message'])


def pest_case():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / 'profile.json').write_text(json.dumps({'engine': 'torch-graph'}))
        (work / 'mfsim.lst').write_text('old\n')
        (work / 'linear.jsonl').write_text('')
        real_run_path = runpy.run_path

        def fake_engine(path, run_name):
            (work / 'mfsim.lst').write_text(FAILURE_TEXT)
            (work / 'linear.jsonl').write_text(json.dumps({
                'types': ['torch.cuda', 'pcg', 'torch.float64', 'TEST DEVICE'],
                'residual_inf': 5e-6, 'rows': 4}) + '\n')

        import runpy as runpy_module
        runpy_module.run_path = fake_engine
        old_cwd = Path.cwd()
        try:
            os.chdir(work)
            real_run_path(str(APP / 'pest_cuda.py'), run_name='__main__')
        except Exception as exc:
            return dict(accepted=False, exception=str(exc))
        finally:
            runpy_module.run_path = real_run_path
            os.chdir(old_cwd)
        runs = [json.loads(line) for line in (work / 'forward_runs.jsonl').read_text().splitlines()]
        return dict(accepted=True, records=runs)


def main():
    forward = forward_case()
    pest = pest_case()
    print(json.dumps(dict(forward=forward, pest_cuda=pest), indent=2))
    if forward['accepted'] or pest['accepted']:
        raise SystemExit('FAILED as expected on unfixed code: failure listing/budget acceptance reproduced')
    print('PASS: failure listing and budget were rejected')


if __name__ == '__main__':
    main()
