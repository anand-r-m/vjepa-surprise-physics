#!/usr/bin/env python
"""Check PhysCut clips against the frame hashes of a packed manifest.

  check_physcut_clips.py --regenerate 1                  render the first scene per property again, in memory
  check_physcut_clips.py --clips data/physcut/rerun      check clips that make_physcut.py has written

Two hashes per clip: sha256 of the raw frames and the frame hash that the model runs stored."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("MUJOCO_GL", "egl")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402

from vjepa_study.amend import frame_hash  # noqa: E402

PROPERTIES = ("permanence", "solidity", "support")


def rendered(prop, seed):
    from physcut.assemble import clip_name
    from physcut.checks import build_scene
    return {clip_name(*k): v for k, v in build_scene(prop, seed)["clips"].items()}


def stored(folder, prop, seed, names):
    out = {}
    for n in names:
        with np.load(folder / f"{prop}_{seed}_{n}.npz") as z:
            out[n] = z["frames"]
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=str(ROOT / "kaggle" / "datasets" / "physcut-main" / "manifest.json"))
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--regenerate", type=int, metavar="N", help="first N scenes per property")
    g.add_argument("--clips", type=Path, help="folder with <property>_<seed>_<clip>.npz")
    a = ap.parse_args()
    scenes = json.loads(Path(a.manifest).read_text())["scenes"]
    if a.regenerate:
        scenes = [s for p in PROPERTIES for s in [x for x in scenes if x["property"] == p][:a.regenerate]]
    bad = total = 0
    for s in scenes:
        clips = (rendered(s["property"], s["seed"]) if a.regenerate
                 else stored(a.clips, s["property"], s["seed"], s["clips"]))
        wrong = [n for n, c in s["clips"].items()
                 if hashlib.sha256(clips[n].tobytes()).hexdigest() != c["sha256"] or frame_hash(clips[n]) != c["frame_hash"]]
        bad, total = bad + len(wrong), total + len(s["clips"])
        print(f"{s['property']} {s['seed']}: {len(s['clips']) - len(wrong)}/{len(s['clips'])} clips equal", *wrong, flush=True)
    print(f"{total - bad}/{total} clips equal")
    sys.exit(bad > 0)
