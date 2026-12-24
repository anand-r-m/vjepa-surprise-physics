"""kaggle/physcut on real pilot scenes with a fake model (no GPU, no mujoco)."""
import base64
import importlib
import io
import json
import os
import re
import sys
import tarfile
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "kaggle" / "common"), str(ROOT / "kaggle" / "physcut"), str(ROOT / "scripts"), str(ROOT / "src")]
import pack_physcut  # noqa: E402
import physcut_analysis as A  # noqa: E402
import physcut_lib  # noqa: E402
from test_run_lib import FakeModel  # noqa: E402
from physcut import assemble  # noqa: E402
from vjepa_study import amend, schema  # noqa: E402

PILOT = ROOT / "data" / "physcut" / "pilot"
pytestmark = pytest.mark.skipif(not (PILOT / "manifest.json").exists(), reason="pilot clips not local")
QUIET = dict(log=lambda *a: None)


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    """One pilot scene per property, packed as for Kaggle."""
    if not (PILOT / "permanence_1000_A1_cam1.npz").exists():
        pytest.skip("pilot clips not local")
    scenes = json.loads((PILOT / "manifest.json").read_text())["scenes"]
    pick = [next((s["property"], s["seed"]) for s in scenes if s["property"] == p) for p in A.PROPERTIES]
    root = tmp_path_factory.mktemp("pc")
    return root, pack_physcut.pack(PILOT, root, scenes=pick, processes=1)


@pytest.fixture
def rl():
    import run_lib
    return physcut_lib.install(importlib.reload(run_lib))


class Tagged(FakeModel):
    def __init__(self, name):
        super().__init__()
        self.device, self.seen = name, set()

    def surprise(self, frames, **kw):
        self.seen.add(amend.frame_hash(frames))
        return super().surprise(frames, **kw)


def test_items_match_the_source_clips(data, rl):
    root, man = data
    items = list(rl.iter_items(dict(dataset="physcut", root=str(root), n_gpus=1)))
    assert len(items) == 54 and len({i["video_id"] for i in items}) == 54
    for it in items:
        with np.load(PILOT / f"{it['video_id']}.npz") as z:
            np.testing.assert_array_equal(it["frames"], z["frames"])
            assert it["label"] == int(not z["is_possible"])
        assert it["scene_id"].split("/")[0] == it["block"]
    pairs = {}
    for it in items:
        pairs.setdefault(it["pair_id"], []).append(it["label"])
    assert len(pairs) == 30 and sorted(map(sorted, pairs.values())) == [[0]] * 6 + [[0, 1]] * 24


def test_scene_stays_on_one_gpu_and_run_feeds_analysis(data, rl, tmp_path):
    root, man = data
    models = [Tagged(f"cuda:{i}") for i in range(3)]
    run = dict(run_id="PILOT_M1_physcut_s1", model="M1", dataset="physcut", root=str(root), frame_step=2,
               edit=None, seed=1, baselines=True, store_feats=False, n_gpus=3)
    assert rl.run_one(run, models, tmp_path, **QUIET) == "done"
    for s in man["scenes"]:
        hashes = {c["frame_hash"] for c in s["clips"].values()}
        assert sum(bool(hashes & m.seen) for m in models) == 1
    d = schema.load_surprise(tmp_path / run["run_id"] / "surprise.npz")
    assert d["S"].shape == (54, 17, 5) and d["B1"].shape == d["B2"].shape == d["B3"].shape == (54, 17, 5)
    res = A.analyse(tmp_path, man, n_boot=200)
    assert max(res["copy_max_abs_P"]["M1"].values()) < 1e-6          # the copy guarantee on real clips
    assert res["stop_checks"] == [] and res["missing_runs"] == ["M1H", "M2", "M0r"]


def test_item_order_two_gpus_full_pilot():
    man = json.loads((ROOT / "kaggle" / "datasets" / "physcut-pilot" / "manifest.json").read_text())
    groups = physcut_lib.ordered_scenes(man["scenes"], 2)
    where = {}
    for i, (s, _) in enumerate((s, n) for g in groups for n in physcut_lib.CLIPS for s in g):
        where.setdefault((s["property"], s["seed"]), []).append(i % 2)
    assert len(where) == 30 and all(len(v) == 18 and len(set(v)) == 1 for v in where.values())
    assert sum(v[0] for v in where.values()) == 15


def test_uneven_split_and_hash_mismatch_fail_before_scoring(data, rl, tmp_path):
    root, man = data
    with pytest.raises(ValueError, match="evenly"):
        next(rl.iter_items(dict(dataset="physcut", root=str(root), n_gpus=2)))
    bad = json.loads(json.dumps(man))
    bad["scenes"][-1]["clips"][physcut_lib.CLIPS[-1]]["sha256"] = "0" * 64        # the LAST clip
    for f in root.glob("*.npz"):
        (tmp_path / f.name).symlink_to(f)
    (tmp_path / "manifest.json").write_text(json.dumps(bad))
    with pytest.raises(ValueError, match="hash mismatch"):
        next(rl.iter_items(dict(dataset="physcut", root=str(tmp_path), n_gpus=1)))


