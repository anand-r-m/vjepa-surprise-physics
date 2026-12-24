"""Build kaggle/latent_ideal_{m1,m2}/run.py: a self-contained bundle header + kernel_body.py.
Same pattern as kaggle/build_kernel.py (whose helper adds the files), plus src/physcut, kaggle/latent_ideal
and the stored scores of the clips that the kernel checks itself against."""
import base64
import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "kaggle"), str(ROOT / "kaggle" / "physcut"), str(ROOT / "src"), str(HERE)]
import build_kernel  # noqa: E402
import latent_ideal_lib as lib  # noqa: E402

BUNDLE = ["src/vjepa_study", "src/physcut", "kaggle/common", "kaggle/physcut", "kaggle/latent_ideal",
          "configs/edit_params.yaml", "external/jepa-intuitive-physics/evaluation_code", "external/vjepa2/src",
          "external/vjepa2/evals/hub"]


def main_dirs(model):
    k = "m2" if model == "M2" else "m1"
    return [ROOT / "results" / "raw" / f"physcut_main_{k}_{model}_h{h}" / "results" / f"MAIN_{model}_physcut_s1_h{h}"
            for h in (1, 2)]


def stored_check(models):
    """S and latent-copy grids of the A1_shift clip of the first two scenes in order; checkpoint hashes."""
    man = json.loads((ROOT / "kaggle/datasets/physcut-main/manifest.json").read_text())
    vids = [f"{s['property']}_{s['seed']}_A1_shift" for s in lib.scene_order(man["scenes"])[:2]]
    arrays, sha = {}, {}
    for m in models:
        for d in main_dirs(m):
            sha.setdefault(m, set()).update(i["sha256"] for i in json.loads((d / "meta.json").read_text())["model_info"])
            for kind, name in (("S", "surprise.npz"), ("copy", "latent_copy.npz")):
                with np.load(d / name) as z:
                    ids = list(z["video_ids"])
                    arrays.update({f"{m}|{v}|{kind}": z["S"][ids.index(v)] for v in vids if v in ids})
    assert len(arrays) == 2 * len(vids) * len(models) and all(len(x) == 1 for x in sha.values())
    return arrays, {m: x.pop() for m, x in sha.items()}


def add_bytes(tf, name, b):
    ti = tarfile.TarInfo(name)
    ti.size = len(b)
    tf.addfile(ti, io.BytesIO(b))


def build(group):
    gdir = ROOT / "kaggle" / group
    cfg = json.loads((gdir / "runs.json").read_text())
    arrays, cfg["ckpt_sha256"] = stored_check(cfg["models"])
    git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = git("status", "--porcelain", "--", *[b for b in BUNDLE if not b.startswith("external")], f"kaggle/{group}/runs.json")
    if dirty:
        raise SystemExit(f"commit first, the bundle has uncommitted files:\n{dirty}")
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for rel in BUNDLE:
            build_kernel.add(tf, rel)
        npz = io.BytesIO()
        np.savez(npz, **arrays)
        add_bytes(tf, "stored_check.npz", npz.getvalue())
        add_bytes(tf, "runs.json", json.dumps(cfg, indent=1).encode())
        add_bytes(tf, "BUNDLE_INFO.json", json.dumps(dict(group=group, repo_head=git("rev-parse", "HEAD"),
                                                          repo_dirty=False)).encode())
    b64 = base64.b64encode(buf.getvalue()).decode()
    header = ("import base64, io, os, tarfile\n"
              f"_B = '{b64}'\n"
              "os.makedirs('/kaggle/working/code', exist_ok=True)\n"
              "tarfile.open(fileobj=io.BytesIO(base64.b64decode(_B)), mode='r:gz').extractall('/kaggle/working/code')\n"
              "del _B\n")
    (gdir / "run.py").write_text(header + (HERE / "kernel_body.py").read_text())
    print(f"wrote {gdir / 'run.py'}; checks {sorted(arrays)}; {cfg}")


if __name__ == "__main__":
    for g in sys.argv[1:] or ["latent_ideal_m1", "latent_ideal_m2"]:
        build(g)
