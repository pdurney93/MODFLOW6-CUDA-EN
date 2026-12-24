# Building and running on Windows x64

**Experimental support for GeForce RTX 50.** Verification on an actual RTX 50 is pending. [How to test](RTX50.md) For an offline RTX 50 setup replace the torch and SymPy files in the cache list with all three entries from [cu128.json](../tools/cu128.json).

Use a trusted source checkout in a short writable ASCII path without spaces. Keep the source ZIP, models and working directories separate. For automatic installation use `Start.cmd`. The older `Setup.cmd` and `Build.cmd` commands remain available for manual installation.

## Automatic installation

Open `Start.cmd` on Windows x64 with the built-in `curl.exe`, `tar.exe` and Windows PowerShell. Setup runs as the current user and leaves system PATH, Python and drivers unchanged. Keep the console open until the application starts. The console shows download and build progress. Starting with Python package installation, details go to `.bootstrap/install.log`.

- For a new environment the launcher uses a private [CPython 3.11.18 with Tk](https://github.com/astral-sh/python-build-standalone/releases/tag/20261215) in `.bootstrap`. Packages from PyPI and [PyTorch for CUDA 12.1 or 12.8](https://pytorch.org/get-started/previous-versions/) go into `.venv`. The DLL build uses a temporary [WinLibs GCC and GFortran 16.2.0](https://github.com/brechtsanders/winlibs_mingw/releases/tag/16.2.0posix-23.1.3-14.0.0-ucrt-r3) toolchain.
- The installer fetches MODFLOW 6.8.2, PEST 18.8, PEST_HP 18.7 and PLPROC directly from their publishers. It extracts eight specific programs to `bin`. A recognized PEST_HP 18.46 pair is preserved. Unknown executables stop setup and remain untouched. Model-specific tools such as ZoneBudget must be supplied separately.
- Initial downloads total 3.06–3.36 GB. Allow about 14 GB on a single drive, or 8 GB for the project, 3.5 GB for downloads and 2 GB for temporary build files on separate drives. Models and agent workspaces need additional space.
- Downloads are cached in `%LOCALAPPDATA%\MODFLOW6-CUDA\downloads`. Override with `MF6_DOWNLOADS`. Set `MF6_OFFLINE=1` to forbid network downloads. To reuse a cache, copy the files listed in the [download manifest](../tools/downloads.json). Each archive and wheel is verified against its SHA-256 digest. If an upstream file changes, check the source and test the new version before updating the digest.
- Use `Start.cmd --setup-only` to prepare the installation without opening the GUI, `Start.cmd --repair` to reinstall Python packages and recheck components, or `Start.cmd --manual` for an existing manual setup without automatic installation. Keep the installed virtual environment at its original location.
- GPU use requires an NVIDIA driver installed separately. Missing Visual C++ system libraries may require [Microsoft's installer](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist). If the CUDA check fails, use `Check.cmd` before GPU runs. CPU forward simulation works without an NVIDIA GPU.

## Manual installation

1. Install [CPython 3.11 x64](https://www.python.org/downloads/windows/) with Tcl/Tk, pip and the Windows launcher. Install a 64-bit MinGW-w64 distribution with GCC and GFortran. The local test used GCC/GFortran 16.2.0 UCRT, Meson 1.13.0 and Ninja 1.13.2. Check `where gcc`, `where gfortran` and `py -3.11 --version` in Command Prompt.
2. For GPU use, install an NVIDIA driver compatible with [the selected PyTorch build for CUDA 12.1 or 12.8](https://pytorch.org/get-started/previous-versions/). The particle kernel uses the Windows NVRTC library in that wheel. A different wheel layout can break its loader. If Windows requires Visual C++ runtime files, use [Microsoft's installer](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist).
3. Download [the upstream tag ZIP](https://github.com/MODFLOW-ORG/modflow6/archive/refs/tags/6.8.2.zip). The expected archive SHA-256 is `564600bc170a24484e6431ded75db4b4c9f0f736e6584801dd3b23d51cf8a169`. The tested ZIP carries commit ID `cea8ddbc4028b38ab572318602bb1dc4ce36408b`. The release asset containing Windows executables is a different file. If the digest changes, verify archive origin and review the source diff before changing the pin.
4. Close applications using these DLLs. Run the following from the project root in Command Prompt. Both steps can also be combined as `Setup.cmd "..\modflow6-6.8.2.zip"`.

```bat
Setup.cmd
Build.cmd "..\modflow6-6.8.2.zip"
```

Setup.cmd selects the same pinned packages as Start.cmd. The raw pip commands below only apply to the older cu121 profile. For RTX 50 use Start.cmd or Setup.cmd in a fresh folder.

```bat
py -3.11 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --only-binary=:all: -r requirements.txt -r requirements-build.txt
python -m pip install --only-binary=:all: torch==2.5.1+cu121 --index-url https://download.pytorch.org/whl/cu121
python -m pip check
python -X utf8 native\build.py "..\modflow6-6.8.2.zip" --jobs 8
```

`native/build.py` verifies the archive, extracts a temporary tree, patches source files and builds `app/build/windows/libmf6.dll` and `aggregate.dll`. It tests the exported entry points before installation. The patched DLL has additional callbacks for the linear solver, matrix assembly and DISV geometry. Never overwrite a stock MODFLOW installation. If the build fails, check compiler architecture, available space in TEMP and the first compiler error.

## External programs

For manual installation create `bin\` in the project directory if necessary. Users obtain these Windows x64 executables directly from their respective publishers. Check their terms and provenance before installation.

| File in bin | Source and use |
| --- | --- |
| `mf6.exe` | Stock [MODFLOW 6.8.2 release](https://github.com/MODFLOW-ORG/modflow6/releases/tag/6.8.2) for CPU forward and PRT |
| `pest_hp.exe`, `agent_hp.exe` | Matching manager and agent from [PEST_HP](https://pesthomepage.org/programs). Automatic setup uses 18.7. Earlier performance tests used 18.46. |
| `pestchek.exe`, `pstopst.exe` | [PEST suite](https://pesthomepage.org/programs), PST input checking and stop requests |
| `parrep.exe`, `tempchek.exe` | PEST suite 18.8, calibrated export and template processing |
| `plproc.exe` | [PLPROC](https://pesthomepage.org/plproc), only for supported preprocessing workflows |

For a CPU-only forward test you can install Python with Tk, the dependencies in `requirements.txt` in `.venv` and the official `bin/mf6.exe`. Full setup also installs GPU dependencies. The diagnosis in `Check.cmd` targets the **full** installation and flags missing optional components too. The historical PETSc backend in `engine.py` is outside the supported Windows GUI paths.

`tools/reference-sha256.json` records local reference hashes. A match checks byte equality with tested files. It cannot verify who published them. `app/export_pest.py` rejects unrecognized PARREP, TEMPCHEK and PLPROC builds when invoked. Review and retest any replacement before updating both files. Do not rename another executable to bypass a check. Model-specific programs such as ZoneBudget or an observation extractor must be provided separately if a trusted workflow calls them.

## Running a model

- Run `Check.cmd` then `Start.cmd`. Review `startup_error.txt` if startup fails.
- Direct simulation expects a self-contained MF6 folder with safe relative paths. Choose an output folder outside it. Inspect `forward_runs/<run>/model/`, `result.json`, `linear.jsonl` and `cuda.json` where available. Configure OC to save outputs and print budgets. CUDA support is checked per system. Unverified systems are errors. GPU transport is limited to one coupled DIS6 GWT with the package allowlist in `app/forward_inputs.py`.
- PEST calibration expects a local text PST, templates, instruction files and any referenced local assets. The manager opens a TCP port. Restrict inbound access with the host firewall. Only use trusted scripts and workspaces. PEST_HP and model preparation use CPU time even with CUDA enabled.
- The **agent count** controls model workers. The **GPU task limit** bounds active jobs. The **batch size** caps systems per batch. The **lane count** allows multiple batches in flight. Smaller jobs may leave batches partially filled. Test several configurations with identical workloads. Watch both free VRAM and disk space.
- `Results.cmd` rebuilds a local XLSX and CSV in `outputs/` from completed standard `runs/` entries. Close open workbooks before refreshing.
- Tracking requires a compatible completed forward run, a scalar effective porosity in (0, 1] and a CSV with header `x,y,z,time` in the same units as the flow model. Use a confined steady DIS6 case with CHD, one time step, GRB, HDS and CBC. Save flows, saturation and specific discharge. FLOW-JA-FACE is required. Avoid releases in CHD cells. Transient, DISV, dry-cell, density-dependent and general sink behavior have no validated GPU tracking support here.

See [validation](VALIDATION.md) and [third-party notices](THIRD_PARTY.md) before sharing results or packages.
