"""Main-set mode: freeze refusal, and the mode itself on seeds from 2000 with small counts."""
import json
import os
import sys
from pathlib import Path

import pytest

pytest.importorskip("mujoco")
os.environ.setdefault("MUJOCO_GL", "egl")
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src"), str(ROOT / "kaggle" / "physcut")]
import make_physcut as M  # noqa: E402
import pack_physcut  # noqa: E402
import physcut_lib  # noqa: E402

BLOCK = "# x\n\nFrozen: yes is needed.\n\n## Freeze block\nFrozen: {}. Date: .\n"
QUIET = dict(log=lambda *a: None)


@pytest.fixture
def unfrozen(tmp_path, monkeypatch):
    f = tmp_path / "prereg.md"
    f.write_text(BLOCK.format("no"))
    monkeypatch.setattr(M, "PREREG", f)
    return f


def test_freeze_block_is_read(tmp_path):
    f = tmp_path / "p.md"
    for text, ok in ((BLOCK.format("yes"), True), (BLOCK.format("no"), False), ("Frozen: yes\n", False)):
        f.write_text(text)
        if ok:
            M.require_frozen(f)
        else:
            with pytest.raises(SystemExit, match="Frozen: yes"):
                M.require_frozen(f)


def test_main_set_refuses_before_the_freeze(unfrozen, tmp_path, monkeypatch):
    out = tmp_path / "main"
    for start in (0, 999):
        with pytest.raises(SystemExit, match="refusing"):
            M.run_main(out, dict(solidity=1), start_seed=start, **QUIET)
    monkeypatch.setattr(M, "run_main", lambda *a, **k: pytest.fail("rendered while unfrozen"))
    with pytest.raises(SystemExit, match="refusing"):
        M.main_set(type("A", (), dict(out=str(out), processes=4)))
    assert not out.exists()


COUNTS = dict(permanence=4, solidity=4, support=4)


@pytest.fixture(scope="module")
def main_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("main")
    M.run_main(out, COUNTS, start_seed=2000, processes=4, n_noscreen=2, **QUIET)
    return out


def test_main_mode(main_dir):
    man = json.loads((main_dir / "manifest.json").read_text())
    for prop, n in COUNTS.items():
        s = [x for x in man["scenes"] if x["property"] == prop]
        assert [len(x["clips"]) for x in s] == [18, 18, 14, 14]
        seeds = [x["seed"] for x in s]
        rejected = [r for r in man["rejected"] if r["property"] == prop]
        assert seeds == sorted(seeds) and all(r["reason"] for r in rejected)
        # the first accepted: every seed up to the last one is either accepted or a logged reject
        assert sorted(seeds + [r["seed"] for r in rejected]) == list(range(2000, seeds[-1] + 1))
    listed = {n for s in man["scenes"] for n in s["clips"]}
    assert {p.stem for p in main_dir.glob("*.npz")} == listed


def test_main_mode_resumes_to_the_same_result(main_dir):
    before = json.loads((main_dir / "manifest.json").read_text())
    sha = lambda m: [(s["property"], s["seed"], {n: c["sha256"] for n, c in s["clips"].items()}) for s in m["scenes"]]
    victim = before["scenes"][-1]                          # as if interrupted while this scene was rendering
    (main_dir / "scenes" / f"{victim['property']}_{victim['seed']}.json").unlink()
    kept = main_dir / f"{next(iter(before['scenes'][0]['clips']))}.npz"
    stamp = kept.stat().st_mtime_ns
    M.run_main(main_dir, COUNTS, start_seed=2000, processes=2, n_noscreen=2, **QUIET)
    after = json.loads((main_dir / "manifest.json").read_text())
    assert sha(after) == sha(before) and after["rejected"] == before["rejected"]
    assert kept.stat().st_mtime_ns == stamp                # finished scenes are not rendered again


def test_main_set_packs_and_splits(main_dir, tmp_path):
    packed = pack_physcut.pack(main_dir, tmp_path / "physcut-main", processes=4)
    assert sorted(len(s["clips"]) for s in packed["scenes"]) == [14] * 6 + [18] * 6
    assert json.loads((tmp_path / "physcut-main" / "dataset-metadata.json").read_text())["isPrivate"]
    seen = {}
    for half in (1, 2):
        items = list(physcut_lib.physcut_items(dict(root=str(tmp_path / "physcut-main"), n_gpus=2, half=half)))
        where = {}
        for i, it in enumerate(items):
            where.setdefault(it["scene_id"], []).append(i % 2)
        assert all(len(set(g)) == 1 and len(g) in (14, 18) for g in where.values())
        assert not set(where) & set(seen)
        seen.update(where)
    assert len(seen) == 12
