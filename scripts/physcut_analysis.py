#!/usr/bin/env python
"""PhysCut analysis, following docs/PREREGISTRATION_PHYSCUT.md (draft).

  physcut_analysis.py --runs DIR [--prefix PILOT] [--manifest PATH] [--cpu FILE.npz] [--out FILE.json]

DIR holds <prefix>_<model>_physcut_s1/surprise.npz (and latent_copy.npz), or the two halves of a run
in <prefix>_<model>_physcut_s1_h1 and _h2 (both required; every scene in exactly one). Without --runs only the
CPU controls are analysed. Choices made where the draft is silent are listed in notes/PHYSCUT.md."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PROPERTIES = ("permanence", "solidity", "support")
POOLED = ("solidity", "support")                 # permanence is reported apart: "object persistence"
CONFIRMATORY = ("M1", "M1H", "M2")
RANDOM = "M0r"
HYPOTHESES = dict(H1="P0", H2="H_minus_Pcam1", H3="P0_minus_P1")
CONTEXTS = (2, 4, 6, 8, 10)
SCREENED = ("cam1", "cam2", "cut")
N_BOOT, ALPHA, BOOT_SEED, COPY_LIMIT, N_WINDOWS = 10_000, 0.05, 0, 1e-6, 17
CONTROLS = {"B1": "frame_difference", "B2": "copy_last_frame", "B3": "encoder_change"}
CPU_CONTROLS = {"NN": "nearest_patch", "CV": "constant_velocity"}
QUANTITIES = ("P_cam1", "P_cam2", "P0", "P1", "P_noscreen", "H", "H_minus_Pcam1", "K", "K_minus_P0", "P0_minus_P1")


class Stop(RuntimeError):
    """NaN, missing clip or hash mismatch: nothing is interpreted."""


# ------------------------------------------------------------------ loading
def run_files(runs_dir, run_id, name):
    """[file] of a whole run, the two files of a split run, or [] if the run is absent. A lone half, or
    a whole run next to halves, stops the analysis."""
    whole = Path(runs_dir) / run_id / name
    halves = [Path(runs_dir) / f"{run_id}_h{h}" / name for h in (1, 2)]
    there = [p for p in halves if p.exists()]
    if not there:
        return [whole] if whole.exists() else []
    if whole.exists() or len(there) != 2:
        raise Stop(f"{run_id} {name}: need exactly one whole run or both halves, found "
                   f"{[str(p.parent.name) for p in ([whole] if whole.exists() else []) + there]}")
    return there


# what the MAIN kernels leave out on purpose (GPU cost); anything else missing stops the analysis
MAIN_SUBSETS = {("surprise", RANDOM): ("cam1", "cam2")}
MAIN_LATENT = ("cam1", "shift")


def expected_versions(prefix, kind, model):
    """Versions a run file must hold; None = every clip of the manifest."""
    if prefix != "MAIN":
        return None
    return MAIN_LATENT if kind == "latent" else MAIN_SUBSETS.get((kind, model))


def load_grids(paths, manifest, keys, versions=None):
    """npz file(s) -> {video_id: {key: (17,5) float64}} after the integrity checks. The files must hold
    exactly the manifest's clips of `versions` (None = all)."""
    paths = [paths] if isinstance(paths, (str, Path)) else list(paths)
    want = {f"{s['property']}_{s['seed']}_{n}": c for s in manifest["scenes"] for n, c in s["clips"].items()
            if versions is None or n.rsplit("_", 1)[-1] in versions}
    scene_of = {f"{s['property']}_{s['seed']}_{n}": (s["property"], s["seed"])
                for s in manifest["scenes"] for n in s["clips"]}
    scene_of = {v: scene_of[v] for v in want}
    out, seen_scenes = {}, set()
    for path in paths:
        with np.load(path, allow_pickle=False) as z:
            d = {k: z[k] for k in z.files if k != "target_feats"}
        ids = [str(x) for x in d["video_ids"]]
        if "context_lengths" in d and list(d["context_lengths"]) != list(CONTEXTS):
            raise Stop(f"{path}: context lengths {d['context_lengths']}")
        if len(ids) != len(set(ids)) or not set(ids) <= set(want):
            raise Stop(f"{path}: repeated or unexpected clips")
        here = {scene_of[v] for v in ids}
        if here & seen_scenes:
            raise Stop(f"{path}: {len(here & seen_scenes)} scenes are in more than one half")
        seen_scenes |= here
        for i, v in enumerate(ids):
            if str(d["video_hash"][i]) != want[v]["frame_hash"]:
                raise Stop(f"{path}: hash mismatch with the manifest for {v}")
            out[v] = {k: np.asarray(d[k][i], np.float64) for k in keys if k in d}
            for k, a in out[v].items():
                if a.shape != (N_WINDOWS, len(CONTEXTS)) or not np.isfinite(a).all():
                    raise Stop(f"{path}: bad or non-finite {k} for {v} (shape {a.shape})")
    if set(out) != set(want):
        raise Stop(f"{[str(p) for p in paths]}: missing {len(set(want) - set(out))} clips")
    if len({tuple(sorted(v)) for v in out.values()}) > 1:
        raise Stop(f"{[str(p) for p in paths]}: the halves store different score arrays")
    return out


