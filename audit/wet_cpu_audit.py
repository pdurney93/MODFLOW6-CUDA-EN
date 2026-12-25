from pathlib import Path
import ctypes as C
import json
import math
import shutil
import subprocess
import sys

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import spsolve

ROOT = Path('/mnt/agents/output/mf6_audit')
REPO = ROOT / 'MODFLOW6-CUDA-EN'
sys.path.insert(0, str(REPO / 'app'))
sys.path.insert(0, str(REPO / 'tests'))
from gpu_assembly import Fill, I, D, ip, dp, view
from tune_workload import synthetic
from smoke import as_disv

WetFill = C.CFUNCTYPE(I, I, I, I, D, *([ip] * 5), *([dp] * 14))
Hook = C.CFUNCTYPE(I, I, I, ip, ip, dp, dp, dp)


def make_case(source):
    synthetic(source, 8, 2)
    text = (source / 'wells.tpl').read_text().split('\n', 1)[1]
    for i in (1, 2):
        text = text.replace(f'~w{i:<14}~', str(5 + i))
    (source / 'flow.wel').write_text(text)
    as_disv(source, 8)

    def edit(name, old, new):
        path = source / name
        content = path.read_text()
        assert old in content, (name, old)
        path.write_text(content.replace(old, new))

    edit('flow.ic', 'CONSTANT 60', 'CONSTANT 30')
    edit('flow.chd', ' 61\n', ' 31\n')
    edit('flow.chd', ' 59\n', ' 29\n')
    edit('flow.npf', 'CONSTANT 0', 'CONSTANT 1')
    edit('flow.nam', 'END PACKAGES', '  STO6 flow.sto\nEND PACKAGES')
    edit('run.tdis', '  1 1 1\n', '  1 3 1\n')
    (source / 'flow.sto').write_text(
        'BEGIN GRIDDATA\n ICONVERT\n  CONSTANT 1\n SS\n  CONSTANT 1e-5\n'
        ' SY\n  CONSTANT 0.18\nEND GRIDDATA\nBEGIN PERIOD 1\n TRANSIENT\nEND PERIOD\n')
    (source / 'flow.oc').write_text(
        'BEGIN OPTIONS\n HEAD FILEOUT flow.hds\nEND OPTIONS\n'
        'BEGIN PERIOD 1\n SAVE HEAD ALL\n PRINT BUDGET ALL\nEND PERIOD\n')


