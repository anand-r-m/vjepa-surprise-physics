#!/usr/bin/env python
"""PhysCut pilot: generate, merge manifest, baselines, contact sheet.

  make_physcut.py gen --property solidity [--n 10] [--start-seed 1000]
  make_physcut.py merge | baselines | sheet | preview
  make_physcut.py main [--processes 4]      main set; needs "Frozen: yes" in the pre-registration
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

os.environ.setdefault("MUJOCO_GL", "egl")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from physcut.assemble import CLIPS, SCREENED, clip_name, is_possible  # noqa: E402
from physcut.scenes import PROPERTIES  # noqa: E402

OUT = ROOT / "data" / "physcut" / "pilot"
FIRST_PILOT_SEED = 1000          # 0..999 are reserved for the main set
MAIN_OUT = ROOT / "data" / "physcut" / "main"
PREREG = ROOT / "docs" / "PREREGISTRATION_PHYSCUT.md"
MAIN_COUNTS = dict(permanence=50, solidity=100, support=100)
N_NOSCREEN = 30                  # the no-screen set: first 30 accepted scenes per property


def stem(prop, seed, c, o, v):
    return f"{prop}_{seed}_{clip_name(c, o, v)}"


def gen(args):
    from physcut.checks import Rejected, build_scene
    if args.start_seed < FIRST_PILOT_SEED:
        raise SystemExit("seeds below 1000 are reserved for the main set")
    cv2.setNumThreads(1)
    OUT.mkdir(parents=True, exist_ok=True)
    accepted, rejected, seed = [], [], args.start_seed
    while len(accepted) < args.n:
        if seed - args.start_seed > 10 * args.n:
            raise SystemExit(f"too many rejections: {rejected}")
        t0 = time.time()
        try:
            sc = build_scene(args.property, seed)
        except Rejected as e:
            rejected.append(dict(property=args.property, seed=seed, reason=str(e)))
            print("reject", seed, e, flush=True)
            seed += 1
            continue
        build_s = time.time() - t0
        clips = {}
        for c, o, v in CLIPS:
            fr = sc["clips"][(c, o, v)]
            name = stem(args.property, seed, c, o, v)
            np.savez_compressed(OUT / f"{name}.npz", frames=fr, is_possible=np.bool_(is_possible(c, o)))
            clips[name] = dict(context=c, outcome=o, version=v, is_possible=is_possible(c, o),
                               sha256=hashlib.sha256(fr.tobytes()).hexdigest())
        accepted.append(dict(property=args.property, seed=seed, t_star=sc["t_star"], params=sc["params"],
                             layout={k: v for k, v in sc["layout"].items() if k != "screen_z"},
                             checks=sc["checks"], clips=clips))
        print("accept", seed, "t*", sc["t_star"], "info", sc["checks"]["informative_windows"],
              f"build {build_s:.1f}s total {time.time()-t0:.1f}s", flush=True)
        seed += 1
    (OUT / f"manifest_{args.property}.json").write_text(json.dumps(dict(accepted=accepted, rejected=rejected)))


# ------------------------------------------------------------------ main set
def require_frozen(path=None):
    """Refuse unless the freeze block of the pre-registration says "Frozen: yes"."""
    path = Path(path or PREREG)
    block = path.read_text().split("## Freeze block")
    if len(block) != 2 or not re.search(r"^Frozen:\s*yes\b", block[1], re.M):
        raise SystemExit(f'refusing to render the main set: the freeze block of {path.name} does not say "Frozen: yes"')


def _write(path, write):
    tmp = path.with_name("tmp_" + path.name)
    write(tmp)
    os.replace(tmp, path)


def _render_scene(job):
    """One seed -> <out>/scenes/<property>_<seed>.json (accepted entry or reject reason) and its clips.
    A finished seed is read back instead of rendered."""
    out, prop, seed = Path(job[0]), job[1], job[2]
    record = out / "scenes" / f"{prop}_{seed}.json"
    if record.exists():
        d = json.loads(record.read_text())
        if "reason" in d or all((out / f"{n}.npz").exists() for n, c in d["clips"].items()
                                if c["version"] != "noscreen"):
            return d
    from physcut.checks import Rejected, build_scene
    cv2.setNumThreads(1)
    t0 = time.time()
    try:
        sc = build_scene(prop, seed)
    except Rejected as e:
        d = dict(property=prop, seed=seed, reason=str(e), seconds=time.time() - t0)
    else:
        build_s = time.time() - t0
        clips = {}
        for c, o, v in CLIPS:
            fr = sc["clips"][(c, o, v)]
            name = stem(prop, seed, c, o, v)
            _write(out / f"{name}.npz",
                   lambda p: np.savez_compressed(p, frames=fr, is_possible=np.bool_(is_possible(c, o))))
            clips[name] = dict(context=c, outcome=o, version=v, is_possible=is_possible(c, o),
                               sha256=hashlib.sha256(fr.tobytes()).hexdigest())
        d = dict(property=prop, seed=seed, t_star=sc["t_star"], params=sc["params"],
                 layout={k: v for k, v in sc["layout"].items() if k != "screen_z"}, checks=sc["checks"],
                 clips=clips, build_seconds=build_s, seconds=time.time() - t0)
    _write(record, lambda p: p.write_text(json.dumps(d)))
    return d


def run_main(out, counts=None, start_seed=0, processes=4, n_noscreen=N_NOSCREEN, log=print):
    """Accept, in seed order, the first counts[property] scenes. Resumable: rerun with the same
    arguments. manifest.json is written only when every property is complete. The result does not
    depend on the number of processes."""
    from collections import deque
    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context
    if start_seed < FIRST_PILOT_SEED:
        require_frozen()
    if not 1 <= processes <= 4:
        raise SystemExit("processes must be 1 to 4")
    out, counts = Path(out), dict(counts or MAIN_COUNTS)
    (out / "scenes").mkdir(parents=True, exist_ok=True)
    (out / "manifest.json").unlink(missing_ok=True)
    scenes, rejected, t0 = [], [], time.time()
    with ProcessPoolExecutor(processes, mp_context=get_context("spawn")) as pool:
        for prop in PROPERTIES:
            want, accepted, seed, running = counts.get(prop, 0), [], start_seed, deque()
            while len(accepted) < want:
                while len(running) < processes:
                    if start_seed < FIRST_PILOT_SEED <= seed:
                        raise SystemExit(f"{prop}: ran into the pilot seeds")
                    running.append(pool.submit(_render_scene, (str(out), prop, seed)))
                    seed += 1
                d = running.popleft().result()
                if "reason" in d:
                    rejected.append(dict(property=prop, seed=d["seed"], reason=d["reason"]))
                    log(f"{prop} {d['seed']} reject {d['reason']}")
                    if len([r for r in rejected if r["property"] == prop]) > 10 * want:
                        raise SystemExit(f"{prop}: too many rejections")
                else:
                    accepted.append(d)
                    log(f"{prop} {d['seed']} accept {len(accepted)}/{want} {d['seconds']:.1f}s")
            surplus = [f.result() for f in running]      # rendered past the last one needed
            for rank, d in enumerate([*accepted, *surplus]):
                if "reason" in d:
                    continue
                drop = [n for n, c in d["clips"].items()
                        if rank >= want or (c["version"] == "noscreen" and rank >= n_noscreen)]
                if rank < min(want, n_noscreen):
                    lost = [n for n in d["clips"] if not (out / f"{n}.npz").exists()]
                    if lost:
                        raise SystemExit(f"clips missing, delete scenes/{prop}_{d['seed']}.json: {lost[:3]}")
                for n in drop:
                    (out / f"{n}.npz").unlink(missing_ok=True)
                if rank >= want:
                    (out / "scenes" / f"{prop}_{d['seed']}.json").unlink()
                else:
                    d["clips"] = {n: c for n, c in d["clips"].items() if n not in drop}
            scenes += accepted
    _write(out / "manifest.json", lambda p: p.write_text(json.dumps(
        dict(scenes=scenes, rejected=rejected, start_seed=start_seed, counts=counts), indent=1)))
    log(f"done: {len(scenes)} scenes, {sum(len(s['clips']) for s in scenes)} clips, "
        f"{len(rejected)} rejected, {time.time() - t0:.0f}s")


def main_set(args):
    require_frozen()
    run_main(args.out, processes=args.processes)


def merge(args):
    scenes, rejected = [], []
    for prop in PROPERTIES:
        part = OUT / f"manifest_{prop}.json"
        d = json.loads(part.read_text())
        scenes += d["accepted"]
        rejected += d["rejected"]
    (OUT / "manifest.json").write_text(json.dumps(dict(scenes=scenes, rejected=rejected), indent=1))
    for prop in PROPERTIES:
        s = [x for x in scenes if x["property"] == prop]
        r = [x["reason"] for x in rejected if x["property"] == prop]
        print(prop, "accepted", len(s), "rejected", len(r), {k: r.count(k) for k in sorted(set(r))})
        for v in SCREENED:
            n = [x["checks"]["informative_windows"][v] for x in s]
            line = f"  {v} informative windows: min {min(n)} median {np.median(n)} max {max(n)}"
            if prop == "permanence":
                e = [x["checks"]["empty_place_windows"][v] for x in s]
                line += f"; with empty place seen: min {min(e)} max {max(e)}"
            print(line)
        sh = [x["checks"]["shift"]["pixels_at_lookat"] for x in s]
        print(f"  shift: {min(sh):.2f} / {np.mean(sh):.2f} / {max(sh):.2f} px (min/mean/max)")
        for k in ("P", "H", "R"):
            v = [x["checks"]["ideal"][k] for x in s]
            print(f"  ideal {k}: min {min(v):.4g} mean {np.mean(v):.4g} max {max(v):.4g}")
        print("  overlap px (max):", {k: max(x["checks"]["context_outcome_overlap_px"][k] for x in s)
                                      for k in s[0]["checks"]["context_outcome_overlap_px"]},
              " ball px:", min(min(v[0] for v in x["checks"]["ball_px"].values()) for x in s),
              max(max(v[1] for v in x["checks"]["ball_px"].values()) for x in s))
        print("  t*:", sorted(x["t_star"] for x in s))


def load_manifest():
    return json.loads((OUT / "manifest.json").read_text())


def _score(path):
    """Per clip: B1 and B2 (17 windows x 5 context lengths) and B2 as exact integer pixel sums."""
    from vjepa_study.amend import to_model_res
    from vjepa_study.analysis.baselines import b1_windows, b2_windows
    cv2.setNumThreads(1)
    with np.load(path) as z:
        f = to_model_res(z["frames"][::2][:48])          # 48 sampled frames -> 17 windows
    b1, b2 = b1_windows(f), b2_windows(f)
    assert b1.shape == b2.shape == (17, 5), b2.shape
    u = np.rint(f * 255).astype(np.uint8)
    cache = {}

    def sad(p, q):
        if (p, q) not in cache:
            cache[p, q] = int(cv2.absdiff(u[p], u[q]).sum(dtype=np.int64))
        return cache[p, q]

    exact = np.array([[sum(sad(p, w * 2 + c - 1) for p in range(w * 2 + c, w * 2 + 16))
                       for c in (2, 4, 6, 8, 10)] for w in range(17)], np.int64)
    return b1, b2, exact


def baselines(args):
    from multiprocessing import Pool
    scenes = load_manifest()["scenes"]
    names = [n for s in scenes for n in s["clips"]]
    with Pool(4) as pool:
        S = dict(zip(names, pool.map(_score, [OUT / f"{n}.npz" for n in names])))
    rows, residual = [], {}
    for prop in PROPERTIES:
        sel = [x for x in scenes if x["property"] == prop]
        for v in SCREENED:          # fixed-C copy residual: impossible minus possible, per window and C
            f_max, i_max = np.zeros(5), np.zeros(5, np.int64)
            for s in sel:
                g = lambda c, o, i: S[stem(prop, s["seed"], c, o, v)][i]
                for i, acc in ((1, f_max), (2, i_max)):
                    a2, b1_, a1, b2_ = (g(*k, i).astype(np.float64 if i == 1 else np.int64)
                                        for k in (("A", 2), ("B", 1), ("A", 1), ("B", 2)))
                    np.maximum(acc, np.abs((a2 + b1_) - (a1 + b2_)).max(axis=0), out=acc)
            residual[f"{prop}_{v}"] = dict(float_b2_per_C=f_max.tolist(), integer_sum_per_C=i_max.tolist())
    (OUT / "baselines.json").write_text(json.dumps(dict(fixed_c_residual=residual), indent=1))
    for k, v in residual.items():
        print(k, "max |residual| float", max(v["float_b2_per_C"]), "integer", max(v["integer_sum_per_C"]))


VERSION_LABEL = dict(cam1="camera 1", cam2="camera 2", cut="CAMERA CUT", shift="SMALL SHIFT",
                     noscreen="no screen")


def sheet(args):
    """One PNG per property: the 18 clips of its first scene."""
    scenes = load_manifest()["scenes"]
    cell, label_w = 232, 200
    font = cv2.FONT_HERSHEY_SIMPLEX
    for prop in PROPERTIES:
        s = next(x for x in scenes if x["property"] == prop)
        t, keys = s["t_star"], s["checks"]["key_frames"]
        later = keys.get("falling", t + 9)
        times = [0, keys["ball_before"], t - 1, t, later, t + 18, 90]
        width = label_w + cell * len(times)
        head = np.full((52, width, 3), 30, np.uint8)
        cv2.putText(head, f"{prop.upper()}  seed {s['seed']}  t* = {t}", (6, 20), font, .65, (255, 255, 255), 1, cv2.LINE_AA)
        for i, tt in enumerate(times):
            txt = f"t={tt}" + (" (t*-1)" if tt == t - 1 else " (t*)" if tt == t else "")
            cv2.putText(head, txt, (label_w + i * cell + 6, 43), font, .55, (255, 255, 255), 1, cv2.LINE_AA)
        rows = [head]
        for name, c in s["clips"].items():
            with np.load(OUT / f"{name}.npz") as z:
                fr = z["frames"]
            lab = np.full((cell, label_w, 3), 255, np.uint8)
            col = (0, 120, 0) if c["is_possible"] else (200, 0, 0)
            cv2.putText(lab, "POSSIBLE" if c["is_possible"] else "IMPOSSIBLE", (8, 90), font, .8, col, 2, cv2.LINE_AA)
            cv2.putText(lab, VERSION_LABEL[c["version"]], (8, 125), font, .6, (0, 0, 0),
                        1 if c["version"].startswith("cam") else 2, cv2.LINE_AA)
            cv2.putText(lab, f"context {c['context']} -> outcome {c['outcome']}", (8, 158), font, .48, (60, 60, 60), 1, cv2.LINE_AA)
            tiles = [cv2.resize(fr[tt], (cell, cell), interpolation=cv2.INTER_AREA) for tt in times]
            row = np.concatenate([lab] + tiles, axis=1)
            row[-3:] = 0
            row[:, label_w + 3 * cell - 2: label_w + 3 * cell + 2] = (255, 0, 0)
            rows.append(row)
        img = np.concatenate(rows)
        cv2.imwrite(str(OUT / f"contact_sheet_{prop}.png"), img[..., ::-1])
        print(prop, img.shape)


CAPTIONS = {                      # (context, outcome) -> what a viewer sees
    "permanence": {("A", 1): "ball goes in, ball comes out", ("A", 2): "ball goes in and never comes out",
                   ("B", 1): "no ball goes in, yet one comes out", ("B", 2): "no ball goes in, none comes out"},
    "solidity": {("A", 1): "the wall turns the ball aside", ("A", 2): "ball goes through the wall",
                 ("B", 1): "ball turns where there is no wall", ("B", 2): "no wall: ball rolls straight on"},
    "support": {("A", 1): "track is whole: ball crosses", ("A", 2): "ball falls through a whole track",
                ("B", 1): "ball crosses a gap in the track", ("B", 2): "track has a gap: ball falls"},
}


def preview(args):
    """One MP4 per property: the 4 camera-1 clips of its first scene, half speed, 3 loops."""
    import shutil
    import subprocess
    from physcut.render import project
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg not found")
    scenes = load_manifest()["scenes"]
    size, bar, gap = 448, 64, 8
    font = cv2.FONT_HERSHEY_SIMPLEX
    for prop in PROPERTIES:
        s = next(x for x in scenes if x["property"] == prop)
        lay, sc = s["layout"], s["layout"]["screen"]
        u, v = project(lay["cam1"], [[sc["cx"], sc["y"], sc["down_z"]]])[0]
        centre = (int((u + 1) / 2 * size), int((1 - v) / 2 * size))
        tiles = []
        for ctx, o in (("A", 1), ("A", 2), ("B", 1), ("B", 2)):
            with np.load(OUT / f"{stem(prop, s['seed'], ctx, o, "cam1")}.npz") as z:
                fr, possible = z["frames"], bool(z["is_possible"])
            head = np.full((bar, size, 3), 255, np.uint8)
            cv2.putText(head, "POSSIBLE" if possible else "IMPOSSIBLE", (10, 27), font, .85,
                        (0, 120, 0) if possible else (200, 0, 0), 2, cv2.LINE_AA)
            cv2.putText(head, CAPTIONS[prop][ctx, o], (10, 53), font, .62, (0, 0, 0), 1, cv2.LINE_AA)
            clip = []
            for t, f in enumerate(fr):
                img = cv2.resize(f, (size, size), interpolation=cv2.INTER_CUBIC)
                if t >= lay["down"]:
                    (w, h), _ = cv2.getTextSize("screen", font, .7, 2)
                    cv2.putText(img, "screen", (centre[0] - w // 2, centre[1] + h // 2), font, .7,
                                (255, 255, 255), 2, cv2.LINE_AA)
                clip.append(np.concatenate([head, img]))
            tiles.append(np.stack(clip))
        sep_v = np.zeros((100, size + bar, gap, 3), np.uint8)
        top, bottom = (np.concatenate([tiles[i], sep_v, tiles[i + 1]], axis=2) for i in (0, 2))
        video = np.concatenate([top, np.zeros((100, gap, top.shape[2], 3), np.uint8), bottom], axis=1)
        h, w = video.shape[1:3]
        path = OUT / f"preview_{prop}.mp4"
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
               "-r", "12.5", "-i", "-", "-c:v", "libx264", "-threads", "4", "-pix_fmt", "yuv420p", "-crf", "20",
               "-movflags", "+faststart", str(path)]
        subprocess.run(cmd, input=np.concatenate([video] * 3).tobytes(), check=True)
        print(path, w, h)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gen")
    g.add_argument("--property", choices=PROPERTIES, required=True)
    g.add_argument("--n", type=int, default=10)
    g.add_argument("--start-seed", type=int, default=FIRST_PILOT_SEED)
    g.add_argument("--out", help="default data/physcut/pilot")
    sub.add_parser("merge").add_argument("--out")
    sub.add_parser("baselines")
    sub.add_parser("sheet")
    sub.add_parser("preview")
    m = sub.add_parser("main")
    m.add_argument("--out", default=str(MAIN_OUT))
    m.add_argument("--processes", type=int, default=4)
    a = ap.parse_args()
    if a.cmd in ("gen", "merge") and a.out:
        OUT = Path(a.out).resolve()
    dict(main=main_set, gen=gen, merge=merge, baselines=baselines, sheet=sheet, preview=preview)[a.cmd](a)
