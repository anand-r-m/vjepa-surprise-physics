#!/usr/bin/env python
"""Pack PhysCut clips into the private Kaggle dataset folder (nothing is uploaded).

Per scene: the pieces its 18 clips (14 without the no-screen set) are joined from, delta-coded. The manifest keeps the source
sha256 per clip, the generator's informative (window, C) lists and adds run_lib's frame hash."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "kaggle" / "physcut")]

import cv2  # noqa: E402
import numpy as np  # noqa: E402

import physcut_lib as lib  # noqa: E402
from vjepa_study.amend import frame_hash  # noqa: E402


def pack_scene(job):
    src, dst, scene = job
    src, dst = Path(src), Path(dst)
    cv2.setNumThreads(1)
    stem, t = f"{scene['property']}_{scene['seed']}", scene["t_star"]
    want = {f"{stem}_{n}" for n in lib.CLIPS}
    names = lib.clip_names([n[len(stem) + 1:] if n in want else n for n in scene["clips"]], stem)
    clips = {}
    for name in names:
        with np.load(src / f"{stem}_{name}.npz") as z:
            clips[name] = z["frames"]
    parts = {}
    for c, o in (("A", 1), ("B", 2)):                      # the possible clips are the straight renders
        for v in ("cam1", "cam2", "noscreen") if len(names) == len(lib.CLIPS) else ("cam1", "cam2"):
            parts[f"head_{c}_{v}"] = clips[f"{c}{o}_{v}"][:t]
        for v in ("cam1", "cam2", "shift", "noscreen") if len(names) == len(lib.CLIPS) else ("cam1", "cam2", "shift"):
            parts[f"tail_{c}_{v}"] = clips[f"{c}{o}_{v}"][t:]
    np.savez_compressed(dst / f"{stem}.npz", **{k: lib.encode(v) for k, v in parts.items()})
    entry = dict(property=scene["property"], seed=scene["seed"], t_star=t, file=f"{stem}.npz", clips={},
                 informative=scene["checks"]["informative"],      # needs the simulator: copied, not recomputed
                 ideal=scene["checks"]["ideal"])
    for name in names:
        m = scene["clips"][f"{stem}_{name}"]
        entry["clips"][name] = dict(context=m["context"], outcome=m["outcome"], version=m["version"],
                                    is_possible=m["is_possible"], sha256=m["sha256"],
                                    frame_hash=frame_hash(clips[name]))
    lib.scene_clips(dst, entry)                     # round trip: raises on any hash mismatch
    return entry


def pack(src, dst, scenes=None, processes=4):
    """`scenes`: list of (property, seed) to keep; default all."""
    src, dst = Path(src), Path(dst)
    dst.mkdir(parents=True, exist_ok=True)
    raw = (src / "manifest.json").read_bytes()
    man = json.loads(raw)
    sel = [s for s in man["scenes"] if scenes is None or (s["property"], s["seed"]) in set(scenes)]
    jobs = [(str(src), str(dst), s) for s in sel]
    if processes > 1:
        with Pool(processes) as pool:
            entries = pool.map(pack_scene, jobs)
    else:
        entries = [pack_scene(j) for j in jobs]
    out = dict(physcut=True, source_manifest_sha256=hashlib.sha256(raw).hexdigest(), scenes=entries)
    (dst / "manifest.json").write_text(json.dumps(out))
    meta = dst / "dataset-metadata.json"
    if not meta.exists():
        meta.write_text(json.dumps(dict(title=dst.name, id=f"anandrodriguezmenon/{dst.name}",
                                        licenses=[dict(name="other")], isPrivate=True,
                                        subtitle="PhysCut clips (rendered), private")))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(ROOT / "data" / "physcut" / "pilot"))
    ap.add_argument("--dst", default=str(ROOT / "kaggle" / "datasets" / "physcut-pilot"))
    a = ap.parse_args()
    out = pack(a.src, a.dst)
    size = sum(f.stat().st_size for f in Path(a.dst).iterdir())
    print(f"scenes {len(out['scenes'])} clips {sum(len(s['clips']) for s in out['scenes'])} size {size/1e6:.1f} MB")
