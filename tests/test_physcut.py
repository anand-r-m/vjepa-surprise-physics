"""PhysCut generator tests. Seeds 9000+ (0..999 are reserved for the main set)."""
import os
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("mujoco")
os.environ.setdefault("MUJOCO_GL", "egl")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from physcut.assemble import CLIPS, assemble, is_possible          # noqa: E402
from physcut.scenes import PROPERTIES, make_params, simulate       # noqa: E402


def test_assemble_labels_and_join():
    renders = {(c, k): np.full((100, 2, 2, 3), 10 * i + j, np.uint8)
               for i, c in enumerate("AB") for j, k in enumerate(("cam1", "cam2", "shift", "noscreen"))}
    clips = assemble(renders, 40)
    assert len(clips) == 18 and set(clips) == set(CLIPS)
    assert sorted((c, o) for c, o, v in CLIPS if v == "shift") == [("A", 1), ("B", 2)]
    assert [is_possible("A", 1), is_possible("B", 2), is_possible("A", 2), is_possible("B", 1)] == [True, True, False, False]
    x = clips[("A", 2, "cut")]                   # context A on cam1, outcome of sim B on cam2
    assert (x[39] == 0).all() and (x[40] == 11).all()
    assert (clips[("B", 2, "cam2")] == 11).all()


def test_params_and_physics_are_deterministic():
    for prop in PROPERTIES:
        assert make_params(prop, 9000) == make_params(prop, 9000)
        p = make_params(prop, 9000)
        np.testing.assert_array_equal(simulate(p, "A")["qpos"], simulate(p, "A")["qpos"])


def test_informative_rule():
    from physcut.checks import empty_place_windows, informative
    vis = np.zeros(100, bool)
    vis[:30] = vis[42:] = True
    ball = np.ones(100, bool)
    pairs = informative(vis, 36, ball)
    assert pairs and all(14 <= 4 * w <= 28 for w, _ in pairs)
    assert informative(vis, 36, np.zeros(100, bool)) == []
    empty = np.zeros(100, bool)
    assert empty_place_windows(pairs, empty, 36) == 0
    empty[:36] = True
    assert empty_place_windows(pairs, empty, 36) > 0
    vis[42:] = False
    assert informative(vis, 36, ball) == []


def test_extrapolation_beats_copying_on_a_moving_square():
    from physcut.controls import extrapolate
    def frame(x):
        f = np.full((64, 64, 3), 40, np.uint8)
        f[20:36, x:x + 16] = np.random.default_rng(0).integers(100, 255, (16, 16, 3))
        return f
    frames = [frame(4 + 3 * k) for k in range(6)]
    pred = extrapolate(frames[0], frames[1], np.full((64, 64, 3), 40, np.uint8), 4)
    for p, truth in zip(pred, frames[2:]):
        assert np.abs(p.astype(int) - truth).mean() < .5 * np.abs(frames[1].astype(int) - truth).mean()


@pytest.fixture(scope="module", params=PROPERTIES)
def scene(request):
    from physcut.checks import Rejected, build_scene
    try:
        import mujoco
        mujoco.GLContext(8, 8).free()
    except Exception as e:                       # pragma: no cover - no EGL device
        pytest.skip(f"no GL context: {e}")
    for seed in range(9000, 9010):              # first accepted seed; rejection is normal
        try:
            return build_scene(request.param, seed)
        except Rejected:
            pass
    pytest.fail("ten rejections in a row")


def test_clips_no_seam_and_reuse(scene):
    t, clips = scene["t_star"], scene["clips"]
    assert len(clips) == 18
    assert all(v.shape == (100, 288, 288, 3) and v.dtype == np.uint8 for v in clips.values())
    for v in ("cam1", "cam2", "cut"):
        for tt in (t - 1, t):
            np.testing.assert_array_equal(clips[("A", 1, v)][tt], clips[("B", 2, v)][tt])
    for v in ("cam1", "cam2", "cut", "noscreen"):
        for o in (1, 2):
            np.testing.assert_array_equal(clips[("A", o, v)][t:], clips[("B", o, v)][t:])
        for c in "AB":
            np.testing.assert_array_equal(clips[(c, 1, v)][:t], clips[(c, 2, v)][:t])
    np.testing.assert_array_equal(clips[("A", 1, "cam1")][:t], clips[("A", 1, "cut")][:t])
    np.testing.assert_array_equal(clips[("A", 1, "cam2")][t:], clips[("A", 1, "cut")][t:])
    np.testing.assert_array_equal(clips[("A", 1, "cam1")][:t], clips[("A", 1, "shift")][:t])
    assert min(scene["checks"]["informative_windows"].values()) >= 3
    if scene["params"]["property"] == "permanence":
        assert min(scene["checks"]["empty_place_windows"].values()) >= 2


