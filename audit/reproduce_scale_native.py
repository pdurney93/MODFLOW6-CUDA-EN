"""Native end-to-end scale counterexample against the repository's original callback.

On unfixed code the native reference and external callback both report normal
termination, but the callback leaves the initial heads. The script then fails an
expected-accuracy assertion. On a correct implementation it passes.
"""
import argparse
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import numpy as np


def write_case(base):
    base.mkdir(parents=True)
    files = {
        'mfsim.nam': '''BEGIN TIMING
 TDIS6 test.tdis
END TIMING
BEGIN MODELS
 GWF6 flow.nam flow
END MODELS
BEGIN EXCHANGES
END EXCHANGES
BEGIN SOLUTIONGROUP 1
 IMS6 flow.ims flow
END SOLUTIONGROUP''',
        'test.tdis': '''BEGIN OPTIONS
 TIME_UNITS DAYS
END OPTIONS
BEGIN DIMENSIONS
 NPER 1
END DIMENSIONS
BEGIN PERIODDATA
 1 1 1
END PERIODDATA''',
        'flow.nam': '''BEGIN PACKAGES
 DIS6 flow.dis
 IC6 flow.ic
 NPF6 flow.npf
 CHD6 flow.chd
 OC6 flow.oc
END PACKAGES''',
        'flow.dis': '''BEGIN OPTIONS
 NOGRB
END OPTIONS
BEGIN DIMENSIONS
 NLAY 1
 NROW 1
 NCOL 4
END DIMENSIONS
BEGIN GRIDDATA
 DELR
  CONSTANT 10
 DELC
  CONSTANT 10
 TOP
  CONSTANT 10
 BOTM
  CONSTANT 0
END GRIDDATA''',
        'flow.ic': 'BEGIN GRIDDATA\n STRT\n  CONSTANT 50\nEND GRIDDATA',
        'flow.npf': 'BEGIN GRIDDATA\n ICELLTYPE\n  CONSTANT 0\n K\n  CONSTANT 1e-11\nEND GRIDDATA',
        'flow.chd': '''BEGIN DIMENSIONS
 MAXBOUND 2
END DIMENSIONS
BEGIN PERIOD 1
 1 1 1 10
 1 1 4 0
END PERIOD''',
        'flow.oc': '''BEGIN OPTIONS
 HEAD FILEOUT flow.hds
END OPTIONS
BEGIN PERIOD 1
 SAVE HEAD ALL
 PRINT BUDGET ALL
END PERIOD''',
        'flow.ims': '''BEGIN OPTIONS
 COMPLEXITY SIMPLE
END OPTIONS
BEGIN NONLINEAR
 OUTER_DVCLOSE 1e-7
 OUTER_MAXIMUM 100
END NONLINEAR
BEGIN LINEAR
 INNER_DVCLOSE 1e-12
 INNER_RCLOSE 1e-10
 INNER_MAXIMUM 1000
 LINEAR_ACCELERATION CG
END LINEAR''',
    }
    for name, content in files.items():
        (base / name).write_text(content + '\n', encoding='ascii')


def read_heads(path):
    raw = path.read_bytes()
    header_size = struct.calcsize('<iidd16siii')
    record_size = header_size + 4 * 8
    assert len(raw) == record_size, (len(raw), record_size)
    return np.frombuffer(raw, dtype='<f8', count=4, offset=header_size).copy().tolist()


def run(cmd, cwd):
    env = dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')
    with (cwd / 'console.log').open('wb') as log:
        return subprocess.run(cmd, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT).returncode


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--mf6', type=Path, default=None, help='Native mf6 executable for reference')
    parser.add_argument('--work', type=Path, default=None)
    args = parser.parse_args()
    repo = args.repo.resolve()
    mf6 = (args.mf6 or (repo / 'bin' / 'mf6.exe')).resolve()
    work = (args.work or Path(tempfile.mkdtemp(prefix='mf6_scale_acceptance_'))).resolve()
    work.mkdir(parents=True, exist_ok=True)
    source = work / 'input'
    write_case(source)
    import shutil
    stock = work / 'stock'
    callback = work / 'callback'
    shutil.copytree(source, stock)
    shutil.copytree(source, callback)
    stock_rc = run([str(mf6)], stock)
    callback_rc = run([sys.executable, '-B', '-X', 'utf8',
                       str(repo / 'app' / 'engine.py'), 'scipy'], callback)
    stock_heads = read_heads(stock / 'flow.hds')
    callback_heads = read_heads(callback / 'flow.hds')
    logs = [json.loads(line) for line in (callback / 'linear.jsonl').read_text().splitlines()]
    report = dict(work=str(work), stock_returncode=stock_rc, callback_returncode=callback_rc,
                  stock_normal='Normal termination of simulation' in (stock / 'mfsim.lst').read_text(errors='replace'),
                  callback_normal='Normal termination of simulation' in (callback / 'mfsim.lst').read_text(errors='replace'),
                  stock_heads=stock_heads, callback_heads=callback_heads, callback_log=logs)
    print(json.dumps(report, indent=2))
    np.testing.assert_allclose(callback_heads, stock_heads, rtol=0, atol=1e-6)


if __name__ == '__main__':
    main()