def test_other_datasets_are_delegated(rl):
    with pytest.raises(KeyError):
        next(rl.iter_items(dict(dataset="nope")))


@pytest.mark.parametrize("group", ["physcut_pilot_m1", "physcut_pilot_m2"])
def test_built_bundle(group, data, tmp_path, monkeypatch):
    src = ROOT / "kaggle" / group / "run.py"
    if not src.exists():
        pytest.skip("not built")
    text = src.read_text()
    assert "physcut preamble" in text
    blob = base64.b64decode(re.search(r"_B = '([^']+)'", text).group(1))
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tf:
        tf.extractall(tmp_path, filter="data")
    # the pilot kernels are what was pushed: only the shared run code is compared
    assert (tmp_path / "kaggle/common/run_lib.py").read_text() == (ROOT / "kaggle/common/run_lib.py").read_text()
    assert (tmp_path / "kaggle/physcut/physcut_lib.py").exists()
    runs = json.loads((tmp_path / "runs.json").read_text())["runs"]
    assert all(r.get("latent_copy", False) == (r["model"] != "M0r") for r in runs)
    assert all(r["run_id"] == f"PILOT_{r['model']}_physcut_s1" and r["n_gpus"] == 2 and r["precision"] == "fp16"
               and r["frame_step"] == 2 and r["dataset"] == "physcut" for r in runs)


def test_clip_table_matches_the_generator():
    assert physcut_lib.CLIPS == [assemble.clip_name(*c) for c in assemble.CLIPS] and len(physcut_lib.CLIPS) == 18
    assert physcut_lib.SOURCES == assemble.SOURCES


class TokenModel:
    """Smallest model with the wrappers' internals: tokens = 2x2 spatial means of each 2-frame tubelet."""

    def __init__(self):
        import torch
        self.torch, self.device, self.amp_dtype = torch, torch.device("cpu"), None
        self.res, self.patch, self.tub, self.fpc = 4, 2, 2, 16

    def target_encoder(self, pieces, masks=None):
        x = pieces.unfold(2, 2, 2).mean(-1)                                  # (B,3,8,4,4)
        x = x.unfold(3, 2, 2).unfold(4, 2, 2).mean((-1, -2))                 # (B,3,8,2,2)
        x = x.permute(0, 2, 3, 4, 1).reshape(x.shape[0], 32, 3)
        return x if masks is None else x[:, masks[0][0]]

    def _window_losses(self, pieces, ctx_len, h=None):
        if h is None:
            h = self.torch.nn.functional.layer_norm(self.target_encoder(pieces), (3,))
        return pieces.new_zeros(len(pieces)), h

    def surprise(self, frames, ctx=(2, 4), **kw):
        W = self.torch.as_tensor(frames).float().permute(3, 0, 1, 2)[None]   # one window
        h = None
        for c in ctx:
            _, h = self._window_losses(W, c, h)
        return dict(S=np.zeros((1, len(ctx))))


def test_latent_copy_is_zero_for_a_still_clip_and_uses_context_only():
    store = {}
    m = physcut_lib.LatentCopyModel(TokenModel(), store, amend.frame_hash)
    frames = np.random.default_rng(0).integers(0, 255, (16, 4, 4, 3)).astype(np.uint8)
    still = np.repeat(frames[:1], 16, axis=0)
    m.surprise(still, ctx=(2, 4))
    assert np.allclose(store[amend.frame_hash(still)], 0, atol=1e-6)
    m.surprise(frames, ctx=(2, 4))
    got = store[amend.frame_hash(frames)]
    h = m.mdl.torch.nn.functional.layer_norm(m.mdl.target_encoder(m.mdl.torch.as_tensor(frames).float().permute(3, 0, 1, 2)[None]), (3,))[0]
    for j, c in enumerate((2, 4)):
        k = c // 2
        want = (h[4 * k:] - h[4 * (k - 1):4 * k].repeat(8 - k, 1)).abs().mean()
        assert got[0, j] == pytest.approx(float(want), rel=1e-5)
    assert "_window_losses" not in vars(m.mdl)