def main():
    base = ROOT / 'wet_cpu'
    if base.exists():
        shutil.rmtree(base)
    source = base / 'input'
    base.mkdir(parents=True)
    make_case(source)
    reference = base / 'reference'
    callback = base / 'callback'
    shutil.copytree(source, reference)
    shutil.copytree(source, callback)
    with (reference / 'console.log').open('wb') as log:
        subprocess.run([ROOT / 'mf6-build/src/mf6'], cwd=reference,
                       stdout=log, stderr=subprocess.STDOUT, check=True)

    lib = C.CDLL(str(ROOT / 'mf6-build/srcbmi/libmf6.so'))
    cpu = C.CDLL(str(ROOT / 'libwetcpu.so'))
    cpu.wet_cpu.argtypes = [I, I, D, ip, ip, ip, *([dp] * 12), ip, dp]
    cpu.wet_cpu.restype = None
    calls = 0

    @WetFill
    def wet(n, m, ns, dt, ia, ja, jas, mapping, ib, cl1, cl2, width,
            top, bot, area, hk, ss, sy, sat, old, x, a, b):
        nonlocal calls
        out = np.zeros(m + n, dtype=np.float64)
        ia32 = np.ascontiguousarray(view(ia, n + 1) - 1, dtype=np.int32)
        ja32 = np.ascontiguousarray(view(ja, m) - 1, dtype=np.int32)
        jas32 = np.ascontiguousarray(view(jas, m) - 1, dtype=np.int32)
        jas32[ia32[:-1]] = 0
        cpu.wet_cpu(n, m, 1. / dt, ia32.ctypes.data_as(ip),
                    ja32.ctypes.data_as(ip), jas32.ctypes.data_as(ip),
                    cl1, cl2, width, top, bot, area, hk, ss, sy, sat, old, x,
                    ib, out.ctypes.data_as(dp))
        view(a, m)[:] += out[:m]
        view(b, n)[:] += out[m:]
        calls += 1
        return 0

    @Fill
    def confined_fallback(*args):
        return 1

    solves = []

    @Hook
    def solve(n, m, ia, ja, a, b, x):
        matrix = csr_matrix((-view(a, m), view(ja, m) - 1, view(ia, n + 1) - 1),
                            shape=(n, n))
        vector = view(x, n)
        target = -view(b, n)
        rhs = target - matrix @ vector
        iterations = 0
        if np.linalg.norm(rhs) > 1e-10:
            vector += spsolve(matrix, rhs)
            iterations = 1
        residual = float(np.max(np.abs(target - matrix @ vector)))
        if not math.isfinite(residual) or residual > 1e-8:
            return -1
        solves.append(residual)
        return iterations

    lib.register_wet.argtypes = [WetFill, I]
    lib.register_wet(wet, 1)
    lib.register_assembly.argtypes = [Fill]
    lib.register_assembly(confined_fallback)
    lib.register_solver.argtypes = [Hook]
    lib.register_solver(solve)

    def call(name, *args):
        if getattr(lib, name)(*args) != 0:
            raise RuntimeError(name)

    import os
    os.chdir(callback)
    call('initialize')
    end, now = D(), D()
    call('get_end_time', C.byref(end))
    call('get_current_time', C.byref(now))
    while now.value < end.value:
        previous = now.value
        call('update')
        call('get_current_time', C.byref(now))
        if now.value <= previous:
            raise RuntimeError('time stalled')
    call('finalize')
    assert 'Normal termination of simulation' in (callback / 'mfsim.lst').read_text(errors='replace')
    class DlInfo(C.Structure):
        _fields_ = [('filename', C.c_char_p), ('base', C.c_void_p),
                    ('symbol', C.c_char_p), ('address', C.c_void_p)]

    libc = C.CDLL(None)
    info = DlInfo()
    if not libc.dladdr(C.cast(lib.register_wet, C.c_void_p), C.byref(info)):
        raise RuntimeError('dladdr failed')
    symbols = {}
    for line in subprocess.check_output(['nm', str(ROOT / 'mf6-build/srcbmi/libmf6.so')],
                                        text=True).splitlines():
        fields = line.split()
        if len(fields) == 3:
            symbols[fields[2]] = int(fields[0], 16)

    def local_value(name, value_type):
        return value_type.from_address(info.base + symbols[name]).value

    checks = local_value('wet_checks', I)
    max_a = local_value('wet_a_error', D)
    max_b = local_value('wet_b_error', D)
    assert calls > 0 and checks == calls, (calls, checks)
    assert max(max_a, max_b) <= 1e-9, (max_a, max_b)

    from flopy.utils import HeadFile
    left = HeadFile(reference / 'flow.hds')
    right = HeadFile(callback / 'flow.hds')
    times = left.get_times()
    assert times == right.get_times() and len(times) == 3
    max_head = 0.
    for time in times:
        a = left.get_data(totim=time)
        b = right.get_data(totim=time)
        np.testing.assert_allclose(a, b, rtol=0, atol=1e-8)
        max_head = max(max_head, float(np.max(np.abs(a - b))))
    print(json.dumps(dict(wet_callbacks=calls, fortran_audit_checks=checks,
                          max_matrix_error=max_a, max_rhs_error=max_b,
                          max_head_difference=max_head, solver_calls=len(solves),
                          max_solution_residual=max(solves)), indent=2))


if __name__ == '__main__':
    main()
