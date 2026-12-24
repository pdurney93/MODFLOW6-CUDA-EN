"""Check a local Windows installation. Do not execute the external EXEs."""
import ctypes
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
sys.path.insert(0, str(APP))


def main():
    errors = []
    print("Python", sys.version.split()[0])
    if sys.version_info[:2] != (3, 11) or sys.maxsize <= 2**32:
        errors.append("Use Python 3.11 x64.")
    refs = json.loads((ROOT / "tools/reference-sha256.json").read_text("ascii"))
    downloads = json.loads((ROOT / "tools/downloads.json").read_text("ascii"))
    hp = downloads["hp_suite_18.7.zip"]["files"]
    matched_hp = set()
    for name, ref in refs.items():
        path = ROOT / "bin" / name
        if not path.is_file():
            errors.append("Missing bin/" + name)
            continue
        with path.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if name in hp:
            matched_hp.add("18.7" if actual == hp[name] else "18.46" if actual == ref else "?")
        if actual == hp.get(name):
            print(name, "PEST_HP 18.7 OK")
        elif actual == ref:
            print(name, "matches reference")
        elif name in {"tempchek.exe", "parrep.exe", "plproc.exe"}:
            errors.append(f"Export will reject {name} (SHA-256 {actual})")
        else:
            print("WARNING:", name, "differs from the tested version", actual)
    if len(matched_hp) > 1:
        errors.append("PEST_HP manager and agent versions differ.")
    try:
        import tkinter as tk
        import numpy, scipy, scipy.sparse.linalg
        import win32api, win32event, win32job, win32process
        import results, calibration
        print("NumPy", numpy.__version__, "SciPy", scipy.__version__)
        win = tk.Tk()
        win.withdraw()
        win.update_idletasks()
        win.destroy()
        print("Tk", tk.TkVersion)
    except Exception as exc:
        errors.append("Python/Tk: " + str(exc))
    try:
        dll = APP / "build/windows"
        mf = ctypes.CDLL(str(dll / "libmf6.dll"))
        _ = (mf.register_solver, mf.register_assembly, mf.register_wet, mf.register_polygon_probe, mf.register_disv_reader)
        _ = ctypes.CDLL(str(dll / "aggregate.dll")).aggregate
        print("MODFLOW hooks and graph library loaded")
    except Exception as exc:
        errors.append("Native build: " + str(exc))
    try:
        import torch
        print("PyTorch", torch.__version__, "CUDA", torch.version.cuda)
        v = torch.arange(1, 5, dtype=torch.float64, device="cuda")
        if float(v.dot(v)) != 30.0:
            raise RuntimeError("FP64 dot product failed")
        free, total = torch.cuda.mem_get_info()
        print(torch.cuda.get_device_name(), f"{free/2**30:.2f}/{total/2**30:.2f} GiB free, FP64 OK")
        from particle_cuda import compile_kernel
        driver, module, fn = compile_kernel(torch)
        if not fn.value:
            raise RuntimeError("CUDA kernel unavailable")
        driver.cuModuleUnload(module)
        print("NVRTC particle kernel loaded")
    except Exception as exc:
        errors.append("CUDA: " + str(exc))
    try:
        from tune_metrics import Meter
        Meter().video()
        print("GPU telemetry available")
    except Exception as exc:
        print("WARNING: tuning telemetry:", exc)
    for message in errors:
        print("ERROR:", message)
    print("Full installation incomplete. See README.md." if errors else "Full installation checks passed.")
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