def test_shift_matches_ideal_predictor(scene):
    """Brute force over the windows from the finished clips: H = P(cam1) within 10%."""
    from vjepa_study.amend import to_model_res
    t, clips = scene["t_star"], scene["clips"]
    f = {k: to_model_res(clips[k][::2][:48]) for k in clips}
    d = lambda a, b: np.abs(f[a] - f[b]).mean(axis=(1, 2, 3))
    out = (d(("A", 1, "cam1"), ("A", 2, "cam1")) + d(("B", 1, "cam1"), ("B", 2, "cam1"))) / 2
    moved = (d(("A", 1, "shift"), ("A", 1, "cam1")) + d(("B", 2, "shift"), ("B", 2, "cam1"))) / 2
    ctxd, raw = d(("A", 1, "cam1"), ("B", 1, "cam1")), np.arange(48) * 2
    P, H = np.zeros((17, 5)), np.zeros((17, 5))
    for w in range(17):
        for i, c in enumerate((2, 4, 6, 8, 10)):
            cx, pred = np.arange(2 * w, 2 * w + c), np.arange(2 * w + c, 2 * w + 16)
            if ((ctxd[cx] > 0) & (raw[cx] < t)).any() and not (out[cx] > 0).any():
                P[w, i] = out[pred].mean()
            if (raw[cx] < t).all():
                H[w, i] = moved[pred].mean()
    assert P.mean() > 0 and H.mean() == pytest.approx(P.mean(), rel=0.1)
    ideal = scene["checks"]["ideal"]
    assert ideal["P"] == pytest.approx(P.mean(), rel=1e-5) and ideal["H"] == pytest.approx(H.mean(), rel=1e-5)
    assert ideal["R"] == pytest.approx(ideal["P"] / ideal["H"])


def test_ideal_predictor_on_synthetic_differences():
    from physcut.ideal import SAMPLED, ideal_h, ideal_p, shift_weights
    t = 40
    after = (SAMPLED >= t).astype(float)
    context = np.where(SAMPLED < 20, 0.5, 0.0)
    want = sum(after[2 * w + c:2 * w + 16].mean() for w in range(17) for c in (2, 4, 6, 8, 10)
               if 2 * w < 10 and 2 * (2 * w + c - 1) < t) / 85
    assert ideal_p(after, context, t) == pytest.approx(want) and want > 0
    assert ideal_p(after, np.zeros(48), t) == 0                # nothing in the context tells them apart
    assert ideal_p(np.zeros(48), context, t) == 0
    assert ideal_p(after, context * 1e-9, t) == pytest.approx(want)            # no cutoff on a context
    sliver = after.copy()
    sliver[9] = 1e-9                                                           # any difference counts as seen
    assert ideal_p(sliver, context, t) < want
    assert ideal_h(np.zeros(48), t) == 0
    assert ideal_h(after, t) == pytest.approx(shift_weights(t) @ after)
    assert ideal_h(np.ones(48), 96) == pytest.approx(1.0)      # every context before t*


def test_context_and_outcome_pixels_disjoint_and_copy_residual_zero(scene):
    """No pixel differs both between contexts and between outcomes, so a pixelwise copy predictor
    at a fixed C scores impossible minus possible exactly 0."""
    t, clips = scene["t_star"], scene["clips"]
    assert not any(scene["checks"]["context_outcome_overlap_px"].values())
    for v in ("cam1", "cam2", "cut"):
        f = {k: clips[(*k, v)].astype(np.int32) for k in (("A", 1), ("A", 2), ("B", 1), ("B", 2))}
        for last in (t - 5, t - 1, t + 3):
            err = {k: np.abs(x[last + 1:] - x[last]).sum(dtype=np.int64) for k, x in f.items()}
            assert err["A", 2] + err["B", 1] == err["A", 1] + err["B", 2]
