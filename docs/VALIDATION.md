# Reproducing the source checks and small numerical tests

[24 December 2026 · Numerical results, hardware and limitations](BENCHMARKS.md) · [Generating the examples and running IES checks](IES.md)

The offline check uses Python 3.11 without a GPU or model files.

```bat
py -3.11 -B -X utf8 tests\check_source.py
```

For local end-to-end tests, complete [installation](BUILD.md), finish other PEST jobs and use a trusted private workstation. These commands create fresh inputs and retain logs in `.test-runs/`. The calibration option runs local PEST_HP and opens the progress window. The tests also write the normal application journal under `outputs/`. Use a disposable checkout.

```bat
Check.cmd --no-pause
.venv\Scripts\python.exe -B -X utf8 tests\smoke.py --pest
.venv\Scripts\python.exe -B -X utf8 tests\smoke.py --disv
```

## Local verification on 2026-12-23

Windows x64, RTX 3070 Ti with 8 GiB, Python 3.11.9, Tk 8.6, PyTorch 2.5.1+cu121, NumPy 2.4.6, SciPy 1.17.0. The CPU executable identified itself as MODFLOW 6.8.2. The GPU DLL was rebuilt from the matching upstream ZIP with this patch set. Testing used an isolated virtual environment with access to the locally installed reference packages. A clean online install and GitHub-hosted execution remain unverified.

Both cases have 1,600 cells, a single confined layer, one steady step, two fixed heads and two wells. DISV uses quadrilaterals of alternating widths. The tests require successful termination, a verified CUDA solve, no budget warning, unchanged inputs and absolute head differences at two observation points below 1e-5 model length units.

| Case | Stock CPU, s | GPU, s | Max absolute head difference | Printed max budget discrepancy, CPU / GPU |
| --- | ---: | ---: | ---: | ---: |
| DIS6, run 1 | 0.043 | 1.364 | 6.734e-9 | 0.00% / 0.00% |
| DIS6, run 2 | 0.031 | 1.419 | 6.734e-9 | 0.00% / 0.00% |
| DISV | 0.039 | 1.373 | 1.2494e-8 | 0.00% / 0.00% |

Each wall time is the application-reported model process duration for a single run, including interpreter and CUDA startup where applicable. CPU was faster here. The printed budget has limited precision. The checks cover two observation values per run. They do not bound the full head field or predict performance on larger models. The DISV diagnostics recorded two GPU NPF assembly calls and zero native assembly calls on this input.

The launcher and all four feature dialogs opened on the test system. Each DIS6 calibration ran one iteration with two agents and two active parameters using PEST_HP 18.46. Six CUDA model calls were recorded per run. The test confirmed the parameter snapshot and a template export with a new simulation name file and well input. It does not establish calibration convergence. The particle kernel compiled via NVRTC and loaded on the GPU.

This pass did not validate a new PEST_HP version, PLPROC pipelines, numerical particle paths, transport, a full tuning sweep or large production workloads. Always check independent reference results for your model.

<a id="transient-disv"></a>

## Unconfined DISV benchmark

[24 December 2026 results](../CHANGELOG.md). Use a separate Python 3.11 environment with FloPy 3.9.5 and NumPy to create the inputs. Each target directory must be new. Run commands from the project root after setup.

```bat
py -3.11 tests\make_transient.py .test-runs\audit60
py -3.11 tests\make_transient.py .test-runs\full10000 --steps 10000
.venv\Scripts\python.exe tests\test_transient.py
```

Open the generated mfsim.nam in the forward simulation window. To audit 60 steps, set `MF6_AUDIT_WET=1` in a command prompt and run `Start.cmd` from that prompt. Inspect `assembly.unconfined` in cuda.json. The reference run produced 125 checks with zero maximum error in the matrix and right-hand side. Clear the variable before timing.

For the full benchmark, run the same input on CPU and in two GPU sessions. Start one GPU session with `MF6_WET_ASSEMBLY=0` and the other with `MF6_WET_ASSEMBLY=1`. Leave `MF6_TRANSIENT_PCG` enabled (default). Restart the application after each change. Compare wall_seconds in result.json, all 101 saved head fields and 10,000 daily budgets. Check the actual assembly and solver counters in cuda.json. The two GPU runs should use the same solver. A fallback changes the comparison.
