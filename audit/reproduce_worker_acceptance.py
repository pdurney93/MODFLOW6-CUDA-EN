"""Reproduce worker.py accepting a simulated failed-convergence run.

Uses no subprocesses, MODFLOW, PEST, or GPU. It fails on unfixed code after
showing that the worker writes history and sets state to idle.
"""
from pathlib import Path
from types import ModuleType
import json
import os
import runpy
import subprocess
import sys
import tempfile

APP = Path(__file__).resolve().parents[1] / 'app'
sys.path.insert(0, str(APP))
worker_path = APP / 'worker.py'


def main():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        work = base / 'agent'
        work.mkdir()
        (work / 'profile.json').write_text(json.dumps({
            'engine': 'torch-graph', 'script': False, 'outputs': ['heads.csv'], 'slots': 1}))
        win32event = ModuleType('win32event')
        win32event.ReleaseMutex = lambda handle: None
        sys.modules['win32event'] = win32event
        control = ModuleType('gpu_control')
        control.acquire = lambda d, slots: object()
        control.service = lambda d: None
        sys.modules['gpu_control'] = control

        class FakeProcess:
            returncode = 0
            def poll(self):
                return 0
            def wait(self, timeout=None):
                return 0

        def fake_popen(*args, **kwargs):
            (work / 'heads.csv').write_text('head\n123.0\n')
            (work / 'mfsim.lst').write_text(
                'Normal termination of simulation.\nFAILED TO MEET SOLVER CONVERGENCE CRITERIA\n')
            with (work / 'forward_runs.jsonl').open('a') as stream:
                stream.write(json.dumps({'seconds': 0.1, 'solves': 2,
                                         'max_residual': 5e-6, 'device': 'TEST DEVICE'}) + '\n')
            return FakeProcess()

        original_popen = subprocess.Popen
        subprocess.Popen = fake_popen
        old_cwd = Path.cwd()
        try:
            os.chdir(work)
            runpy.run_path(str(worker_path), run_name='__main__')
        finally:
            subprocess.Popen = original_popen
            os.chdir(old_cwd)
        accepted = (not (work / 'error.log').exists() and (work / 'history.jsonl').exists())
        print(json.dumps(dict(accepted=accepted, state=(work / 'state.txt').read_text(),
                              history=(work / 'history.jsonl').read_text().strip(),
                              forward_runs=(work / 'forward_runs.jsonl').read_text().strip()), indent=2))
        if accepted:
            raise SystemExit('FAILED as expected on unfixed code: worker accepted the simulated failed run')


if __name__ == '__main__':
    main()
