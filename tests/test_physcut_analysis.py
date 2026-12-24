"""Analysis on synthetic surprise grids with known effects."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import physcut_analysis as A  # noqa: E402
from vjepa_study import schema  # noqa: E402

POSSIBLE = ("A1", "B2")
NAMES = [f"{c}_{v}" for v in ("cam1", "cam2", "cut", "noscreen") for c in ("A1", "A2", "B1", "B2")]
NAMES += ["A1_shift", "B2_shift"]
T_STAR = 38                                   # join windows: 2..9
JOIN = list(range(2, 10))


def manifest(n=10):
    scenes = []
    for p in A.PROPERTIES:
        for seed in range(n):
            clips = {name: dict(frame_hash=f"{p}{seed}{name}") for name in NAMES}
            inf = [[w, 10] for w in (3, 4, 5)]
            scenes.append(dict(property=p, seed=seed, t_star=T_STAR, clips=clips,
                               informative={v: inf for v in A.SCREENED}))
    return dict(physcut=True, scenes=scenes)


def write(tmp, man, p=None, shift=0.0, cut=0.0, outside_join=0.0, noise=0.01, models=("M1", "M1H", "M2", "M0r"),
          per_model=None, copy=None, drop=0, bad_hash=False, nan=False, latent=None):
    """p: {version: physics effect}; `cut`: added to cut clips on join windows, `outside_join` elsewhere;
    `shift`: added to shift clips."""
    for i, m in enumerate(models):
        eff = dict(p=p or {}, shift=shift, cut=cut, noise=noise)
        eff.update((per_model or {}).get(m, {}))
        rng = np.random.default_rng(1 + i)
        ids, S, B2, L, hashes = [], [], [], [], []
        for s in man["scenes"]:
            base = {o: 1.0 + float(rng.random()) for o in "12"}
            jitter = 1 + eff["noise"] * float(rng.standard_normal())
            for name in NAMES:
                c, v = name.split("_")
                imp = c not in POSSIBLE
                g = np.full((17, 5), base[c[1]] + imp * eff["p"].get(v, 0.0) * jitter)
                if v == "shift":
                    g += eff["shift"] * jitter
                if v == "cut":
                    g[JOIN] += eff["cut"] * jitter
                    g[[w for w in range(17) if w not in JOIN]] += outside_join
                ids.append(f"{s['property']}_{s['seed']}_{name}")
                S.append(g)
                B2.append(np.full((17, 5), base[c[1]] + imp * (copy or {}).get(v, 0.0)))
                L.append(np.full((17, 5), base[c[1]] + (imp * (latent or 0.0) + (v == "shift") * eff["shift"]) * jitter))
                hashes.append(s["clips"][name]["frame_hash"])
        if nan:
            S[0][0, 0] = np.nan
        if bad_hash:
            hashes[0] = "x"
        n = len(ids) - drop
        folder = tmp / f"PILOT_{m}_physcut_s1"
        schema.save_run(folder / "surprise.npz", ids[:n], S[:n], baselines=dict(B2=B2[:n]),
                        video_hash=np.array(hashes[:n]))
        if latent is not None and m != "M0r":
            np.savez(folder / "latent_copy.npz", video_ids=ids[:n], video_hash=hashes[:n], S=np.stack(L[:n]))


def hyp(res):
    return {(h["model"], h["hypothesis"]): h for h in res["hypotheses"]}


def pooled(res, m="M1", kind="primary"):
    return res["models"][m][kind]["pooled"]


def test_nothing(tmp_path):
    man = manifest()
    write(tmp_path, man)
    res = A.analyse(tmp_path, man, n_boot=500)
    q = pooled(res)
    for k in A.QUANTITIES:
        assert q[k]["estimate"] == 0, k
    assert q["acc4_P0"] == 0.5 and q["P0"]["p"] == 1.0
    h = hyp(res)
    assert len(h) == 9 and not any(x["supported"] for x in h.values())
    assert not h["M1", "H3"]["testable"] and h["M1", "H3"]["p_holm"] is None
    assert res["stop_checks"] == [] and res["training_rule"]["M1"]["not_attributable"]


def test_p0_is_mean_of_both_cameras_p1_is_cut(tmp_path):
    man = manifest()
    write(tmp_path, man, p=dict(cam1=0.3, cam2=0.1, cut=0.05, noscreen=0.7), noise=0)
    q = pooled(A.analyse(tmp_path, man, n_boot=200))
    for k, v in dict(P_cam1=0.3, P_cam2=0.1, P0=0.2, P1=0.05, P0_minus_P1=0.15, P_noscreen=0.7).items():
        assert q[k]["estimate"] == pytest.approx(v), k
    assert q["acc4_P0"] == q["acc4_cam1"] == q["acc4_cut"] == q["acc4_noscreen"] == 1.0


def test_h_compares_shift_with_cam1_violation(tmp_path):
    man = manifest()
    write(tmp_path, man, p=dict(cam1=0.1, cam2=0.3, cut=0.2), shift=0.5, latent=0.001)
    res = A.analyse(tmp_path, man, n_boot=2000, cpu=cpu_file(tmp_path, man, p=0.001))
    q = pooled(res, "M2")
    assert q["H"]["estimate"] == pytest.approx(0.5, abs=0.01)
    assert q["H_minus_Pcam1"]["estimate"] == pytest.approx(0.4, abs=0.01)
    assert all(hyp(res)[m, "H2"]["supported"] for m in A.CONFIRMATORY)
    write(tmp_path / "low", man, p=dict(cam1=0.5, cam2=0.5), shift=0.1)
    assert not any(hyp(A.analyse(tmp_path / "low", man, n_boot=500))[m, "H2"]["supported"] for m in A.CONFIRMATORY)


def test_k_uses_join_windows_and_both_cameras(tmp_path):
    man = manifest()
    write(tmp_path, man, p=dict(cam1=0.2, cam2=0.2), cut=0.5, outside_join=9.0, noise=0)
    q = pooled(A.analyse(tmp_path, man, n_boot=200))
    assert q["K"]["estimate"] == pytest.approx(0.5)
    assert q["K_minus_P0"]["estimate"] == pytest.approx(0.3)
    assert A.join_windows(T_STAR) == JOIN


def test_h3_only_for_models_that_pass_h1(tmp_path):
    man = manifest()
    write(tmp_path, man, per_model=dict(M1=dict(p=dict(cam1=0.2, cam2=0.2, cut=0.05)),
                                        M2=dict(p=dict(cut=-0.2))), shift=0.5, latent=0.001)
    res = A.analyse(tmp_path, man, n_boot=2000, cpu=cpu_file(tmp_path, man, p=0.001))
    h = hyp(res)
    assert h["M1", "H1"]["supported"] and h["M1", "H3"]["supported"]
    assert h["M2", "H3"]["estimate"] > 0 and not h["M2", "H3"]["testable"] and not h["M2", "H3"]["supported"]
    json.dumps(res)


def test_permanence_is_kept_out_of_the_pool(tmp_path):
    man = manifest()
    write(tmp_path, man, p=dict(cam1=0.2, cam2=0.2), noise=0)
    d = A.load_grids(tmp_path / "PILOT_M1_physcut_s1" / "surprise.npz", man, ("S",))
    for k, v in d.items():
        if k.startswith("permanence") and k.split("_")[2] in ("A2", "B1"):
            v["S"] += 100
    out = A.summarise(A.effects_of(d, man), n_boot=200)
    assert out["pooled"]["P0"]["estimate"] == pytest.approx(0.2)
    assert set(out["pooled"]["n"]) == {"solidity", "support"}
    assert out["per_property"]["permanence"]["P0"]["estimate"] == pytest.approx(100.2)


def test_random_weight_rule_is_relative(tmp_path):
    man = manifest()
    same = dict(p=dict(cam1=0.2, cam2=0.2), noise=0.5)
    write(tmp_path / "same", man, per_model=dict(M1=same, M0r=same))
    assert A.analyse(tmp_path / "same", man, n_boot=1000)["training_rule"]["M1"]["not_attributable"]
    write(tmp_path / "better", man, per_model=dict(M1=dict(p=dict(cam1=0.2, cam2=0.2), noise=0.05),
                                                   M0r=dict(p=dict(cam1=0.2, cam2=0.2), noise=1.0)))
    t = A.analyse(tmp_path / "better", man, n_boot=1000)["training_rule"]["M1"]
    assert t["difference"] > 0 and not t["not_attributable"]


@pytest.mark.parametrize("version", A.SCREENED)
def test_copy_check_covers_every_screened_version(tmp_path, version):
    man = manifest(3)
    write(tmp_path, man, copy={version: 1e-3, "noscreen": 1e-3})
    stops = A.analyse(tmp_path, man, n_boot=100)["stop_checks"]
    assert stops and all(f"P({version})" in s for s in stops)


def test_latent_copy_and_cpu_controls(tmp_path):
    man = manifest()
    write(tmp_path, man, p=dict(cam1=0.2, cam2=0.2), noise=0, latent=0.05)
    ids = [f"{s['property']}_{s['seed']}_{n}" for s in man["scenes"] for n in NAMES]
    h = [f"{s['property']}{s['seed']}{n}" for s in man["scenes"] for n in NAMES]
    grid = np.stack([np.full((17, 5), float(n.split("_")[0] in ("A2", "B1"))) for s in man["scenes"] for n in NAMES])
    np.savez(tmp_path / "cpu.npz", video_ids=ids, video_hash=h, NN=grid, CV=-grid)
    res = A.analyse(tmp_path, man, n_boot=200, cpu=tmp_path / "cpu.npz")
    assert res["latent_copy_comparison"]["M1"]["pooled"]["estimate"] == pytest.approx(0.15)
    assert res["controls"]["nearest_patch"]["per_property"]["support"]["P0"]["estimate"] == 1
    assert res["controls"]["constant_velocity"]["pooled"]["P0"]["estimate"] == -1
    only_cpu = A.analyse(None, man, n_boot=100, cpu=tmp_path / "cpu.npz")
    assert only_cpu["stop_checks"] == [] and only_cpu["hypotheses"] == []


def test_missing_model_counts_in_holm(tmp_path):
    man = manifest()
    write(tmp_path, man, p=dict(cam1=0.2, cam2=0.2), models=("M1", "M0r"), shift=0.5, latent=0.001)
    res = A.analyse(tmp_path, man, n_boot=2000, cpu=cpu_file(tmp_path, man, p=0.001))
    assert res["missing_runs"] == ["M1H", "M2"] and len(res["hypotheses"]) == 3
    # H1 and H3 (P0 - P1 = 0.2) both have the smallest possible p
    assert hyp(res)["M1", "H1"]["p_holm"] == pytest.approx(9 * 2 / 2001)


def test_hard_stops(tmp_path):
    man = manifest(3)
    for name, kw, msg in (("m", dict(drop=1), "missing"), ("h", dict(bad_hash=True), "hash"),
                          ("n", dict(nan=True), "non-finite")):
        write(tmp_path / name, man, **kw)
        with pytest.raises(A.Stop, match=msg):
            A.analyse(tmp_path / name, man, n_boot=100)


def test_scores_and_windows():
    g = np.zeros((17, 5))
    g[:, 0], g[3] = -1, 2
    assert A.score(g, "primary") == pytest.approx((16 * -0.2 + 2) / 17)
    assert A.score(g, "min_c") == pytest.approx((16 * -1 + 2) / 17)
    assert A.score(g, "informative", [3]) == 2
    inf = dict(cam1=[[1, 2], [2, 4]], cam2=[[2, 2], [5, 2]], cut=[[2, 8]])
    assert A.informative_windows(dict(informative=inf)) == [2]


def test_holm():
    out = A.holm(dict(a=0.01, b=0.04, c=0.03, d=0.005))
    assert [out[k][1] for k in "abcd"] == [True, False, False, True]
    assert out["b"][0] == out["c"][0] == pytest.approx(0.06)


def effects(p, h, n=10, noise=0.0, seed=0):
    """Per-scene effect dicts for both pooled properties with P(cam1) = p and H = h."""
    rng = np.random.default_rng(seed)
    return [(q, dict(P_cam1=p * (1 + noise * rng.standard_normal()), H=h * (1 + noise * rng.standard_normal())))
            for q in A.POOLED for _ in range(n)]


def test_relative_effect_is_a_ratio_of_means_averaged_over_properties():
    e = [("solidity", dict(P_cam1=1.0, H=2.0)), ("solidity", dict(P_cam1=3.0, H=6.0)),
         ("support", dict(P_cam1=1.0, H=10.0)), ("support", dict(P_cam1=1.0, H=10.0))]
    r = A.relative(e, A.POOLED, n_boot=200)
    assert r["kind"] == "R" and r["estimate"] == pytest.approx((0.5 + 0.1) / 2)


def test_relative_effect_falls_back_to_p_over_sd_when_h_includes_zero():
    e = [(q, dict(P_cam1=p, H=h)) for q in A.POOLED for p, h in zip((1, 2, 3, 4), (1, -1, 1, -1))]
    r = A.relative(e, A.POOLED, n_boot=500)
    assert r["kind"] == "P/SD" and r["estimate"] == pytest.approx(2.5 / np.std([1, 2, 3, 4], ddof=1))
    d = A.relative_difference(effects(1, 1, noise=0.1), e, n_boot=200)
    assert d["kind"] == "P/SD"                       # both sides use the same statistic


def test_difference_of_r_pairs_scenes_and_is_scale_free():
    model = effects(0.2, 1.0, noise=0.3)
    scaled = [(q, {k: 100 * v for k, v in e.items()}) for q, e in model]     # pixel units do not matter
    d = A.relative_difference(model, scaled, n_boot=500)
    assert d["kind"] == "R" and d["difference"] == pytest.approx(0, abs=1e-12) and not d["above_zero"]
    assert max(map(abs, d["ci95"])) < 1e-12
    assert A.relative_difference(model, effects(0.01, 1.0), n_boot=500)["above_zero"]


def cpu_file(tmp_path, man, p, h=0.5):
    """CPU controls with violation effect p and shift effect h."""
    ids, hashes, grid = [], [], []
    for s in man["scenes"]:
        for n in NAMES:
            c, v = n.split("_")
            ids.append(f"{s['property']}_{s['seed']}_{n}")
            hashes.append(s["clips"][n]["frame_hash"])
            grid.append(np.full((17, 5), 1 + p * (c in ("A2", "B1")) + h * (v == "shift")))
    np.savez(tmp_path / "cpu.npz", video_ids=ids, video_hash=hashes, NN=grid, CV=grid)
    return tmp_path / "cpu.npz"


def test_h1_needs_holm_and_credit_over_all_three_controls(tmp_path):
    man = manifest()
    write(tmp_path, man, p=dict(cam1=0.2, cam2=0.2, cut=0.05), shift=0.5, noise=0.05, latent=0.01)
    res = A.analyse(tmp_path, man, n_boot=1000, cpu=cpu_file(tmp_path, man, p=0.01))
    h = hyp(res)
    c = h["M1", "H1"]["credit"]
    assert h["M1", "H1"]["holm_significant"] and h["M1", "H1"]["supported"] and c["missing_controls"] == []
    assert set(c["differences"]) == {"solidity", "support"}
    assert all(set(d) == {"nearest_patch", "constant_velocity", "latent_copy"} for d in c["differences"].values())
    assert h["M1", "H2"]["interpreted"] and h["M1", "H3"]["testable"] and h["M1", "H1"]["null_interpretable"] is None

    for name, kw in (("big_control", dict(cpu=cpu_file(tmp_path, man, p=0.4))), ("no_cpu", {})):
        res = A.analyse(tmp_path, man, n_boot=500, **kw)
        h = hyp(res)
        assert h["M1", "H1"]["holm_significant"] and not h["M1", "H1"]["supported"], name
        assert not h["M1", "H2"]["interpreted"] and not h["M1", "H2"]["supported"], name
        assert not h["M1", "H3"]["testable"] and h["M1", "H3"]["p_holm"] is None, name


def test_credit_is_required_in_each_property_separately(tmp_path):
    man = manifest()
    write(tmp_path, man, p=dict(cam1=0.2, cam2=0.2), shift=0.5, noise=0.05, latent=0.01)
    cpu = cpu_file(tmp_path, man, p=0.01)
    d = dict(np.load(cpu))
    for i, v in enumerate(d["video_ids"]):                       # controls beat the model in support only
        prop, _, clip, _ = str(v).split("_")
        if prop == "support" and clip in ("A2", "B1"):
            d["NN"][i] += 0.4
    np.savez(cpu, **d)
    h = hyp(A.analyse(tmp_path, man, n_boot=500, cpu=cpu))["M1", "H1"]
    diffs = h["credit"]["differences"]
    assert diffs["solidity"]["nearest_patch"]["above_zero"] and not diffs["support"]["nearest_patch"]["above_zero"]
    assert not h["supported"]


def as_model(tmp_path, man, cpu, key):
    """The control's own scores saved as a model run, with a latent copy that sees nothing."""
    d = np.load(cpu)
    folder = tmp_path / "PILOT_M1_physcut_s1"
    ids, hashes, S = [str(x) for x in d["video_ids"]], d["video_hash"], d[key]
    schema.save_run(folder / "surprise.npz", ids, list(S), video_hash=hashes)
    shift = {v: S[i] for i, v in enumerate(ids)}
    flat = [shift[v] if v.endswith("_shift") else np.ones((17, 5)) for v in ids]
    np.savez(folder / "latent_copy.npz", video_ids=ids, video_hash=hashes, S=np.stack(flat))