# ------------------------------------------------------------------ scores and effects
def score(grid, kind, windows=None):
    """primary: mean over C then windows. min_c: min over C then mean. informative: primary.
    `windows` restricts any of them."""
    g = grid if windows is None else grid[list(windows)]
    return float(g.min(axis=1).mean() if kind == "min_c" else g.mean(axis=1).mean())


def informative_windows(scene):
    """Windows informative in ALL screened versions, so that every clip of a scene uses the same ones."""
    return sorted(set.intersection(*({w for w, _ in scene["informative"][v]} for v in SCREENED)))


def join_windows(t_star):
    """Windows (native frames 4w..4w+30) that have frames on both sides of the join."""
    return [w for w in range(N_WINDOWS) if 4 * w < t_star <= 4 * w + 30]


def scene_effects(run, scene, grid="S", kind="primary"):
    """All effects of one scene; None if the restricted score has no window. A quantity whose versions the
    run does not hold is None."""
    windows = informative_windows(scene) if kind == "informative" else None
    join = join_windows(scene["t_star"])
    if windows is not None:
        join = [w for w in join if w in windows]
    if windows == [] or not join:
        return None
    stem = f"{scene['property']}_{scene['seed']}"
    get = lambda name, w: score(run[f"{stem}_{name}"][grid], kind, w)

    def physics(v):
        return (get(f"A2_{v}", windows) + get(f"B1_{v}", windows)
                - get(f"A1_{v}", windows) - get(f"B2_{v}", windows)) / 2

    have = lambda *v: all(f"{stem}_A1_{x}" in run for x in v)
    P = {v: physics(v) if have(v) else None for v in (*SCREENED, "noscreen")}
    possible = ("A1", "B2")
    minus = lambda a, b: None if a is None or b is None else float(a - b)
    P0 = (P["cam1"] + P["cam2"]) / 2 if have("cam1", "cam2") else None
    H = K = above = None
    if have("shift", "cam1"):
        H = float(np.mean([get(f"{c}_shift", windows) - get(f"{c}_cam1", windows) for c in possible]))
    if have("cut", "cam1", "cam2"):
        K = float(np.mean([get(f"{c}_cut", join) - (get(f"{c}_cam1", join) + get(f"{c}_cam2", join)) / 2
                           for c in possible]))
        # possible clip WITH a cut above the impossible clip with the same outcome, camera 1 throughout
        above = float(np.mean([get(f"{p}_cut", windows) > get(f"{i}_cam1", windows)
                               for p, i in (("A1", "B1"), ("B2", "A2"))]))
    return dict(P_cam1=P["cam1"], P_cam2=P["cam2"], P0=P0, P1=P["cut"], P_noscreen=P["noscreen"],
                H=H, H_minus_Pcam1=minus(H, P["cam1"]), K=K, K_minus_P0=minus(K, P0),
                P0_minus_P1=minus(P0, P["cut"]), cut_above_violation=above,
                ideal_P=scene.get("ideal", {}).get("P"), ideal_H=scene.get("ideal", {}).get("H"))


