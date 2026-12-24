"""kaggle/latent_ideal: with raw pixels as the "target features", the score's own window, batch, mask and loss
code must give back the pixel ideal predictor's P and H (real main-set scenes, CPU, no model weights)."""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pytest

torch = pytest.importorskip("torch")
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "kaggle" / "physcut"), str(ROOT / "kaggle" / "latent_ideal"), str(ROOT / "src")]
import latent_ideal_lib as lib  # noqa: E402
from physcut import ideal  # noqa: E402
from vjepa_study import amend  # noqa: E402
from vjepa_study.models import common  # noqa: E402

DATA = ROOT / "kaggle" / "datasets" / "physcut-main"
pytestmark = pytest.mark.skipif(not (DATA / "permanence_0.npz").exists(), reason="main set not local")
ORDER = lib.scene_order(json.loads((DATA / "manifest.json").read_text())["scenes"]) if (DATA / "manifest.json").exists() else []


def pixel_tokens(x, *_):
    """(B,3,16,H,W) -> (B, tokens, 1536): tubelet by tubelet, 16 px patches, raw values."""
    B, _, T, H, _ = x.shape
    g = H // 16
    return x.reshape(B, 3, T // 2, 2, g, 16, g, 16).permute(0, 2, 4, 6, 1, 3, 5, 7).reshape(B, T // 2 * g * g, -1)


def pixel_model(kind, monkeypatch):
    """The real wrapper class without weights: only its target encoder and preprocessing are replaced."""
    from vjepa_study.models.m1_vjepa import M1VJEPA
    from vjepa_study.models.m2_vjepa2 import M2VJEPA2
    m = object.__new__(M1VJEPA if kind == "M1" else M2VJEPA2)
    m.torch, m.F, m.device = torch, torch.nn.functional, torch.device("cpu")
    m.res, m.patch, m.tub, m.fpc, m.amp_dtype = 224, 16, 2, 16, None     # 224 for both: that is where P is defined
    m.bw = 6 if kind == "M1" else 4
    if kind == "M1":
        common.use_repo(common.external_dir("jepa-intuitive-physics") / "evaluation_code")
        import evals.intuitive_physics.utils as ut
        m.ut, m.target_encoder = ut, lambda x, masks: [pixel_tokens(x)]
    else:
        common.use_repo(common.external_dir("vjepa2"), stub_videomae=False)
        m.mask_index, m.target_encoder = 0, pixel_tokens
    from src.masks.utils import apply_masks
    m.apply_masks = apply_masks
    monkeypatch.setattr(torch.nn.functional, "layer_norm", lambda x, *a, **k: x)
    monkeypatch.setattr(common, "preprocess", lambda f, res, device: torch.from_numpy(amend.to_model_res(f, res)).permute(0, 3, 1, 2))
    return lib.drop_predictor(m)


def test_order_takes_turns():
    assert [(s["property"], s["seed"]) for s in ORDER[:4]] == [("permanence", 0), ("solidity", 0), ("support", 0), ("permanence", 1)] \
        or [s["property"] for s in ORDER[:4]] == ["permanence", "solidity", "support", "permanence"]
    assert len(ORDER) == 250 and len({(s["property"], s["seed"]) for s in ORDER}) == 250


@pytest.mark.parametrize("kind,index", [("M1", 0), ("M1", 1), ("M1", 2), ("M2", 40), ("M2", 91), ("M2", 200)])
def test_pixels_as_features_give_the_pixel_ideal(kind, index, monkeypatch):
    s = ORDER[index]
    clips, _, masks, P, H = lib.load_scene(DATA, s)
    np.testing.assert_allclose([P, H], [s["ideal"]["P"], s["ideal"]["H"]], rtol=1e-6)
    m = pixel_model(kind, monkeypatch)
    d = lib.scene_d(m, clips)
    got = lib.ideal_values(d, masks)
    print(s["property"], s["seed"], "got", got, "pixel ideal", (P, H), "masked", {k: int(v.sum()) for k, v in masks.items()})
    np.testing.assert_allclose(got, [s["ideal"]["P"], s["ideal"]["H"]], rtol=1e-4)
    h = lib.target_features(m, clips["A1_cam1"])
    assert (lib.latent_d(m, h, lib.target_features(m, clips["A1_cam1"])) == 0).all()      # identical clips
    assert (masks["P_A"] == masks["P_B"]).all() and not (masks["P_A"] & (d[0] == 0)).all()


def test_run_saves_a_prefix_and_respects_the_deadline(tmp_path, monkeypatch):
    fake = lambda m, clips: np.ones((4, 17, 5), np.float32)
    monkeypatch.setattr(lib, "scene_d", fake)
    lib.run({"X": [None, None], "Y": [None, None]}, DATA, tmp_path, time.time() + 60, lambda *a: None, limit=5)
    for k in "XY":
        with np.load(tmp_path / f"LATENT_IDEAL_{k}" / "latent_ideal.npz") as z:
            assert list(z["order"]) == [0, 1, 2, 3, 4] and z["d"].shape == (5, 4, 17, 5) and z["mask_H"].dtype == bool
    slow = lambda m, clips: (time.sleep(1.5), fake(m, clips))[1]
    monkeypatch.setattr(lib, "scene_d", slow)
    lib.run({"Z": [None, None]}, DATA, tmp_path, time.time() + 15, lambda *a: None)
    with np.load(tmp_path / "LATENT_IDEAL_Z" / "latent_ideal.npz") as z:
        n = len(z["order"])
        assert 0 < n < 40 and list(z["order"]) == list(range(n))


def test_gpu_check_on_a_tiny_model():
    """The kernel's check: passes against scores stored by the unmodified pipeline, raises on wrong ones."""
    import physcut_lib
    from vjepa_study.models.m0r import M0r
    build = lambda: M0r(init_seed=0, model_name="vit_base", resolution=32, device="cpu", batch_windows=4)
    fr = np.random.default_rng(0).integers(0, 255, (60, 40, 40, 3), dtype=np.uint8)
    store = {}
    S = physcut_lib.LatentCopyModel(build(), store, amend.frame_hash).surprise(fr, frame_step=2, ctx=lib.CTX)["S"]
    copy = store[amend.frame_hash(fr)]
    r = lib.check_against_stored(build(), fr, S, copy, lambda *a: None, "x")
    assert r["features_equal_full_pipeline"] and r["S_max_abs_diff"] < 1e-6 and r["latent_copy_max_abs_diff"] < 1e-6
    for s, c in ((S + .01, copy), (S, copy + .01)):
        with pytest.raises(RuntimeError):
            lib.check_against_stored(build(), fr, s, c, lambda *a: None, "x")