@pytest.mark.parametrize("key", ["CV", "NN"])
def test_a_control_put_in_as_a_model_does_not_pass_h1(tmp_path, key):
    man = manifest()
    cpu = cpu_file(tmp_path, man, p=0.05)        # a consistent violation effect: Holm alone would pass it
    as_model(tmp_path, man, cpu, key)
    h = hyp(A.analyse(tmp_path, man, n_boot=1000, cpu=cpu))["M1", "H1"]
    assert h["holm_significant"] and h["credit"]["missing_controls"] == [] and not h["supported"]


PILOT = Path(__file__).resolve().parents[1] / "data" / "physcut" / "pilot"


@pytest.mark.skipif(not (PILOT / "cpu_controls.npz").exists(), reason="pilot controls not local")
@pytest.mark.parametrize("key", ["CV", "NN"])
def test_real_pilot_controls_do_not_pass_h1(tmp_path, key):
    man = json.loads((Path(__file__).resolve().parents[1] / "kaggle/datasets/physcut-pilot/manifest.json").read_text())
    as_model(tmp_path, man, PILOT / "cpu_controls.npz", key)
    res = A.analyse(tmp_path, man, n_boot=2000, cpu=PILOT / "cpu_controls.npz")
    assert not hyp(res)["M1", "H1"]["supported"]
    assert res["models"]["M1"]["primary"]["pooled"]["ideal_R"] == pytest.approx(1, abs=0.1)


