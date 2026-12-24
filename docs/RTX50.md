# Testing GeForce RTX 50 on Windows

**Experimental build.** We have compiled the application kernels for `sm_120` and run the numerical tests on an RTX 3070 Ti. Hardware verification on an actual RTX 50 remains pending.

## First run

1. Install a current NVIDIA driver for your card. The new profile requires CUDA Driver API 12.8 or newer. NVIDIA lists Windows driver 572.61 for [CUDA 12.8 Update 1](https://docs.nvidia.com/cuda/archive/12.8.1/cuda-toolkit-release-notes/index.html). Some cards require a newer driver. A separate CUDA Toolkit installation is unnecessary.
2. Extract the entire archive to a fresh writable directory with a short ASCII path without spaces, such as `C:\MF6Test\EN`. Allow about 14 GB for installation. Keep your existing installation separate.
3. Double-click `Start.cmd`. The first installation requires internet access. The installer queries the first visible device through the NVIDIA driver. Look for `PyTorch cu128` on an RTX 50. Wait for the application window to open.
4. Close the window, wait for any other jobs to finish and double-click **`Verify-RTX50.cmd`**. It generates small test cases under `.test-runs`. You do not need a model of your own.
5. A successful run ends with `OK` followed by the GPU name. Save the file `.test-runs\rtx50_…\verification.log` shown at the end. For installation errors check `.bootstrap\install.log`. Review local paths before sharing logs.

## How the installer selects a profile

| First visible device at installation | Profile | PyTorch | SymPy |
| --- | --- | --- | --- |
| RTX 20, 30 or 40 | cu121 | 2.5.1+cu121 | 1.13.1 |
| RTX 50, compute capability 12.0 | cu128 | 2.11.0+cu128 | 1.14.0 |

NVIDIA lists GeForce RTX 50 under [compute capability 12.0](https://developer.nvidia.com/cuda/gpus). Blackwell support arrived with [PyTorch 2.7 and CUDA 12.8](https://pytorch.org/blog/pytorch-2.7/). This candidate uses the newer [2.11.0 wheel for Windows x64 and Python 3.11](https://download.pytorch.org/whl/cu128/torch/). It includes `sm_120`, cuSPARSE and NVRTC 12.8. [cu128.json](../tools/cu128.json) pins the three replacement or extra packages by SHA-256, including setuptools 80.10.2.

- On multi-GPU computers select the card with `CUDA_VISIBLE_DEVICES` before installation. Auto-tuning still requires a single NVIDIA device at index 0.
- CPU forward runs remain available without a visible GPU. Run `Check.cmd` to diagnose driver errors. To request the new profile explicitly, run `Start.cmd --cu128` in a fresh directory. For setup without opening the GUI use `Start.cmd --setup-only --cu128`. A conflicting installed PyTorch build will be preserved. Extract a fresh copy to use another profile.
- Check the profile and the FP64 and CSR probe result (`cuda_ok`) in `.bootstrap/ready.json`. Opening the GUI alone does not confirm CUDA operation. For a GPU forward simulation inspect the device, runtime, methods and solve counts in `cuda.json`.

## Test coverage

Tests check the card, driver, native `sm_120` support, NVRTC compilation, FP64 and CSR operations, PCG, BiCGSTAB, 257 particle tracks in an analytic velocity field, DIS6 and DISV, NPF/STO assembly against Fortran, 12 transport steps, two-agent PEST_HP jobs with batched and independent GPU processes, and export. The tests run sequentially. They do not estimate speedup for large models. Validate heads, concentrations and budgets against a CPU reference for each production workload.
