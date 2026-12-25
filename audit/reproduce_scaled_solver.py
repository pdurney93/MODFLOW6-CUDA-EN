"""Reproduce scaled-system acceptance in torch_solver without a GPU.

This runs the repository's algorithms on CPU tensors and emulates .to('cuda') as
copying to a CPU tensor, preserving GPU copy semantics. Flags returned by
solve_cuda therefore say torch.cuda; that is expected from the emulation and is
not evidence of GPU execution.
"""
from pathlib import Path
import sys
import numpy as np
import torch
from scipy.sparse import diags

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'app'))

torch.set_num_threads(1)
original_to = torch.Tensor.to
original_sparse = torch.sparse_csr_tensor


def cpu_copy_to(self, *args, **kwargs):
    if args and args[0] == 'cuda' or kwargs.get('device') == 'cuda':
        return self.clone()
    return original_to(self, *args, **kwargs)


def cpu_sparse(*args, **kwargs):
    if kwargs.get('device') == 'cuda':
        kwargs['device'] = 'cpu'
    return original_sparse(*args, **kwargs)


torch.Tensor.to = cpu_copy_to
torch.sparse_csr_tensor = cpu_sparse
torch.cuda.is_available = lambda: True
torch.cuda.get_device_name = lambda: 'CPU ALGORITHM EMULATOR (NOT GPU)'

from torch_solver import solve_cuda


def main():
    n = 1000
    scale = 1e-9
    a = diags([-np.full(n - 1, scale), np.full(n, 2.2 * scale), -np.full(n - 1, scale)],
              [-1, 0, 1], format='csr')
    x_true = np.random.default_rng(12345).normal(size=n) * 100.
    b = a @ x_true
    failures = 0
    for fast in (True, False):
        original_b = b.copy()
        x, iterations, flags = solve_cuda(a, b.copy(), 1e-7, fast=fast)
        residual = float(np.max(np.abs(original_b - a @ x)))
        error = float(np.max(np.abs(x - x_true)))
        rms = float(np.sqrt(np.mean((x - x_true) ** 2)))
        accepted = residual <= 1e-7 and error < 1e-3
        failures += int(not accepted)
        print(dict(fast=fast, iterations=iterations, method=flags[1], residual_inf=residual,
                   max_solution_error=error, rms_solution_error=rms, accepted=accepted))
    if failures:
        raise SystemExit('FAILED as expected on unfixed code: small residuals masked large solution errors')
    print('PASS: scaled systems converged with small solution error')


if __name__ == '__main__':
    main()