def test_scenes_without_the_no_screen_set(tmp_path):
    man = manifest(5)
    write(tmp_path, man, p=dict(cam1=0.2, cam2=0.2, noscreen=0.3))
    keep = lambda v: not (v.endswith("_noscreen") and int(v.split("_")[1]) >= 2)
    for folder in tmp_path.iterdir():
        d = dict(np.load(folder / "surprise.npz"))
        mask = np.array([keep(str(v)) for v in d["video_ids"]])
        for k, a in d.items():
            if a.ndim and len(a) == len(mask):
                d[k] = a[mask]
        np.savez(folder / "surprise.npz", **d)
    for s in man["scenes"]:
        s["clips"] = {n: c for n, c in s["clips"].items() if keep(f"{s['property']}_{s['seed']}_{n}")}
    res = A.analyse(tmp_path, man, n_boot=200)
    assert pooled(res)["P_noscreen"]["estimate"] == pytest.approx(0.3, abs=0.01)
    assert pooled(res)["P0"]["estimate"] == pytest.approx(0.2, abs=0.01)

    for s in man["scenes"]:                                      # none at all
        s["clips"] = {n: c for n, c in s["clips"].items() if not n.endswith("_noscreen")}
    for folder in tmp_path.iterdir():
        d = dict(np.load(folder / "surprise.npz"))
        mask = np.array([not str(v).endswith("_noscreen") for v in d["video_ids"]])
        for k, a in d.items():
            if a.ndim and len(a) == len(mask):
                d[k] = a[mask]
        np.savez(folder / "surprise.npz", **d)
    res = A.analyse(tmp_path, man, n_boot=200)
    assert pooled(res)["P_noscreen"] is None and pooled(res)["acc4_noscreen"] is None
    assert hyp(res)["M1", "H1"]["no_screen_effect"] is False
    json.dumps(res)


