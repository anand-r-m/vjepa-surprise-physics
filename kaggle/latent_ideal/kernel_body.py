# Kernel body (after the bundle header): pinned installs, checkpoints, check against the stored scores, run.
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

T0 = time.time()
CODE = Path("/kaggle/working/code")
OUT = Path("/kaggle/working/results")
CKPT_DIR = Path("/tmp/ckpt")
sys.path[:0] = [str(CODE / "src"), str(CODE / "kaggle" / "common"), str(CODE / "kaggle" / "physcut"),
                str(CODE / "kaggle" / "latent_ideal")]
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
OUT.mkdir(parents=True, exist_ok=True)
CFG = json.loads((CODE / "runs.json").read_text())
PIP = ["einops==0.8.1", "beartype==0.21.0"]       # as the main kernels
URLS = {"M1": "https://dl.fbaipublicfiles.com/jepa/vitl16/vitl16.pth.tar",
        "M2": "https://dl.fbaipublicfiles.com/vjepa2/vitl.pt",
        "M1H": "https://dl.fbaipublicfiles.com/jepa/vith16/vith16.pth.tar"}


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    with open(OUT / "kernel_log.txt", "a") as fh:
        fh.write(s + "\n")


def hard_stop():
    log(f"HARD LIMIT {CFG['hard_hours']} h reached: exit; results saved so far are kept")
    os._exit(0)


timer = threading.Timer(CFG["hard_hours"] * 3600, hard_stop)
timer.daemon = True
timer.start()
log("kernel start", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", *PIP], capture_output=True, text=True)
log("pip install rc", r.returncode, r.stderr[-300:])

import numpy as np
import torch

import latent_ideal_lib as lib
import physcut_lib
import run_lib
from vjepa_study.models.m1_vjepa import M1VJEPA
from vjepa_study.models.m2_vjepa2 import M2VJEPA2

ROOT = physcut_lib.find_root(dict(root=None))
MAN = json.loads((ROOT / "manifest.json").read_text())
n_gpus = torch.cuda.device_count()
log("data", ROOT, "gpus", [torch.cuda.get_device_name(i) for i in range(n_gpus)], "torch", torch.__version__)
if n_gpus < 1:
    raise SystemExit("no GPU")
env = run_lib.env_info(json.loads((CODE / "BUNDLE_INFO.json").read_text()))
stored = np.load(CODE / "stored_check.npz", allow_pickle=False)
order = lib.scene_order(MAN["scenes"])
models, info, checks = {}, {}, []
for name in CFG["models"]:
    t = time.time()
    CKPT_DIR.mkdir(parents=True, exist_ok=True)
    p = CKPT_DIR / Path(URLS[name]).name
    urllib.request.urlretrieve(URLS[name], p)
    info[name] = dict(url=URLS[name], bytes=p.stat().st_size, sha256=run_lib.sha256_file(p))
    if info[name]["sha256"] != CFG["ckpt_sha256"][name]:
        raise RuntimeError(f"{name}: checkpoint differs from the main runs: {info[name]}")
    log(f"{name} checkpoint {p.stat().st_size/1e9:.2f} GB, sha256 as in the main runs, {time.time()-t:.0f}s")
    models[name] = []
    for g in range(n_gpus):
        kw = dict(ckpt_path=str(p), repo_root=CODE, device=f"cuda:{g}", precision="fp16")
        m = M2VJEPA2(**kw) if name == "M2" else M1VJEPA(
            model_name="vit_large" if name == "M1" else "vit_huge", resolution=224, **kw)
        s = order[g]                              # one clip per GPU: the first scenes in order
        vid = f"{s['property']}_{s['seed']}_A1_shift"
        frames = physcut_lib.scene_clips(ROOT, s)["A1_shift"]
        checks.append(lib.check_against_stored(m, frames, stored[f"{name}|{vid}|S"], stored[f"{name}|{vid}|copy"],
                                               log, f"{name} {vid}"))
        models[name].append(m)
    p.unlink()
    log(f"{name} built and checked on {n_gpus} GPU(s) in {time.time()-t:.0f}s; elapsed {time.time()-T0:.0f}s; "
        f"GPU memory {[round(torch.cuda.memory_allocated(i)/1e9, 2) for i in range(n_gpus)]} GB")

meta = dict(config=CFG, env=env, model_info=info, checks=checks)
(OUT / "checks.json").write_text(json.dumps(meta, indent=1, default=str))
lib.run(models, ROOT, OUT, T0 + CFG["soft_hours"] * 3600, log, limit=CFG.get("limit"), meta=meta)
log(f"kernel total {time.time()-T0:.0f}s")
(OUT / "status.json").write_text(json.dumps(dict(status="done", seconds=time.time() - T0)))
