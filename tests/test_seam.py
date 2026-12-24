import importlib, sys
from pathlib import Path
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "kaggle" / "common"), str(ROOT / "kaggle" / "seam")]
import seam_lib


def clips():
    rng = np.random.default_rng(0)
    pos = rng.integers(20, 200, (12, 16, 16, 3), dtype=np.uint8)
    imp = pos.copy()
    imp[6:] += rng.integers(0, 3, imp[6:].shape, dtype=np.uint8)      # noise seam
    imp[8:, 4:8, 4:8] = 255                                           # visible content
    return imp, pos


def test_modes_split_the_difference():
    imp, pos = clips()
    fix, only = seam_lib.seam(imp, pos, "fix"), seam_lib.seam(imp, pos, "only")
    vis = ~seam_lib.near_mask(imp, pos)[..., 0]
    assert vis[8:, 4:8, 4:8].all() and vis.sum() == 4 * 16
    assert (fix[vis] == imp[vis]).all() and (fix[~vis] == pos[~vis]).all()
    assert (only[vis] == pos[vis]).all() and (only[~vis] == imp[~vis]).all()
    assert np.abs(only.astype(int) - pos).max() <= seam_lib.TOL and (only != pos).any()
    assert (fix[:8] == pos[:8]).all()


def test_no_uint8_wraparound():
    a, b = np.zeros((1, 1, 1, 3), np.uint8), np.full((1, 1, 1, 3), 255, np.uint8)
    assert not seam_lib.near_mask(a, b).any()


@pytest.fixture
def rl():
    import run_lib
    return seam_lib.install(importlib.reload(run_lib))


DEV = ROOT / "kaggle" / "datasets" / "intphys-dev-npz"


@pytest.mark.skipif(not DEV.exists(), reason="dev npz not local")
def test_on_real_scene(rl):
    base = dict(dataset="ipdev", subset=dict(scenes=["O1/01"]), members="all")
    clean = list(rl.iter_items(base, DEV))
    get = lambda mode, members="all", **k: list(rl.iter_items(dict(base, members=members, edit=dict(name="seam", mode=mode, **k)), DEV))
    fix, only = get("fix"), get("only", "impossible")
    assert [i["video_id"] for i in fix] == [i["video_id"] for i in clean]
    assert [i["video_id"] for i in only] == [i["video_id"] for i in clean if i["label"] == 1]
    for c, f in zip(clean, fix):
        assert (f["frames"] == c["frames"]).all() == (c["label"] == 0)
    e = dict(name="seam", mode="fix", blur="mid")
    out, m = rl.apply_run_edit(fix[0], e, 1)
    ref, _ = rl.apply_run_edit(clean[0], dict(name="blur", strength="mid"), 1)
    assert m == 1 and (out == ref).all()
    assert rl.apply_run_edit(fix[1], dict(name="seam", mode="fix"), 1)[0] is fix[1]["frames"]