def test_fallback_when_h_is_wholly_below_zero():
    r = A.relative([(q, dict(P_cam1=p, H=-1.0)) for q in A.POOLED for p in (1, 2, 3)], A.POOLED, n_boot=100)
    assert r["kind"] == "P/SD" and r["estimate"] == pytest.approx(2)


def test_ideal_r_comes_from_the_manifest(tmp_path):
    man = manifest()
    write(tmp_path, man)
    assert pooled(A.analyse(tmp_path, man, n_boot=100))["ideal_R"] is None
    for s in man["scenes"]:
        s["ideal"] = dict(P=2.0 if s["property"] == "solidity" else 1.0, H=2.0)
    res = A.analyse(tmp_path, man, n_boot=100)
    assert pooled(res)["ideal_R"] == pytest.approx(0.75)
    assert res["models"]["M2"]["primary"]["per_property"]["support"]["ideal_R"] == pytest.approx(0.5)


def test_null_h1_is_read_only_with_a_no_screen_effect(tmp_path):
    man = manifest()
    write(tmp_path / "a", man)
    assert hyp(A.analyse(tmp_path / "a", man, n_boot=200))["M1", "H1"]["null_interpretable"] is False
    write(tmp_path / "b", man, p=dict(noscreen=0.3))
    assert hyp(A.analyse(tmp_path / "b", man, n_boot=200))["M1", "H1"]["null_interpretable"] is True


