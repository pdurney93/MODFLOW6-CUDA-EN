# Additional numerical checks · 24 December 2026

The [original five-year DISV benchmark](../benchmarks/README.md) is available separately. It uses monthly recharge and a steady-state initialization. The two 480,000-cell cases below are different tests.

Experiments on Windows x64 with MODFLOW 6.8.2, PEST++ IES 5.2.25, AMD Ryzen 9 9950X and one RTX 3070 Ti (8 GiB). Each timing below is from one completed run per configuration. All data are synthetic. [Numerical summary](benchmark_2026-12-24.json) · [Unconfined assembly audit](VALIDATION.md#transient-disv)

## Direct simulation with variable elevations

Eight confined layers on a Voronoi DISV grid with 480,000 cells, 475,056 active. The model top ranged from +53.52 to +67.69 m relative to the model datum, a relief of 14.17 m. The bottom of layer 8 ranged from −27.69 to −12.30 m, a relief of 15.39 m. All nine surfaces varied spatially. Layer thickness was 7.23–12.77 m.

We used 113 daily steps, variable recharge, 1,200 DRN nodes and daily head and budget output. We checked all 21 input files by SHA-256. The 12-step CPU pilot took 66.00 s and was excluded from timing.

| Run | Solver process | Controller including staging and checks | Peak absolute budget discrepancy |
| --- | ---: | ---: | ---: |
| Stock CPU | 600.59 s | 602.28 s | 4.31 × 10⁻⁸ % |
| GPU-assisted | 42.72 s | 44.39 s | 1.17 × 10⁻⁹ % |

The solver-process ratio was **14.06×**. Including the controller it was 13.57×. We compared 53,681,328 active head values. Maximum absolute differences were 3.27 × 10⁻⁹ m in head and 1.21 × 10⁻⁶ m³/day in total drain discharge. The maximum head difference occurred on day 22, layer 8, cell 54,421. Active drain sets matched every day.

Native MF6 calculated saturated intercell conductances and applied boundary terms. CUDA used the conductances for assembly, including 247 NPF and 247 STO calls. The GPU solved 137 linear systems in FP64. The other 110 calls needed no correction. The two runs used the same IMS file and outer head tolerance of 10⁻⁷ m. The CPU used modified incomplete LU with CG, L₂ residual target 10⁻⁷ and an inner head-change threshold of 10⁻²⁰ m to make the residual criterion dominant. GPU PCG used a graph multigrid V-cycle, checking every eight iterations with a target of max(10⁻⁷, 10⁻¹⁴‖r₀‖₂). The external solver replaces the inner IMS loop. The preconditioners and stopping logic differ, so the timing measures the full implementation. Background workloads contributed to the whole-system utilization readings.

## Ensemble calibration with 20 parameters

This 60-day model has horizontal interfaces, one convertible top layer, seven confined layers, daily recharge and 12 groups of 100 drains. We adjusted eight horizontal K multipliers and 12 drain conductances. There were 24 members including base, two updates, one trial scale, initial λ = 1 and seed 61224. The 616 head observations and seven drain discharges on days 1, 3, 7, 14, 21, 30 and 45 had positive weights. All 89 day-60 values had zero weight.

| Four PEST++ agents | Runs | Elapsed | Runs/min | Final mean Φ | Best Φ |
| --- | ---: | ---: | ---: | ---: | ---: |
| CPU | 72 | 2,246.83 s | 1.92 | 4.11274 | 2.58689 |
| GPU-assisted | 72 | 1,037.94 s | 4.16 | 4.11274 | 2.58689 |

**2.16×** is the ratio for the completed IES sessions. About 27 seconds of the CPU series overlapped a short geometry check. Preparation, export and verification are excluded. PEST++ updated the ensemble on CPU. All 10,683 matrix assemblies used native MF6 because of the mixed layers. The test-only PCG dispatch handled all 10,683 solves on GPU. A previous attempt reusing GPU processes failed during BMI update after 60 runs. Its partial timing is excluded. We repeated the entire GPU series with fresh processes and retained the failure record locally.

- Both backends selected member 7 at iteration 2. Mean absolute relative parameter error fell from 12.03% to 0.66%. Separate runs of the exported inputs reproduced the saved observations.
- The best day-60 drain forecast was 4,481.334 m³/day against 4,478.846 m³/day. The 88 held-out heads had an RMSE of 0.000667 m. The first update had a smaller discharge error than the second, despite the improvement in calibration Φ.
- The final ensemble’s P05–P95 discharge range, excluding base, was 4,479.70–4,482.72 m³/day. The reference fell below P05. One noise-free ensemble with one seed cannot establish uncertainty coverage.

## Single-layer cross-checks

A 40,000-cell unconfined model with varying top and bottom elevations matched native Fortran in all 127 matrix and right-hand-side checks. Maximum head difference from stock CPU was 1.99 × 10⁻⁹ m over 60 days. Here the CUDA kernel calculated horizontal conductances. These tests do not cover multilayer drying and rewetting.

In the two-parameter 60-day test, changing the damping and trial settings reduced the count from 72 to 48 per backend. The tuned run took 142.61 s on CPU and 91.39 s with CUDA context reuse. Four additional local Gauss–Newton evaluations per backend were timed separately. The local refinement is not part of IES or the GUI. In the release integration check with four members, one iteration and fresh processes, CPU took about 43 s and GPU about 59 s for 16 runs each. Small cases can be slower on GPU.

## Reproducing the cases

Run from the repository root on Windows using [the configured runtime](BUILD.md). Use Python 3.11 with FloPy 3.9.5, NumPy and SciPy for generation in a new folder. The supplied CPU reference contains only synthetic values. Use a short path without spaces.

~~~bat
py -3.11 -B tests\bench480\generate.py .test-runs\large
~~~

- Open .test-runs\large\relief\mfsim.nam in Forward simulation. Run CPU and GPU separately with the same inputs. Keep room for daily head files. Compare the active cells, water.csv, result.json, cuda.json and linear.jsonl.
- The source folder contains the mixed calibration case. The truth folder contains the forward reference model. For the full four-agent test, install pestpp-ies.exe in bin or on PATH, keep worker ports private and use the following command. It starts both timed series, creates a separate comparison folder and keeps its diagnostic files. The large PCG pattern handler runs only in these test subprocesses.

~~~bat
.venv\Scripts\python.exe -B -X utf8 tests\bench480\run480.py .test-runs\large
~~~

The original measurements used local research runners. We verified generated inputs against the tested files except for FloPy header comments. The complete 72+72 timing has not been repeated from a fresh public checkout. [IES setup and smaller checks](IES.md).
