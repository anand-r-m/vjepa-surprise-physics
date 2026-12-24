#!/usr/bin/env python
"""CPU controls (nearest-patch matching, constant-velocity extrapolation) on the local PhysCut clips.

Writes <data>/cpu_controls.npz: video_ids, video_hash, NN and CV (N,17,5)."""
from __future__ import annotations

import argparse
import json
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from physcut.controls import const_velocity, nn_patch  # noqa: E402
from vjepa_study.amend import frame_hash, to_model_res  # noqa: E402


def one(path):
    cv2.setNumThreads(1)
    with np.load(path) as z:
        frames = z["frames"]
    f = to_model_res(frames[::2][:48])                   # the sampled frames the models see
    return nn_patch(f), const_velocity(f), frame_hash(frames)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data" / "physcut" / "pilot"))
    data = Path(ap.parse_args().data)
    man = json.loads((data / "manifest.json").read_text())
    names = [n for s in man["scenes"] for n in s["clips"]]
    with Pool(4) as pool:
        out = pool.map(one, [data / f"{n}.npz" for n in names], chunksize=4)
    nn, cv, h = zip(*out)
    np.savez_compressed(data / "cpu_controls.npz", video_ids=np.array(names), video_hash=np.array(h),
                        NN=np.stack(nn).astype(np.float64), CV=np.stack(cv).astype(np.float64))
    print("clips", len(names))