def test_cut_above_violation_compares_with_camera_1_only(tmp_path):
    man = manifest()
    write(tmp_path, man, p=dict(cam1=0.2, cam2=5.0), cut=1.0, noise=0)
    assert pooled(A.analyse(tmp_path, man, n_boot=100))["cut_above_violation"] == 1.0


def split(tmp_path, model="M1", cut=None):
    """Turn PILOT_<model> into two halves by scene; `cut` = how many scenes go to half 1."""
    whole = tmp_path / f"PILOT_{model}_physcut_s1"
    for name in ("surprise.npz", "latent_copy.npz"):
        if not (whole / name).exists():
            continue
        d = dict(np.load(whole / name))
        scene = [str(v).rsplit("_", 2)[0] for v in d["video_ids"]]
        first = set(sorted(set(scene))[::2])
        for h, keep in ((1, True), (2, False)):
            mask = np.array([(s in first) == keep for s in scene])
            (tmp_path / f"{whole.name}_h{h}").mkdir(exist_ok=True)
            np.savez(tmp_path / f"{whole.name}_h{h}" / name,
                     **{k: a[mask] if a.ndim and len(a) == len(mask) else a for k, a in d.items()})
        (whole / name).unlink()


def test_halves_are_joined(tmp_path):
    man = manifest()
    write(tmp_path, man, p=dict(cam1=0.2, cam2=0.2), shift=0.5, latent=0.01)
    cpu = cpu_file(tmp_path, man, p=0.01)
    before = A.analyse(tmp_path, man, n_boot=300, cpu=cpu)
    for m in ("M1", "M1H", "M2", "M0r"):
        split(tmp_path, m)
    after = A.analyse(tmp_path, man, n_boot=300, cpu=cpu)
    assert after == before


