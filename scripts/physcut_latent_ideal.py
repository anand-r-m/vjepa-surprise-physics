#!/usr/bin/env python
"""Latent ideal predictor (EXPLORATORY): P_ideal, H_ideal, R_ideal and Share, as fixed in
notes/PHYSCUT_LATENT_IDEAL.md before the run.

  physcut_latent_ideal.py [--raw results/raw] [--out results/analysis/physcut_latent_ideal.json]

d() comes from results/raw/physcut_latent_ideal_{m1,m2}; the model's P(cam1) and H from the main runs, on the
same scenes. Scenes are resampled within a property (10,000 times, seed 0), the same scenes for every quantity;
the resamples are those of scripts/physcut_analysis.py. Pooled = mean of solidity and support."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src"), str(ROOT / "kaggle" / "physcut"), str(ROOT / "kaggle" / "latent_ideal")]
import latent_ideal_lib as lib  # noqa: E402
import physcut_analysis as A  # noqa: E402

KERNEL = dict(M1="m1", M1H="m1", M2="m2")
MAIN = dict(M1="m1", M1H="m1", M2="m2")
PAIRS_EXPECTED = lib.PAIR_NAMES


def load_latent(path, manifest):
    """[scene dict] after the checks: finite, hashes as in the manifest, a prefix of the fixed scene order."""
    with np.load(path, allow_pickle=False) as z:
        z = {k: z[k] for k in z.files}
    order = lib.scene_order(manifest["scenes"])
    n = len(z["order"])
    if list(z["order"]) != list(range(n)):
        raise A.Stop(f"{path}: scenes are not a prefix of the fixed order")
    if tuple(z["pairs"]) != PAIRS_EXPECTED or tuple(z["clips"]) != lib.CLIPS or tuple(z["context_lengths"]) != A.CONTEXTS:
        raise A.Stop(f"{path}: pairs, clips or context lengths differ")
    if z["d"].shape != (n, 4, A.N_WINDOWS, len(A.CONTEXTS)) or not np.isfinite(z["d"]).all():
        raise A.Stop(f"{path}: bad shape or non-finite d")
    out = []
    for i, s in enumerate(order[:n]):
        if (z["property"][i], z["seed"][i], z["t_star"][i]) != (s["property"], s["seed"], s["t_star"]):
            raise A.Stop(f"{path}: scene {i} is not {s['property']}/{s['seed']}")
        if [str(h) for h in z["frame_hash"][i]] != [s["clips"][c]["frame_hash"] for c in lib.CLIPS]:
            raise A.Stop(f"{path}: hash mismatch in {s['property']}/{s['seed']}")
        P, H = lib.ideal_values(z["d"][i], {k: z[f"mask_{k}"][i] for k in ("P_A", "P_B", "H")})
        out.append(dict(scene=s, P_ideal=P, H_ideal=H, pixel_P=float(z["pixel_P"][i]), pixel_H=float(z["pixel_H"][i])))
    return out


QUANT = ("P_ideal", "H_ideal", "P_model", "H_model")
RATIOS = dict(R_ideal=("P_ideal", "H_ideal"), R_model=("P_model", "H_model"), Share=("P_model", "P_ideal"))


def block(rows, props, n_boot):
    """Estimates and 95% intervals, averaged over props. Ratios are ratios of the property means."""
    point, boot = {}, {}
    for prop in props:
        r = [x for x in rows if x["scene"]["property"] == prop]
        v = {q: np.array([x[q] for x in r]) for q in QUANT}
        idx = np.random.default_rng([A.BOOT_SEED, A.PROPERTIES.index(prop)]).integers(0, len(r), (n_boot, len(r)))
        mean = {q: a.mean() for q, a in v.items()}
        res = {q: a[idx].mean(axis=1) for q, a in v.items()}
        for q in QUANT:
            point.setdefault(q, []).append(mean[q]); boot.setdefault(q, []).append(res[q])
        for k, (a, b) in RATIOS.items():
            point.setdefault(k, []).append(mean[a] / mean[b]); boot.setdefault(k, []).append(res[a] / res[b])
    out = {}
    for k in point:
        lo, hi = np.percentile(np.mean(boot[k], axis=0), [2.5, 97.5])
        out[k] = dict(estimate=float(np.mean(point[k])), ci95=[float(lo), float(hi)])
    out["n"] = {p: sum(x["scene"]["property"] == p for x in rows) for p in props}
    if out["R_ideal"]["ci95"][0] > out["R_model"]["ci95"][1]:
        out["reading"] = "R_ideal clearly above the model's R (intervals do not overlap)"
    elif out["R_ideal"]["ci95"][1] < out["R_model"]["ci95"][0]:
        out["reading"] = "R_ideal below the model's R (intervals do not overlap; not foreseen in the note)"
    else:
        out["reading"] = "R_ideal overlaps the model's R"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=str(ROOT / "results" / "raw"))
    ap.add_argument("--out", default=str(ROOT / "results" / "analysis" / "physcut_latent_ideal.json"))
    ap.add_argument("--n-boot", type=int, default=A.N_BOOT)
    a = ap.parse_args()
    raw = Path(a.raw)
    man = json.loads((ROOT / "kaggle" / "datasets" / "physcut-main" / "manifest.json").read_text())
    res = dict(label="EXPLORATORY", definition="notes/PHYSCUT_LATENT_IDEAL.md", n_boot=a.n_boot, models={})
    for m, k in KERNEL.items():
        hits = list((raw / f"physcut_latent_ideal_{k}").rglob(f"LATENT_IDEAL_{m}/latent_ideal.npz"))
        if len(hits) != 1:
            raise A.Stop(f"{m}: {len(hits)} latent_ideal.npz files")
        rows = load_latent(hits[0], man)
        run_id = f"MAIN_{m}_physcut_s1"
        files = [raw / f"physcut_main_{MAIN[m]}_{m}_h{h}" / "results" / f"{run_id}_h{h}" / "surprise.npz" for h in (1, 2)]
        S = A.load_grids(files, man, ("S",))
        for r in rows:
            e = A.scene_effects(S, r["scene"])
            r["P_model"], r["H_model"] = e["P_cam1"], e["H"]
        blocks = {p: block(rows, [p], a.n_boot) for p in A.PROPERTIES}
        blocks["pooled"] = block(rows, list(A.POOLED), a.n_boot)
        res["models"][m] = dict(
            blocks=blocks, files=[str(p.relative_to(raw)) for p in [hits[0], *files]],
            pixel_ideal_max_rel_dev_from_manifest=max(abs(r[f"pixel_{q}"] / r["scene"]["ideal"][q] - 1)
                                                      for r in rows for q in "PH"),
            per_scene=[dict(scene=f"{r['scene']['property']}/{r['scene']['seed']}", **{q: r[q] for q in QUANT}) for r in rows])
        for name, b in blocks.items():
            f = lambda q, s=1: f"{b[q]['estimate']*s:.3f} [{b[q]['ci95'][0]*s:.3f}, {b[q]['ci95'][1]*s:.3f}]"
            print(f"{m:4s} {name:10s} n={sum(b['n'].values())} P_ideal(e-3) {f('P_ideal', 1e3)}  H_ideal(e-3) {f('H_ideal', 1e3)}  "
                  f"R_ideal {f('R_ideal')}  R_model {f('R_model')}  Share {f('Share')} | {b['reading']}")
    Path(a.out).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