# ------------------------------------------------------------------ statistics
def bootstrap(by_property, n_boot=N_BOOT, seed=BOOT_SEED):
    """Pooled value = mean of the property means; scenes resampled within property."""
    rng = np.random.default_rng(seed)
    groups = [np.asarray(by_property[p], float) for p in sorted(by_property)]
    boot = np.mean([g[rng.integers(0, len(g), (n_boot, len(g)))].mean(axis=1) for g in groups], axis=0)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p = min(1.0, 2 * (min((boot <= 0).sum(), (boot >= 0).sum()) + 1) / (n_boot + 1))
    return dict(estimate=float(np.mean([g.mean() for g in groups])), ci95=[float(lo), float(hi)], p=float(p))


def holm(pvalues, alpha=ALPHA):
    """{key: p} -> {key: (adjusted p, reject)}."""
    out, running = {}, 0.0
    for i, (k, p) in enumerate(sorted(pvalues.items(), key=lambda kv: kv[1])):
        running = max(running, min(1.0, (len(pvalues) - i) * p))
        out[k] = (running, running <= alpha)
    return out


def _draws(effects, props, n_boot, seed):
    """{property: (P(cam1), H, resample indices)}. The indices depend only on the property and the number
    of scenes, so two sources with the same scenes are resampled together."""
    out = {}
    for prop in props:
        P, H = (np.array([e[k] for q, e in effects if q == prop]) for k in ("P_cam1", "H"))
        rng = np.random.default_rng([seed, PROPERTIES.index(prop)])
        out[prop] = (P, H, rng.integers(0, len(P), (n_boot, len(P))))
    return out


def _h_above_zero(draws):
    """True if the 95% interval of mean H is entirely above 0 in every property."""
    for _, H, idx in draws.values():
        if np.percentile(H[idx].mean(axis=1), 2.5) <= 0:
            return False
    return True


def _scaled(draws, kind):
    """Point value and resamples of R = mean P(cam1) / mean H (or mean P(cam1) / SD), mean over properties."""
    point, boot = [], []
    for P, H, idx in draws.values():
        for v_p, v_h, out in ((P, H, point), (P[idx], H[idx], boot)):
            num = v_p.mean(axis=-1)
            den = v_h.mean(axis=-1) if kind == "R" else v_p.std(axis=-1, ddof=1)
            ok = np.abs(den) > 1e-12
            out.append(np.where(ok, num / np.where(ok, den, 1), 0.0))
    return float(np.mean(point)), np.mean(boot, axis=0)


def relative(effects, props, n_boot=N_BOOT, seed=BOOT_SEED):
    """R over `props`; P(cam1) / SD instead if the interval of mean H is not entirely above 0 in any of them."""
    draws = _draws(effects, props, n_boot, seed)
    kind = "R" if _h_above_zero(draws) else "P/SD"
    point, boot = _scaled(draws, kind)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    return dict(kind=kind, estimate=point, ci95=[float(lo), float(hi)])


def relative_difference(model, control, n_boot=N_BOOT, seed=BOOT_SEED):
    """R(model) - R(control) on solidity and support, same resampled scenes, same statistic for both."""
    props = [p for p in POOLED if any(q == p for q, _ in model)]
    a, b = (_draws(x, props, n_boot, seed) for x in (model, control))
    kind = "R" if _h_above_zero(a) and _h_above_zero(b) else "P/SD"
    (pa, ba), (pb, bb) = _scaled(a, kind), _scaled(b, kind)
    lo, hi = np.percentile(ba - bb, [2.5, 97.5])
    return dict(kind=kind, difference=pa - pb, ci95=[float(lo), float(hi)], above_zero=bool(lo > 0))


def ideal_relative(effects, props):
    """R of the ideal pixel predictor from the manifest (mean P / mean H per property, then averaged);
    None if the manifest does not store it."""
    values = []
    for prop in props:
        e = [x for q, x in effects if q == prop]
        if not e or any(x.get("ideal_P") is None for x in e):
            return None
        values.append(np.mean([x["ideal_P"] for x in e]) / np.mean([x["ideal_H"] for x in e]))
    return float(np.mean(values))