def test_every_scene_exactly_once_across_halves(tmp_path):
    man = manifest(4)
    for name, damage, msg in (
            ("lone", lambda d: (d / "PILOT_M1_physcut_s1_h2" / "surprise.npz").unlink(), "both halves"),
            ("twice", lambda d: (d / "PILOT_M1_physcut_s1_h2" / "surprise.npz").write_bytes(
                (d / "PILOT_M1_physcut_s1_h1" / "surprise.npz").read_bytes()), "more than one half")):
        d = tmp_path / name
        write(d, man, models=("M1",))
        split(d)
        damage(d)
        with pytest.raises(A.Stop, match=msg):
            A.analyse(d, man, n_boot=50)
    d = tmp_path / "gone"                                   # a scene in neither half
    write(d, man, models=("M1",))
    split(d)
    f = d / "PILOT_M1_physcut_s1_h1" / "surprise.npz"
    z = dict(np.load(f))
    mask = np.array([not str(v).startswith("support_0_") for v in z["video_ids"]])
    np.savez(f, **{k: a[mask] if a.ndim and len(a) == len(mask) else a for k, a in z.items()})
    with pytest.raises(A.Stop, match="missing"):
        A.analyse(d, man, n_boot=50)


def test_main_subsets_are_accepted_and_nothing_else_may_be_missing(tmp_path):
    man = manifest()
    write(tmp_path, man, p=dict(cam1=0.2, cam2=0.2, cut=0.05), shift=0.5, latent=0.01)
    cpu = cpu_file(tmp_path, man, p=0.01)
    full = A.analyse(tmp_path, man, n_boot=500, cpu=cpu)
    keep = {("surprise", "M0r"): ("cam1", "cam2"), **{("latent_copy", m): ("cam1", "shift") for m in A.CONFIRMATORY}}

    def cut_file(path, drop):
        d = dict(np.load(path))
        mask = np.array([not drop(str(v)) for v in d["video_ids"]])
        np.savez(path, **{k: a[mask] if a.ndim and len(a) == len(mask) else a for k, a in d.items()})

    for m in (*A.CONFIRMATORY, A.RANDOM):
        folder = tmp_path / f"PILOT_{m}_physcut_s1"
        for name in ("surprise", "latent_copy"):
            f = folder / f"{name}.npz"
            if f.exists() and (name, m) in keep:
                cut_file(f, lambda v: v.rsplit("_", 1)[1] not in keep[name, m])
        folder.rename(tmp_path / f"MAIN_{m}_physcut_s1")
    res = A.analyse(tmp_path, man, prefix="MAIN", n_boot=500, cpu=cpu)
    assert res["hypotheses"] == full["hypotheses"] and res["training_rule"] == full["training_rule"]
    r = res["models"]["M0r"]["primary"]["pooled"]
    assert r["P0"] and r["P1"] is None and r["H"] is None and r["R"] is None
    assert res["latent_copy_comparison"]["M1"]["quantity"] == "P_cam1"
    json.dumps(res)

    for file, drop in (("MAIN_M0r_physcut_s1/surprise.npz", "support_3_A1_cam2"),
                       ("MAIN_M1_physcut_s1/latent_copy.npz", "support_3_B2_shift"),
                       ("MAIN_M2_physcut_s1/surprise.npz", "solidity_1_A2_cut")):
        saved = (tmp_path / file).read_bytes()
        cut_file(tmp_path / file, lambda v: v == drop)
        with pytest.raises(A.Stop, match="missing"):
            A.analyse(tmp_path, man, prefix="MAIN", n_boot=50)
        (tmp_path / file).write_bytes(saved)
