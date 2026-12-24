# PEST++ IES in the Windows application

Open **PEST++ IES** in the main window. This workflow is independent of PEST_HP and its agent settings. The program prepares private input copies. **Check files** stages and validates inputs without executing PEST++, MODFLOW or CUDA. It cannot establish convergence.

1. Complete the [Windows setup](BUILD.md). Install PEST++ separately. Select a trusted local pestpp-ies.exe in the dialog, put it in bin or add it to PATH. Tests used 5.2.25.
2. Select mfsim.nam, a matching classic text PST and an output directory outside the input model. Start with a short run.
3. Set members, iterations, seed and subset. Run on CPU or GPU, or compare them sequentially. A single worker evaluates one realization at a time. CUDA context reuse is experimental and **off by default**. Leave it off for process isolation.
4. Inspect fit.rec, the ensembles, summary.json, best.json and best_model in each mode. In compare mode, check comparison.csv and comparison.json. Compare runs/minute if the run counts differ. Retain the input files and sufficient disk space for both copies.

## Synthetic examples

From the repository root, use a Python 3.11 environment with FloPy 3.9.5 and NumPy for generation. A separate environment keeps the pinned solver installation unchanged.

~~~bat
py -3.11 -B tests\make_ies_examples.py
.venv\Scripts\python.exe -B -X utf8 tests\test_ies.py
~~~

The generator creates examples/ies_drn_60 and examples/ies_drn_10000 and skips existing example directories. It uses a deterministic recharge series and synthetic drain observations from a stock CPU run. Both cases have 40,000 cells, 400 drains, a K multiplier and a drain conductance parameter. Day 60 or days 9,000 and 10,000 have zero weight. The long example can require substantial time. It was checked for preparation, not timed as a complete 10,000-day ensemble.

## Scope and interpretation

- Use estimation mode, one mf6.exe command, numeric templates and output instruction files. Scripted model commands, tied parameters, prior information, external tables and unsupported PST options are rejected. The application builds a temporary PST using the dialog settings. Use trusted inputs only.
- The model with the lowest sum of squared weighted observation errors is selected across saved iterations, including the initial ensemble and base. Zero-weight observations are excluded from selection. The export contains model inputs, not the last trial output.
- P05, P50 and P95 use the final ensemble without base. A small synthetic test without observation noise does not validate uncertainty coverage.
- The paired check compares input hashes, initial parameter ensembles and observation ensembles. If IMS iteration CSV output changes the staged inputs, turn that optional output off before comparison.
- The [four-agent experiment](BENCHMARKS.md) uses a separate research script and a larger CUDA PCG dispatch. Its timing is not a GUI throughput estimate.