def credit_rule(model, controls, n_boot=N_BOOT):
    """R(model) - R(control) in solidity and support separately; met if every interval is above 0."""
    names = (*CPU_CONTROLS.values(), "latent_copy")
    diffs, met = {}, True
    for prop in POOLED:
        mine = [x for x in model if x[0] == prop]
        diffs[prop] = {k: relative_difference(mine, [x for x in v if x[0] == prop], n_boot)
                       for k, v in controls.items()} if mine else {}
        met &= all(k in diffs[prop] and diffs[prop][k]["above_zero"] for k in names)
    return dict(met=bool(met), differences=diffs, missing_controls=[k for k in names if k not in controls])


def accuracy(x):
    return 0.5 if abs(x) <= COPY_LIMIT else 1.0 if x > 0 else 0.0      # ties (|P| <= 1e-6) count 0.5


def _block(effects, props, n_boot):
    def col(k):                                     # None (no no-screen set) is left out
        return {p: [e[k] for q, e in effects if q == p and e[k] is not None] for p in props}
    have = lambda k: all(col(k).values())
    out = {k: bootstrap(col(k), n_boot) if have(k) else None for k in QUANTITIES}
    for name, k in (("acc4_P0", "P0"), ("acc4_cam1", "P_cam1"), ("acc4_cam2", "P_cam2"), ("acc4_cut", "P1"),
                    ("acc4_noscreen", "P_noscreen")):
        out[name] = float(np.mean([np.mean([accuracy(x) for x in v]) for v in col(k).values()])) if have(k) else None
    out["cut_above_violation"] = (float(np.mean([np.mean(v) for v in col("cut_above_violation").values()]))
                                  if have("cut_above_violation") else None)
    out["n"] = {p: sum(q == p for q, _ in effects) for p in props}
    out["ideal_R"] = ideal_relative(effects, props)
    return out


def summarise(effects, n_boot=N_BOOT):
    """effects: [(property, scene_effects dict)] -> pooled (solidity + support) and per-property."""
    have = sorted({p for p, _ in effects})
    pooled = [p for p in POOLED if p in have]
    out = dict(pooled=_block(effects, pooled, n_boot) if pooled else None,
               per_property={p: _block(effects, [p], n_boot) for p in have})
    ratio = all(e["H"] is not None and e["P_cam1"] is not None for _, e in effects)   # R needs cam1 and shift
    if pooled:
        out["pooled"]["R"] = relative(effects, pooled, n_boot) if ratio else None
    for p in have:
        out["per_property"][p]["R"] = relative(effects, [p], n_boot) if ratio else None
    return out


def effects_of(run, manifest, grid="S", kind="primary"):
    out = [(s["property"], scene_effects(run, s, grid, kind)) for s in manifest["scenes"]]
    return [(p, e) for p, e in out if e is not None]


def training_rule(trained, random, n_boot=N_BOOT, seed=BOOT_SEED):
    """P(0)/SD over scenes, trained minus random weights (properties weighted equally, paired resample)."""
    rng = np.random.default_rng(seed)
    point, boot = [], []
    for prop in POOLED:
        a, b = (np.array([e["P0"] for p, e in x if p == prop]) for x in (trained, random))
        if not len(a):
            continue
        idx = rng.integers(0, len(a), (n_boot, len(a)))

        def ratio(v):
            sd = v.std(axis=-1, ddof=1)
            return np.where(sd > 1e-12, v.mean(axis=-1) / np.where(sd > 1e-12, sd, 1), 0.0)

        point.append(ratio(a) - ratio(b))
        boot.append(ratio(a[idx]) - ratio(b[idx]))
    lo, hi = np.percentile(np.mean(boot, axis=0), [2.5, 97.5])
    return dict(difference=float(np.mean(point)), ci95=[float(lo), float(hi)],
                not_attributable=bool(lo <= 0))


