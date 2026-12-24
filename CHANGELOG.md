# Changelog

## 2026-12-24 · Original five-year DISV model

[Download the benchmark and compare two runs](benchmarks/README.md). The ZIP contains the 11 unchanged inputs from the original 480,000-cell CPU and GPU runs. SHA-256 checksums cover the ZIP and each input. The optional Python script compares all 61 saved states and checks the printed water budgets.

## 2026-12-24 · Experimental GeForce RTX 50 support

- The Windows installer detects the first visible GPU. A fresh installation selects PyTorch 2.11.0 with CUDA 12.8 for RTX 50 and retains the CUDA 12.1 default for RTX 20–40. If the installed PyTorch version conflicts, setup stops and preserves the existing environment.
- The loader checks driver compatibility, the NVRTC version and target architecture. Forward runs record the GPU and runtime in `cuda.json`.
- The particle tracking, unconfined matrix assembly and transient PCG kernels compiled to PTX and CUBIN for `sm_120`. Numerical tests ran on an RTX 3070 Ti. **Execution, numerical accuracy and speed on an actual RTX 50 are still unverified.**
- [Run Verify-RTX50.cmd](docs/RTX50.md) after setup. It checks the device before running the examples. These checks do not measure speedup on a large model or test PEST++ IES on RTX 50.

## 2026-12-24 · Ensemble calibration and additional DISV tests

### Added

- An independent [PEST++ IES workflow](docs/IES.md) for file checks, CPU or GPU runs, paired comparisons, zero-weight forecasts, and export of the best simulated model. Supply PEST++ separately. The existing PEST_HP workflow remains available.
- Generators for 40,000-cell cases with 60 or 10,000 daily steps and two [480,000-cell benchmarks](tests/bench480). Four local agents and the wider CUDA PCG path are experimental test features.
- [Results and limitations](docs/BENCHMARKS.md) with a [machine-readable summary](docs/benchmark_2026-12-24.json). Model working directories, executables and raw head fields stay local.

### Checked

- In 113 days of confined flow with variable layer interfaces, the maximum head difference was 3.27 × 10⁻⁹ m across 53,681,328 values. Native MODFLOW supplied the saturated conductances. CUDA assembled NPF and STO 247 times each and solved the linear systems.
- Across 60 days of ensemble calibration with 20 adjustable parameters, both backends selected member 7. Mean absolute parameter error was 0.66%. The true day-60 discharge lay below the final ensemble’s fifth percentile.
- A separate unconfined, single-layer test with variable top and bottom elevations matched the Fortran matrix and right-hand side in 127 checks.

### Reliability

CUDA context reuse is off by default. A four-agent GPU attempt failed during a BMI update after 60 completed runs. A fresh process per realization completed the full series. The failure’s root cause remains open. The timed comparison uses the two completed series.

## 2026-12-24 · Unconfined DISV forward simulations

**The 40,000-cell benchmark took 179.73 s on average with CUDA assembly, down from 249.73 s with CPU assembly.** Both configurations used the same FP64 CUDA linear solver. This is a 28% reduction in elapsed time for this case.

### Changes

- A new CUDA kernel assembles horizontal NPF conductances and the SS and SY storage terms in the matrix and right-hand side. MODFLOW still updates saturation, applies boundary packages including DRN and RCHA, runs outer iterations and writes results on the CPU.
- A CUDA Graphs implementation of Jacobi-preconditioned conjugate gradients reuses the sparsity pattern and work buffers. Every solve uses the current coefficients. The CPU checks the correction against the original matrix.
- Setup rebuilds an older project DLL if it lacks the new assembly callback. Close active jobs before updating and start the application with `Start.cmd`. Keep the local compiler and source download cache available for the rebuild.

### Scope

The new assembly path supports a single transient GWF model on DISV with horizontal connections, all cells convertible and active or fixed-head, isotropic horizontal K, harmonic averaging, Picard iteration and standard STO. Vertical connections, mixed convertible and confined cells, Newton, XT3D, BUY, VSC, HFB, GNC, CSUB, TVK and TVS keep the previous assembly path. The graph solver independently checks the active matrix for symmetry, sign and strict diagonal dominance. It supports 2,048 to 131,072 rows and at most eight neighbours per row. Unsupported systems use the previous CUDA solver. PEST calibration and particle tracking are unchanged.

### Validation

Windows, AMD Ryzen 9 9950X, NVIDIA GeForce RTX 3070 Ti, MODFLOW 6.8.2. The synthetic one-layer grid has 200 × 200 cells, a 1,000-fold K contrast, 400 drains and 10,000 daily steps, each with a different recharge rate. All runs used the same inputs and IMS outer tolerance of 10⁻⁴ m. The CUDA tolerance was 10⁻⁷.

| Full run | CPU assembly + CUDA solver | CUDA assembly + CUDA solver | Speedup |
| --- | ---: | ---: | ---: |
| 1 | 229.21 s | 148.59 s | 1.54× |
| 2 | 270.26 s | 210.87 s | 1.28× |

The stock CPU run took 373.95 s, or 2.08 times the mean elapsed time with CUDA assembly. Timings include process startup and output. Solver times also varied between runs. Two runs per GPU configuration do not establish a general speedup.

- Both full GPU runs used 20,005 CUDA assemblies. Saved heads and daily budget CSV files matched the corresponding CPU-assembly runs byte for byte.
- Against stock CPU, the maximum head difference was 3.37 × 10⁻⁹ m across 101 saved dates. The largest daily difference in total drain flow was 4.67 × 10⁻⁷ m³/day.
- The 60-step audit compared 125 matrices and right-hand sides with native Fortran before applying boundary packages. The maximum absolute difference was zero.
- Eight earlier forward cases produced identical checked outputs. The new assembly path did not apply to those cases. Three runs per version showed changes in median elapsed time between −2.6% and +0.3%.

[Generate the test model and verify the assembly](docs/VALIDATION.md#transient-disv)