def test_latent_copy_run_writes_file(data, rl, tmp_path):
    root, man = data

    class Fake(FakeModel, TokenModel):
        def __init__(self):
            FakeModel.__init__(self)
            TokenModel.__init__(self)

        def surprise(self, frames, ctx=(2, 4, 6, 8, 10), **kw):
            W = self.torch.zeros(17, 3, 16, 4, 4)
            h = None
            for c in ctx:
                _, h = self._window_losses(W, c, h)
            return FakeModel.surprise(self, frames, ctx=ctx, **kw)

    run = dict(run_id="PILOT_M1_physcut_s1", model="M1", dataset="physcut", root=str(root), frame_step=2,
               edit=None, seed=1, baselines=True, store_feats=False, n_gpus=1, latent_copy=True)
    assert rl.run_one(run, Fake(), tmp_path, **QUIET) == "done"
    with np.load(tmp_path / run["run_id"] / "latent_copy.npz") as z:
        assert z["S"].shape == (54, 17, 5) and len(set(z["video_ids"])) == 54
    assert "latent_copy@M1" in A.analyse(tmp_path, man, n_boot=100)["controls"]


def mixed_set(tmp_path, data):
    """The three packed scenes plus an unchanged copy without no-screen clips of each: 3 x 18, 3 x 14."""
    scenes = json.loads((PILOT / "manifest.json").read_text())["scenes"]
    src = tmp_path / "src"
    src.mkdir()
    out = []
    for s in [next(x for x in scenes if x["property"] == p) for p in A.PROPERTIES]:
        short = json.loads(json.dumps(s))
        short["seed"] += 500
        short["clips"] = {}
        for name, c in s["clips"].items():
            (src / f"{name}.npz").symlink_to(PILOT / f"{name}.npz")
            if c["version"] != "noscreen":
                new = name.replace(f"_{s['seed']}_", f"_{short['seed']}_")
                short["clips"][new] = c
                (src / f"{new}.npz").symlink_to(PILOT / f"{name}.npz")
        out += [s, short]
    (src / "manifest.json").write_text(json.dumps(dict(scenes=out)))
    return src, pack_physcut.pack(src, tmp_path / "packed", processes=1)


def test_scenes_without_no_screen_clips_and_wrong_counts(data, rl, tmp_path):
    src, man = mixed_set(tmp_path, data)
    root = tmp_path / "packed"
    assert sorted(len(s["clips"]) for s in man["scenes"]) == [14] * 3 + [18] * 3
    items = list(rl.iter_items(dict(dataset="physcut", root=str(root), n_gpus=3)))
    where = {}
    for i, it in enumerate(items):
        where.setdefault(it["scene_id"], []).append(i % 3)
    assert len(items) == 96 and all(len(set(v)) == 1 and len(v) in (14, 18) for v in where.values())
    with pytest.raises(ValueError, match="evenly"):
        physcut_lib.ordered_scenes(man["scenes"], 2)

    full, short = (next(s for s in man["scenes"] if len(s["clips"]) == n) for n in (18, 14))
    for scene, drop in ((full, 1), (short, 1), (full, 4)):
        bad = json.loads(json.dumps(scene))
        for name in [n for n in bad["clips"] if n.endswith("_noscreen") or len(bad["clips"]) == 14][:drop]:
            del bad["clips"][name]
        match = "disagree" if len(bad["clips"]) == 14 else "expected"
        with pytest.raises(ValueError, match=match):
            physcut_lib.scene_clips(root, bad)

    broken = json.loads((src / "manifest.json").read_text())
    del broken["scenes"][0]["clips"][next(iter(broken["scenes"][0]["clips"]))]
    (src / "manifest.json").write_text(json.dumps(broken))
    with pytest.raises(ValueError, match="expected"):
        pack_physcut.pack(src, tmp_path / "bad", processes=1)


def test_halves_are_disjoint_complete_and_mixed():
    scenes = [dict(property=p, seed=i, clips=dict.fromkeys(physcut_lib.CLIPS if i < 30 else physcut_lib.CLIPS_SCREENED))
              for p, n in (("permanence", 50), ("solidity", 100), ("support", 100)) for i in range(n)]
    halves = [physcut_lib.half_scenes(scenes, h, 2) for h in (1, 2)]
    keys = [{(s["property"], s["seed"]) for s in h} for h in halves]
    assert not keys[0] & keys[1] and len(keys[0] | keys[1]) == 250
    sizes = [sum(len(s["clips"]) for s in h) for h in halves]
    assert abs(sizes[0] - sizes[1]) <= 36 and all(len({s["property"] for s in h}) == 3 for h in halves)
    for h in halves:
        physcut_lib.ordered_scenes(h, 2)                  # each half splits evenly again
    with pytest.raises(ValueError):
        physcut_lib.half_scenes(scenes, 3, 2)