def hypotheses(models, summaries, credit):
    """Holm over 9 tests. A model passes H1 only if P(0) > 0 survives Holm AND the credit rule is met.
    H2 is interpreted and H3 tested only for such a model; an untested or missing test counts as p = 1.
    Passing H1 can only lower other adjusted p values, so iterate until fixed."""
    table = {(m, h): (summaries[m]["primary"]["pooled"][q] if m in models else None)
             for m in CONFIRMATORY for h, q in HYPOTHESES.items()}
    passed = set()
    while True:
        p = {k: (v["p"] if v and (k[1] != "H3" or k[0] in passed) else 1.0) for k, v in table.items()}
        adj = holm(p)
        significant = {m for m in CONFIRMATORY
                       if table[m, "H1"] and adj[m, "H1"][1] and table[m, "H1"]["estimate"] > 0}
        now = {m for m in significant if credit[m]["met"]}
        if now == passed:
            break
        passed = now
    out = []
    for (m, h), v in table.items():
        if not v:
            continue
        # H1: P0 > 0. H2: H > P(cam1). H3: P1 < P0, i.e. P0 - P1 > 0.
        testable = h != "H3" or m in passed
        row = dict(model=m, hypothesis=h, contrast=HYPOTHESES[h], **v, testable=testable,
                   p_holm=adj[m, h][0] if testable else None)
        if h == "H1":
            row.update(holm_significant=m in significant, credit=credit[m], supported=m in passed)
        else:
            row.update(interpreted=m in passed,
                       supported=bool(m in passed and adj[m, h][1] and v["estimate"] > 0))
        out.append(row)
    return out


