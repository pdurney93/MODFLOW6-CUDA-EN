"""Explicit PEST++ IES launches only. 'check' stages files and exits without any solver."""
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import traceback

from calibration import APP, BIN, PY, require
from forward import Interrupted, own_process_tree, tail
from forward_inputs import simulation
from gpu_control import save
from ies_case import prepare, export_best
from ies_report import analyse, comparison

MODES = {'check': ('gpu',), 'cpu': ('cpu',), 'gpu': ('gpu',), 'compare': ('cpu', 'gpu')}


def launch(cfg, dest):
    require(cfg['action'] in MODES, 'Unknown action')
    model = simulation(cfg['source'])
    pst = Path(cfg['pst']).resolve()
    require(pst.is_file() and pst.suffix.lower() == '.pst', 'Select a PST file')
    require(dest.strip(), 'Select an output folder')
    out = Path(dest).resolve()
    require(not out.is_relative_to(model.parent), 'Results must be outside the source model')
    out.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=out, prefix=datetime.now().strftime('ies_%Y%m%d_%H%M%S_')))
    exe = str(Path(cfg['exe']).resolve()) if cfg['exe'] else ''
    save(folder / 'request.json', dict(cfg, source=str(model), pst=str(pst), exe=exe))
    with (folder / 'launcher.log').open('wb') as log:
        proc = subprocess.Popen([PY, '-E', '-s', APP / 'ies_run.py'], cwd=folder,
                                stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                creationflags=subprocess.CREATE_NO_WINDOW)
    return folder, proc


def run_case(folder, cfg, case, tick):
    pest = folder / 'pest'
    env = dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')
    start = time.perf_counter()
    with (folder / 'worker.log').open('wb') as worker_log, (folder / 'ies.log').open('wb') as ies_log:
        worker = subprocess.Popen([PY, '-E', '-s', APP / 'ies_worker.py'], cwd=folder, env=env,
                                  stdout=worker_log, stderr=subprocess.STDOUT)
        manager = subprocess.Popen([cfg['exe'], 'fit.pst'], cwd=pest, env=env,
                                   stdout=ies_log, stderr=subprocess.STDOUT)
        while manager.poll() is None:
            tick()
            require(worker.poll() is None, 'MODFLOW error. ' + (tail(folder / 'failed.txt') or
                    tail(folder / 'worker.log'))[-600:])
            time.sleep(.15)
        elapsed = time.perf_counter() - start
        tick()
        require(manager.returncode == 0, 'PEST++ IES error. ' + tail(folder / 'ies.log')[-550:])
        (folder / 'finish.request').touch()
        require(worker.wait(timeout=10) == 0, 'Worker error. ' + tail(folder / 'failed.txt')[-600:])
    require('analysis complete' in tail(pest / 'fit.rec').lower(), 'Completion was not confirmed in fit.rec')
    report = analyse(pest, case)
    require(report['history'][0]['size'] == case['settings']['reals'],
            'Initial ensemble size differs from the request. See fit.rec.')
    runs = [json.loads(line) for line in (folder / 'evaluations.jsonl').read_text().splitlines()]
    require(len(runs) == report['runs'] > 0, 'The run count differs from the IES report')
    report.update(input_hash=case['input_hash'], mode=case['mode'], seconds=elapsed,
                  evaluations=len(runs), runs_per_min=len(runs)*60/elapsed,
                  max_balance_pct=max((r['max_balance_pct'] for r in runs if r['max_balance_pct'] is not None),
                                      default=None),
                  warnings=sorted({w for r in runs for w in r['warnings']}))
    if case['mode'] == 'gpu':
        report.update(device=runs[0]['device'], persistent=cfg['persistent'],
                      cuda_solves=sum(r['cuda_solves'] for r in runs),
                      wet_assembly_calls=sum(r['wet_assembly_calls'] for r in runs),
                      max_residual=max(r['max_residual'] for r in runs))
    export_best(folder, case, report['best'])
    save(folder / 'summary.json', report)
    save(folder / 'best.json', report['best'])
    return report


def main(folder):
    def publish(status, message, mode=None):
        save(folder / 'state.json', dict(status=status, message=message, mode=mode))

    def tick():
        if (folder / 'stop.request').exists():
            raise Interrupted()

    try:
        cfg = json.loads((folder / 'request.json').read_text())
        action = cfg['action']
        if action != 'check':
            own_process_tree()
        publish('running', 'Checking files and preparing working copies…')
        exe = Path(cfg['exe'])
        available = exe.is_file() and exe.name.lower() == 'pestpp-ies.exe'
        if action != 'check':
            require(available, 'Select an installed pestpp-ies.exe')
            require('cpu' not in MODES[action] or (BIN / 'mf6.exe').is_file(), 'Place mf6.exe in bin')
        cases = {}
        for mode in MODES[action]:
            tick()
            dest = folder / ('check' if action == 'check' else mode)
            cases[mode] = prepare(dest, cfg, mode, tick)
        if action == 'check':
            case = cases['gpu']
            count = sum(w > 0 for y, w in case['obs'].values())
            note = 'IES found.' if available else 'Select pestpp-ies.exe before running.'
            publish('checked', f"Inputs ready. Parameters {len(case['params'])}, observations {count}, "
                    f"zero-weight {len(case['obs'])-count}. {note} No simulations were run.")
            return 0
        if action == 'compare':
            require(cases['cpu']['input_hash'] == cases['gpu']['input_hash'],
                    'Inputs differ. Check IMS settings and disable iteration CSV output for comparison.')
        reports = {}
        notes = []
        for mode, case in cases.items():
            tick()
            publish('running', f'PEST++ IES · {mode.upper()}', mode)
            report = reports[mode] = run_case(folder / mode, cfg, case, tick)
            hist = report['history']
            notes.append(f"{mode.upper()} · {report['evaluations']} runs in {report['seconds']:.1f} s, "
                         f"mean Φ {hist[0]['mean_phi']:.5g} → {hist[-1]['mean_phi']:.5g}, "
                         f"best Φ {report['best']['phi']:.5g}")
            if report['mean_phi_change'] >= 0:
                notes.append('Mean Φ did not decrease. Check weights and parameter bounds.')
            if report['warnings']:
                notes.append('Review the balance warnings in summary.json.')
        if action == 'compare':
            result = comparison(folder, **reports)
            notes.append(f"CPU/GPU time ratio {result['wall_ratio_cpu_gpu']:.2f}×"
                         if result['same_run_counts'] else 'Run counts differ. Compare runs per minute.')
            notes.append(f"Maximum |CPU − GPU| for the initial ensemble {result['initial_max_abs']:.5g}.")
        publish('done', '\n'.join(notes))
        return 0
    except Interrupted:
        publish('stopped', 'Stopped. Intermediate files retained.')
        return 2
    except Exception as exc:
        traceback.print_exc()
        publish('error', str(exc)[:750])
        return 1


if __name__ == '__main__':
    sys.exit(main(Path.cwd()))
