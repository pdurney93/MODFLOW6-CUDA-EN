# MODFLOW 6 CUDA / PEST audit evidence

This branch contains **only audit evidence and reproduction harnesses**. It does not
change the application, native source, solver behaviour, or existing tests.

Audited repository: `pdurney93/MODFLOW6-CUDA-EN`

Audited commit: `00540a2dba2da973cc2048ddc06f077f042bfe16` (also `vmatom`'s `main` HEAD at inspection time).

## Executive verdict

The assembly and integration code showed useful positive results in host and
native integration tests. Two high-severity acceptance defects were reproduced.
Physical GPU execution and PEST executables were not run during this audit.

1. **Scale-dependent acceptance:** The external solver can accept a wrong solution
   while reporting convergence. It uses fixed absolute residual thresholds and
   the native patch sets `ICNVG = 1` unconditionally.
2. **Failure acceptance:** Listing and worker checks can report `done` for a run
   containing `FAILED TO MEET SOLVER CONVERGENCE CRITERIA`. Budget checks are not
   consistently applied in PEST workflows.

## Main reproduction results

### Four-cell native model

Model: one-dimensional four-cell DIS6, `K = 1e-11`, fixed heads 10 and 0, initial
head 50. Both runs used identical IMS files (`OUTER_DVCLOSE 1e-7`,
`INNER_DVCLOSE 1e-12`, `INNER_RCLOSE 1e-10`, `INNER_MAXIMUM 1000`, CG).

- Native reference: `[10, 6.6666666903, 3.3333333588, 0]`
- External callback: `[10, 50, 50, 0]`
- Both listings: normal termination, no solver-failure text
- Callback log: zero iterations, `residual_inf = 5e-9`
- Maximum internal head error: **46.67 m**

The callback skipped the solve below an absolute `1e-7` L2 threshold and accepted
it below an absolute `1e-5` infinity threshold. The native hook then set
`ICNVG = 1`. The reproduction used `engine.py`'s SciPy backend; the skip and native
callback semantics are shared by other external-solver paths, but this was not a
GPU execution result.

Run on a configured checkout (the script intentionally fails on unfixed code):

```text
python audit/reproduce_scale_native.py --repo . --mf6 bin/mf6.exe
```

### Scaled matrix through `torch_solver`

A 1,000-row SPD tridiagonal system scaled by `1e-9` was tested through the actual
`torch_solver` algorithms on CPU tensors, with GPU tensor-copy semantics emulated.
Flags returned by `solve_cuda` mention `torch.cuda` because the function labels
its output that way; **this was not CUDA execution**.

- `fast=True` (PCG): 8 iterations, residual `6.755e-9`, maximum solution error
  **10.78**, RMS error `3.72`.
- `fast=False` (BiCGSTAB): 5 iterations, residual `6.783e-9`, maximum solution error
  **24.57**, RMS error `8.62`.

```text
python audit/reproduce_scaled_solver.py
```

### Listing and budget acceptance

With controlled simulated solver output:

- `forward.verify` returned `status: done` and `Normal termination. Budgets verified.`
  for a listing containing both normal-termination and exact failure text, with
  zero budget discrepancy in a separate zero-budget test.
- `pest_cuda.py` accepted a run containing the exact failure text and a **42.5%**
  printed budget discrepancy.
- `worker.py` accepted a simulated run record, wrote history, set `state.txt` to
  `idle`, and wrote no `error.log`.

```text
python audit/reproduce_listing_acceptance.py
python audit/reproduce_worker_acceptance.py
```

The scripts in `audit/` are reproductions, not production fixes. On unfixed code,
they exit nonzero after printing the failure evidence. On corrected code, they
should pass their expected-behavior assertions.

## Other tests performed and results

| Test | Result |
| --- | --- |
| Repository `tests/check_source.py` | Pass; five profile tests pass |
| Transient host tests | Three pass; five CUDA tests skipped (no GPU) |
| Offline IES tests | Nine pass with Windows-only import/file-attribute shims; no PEST++ or MODFLOW execution |
| Benchmark archive | ZIP checksum and all 11 archived input hashes pass |
| All seven patches against hash-verified MF6 6.8.2 source | Apply cleanly |
| Native integration build | Builds with GFortran 12.2.0 on Linux; callback entry points exported; not the supported Windows/MinGW target |
| Coupled flow/transport CPU callback case | 12 steps, 1,440 values per field: max head difference `1.86e-11`, concentration difference `2.81e-8`; max callback residual `4.21e-8` |
| Actual `wet_assembly.cu` source executed serially via `wet_cpu_wrapper.cpp` | Ten matrix/RHS audits match native Fortran exactly (`0.0` max error); head max difference `3.75e-9` |
| NVRTC 12.8 offline compile | All three kernels compile to PTX and CUBIN for `sm_86` and `sm_120` |
| Geometric V-cycle on CPU | Three updates on a 1,024-cell grid; results match direct SciPy solutions; residuals below `6.9e-14` |
| Batched PCG on CPU | Two distinct systems with different fixed-head masks; three updates; residuals below `8e-14` |
| Ordered matrix upload/invalidation and native aggregation invariants | Pass |

The wet-kernel result validates the kernel equations and callback integration for
a small model. It is not evidence about CUDA memory behaviour, device scheduling,
or speed. `wet_cpu_wrapper.cpp` can be compiled by defining `WET_ASSEMBLY_SOURCE`
as the path to `app/wet_assembly.cu`. `wet_cpu_audit.py` is the original host
harness used for the wet-kernel result; its `ROOT` path and native build paths
refer to the audit sandbox and must be adjusted before running elsewhere.

## What remains unverified

- Real CUDA execution, GPU timings, memory/race behaviour, and RTX 50 hardware.
- `pest_hp.exe`, `agent_hp.exe`, `pestpp-ies.exe`, and complete calibration runs.
- The full 480,000-cell benchmark runs and the published 18.9x, 14.06x, and 2.16x
  timings (only inputs, checksums, code, and reported summary data were inspected).
- Persistent GPU process reuse. The repository documents a failure after 60 runs
  with the root cause still open; `persistent=False` is the safe default.

## Benchmark interpretation

- The **18.9x** figure is one forward pair with different compilers, solvers, and
  assembly. It is now better reproducible because all 11 inputs are public and
  hash-verified, but it is not an isolated GPU solver comparison.
- The **14.06x** figure changes the inner solver/preconditioner and convergence
  rules. It measures a complete hybrid implementation against stock MF6, not the
  GPU linear solver in isolation.
- The **2.16x IES** result used the four-agent research runner and fresh processes.
  The JSON reports all **10,683 solves used the test-only PCG dispatch** and all
  **10,683 assemblies used native MF6**. It is therefore not a standard GUI path.
  The same run did produce closely matching outcomes (same selected member 7,
  very small parameter and objective differences), which supports consistency
  for that single case, not general calibration accuracy or uncertainty coverage.
- The earlier PEST_HP `1.39x` Jacobian result used different MF6 versions, agent
  counts, and output settings and stopped before optimization. It is weak evidence
  for calibration speedup or calibration quality.

`results.json` contains the machine-readable measurements and counterexample data.