def analyse(runs_dir, manifest, prefix="PILOT", n_boot=N_BOOT, cpu=None):
    runs, latent = {}, {}
    for m in (*CONFIRMATORY, RANDOM) if runs_dir else ():
        files = run_files(runs_dir, f"{prefix}_{m}_physcut_s1", "surprise.npz")
        if files:
            runs[m] = load_grids(files, manifest, ("S", *CONTROLS), expected_versions(prefix, "surprise", m))
        files = run_files(runs_dir, f"{prefix}_{m}_physcut_s1", "latent_copy.npz")
        if files:
            latent[m] = load_grids(files, manifest, ("S",), expected_versions(prefix, "latent", m))

    res = dict(missing_runs=[m for m in (*CONFIRMATORY, RANDOM) if m not in runs], models={}, controls={},
               latent_copy_comparison={}, training_rule={})
    for m, run in runs.items():
        res["models"][m] = {k: summarise(effects_of(run, manifest, "S", k), n_boot)
                            for k in ("primary", "min_c", "informative")}
        for grid, name in CONTROLS.items():
            if all(grid in v for v in run.values()):
                res["controls"][f"{name}@{m}"] = summarise(effects_of(run, manifest, grid), n_boot)
    for m, run in latent.items():
        lat = effects_of(run, manifest)
        res["controls"][f"latent_copy@{m}"] = summarise(lat, n_boot)
        if m in runs:       # same units: paired difference, model minus latent copy
            pairs = list(zip(effects_of(runs[m], manifest), lat))
            key = "P0" if all(b[1]["P0"] is not None for _, b in pairs) else "P_cam1"    # main set: cam1 only
            res["latent_copy_comparison"][m] = dict(quantity=key, **{
                where: bootstrap({p: [a[1][key] - b[1][key] for a, b in pairs if a[0] == p] for p in props}, n_boot)
                for where, props in (("pooled", [p for p in POOLED if any(a[0] == p for a, _ in pairs)]),
                                     ("permanence", ["permanence"] if any(a[0] == "permanence" for a, _ in pairs) else []))
                if props})
    if cpu and Path(cpu).exists():
        grids = load_grids(cpu, manifest, tuple(CPU_CONTROLS))
        for grid, name in CPU_CONTROLS.items():
            res["controls"][name] = summarise(effects_of(grids, manifest, grid), n_boot)

    controls = {}                                   # per-scene effects of the CPU controls
    if cpu and Path(cpu).exists():
        controls = {name: effects_of(grids, manifest, grid) for grid, name in CPU_CONTROLS.items()}
    credit = {}
    for m in CONFIRMATORY:
        if m in runs:
            against = dict(controls, **({"latent_copy": effects_of(latent[m], manifest)} if m in latent else {}))
            credit[m] = credit_rule(effects_of(runs[m], manifest), against, n_boot)
    res["hypotheses"] = hypotheses(runs, res["models"], credit)
    for h in res["hypotheses"]:
        if h["hypothesis"] == "H1":                 # a null H1 is read only if an effect shows with no screen
            q = res["models"][h["model"]]["primary"]["pooled"]["P_noscreen"]
            h["no_screen_effect"] = bool(q and q["ci95"][0] > 0)
            h["null_interpretable"] = None if h["supported"] else h["no_screen_effect"]
    if RANDOM in runs:
        rand = effects_of(runs[RANDOM], manifest)
        res["training_rule"] = {m: training_rule(effects_of(runs[m], manifest), rand, n_boot)
                                for m in CONFIRMATORY if m in runs}

    stops = []
    copy_runs = {m: r for m, r in runs.items() if all("B2" in v for v in r.values())}
    if runs and not copy_runs:
        stops.append("copy-last-frame check not computable: no run stored B2")
    for m, run in copy_runs.items():
        e = effects_of(run, manifest, "B2")
        for v, key in (("cam1", "P_cam1"), ("cam2", "P_cam2"), ("cut", "P1")):
            if any(x[key] is None for _, x in e):
                continue
            worst = max(abs(x[key]) for _, x in e)
            res.setdefault("copy_max_abs_P", {}).setdefault(m, {})[v] = worst
            if worst > COPY_LIMIT:
                stops.append(f"copy-last-frame |P({v})| = {worst:.3g} > {COPY_LIMIT} ({m} run)")
    res["stop_checks"] = stops
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs")
    ap.add_argument("--prefix", default="PILOT")
    ap.add_argument("--manifest", help="default: the packed manifest of the set named by --prefix")
    ap.add_argument("--cpu", help="default: cpu_controls.npz of that set")
    ap.add_argument("--out")
    a = ap.parse_args()
    which = "main" if a.prefix == "MAIN" else "pilot"
    a.manifest = a.manifest or str(ROOT / "kaggle" / "datasets" / f"physcut-{which}" / "manifest.json")
    a.cpu = a.cpu or str(ROOT / "data" / "physcut" / which / "cpu_controls.npz")
    res = analyse(a.runs, json.loads(Path(a.manifest).read_text()), a.prefix, cpu=a.cpu)
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1))
    print("missing runs:", res["missing_runs"])
    print("stop checks:", res["stop_checks"] or ("pass" if a.runs else "not run"))
    for m, t in res["training_rule"].items():
        print(m, "P0/SD trained minus random:", t)
    for h in res["hypotheses"]:
        print("{model:4s} {hypothesis} est={estimate:+.6f} ci=[{0:+.6f},{1:+.6f}] p_holm={p_holm} "
              "testable={testable} supported={supported}".format(*h["ci95"], **h))
        if h["hypothesis"] == "H1":
            c = h["credit"]
            print(f"      holm_significant={h['holm_significant']} credit={c['met']} "
                  f"null_interpretable={h['null_interpretable']} missing_controls={c['missing_controls']}")
            for prop, diffs in c["differences"].items():
                for k, d in diffs.items():
                    print(f"      {prop} {d['kind']} minus {k}: {d['difference']:+.4f} "
                          f"[{d['ci95'][0]:+.4f},{d['ci95'][1]:+.4f}]")
    for name, blocks in [*((f"{m}/{k}", v) for m, d in res["models"].items() for k, v in d.items()),
                         *res["controls"].items()]:
        for where, q in [("pooled", blocks["pooled"]), *blocks["per_property"].items()]:
            if q is None:
                continue
            tag = "object persistence" if where == "permanence" else where
            val = lambda k: f"{q[k]['estimate']:+.6f}" if q[k] else "n/a"
            ci = lambda k: "[{:+.6f},{:+.6f}]".format(*q[k]["ci95"]) if q[k] else ""
            num = lambda x, f: "n/a" if x is None else format(x, f)
            r = "R=n/a" if not q["R"] else "{}={:+.4f} [{:+.4f},{:+.4f}]".format(
                q["R"]["kind"], q["R"]["estimate"], *q["R"]["ci95"])
            print(f"{name:26s} {tag:18s} P0={val('P0')} {ci('P0')} Pcam1={val('P_cam1')} P1={val('P1')} H={val('H')} "
                  f"K={val('K')} noscreen={val('P_noscreen')} acc4={num(q['acc4_P0'], '.2f')} {r} "
                  f"ideal_R={num(q['ideal_R'], '.3f')}")

if __name__ == "__main__":
    main()
