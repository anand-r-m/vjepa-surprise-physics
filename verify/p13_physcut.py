#!/usr/bin/env python
"""Independent PhysCut analysis, written from docs/PREREGISTRATION_PHYSCUT.md only.

    .venv/bin/python verify/p13_physcut.py --set pilot
    .venv/bin/python verify/p13_physcut.py --set main

Readings of points the pre-registration leaves open are listed in AMBIGUITIES (also written to the JSON)."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
NBOOT, ALPHA, TIE, SEED = 10_000, 0.05, 1e-6, 0
PROPS = ("solidity", "support", "permanence")
POOL = ("solidity", "support")
VERSIONS = ("cam1", "cam2", "cut", "shift", "noscreen")
SCREENED = ("cam1", "cam2", "cut", "shift")
SCORES = ("primary", "minC", "windows")
MODELS = ("M1", "M1H", "M2")                 # confirmatory
RUN_MODELS = ("M1", "M1H", "M0r", "M2")
EXPECT = dict(pilot=dict(scenes=(10, 10, 10), noscreen=120), main=dict(scenes=(100, 100, 50), noscreen=360))
POSSIBLE, IMPOSSIBLE = ("A1", "B2"), ("A2", "B1")

AMBIGUITIES = [
    "Bootstrap seed not fixed: seed 0, numpy default_rng; one index matrix per property shared by every quantity (paired).",
    "'P(0) > 0 (Holm)': two-sided p of the pooled P(0); passing needs Holm rejection and a positive estimate.",
    "H2 test statistic: pooled mean H - mean P(cam1) (the literal 'H > P(cam1)'); pooled R - 1 (mean of per-property ratios) is shown beside it.",
    "H3 test statistic: pooled P(0) - P(1).",
    "Holm family: all 9 p values are computed and enter Holm; gating (H2, H3 read only after H1) is applied afterwards. A missing run counts p = 1. The alternative (p = 1 for gated-off tests) is also reported.",
    "Window rule (secondary b): a window counts for a version if the manifest lists (window, C) for any C; the scene's set is the intersection over cam1, cam2 and cut, and is applied to every version including shift and noscreen. All 5 C are averaged.",
    "Secondary (a): minimum over C per window, then mean over windows.",
    "K 'windows that contain the join': first sampled native frame < t* <= last sampled native frame; score averaged over C first. For secondary (b), join windows are not intersected with the informative set.",
    "R fallback: P(cam1)/SD = mean / SD (ddof 1) of per-scene P(cam1) within property, recomputed in each resample; used on both sides of a comparison in a property if either side's 95% interval of mean H is not entirely above 0.",
    "Pooled R when one property needs the fallback: R not reported pooled; pooled mean/SD given instead.",
    "Trained vs random: P(0)/SD(ddof 1) per property, averaged; 'not larger' = lower bound of the 95% interval of (trained - random) is <= 0. Read for each confirmatory model against the ViT-L random-weight run.",
    "Stop checks: 'interpretation stopped' is flagged; the H verdicts are still printed next to the flag.",
    "'Scores above' in the cut share is strict (>), with no tie tolerance.",
    "4-clip accuracy pooled = mean of the solidity and support shares.",
    "Frame difference and copy-last-frame values are taken from the M1 run and compared with the M2 run's (M1H and M0r store none). Encoder change is reported for M1 and M2 only.",
    "No-screen gate uses the primary score; 'above 0' = lower bound of the 95% interval of pooled P > 0.",
]


def need(cond, msg):
    if not cond:
        raise SystemExit("STOP: " + msg)


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ------------------------------------------------------------------ loading
def run_dirs(args, model):
    base = Path(args.runs_root or ROOT / "results" / "raw")
    if args.set == "pilot":
        group = "m2" if model == "M2" else "m1"
        return [base / f"physcut_pilot_{group}" / "results" / f"PILOT_{model}_physcut_s1"]
    group = "m2" if model == "M2" else "m1"
    out = []
    for half in (1, 2):
        run = f"MAIN_{model}_physcut_s1_h{half}"
        hits = sorted(base.glob(f"physcut_main_*/results/{run}"))
        need(len(hits) <= 1, f"{run} found in several places: {hits}")
        out.append(hits[0] if hits else base / f"physcut_main_{group}_{model}_h{half}" / "results" / run)
    return out


def check_present(args):
    """Before any array is opened: every run directory must be complete."""
    missing = []
    for m in RUN_MODELS:
        for d in run_dirs(args, m):
            files = ["surprise.npz", "meta.json"] + (["latent_copy.npz"] if m in MODELS else [])
            bad = [f for f in files if not (d / f).is_file()]
            if not bad and json.loads((d / "meta.json").read_text()).get("status") != "done":
                bad = ["status != done"]
            if bad:
                missing.append(f"{d.name}: {bad}")
    n = 4 if args.set == "pilot" else 8
    need(not missing, f"not all {n} runs are present and done:\n  " + "\n  ".join(missing))


def load_parts(paths, keys):
    ids, hashes, arrs = [], [], {k: [] for k in keys}
    for p in paths:
        with np.load(p) as z:
            ids += [str(x) for x in z["video_ids"]]
            hashes += [str(x) for x in z["video_hash"]]
            for k in keys:
                arrs[k].append(np.asarray(z[k], np.float64))
            if "context_lengths" in z.files:
                need(list(z["context_lengths"]) == [2, 4, 6, 8, 10], f"{p}: unexpected context lengths")
    need(len(ids) == len(set(ids)), f"clip appears more than once across {[str(p) for p in paths]}")
    arrs = {k: np.concatenate(v) for k, v in arrs.items()}
    return {i: n for n, i in enumerate(ids)}, hashes, arrs


class Source:
    """One (clips x 17 x 5) score array addressed by clip id."""
    def __init__(self, index, arr):
        self.index, self.arr = index, arr

    def get(self, cid):
        n = self.index.get(cid)
        return None if n is None else self.arr[n]


# ------------------------------------------------------------------ per-scene effects
def join_windows(t_star):
    return [w for w in range(17) if 4 * w < t_star <= 4 * w + 30]


def informative_set(scene):
    info = scene["checks"]["informative"]
    return sorted(set.intersection(*[{w for w, _ in info[v]} for v in ("cam1", "cam2", "cut")]))


def scalar(S, score, windows):
    if score == "primary":
        return S.mean(1).mean()
    if score == "minC":
        return S.min(1).mean()
    return S.mean(1)[windows].mean()


def clip_values(src, scene, score, windows=None):
    """{(clip, version): score} for every clip the source holds."""
    stem = f"{scene['property']}_{scene['seed']}"
    ws = informative_set(scene) if windows is None else windows
    out = {}
    for v in VERSIONS:
        for c in POSSIBLE + IMPOSSIBLE:
            S = src.get(f"{stem}_{c}_{v}")
            if S is not None:
                out[c, v] = scalar(S, score, ws)
    return out


def scene_effects(src, scene, score, join_in_set=False):
    x = clip_values(src, scene, score)
    e = {}
    for v, name in (("cam1", "P_cam1"), ("cam2", "P_cam2"), ("cut", "P1"), ("noscreen", "P_noscreen")):
        if all((c, v) in x for c in POSSIBLE + IMPOSSIBLE):
            e[name] = (x["A2", v] + x["B1", v] - x["A1", v] - x["B2", v]) / 2
    if "P_cam1" in e and "P_cam2" in e:
        e["P0"] = (e["P_cam1"] + e["P_cam2"]) / 2
    if all((c, v) in x for c in POSSIBLE for v in ("shift", "cam1")):
        e["H"] = np.mean([x[c, "shift"] - x[c, "cam1"] for c in POSSIBLE])
    # K restricted to join windows
    ws = join_windows(scene["t_star"])
    if join_in_set:                          # other reading of K under secondary (b)
        ws = [w for w in ws if w in informative_set(scene)]
    need(ws, f"no window contains the join: {scene['property']} {scene['seed']}")
    stem = f"{scene['property']}_{scene['seed']}"
    k = []
    for c in POSSIBLE:
        S = {v: src.get(f"{stem}_{c}_{v}") for v in ("cut", "cam1", "cam2")}
        if any(a is None for a in S.values()):
            break
        f = (lambda a: a.min(1)[ws].mean()) if score == "minC" else (lambda a: a.mean(1)[ws].mean())
        k.append(f(S["cut"]) - (f(S["cam1"]) + f(S["cam2"])) / 2)
    if len(k) == 2:
        e["K"] = np.mean(k)
    # possible clip with a cut above impossible camera-1 clip with the same outcome
    pairs = ((("A1", "cut"), ("B1", "cam1")), (("B2", "cut"), ("A2", "cam1")))
    if all(a in x and b in x for a, b in pairs):
        e["cut_above"] = np.mean([float(x[a] > x[b]) for a, b in pairs])
    return e


def effects(src, scenes, score, join_in_set=False):
    """{effect: {property: per-scene vector}}; an effect is kept only if every scene has it."""
    out = {}
    for prop in PROPS:
        rows = [scene_effects(src, s, score, join_in_set) for s in scenes[prop]]
        keys = set().union(*rows)
        for k in keys:
            have = [k in r for r in rows]
            if k == "P_noscreen":             # sensitivity set: only the first scenes by seed have it
                first = [True] * sum(have) + [False] * (len(have) - sum(have))
                need(have == first, f"no-screen clips in {prop} are not the first {sum(have)} scenes by seed")
                out.setdefault(k, {})[prop] = np.array([r[k] for r in rows if k in r])
                continue
            need(all(have), f"missing clips: effect {k} in {prop} only for {sum(have)}/{len(rows)} scenes")
            out.setdefault(k, {})[prop] = np.array([r[k] for r in rows])
    return out


# ------------------------------------------------------------------ statistics
class Boot:
    def __init__(self, n_by_prop):
        rng = np.random.default_rng(SEED)
        self.idx = {(p, n): rng.integers(0, n, (NBOOT, n)) for p, n in n_by_prop.items()}

    def samples(self, x, prop):
        key = (prop, len(x))
        if key not in self.idx:              # a subset of the scenes (no-screen set)
            rng = np.random.default_rng([SEED, PROPS.index(prop), len(x)])
            self.idx[key] = rng.integers(0, len(x), (NBOOT, len(x)))
        return x[self.idx[key]]

    def mean(self, x, prop):
        return self.samples(x, prop).mean(1)

    def snr(self, x, prop):
        s = self.samples(x, prop)
        with np.errstate(divide="ignore", invalid="ignore"):
            return s.mean(1) / s.std(1, ddof=1)


def ci(b):
    return [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))]


def pval(b):
    return float(min(1.0, 2 * min((1 + np.sum(b <= 0)) / (NBOOT + 1), (1 + np.sum(b >= 0)) / (NBOOT + 1))))


def stat(est, b, p=True):
    d = dict(est=float(est), ci=ci(b))
    if p:
        d["p"] = pval(b)
    return d


def acc(x):
    return float(np.mean(np.where(np.abs(x) <= TIE, 0.5, (x > 0).astype(float))))


def pooled_boot(eff, boot):
    return sum(boot.mean(eff[p], p) for p in POOL) / 2


def pooled_est(eff):
    return float(sum(eff[p].mean() for p in POOL) / 2)


def snr(x):
    with np.errstate(divide="ignore", invalid="ignore"):
        return float(x.mean() / x.std(ddof=1))


def h_positive(e, boot, prop):
    return ci(boot.mean(e["H"][prop], prop))[0] > 0


def ratio(e, boot, prop, use_sd):
    """(estimate, bootstrap) of R, or of mean P(cam1)/SD."""
    P = e["P_cam1"][prop]
    if use_sd:
        return snr(P), boot.snr(P, prop)
    H = e["H"][prop]
    return float(P.mean() / H.mean()), boot.mean(P, prop) / boot.mean(H, prop)


def summarise(e, boot):
    out = {}
    for k, per in e.items():
        row = {}
        for prop in PROPS:
            x = per[prop]
            row[prop] = dict(stat(x.mean(), boot.mean(x, prop), p=k != "cut_above"), n=len(x))
            if k.startswith("P"):
                row[prop]["acc4"] = acc(x)
        row["pooled"] = stat(pooled_est(per), pooled_boot(per, boot), p=k != "cut_above")
        if k.startswith("P"):
            row["pooled"]["acc4"] = float(np.mean([row[p]["acc4"] for p in POOL]))
        out[k] = row
    if "P_cam1" in e and "H" in e:
        R, parts = {}, {}
        for prop in PROPS:
            fallback = not h_positive(e, boot, prop)
            est, b = ratio(e, boot, prop, fallback)
            R[prop] = dict(stat(est, b, p=False), measure="P_cam1/SD" if fallback else "R")
            parts[prop] = (est, b, fallback)
        any_fb = any(parts[p][2] for p in POOL)
        if any_fb:
            parts = {p: (*ratio(e, boot, p, True), True) for p in POOL}
        R["pooled"] = dict(stat(np.mean([parts[p][0] for p in POOL]), sum(parts[p][1] for p in POOL) / 2, p=False),
                           measure="P_cam1/SD" if any_fb else "R")
        out["R"] = R
    return out


def holm(ps):
    order = sorted(ps, key=lambda k: ps[k])
    adj, run = {}, 0.0
    for i, k in enumerate(order):
        run = max(run, min(1.0, (len(ps) - i) * ps[k]))
        adj[k] = run
    return adj


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=("pilot", "main"), required=True)
    ap.add_argument("--runs-root", help="override results/raw (testing)")
    ap.add_argument("--data", help="override data/physcut/<set>")
    ap.add_argument("--packed", help="override kaggle/datasets/physcut-<set>/manifest.json")
    ap.add_argument("--out", help="override verify/p13_physcut_<set>.json")
    args = ap.parse_args()
    data = Path(args.data or ROOT / "data" / "physcut" / args.set)
    packed_path = Path(args.packed or ROOT / "kaggle" / "datasets" / f"physcut-{args.set}" / "manifest.json")
    out_path = Path(args.out or ROOT / "verify" / f"p13_physcut_{args.set}.json")

    check_present(args)
    man = json.loads((data / "manifest.json").read_text())
    scenes = {p: sorted((s for s in man["scenes"] if s["property"] == p), key=lambda s: s["seed"]) for p in PROPS}
    want_n = EXPECT[args.set]["scenes"]
    need(tuple(len(scenes[p]) for p in PROPS) == want_n, f"scene counts {[len(scenes[p]) for p in PROPS]} != {want_n}")

    # manifest hashes: run frame hash <-> packed manifest, packed sha256 <-> source manifest
    packed = json.loads(packed_path.read_text())
    need(packed["source_manifest_sha256"] == sha_file(data / "manifest.json"), "packed manifest was built from another source manifest")
    fhash, expected = {}, set()
    src_clips = {k: v for s in man["scenes"] for k, v in s["clips"].items()}
    for s in packed["scenes"]:
        for n, c in s["clips"].items():
            cid = f"{s['property']}_{s['seed']}_{n}"
            need(src_clips.get(cid, {}).get("sha256") == c["sha256"], f"sha256 mismatch for {cid}")
            fhash[cid] = c["frame_hash"]
    expected = set(src_clips)
    need(expected == set(fhash), "packed and source manifests list different clips")
    n_noscreen = sum(k.endswith("_noscreen") for k in expected)
    need(n_noscreen == EXPECT[args.set]["noscreen"], f"no-screen clip count {n_noscreen}")
    clips_of = lambda vs: {c for c in expected if c.rsplit("_", 1)[1] in vs}

    nan_found, n_clips = [], {}

    def checked(name, paths, keys, want):
        index, hashes, arrs = load_parts(paths, keys)
        ids = set(index)
        need(ids == want, f"{name}: missing {len(want - ids)} clips (e.g. {sorted(want - ids)[:3]}), "
                          f"unexpected {len(ids - want)} (e.g. {sorted(ids - want)[:3]})")
        bad = [i for i, n in index.items() if hashes[n] != fhash[i]]
        need(not bad, f"{name}: hash mismatch with the manifest for {len(bad)} clips, e.g. {bad[:3]}")
        for k, a in arrs.items():
            need(a.shape[1:] == (17, 5), f"{name}:{k} shape {a.shape}")
            if not np.isfinite(a).all():
                nan_found.append(f"{name}:{k}")
        n_clips[name] = len(ids)
        return index, arrs

    sources, extra_b = {}, {}
    for m in RUN_MODELS:
        dirs = run_dirs(args, m)
        want = clips_of(("cam1", "cam2")) if (args.set == "main" and m == "M0r") else expected
        index, arrs = checked(m, [d / "surprise.npz" for d in dirs], ("S", "B1", "B2", "B3") if m in ("M1", "M2") else ("S",), want)
        sources[m] = Source(index, arrs["S"])
        extra_b[m] = (index, arrs)
        if m in MODELS:
            want = clips_of(("cam1", "shift")) if args.set == "main" else expected
            index, arrs = checked(f"latent_{m}", [d / "latent_copy.npz" for d in dirs], ("S",), want)
            sources[f"latent_{m}"] = Source(index, arrs["S"])
    cpu_index, cpu = checked("cpu_controls", [data / "cpu_controls.npz"], ("NN", "CV"), expected)
    sources["nearest_patch"] = Source(cpu_index, cpu["NN"])
    sources["const_velocity"] = Source(cpu_index, cpu["CV"])
    i1, a1 = extra_b["M1"]
    sources["frame_diff"] = Source(i1, a1["B1"])
    sources["copy_last"] = Source(i1, a1["B2"])
    for m in ("M1", "M2"):
        sources[f"encoder_change_{m}"] = Source(extra_b[m][0], extra_b[m][1]["B3"])
    b_agree = {}
    for m in ("M2",):                    # M1H and M0r runs store no pixel baselines
        im, am = extra_b[m]
        for k in ("B1", "B2"):
            b_agree[f"{m}:{k}"] = float(max(np.abs(am[k][n] - a1[k][i1[c]]).max() for c, n in im.items()))

    for p in PROPS:
        have = sum(any(n.endswith("_noscreen") for n in s["clips"]) for s in scenes[p])
        need(have == EXPECT[args.set]["noscreen"] // 12, f"{p}: {have} scenes have the no-screen set")
        need(all(informative_set(s) for s in scenes[p]), f"{p}: a scene has no window informative in all versions")

    boot = Boot({p: len(scenes[p]) for p in PROPS})
    E = {sc: {name: effects(src, scenes, sc) for name, src in sources.items()} for sc in SCORES}
    results = {sc: {name: summarise(e, boot) for name, e in E[sc].items()} for sc in SCORES}

    # ---- added after the comparison with the other analysis; the fields above are unchanged
    k_alt = {name: summarise({"K": effects(src, scenes, "windows", True)["K"]}, boot)["K"]
             for name, src in sources.items() if "K" in E["windows"][name]}

    # ---- stop checks
    stops = {"nan": nan_found, "clips_checked": n_clips, "missing_or_hash": "none (the script stops otherwise)",
             "B1_B2_max_abs_difference_from_M1_run": b_agree}
    copy = {}
    for m in ("M1", "M2"):
        im, am = extra_b[m]
        e = effects(Source(im, am["B2"]), scenes, "primary")
        copy[m] = {k: max(float(np.abs(v).max()) for v in e[k].values()) for k in ("P_cam1", "P_cam2", "P1")}
    stops["copy_last_max_abs_P"] = copy
    copy_bad = any(v > TIE for d in copy.values() for v in d.values())
    stops["copy_last_fails"] = copy_bad

    def sd_ratio(name):
        e = E["primary"][name]["P0"]
        return (float(np.mean([snr(e[p]) for p in POOL])), sum(boot.snr(e[p], p) for p in POOL) / 2)

    trained = {}
    r_est, r_b = sd_ratio("M0r")
    for m in MODELS:
        est, b = sd_ratio(m)
        d = stat(est - r_est, b - r_b, p=False)
        trained[m] = dict(trained=est, random=r_est, difference=d, attributable=bool(d["ci"][0] > 0))
    stops["trained_vs_random"] = trained

    # ---- hypotheses (primary score)
    prim = E["primary"]
    pvals, hyp = {}, {}
    for m in MODELS:
        e = prim[m]
        P0b = pooled_boot(e["P0"], boot)
        h1 = stat(pooled_est(e["P0"]), P0b)
        diff = {p: e["H"][p] - e["P_cam1"][p] for p in POOL}
        h2 = stat(pooled_est(diff), pooled_boot(diff, boot))
        d3 = {p: e["P0"][p] - e["P1"][p] for p in POOL}
        h3 = stat(pooled_est(d3), pooled_boot(d3, boot))
        credit = {}
        for ctl, name in (("const_velocity", "const_velocity"), ("nearest_patch", "nearest_patch"),
                          ("latent_copy", f"latent_{m}")):
            c = prim[name]
            credit[ctl] = {}
            for p in POOL:
                fb = not (h_positive(e, boot, p) and h_positive(c, boot, p))
                me, mb = ratio(e, boot, p, fb)
                ce, cb = ratio(c, boot, p, fb)
                d = stat(me - ce, mb - cb, p=False)
                credit[ctl][p] = dict(measure="P_cam1/SD" if fb else "R", model=me, control=ce, difference=d,
                                      passes=bool(d["ci"][0] > 0))
        credit_ok = all(v["passes"] for c in credit.values() for v in c.values())
        R = results["primary"][m]["R"]["pooled"]
        hyp[m] = dict(H1_P0=h1, credit=credit, credit_passes=credit_ok, H2_H_minus_Pcam1=h2, R_pooled=R,
                      H3_P0_minus_P1=h3)
        pvals[f"H1:{m}"], pvals[f"H2:{m}"], pvals[f"H3:{m}"] = h1["p"], h2["p"], h3["p"]
    adj = holm(pvals)
    ns = {m: results["primary"][m]["P_noscreen"]["pooled"] for m in MODELS}

    def passes_h1(m, a):
        return bool(a[f"H1:{m}"] <= ALPHA and hyp[m]["H1_P0"]["est"] > 0 and hyp[m]["credit_passes"])

    gated = dict(pvals)
    for m in MODELS:
        if not passes_h1(m, adj):
            gated[f"H2:{m}"] = gated[f"H3:{m}"] = 1.0
    adj_alt = holm(gated)
    adj_h3 = holm({k: (1.0 if k.startswith("H3:") and not passes_h1(k[3:], adj) else v) for k, v in pvals.items()})
    for m in MODELS:
        h = hyp[m]
        h1 = passes_h1(m, adj)
        h["p_holm"] = {k: adj[f"{k}:{m}"] for k in ("H1", "H2", "H3")}
        h["p_holm_if_gated_off_count_as_1"] = {k: adj_alt[f"{k}:{m}"] for k in ("H1", "H2", "H3")}
        h["P0_holm_positive"] = bool(adj[f"H1:{m}"] <= ALPHA and h["H1_P0"]["est"] > 0)
        h["p_holm_untested_H3_as_1"] = {k: adj_h3[f"{k}:{m}"] for k in ("H1", "H2", "H3")}
        h["H1"] = h1
        h["H2"] = bool(adj[f"H2:{m}"] <= ALPHA and h["H2_H_minus_Pcam1"]["est"] > 0) if h1 else "not interpreted (H1 false)"
        h["H3"] = bool(adj[f"H3:{m}"] <= ALPHA and h["H3_P0_minus_P1"]["est"] > 0) if h1 else "not testable (H1 false)"
        h["no_screen_gate_passes"] = bool(ns[m]["ci"][0] > 0)
        h["H1_false_interpretable"] = None if h1 else h["no_screen_gate_passes"]
        h["interpretation_stopped"] = bool(copy_bad or nan_found)
        h["attributable_to_training"] = trained[m]["attributable"]
    out = dict(set=args.set, nboot=NBOOT, seed=SEED, n_scenes={p: len(scenes[p]) for p in PROPS},
               inputs=dict(manifest_sha256=sha_file(data / "manifest.json"),
                           runs=[str(d) for m in RUN_MODELS for d in run_dirs(args, m)]),
               stop_checks=stops, hypotheses=hyp, holm_raw_p=pvals, results=results,
               K_windows_join_within_informative_set=k_alt,
               per_scene_primary={n: {k: {p: v.tolist() for p, v in per.items()} for k, per in e.items()}
                                  for n, e in prim.items()},
               ambiguities=AMBIGUITIES)
    out_path.write_text(json.dumps(out, indent=1))

    print(f"wrote {out_path}")
    print("clips:", n_clips, "\nNaN:", nan_found, "copy-last max|P|:", copy)
    for n, r in results["primary"].items():
        f = lambda k: f"{r[k]['pooled']['est']:+.3g}" if k in r else "  -  "
        print(f"{n:18s} P0={f('P0')} P1={f('P1')} H={f('H')} K={f('K')} noscr={f('P_noscreen')} "
              f"R={f('R')} {r.get('R', {}).get('pooled', {}).get('measure', '')}")
    for m in MODELS:
        h = hyp[m]
        print(m, "H1", h["H1"], "H2", h["H2"], "H3", h["H3"], "p", {k: round(v, 4) for k, v in h["p_holm"].items()},
              "credit", h["credit_passes"], "trained>random", trained[m]["attributable"],
              "noscreen", h["no_screen_gate_passes"])


if __name__ == "__main__":
    sys.exit(main())