def test_main_groups_are_built_from_the_current_code():
    seen = {}
    for d in sorted((ROOT / "kaggle").glob("physcut_main_*")):
        cfg = json.loads((d / "runs.json").read_text())
        (r,) = cfg["runs"]
        assert r["run_id"] == f"MAIN_{r['model']}_physcut_s1_h{r['half']}" and r["n_gpus"] == 2
        assert cfg["dev_dataset"] == "physcut-main" and r.get("latent_copy", False) == (r["model"] != "M0r")
        assert r.get("latent_versions") == (None if r["model"] == "M0r" else list(A.MAIN_LATENT))
        assert r.get("versions") == (list(A.MAIN_SUBSETS["surprise", "M0r"]) if r["model"] == "M0r" else None)
        meta = json.loads((d / "kernel-metadata.json").read_text())
        assert meta["is_private"] and meta["dataset_sources"] == ["anandrodriguezmenon/physcut-main"]
        blob = base64.b64decode(re.search(r"_B = '([^']+)'", (d / "run.py").read_text()).group(1))
        with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tf:
            for f in ("kaggle/physcut/physcut_lib.py", "kaggle/common/run_lib.py"):
                assert tf.extractfile(f).read().decode() == (ROOT / f).read_text()
        seen.setdefault(r["model"], []).append(r["half"])
    assert seen == {m: [1, 2] for m in ("M0r", "M1", "M1H", "M2")}


class Counting(TokenModel):
    """TokenModel over the real window layout (17 windows, batches of 6); counts context encodings."""

    def __init__(self):
        super().__init__()
        self.encodings = 0

    def target_encoder(self, pieces, masks=None):
        self.encodings += masks is not None
        return super().target_encoder(pieces, masks)

    def surprise(self, frames, ctx=(2, 4, 6, 8, 10), **kw):
        x = self.torch.as_tensor(frames[::2][:48]).float().permute(3, 0, 1, 2)
        W = self.torch.stack([x[:, 2 * w:2 * w + 16] for w in range(17)])
        for a in range(0, 17, 6):
            h = None
            for c in ctx:
                _, h = self._window_losses(W[a:a + 6], c, h)
        return dict(S=np.zeros((17, len(ctx))))


def test_reusing_context_tokens_gives_identical_numbers():
    rng = np.random.default_rng(0)
    head = rng.integers(0, 255, (40, 4, 4, 3)).astype(np.uint8)
    clips = [np.concatenate([head, rng.integers(0, 255, (60, 4, 4, 3)).astype(np.uint8)]) for _ in range(3)]
    ctx = (2, 4, 6, 8, 10)
    out = {}
    for size in (0, 32):                                      # without and with reuse
        store, m = {}, Counting()
        w = physcut_lib.LatentCopyModel(m, store, amend.frame_hash)
        w.CACHE = size
        for f in clips:
            w.surprise(f, frame_step=2, ctx=ctx, stride=2)
        out[size] = (store, m.encodings)
    assert out[0][1] == 45 and out[32][1] == 45 - 2 * 5       # the first batch of clips 2 and 3 is reused
    for k, v in out[0][0].items():
        np.testing.assert_array_equal(out[32][0][k], v)
    skipped = physcut_lib.LatentCopyModel(Counting(), {}, amend.frame_hash, wanted=set())
    skipped.surprise(clips[0], frame_step=2, ctx=ctx)
    assert skipped.store == {} and skipped.mdl.encodings == 0


@pytest.mark.parametrize("model", ["M1", "M0r"])
def test_main_subsets_end_to_end(data, rl, tmp_path, model):
    root, man = data
    cfg = json.loads((ROOT / "kaggle" / f"physcut_main_m1_{model}_h1" / "runs.json").read_text())["runs"][0]

    class Fake(FakeModel, TokenModel):
        def __init__(self):
            FakeModel.__init__(self)
            TokenModel.__init__(self)

        def surprise(self, frames, ctx=(2, 4, 6, 8, 10), **kw):
            W = self.torch.zeros(17, 3, 16, 4, 4)
            h = None
            for c in ctx:
                _, h = self._window_losses(W, c, h)
            return FakeModel.surprise(self, frames, ctx=ctx, **kw)

    run = dict(cfg, run_id=f"MAIN_{model}_physcut_s1", root=str(root), n_gpus=1, half=None)
    assert rl.run_one(run, Fake(), tmp_path, **QUIET) == "done"
    folder = tmp_path / run["run_id"]
    d = schema.load_surprise(folder / "surprise.npz")
    assert len(d["video_ids"]) == (54 if model == "M1" else 24)          # M0r: cam1 and cam2 only
    if model == "M1":
        with np.load(folder / "latent_copy.npz") as z:
            assert sorted({str(v).rsplit("_", 1)[1] for v in z["video_ids"]}) == ["cam1", "shift"]
            assert len(z["video_ids"]) == 18
    res = A.analyse(tmp_path, man, prefix="MAIN", n_boot=100)
    assert model in res["models"]
    with pytest.raises(A.Stop):                        # the same files are incomplete for any other prefix or model
        A.load_grids(folder / ("latent_copy.npz" if model == "M1" else "surprise.npz"), man, ("S",))
