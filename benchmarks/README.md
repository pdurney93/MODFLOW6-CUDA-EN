# Five-year DISV benchmark · 480,000 cells

[Download the original MODFLOW 6 ZIP](https://github.com/vmatom/MODFLOW6-CUDA-EN/raw/main/benchmarks/DISV_480k_5years.zip) · [SHA-256 checksums](SHA256SUMS.txt) · [Comparison script](compare.py)

This is the synthetic model used for the [original 18.9× result](../docs/OVERVIEW.md). The ZIP contains just the 11 input files, verified byte for byte against both original run directories. You can run it with stock MODFLOW 6 or an independent CPU solver without installing this project, CUDA or PEST.

## Reproduce the baseline

1. Extract the ZIP into an empty working directory. Its root contains `mfsim.nam`. Use a separate copy for each solver to preserve the outputs.
2. Run `mf6` from that directory with MODFLOW 6.8.2 on your path. For the hybrid application, select the same `mfsim.nam` in Forward simulation and choose GPU. The application writes the model outputs to the run's `model` subdirectory.
3. Check for normal termination in `mfsim.lst`, the water budgets in `flow.lst` and 61 saved states in `flow.hds`. Allow about 300 MB per working copy.
4. To compare two completed runs, keep `compare.py` and `SHA256SUMS.txt` together and run the following command with Python 3 and NumPy. Give the two directories containing the listings and heads.

~~~text
python compare.py path/to/stock path/to/candidate
~~~

The script checks the output times, active-cell masks and record layout. It reports input files that differ from the ZIP, maximum and RMS head differences, and the maximum absolute discrepancy printed in each listing. Review any changed inputs, including solver settings. A printed 0.00% reflects rounding. The script reports differences without setting a pass threshold.

## Model and original measurements

- One confined GWF model, 8 layers of 60,000 Voronoi cells, 475,056 active cells. Constant-head boundaries (CHD) and spatially uniform recharge (RCHA) that changes each month. The [113-day and 60-day cases](../docs/BENCHMARKS.md) use different inputs.
- One 1-day steady-state initialization, then 60 transient steps of 30 days each. Five 360-day model years follow initialization. The final saved time is day 1,801.
- Stock CPU used IMS, MODERATE, BiCGSTAB and modified ILU. The recorded outer head tolerance was 10⁻⁷ m, inner head tolerance 10⁻⁹ m, and inner residual tolerance 0.1 in the infinity norm. The outer and inner iteration limits were 50 and 2,000.
- The experimental build used FP64 PCG with a graph multigrid V-cycle. It built one six-level hierarchy for 61 linear solves. Its inner residual target was max(10⁻⁷, 10⁻¹⁴ ‖r₀‖₂) in the L₂ norm. The same IMS file supplied the outer settings.

| Original run | MODFLOW 6.8.2 build | Elapsed time |
| --- | --- | ---: |
| Stock CPU | Intel Fortran | 473.44 s |
| GPU-assisted | GCC 16.2.0, RTX 3070 Ti | 25.05 s |

One pair of runs measured simulation wall time, excluding input staging. The maximum absolute difference across 28,978,416 active heads was 1.56 × 10⁻⁷ m. The compiler, preconditioner, inner convergence rules and matrix assembly differed. The 18.9× ratio covers all these differences.

For a CPU AMG comparison, first reproduce the stock baseline. Then agree on a common residual norm and tolerance, output schedule and thread count. Report hardware, builds, iteration counts and repeated wall times. Time assembly, hierarchy construction, subsequent updates, linear solves and transfers separately where possible. Compare reuse enabled and disabled, and check heads and budgets before interpreting timings.
