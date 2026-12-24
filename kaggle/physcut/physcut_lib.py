"""PhysCut items for run_lib (dataset "physcut"). Same pattern as kaggle/seam: bundled only into
physcut_* groups and patched into the imported run_lib; every other dataset is delegated unchanged.

The dataset holds one npz per scene with the pieces its 18 clips (14 without the no-screen set) are joined from (see
scripts/pack_physcut.py), delta-coded in time, plus manifest.json with a sha256 per clip.

run_lib puts item i on GPU i % n_gpus, so the scenes are interleaved in groups of n_gpus: all
clips of a scene land on the same GPU. A run with "half": 1|2 scores half of the scenes.

Runs with "latent_copy": true also write latent_copy.npz: the error of copying the last context
tubelet's tokens to every predicted tubelet, in the units of S (L1 against the layer-normed target
tokens of the full window). The copied tokens come from the target encoder run on the context
tokens only, so nothing of the future is in them."""
from __future__ import annotations

import hashlib
import json
import os
from collections import OrderedDict
from pathlib import Path

import numpy as np

SLUG = "physcut-pilot"
PAIRS = [("A", 1), ("A", 2), ("B", 1), ("B", 2)]
# version -> (renders before t*, renders from t* on); same table as src/physcut/assemble.py
SOURCES = dict(cam1=("cam1", "cam1"), cam2=("cam2", "cam2"), cut=("cam1", "cam2"),
               shift=("cam1", "shift"), noscreen=("noscreen", "noscreen"))
OUTCOME_SIM = {1: "A", 2: "B"}
CLIPS = [f"{c}{o}_{v}" for v in SOURCES for c, o in PAIRS if v != "shift" or OUTCOME_SIM[o] == c]
CLIPS_SCREENED = [n for n in CLIPS if not n.endswith("_noscreen")]      # 14: a scene without the set
PARTS = tuple(f"head_{c}_{v}" for c in "AB" for v in ("cam1", "cam2", "noscreen")) + tuple(
    f"tail_{c}_{v}" for c in "AB" for v in ("cam1", "cam2", "shift", "noscreen"))


def clip_names(clips, where):
    """The 18 names, or the 14 without the no-screen set; anything else is an error."""
    for want in (CLIPS, CLIPS_SCREENED):
        if set(clips) == set(want):
            return want
    raise ValueError(f"PhysCut {where}: {len(clips)} clips, expected the {len(CLIPS)} or the {len(CLIPS_SCREENED)} "
                     f"named ones; missing from the 18: {sorted(set(CLIPS) - set(clips))[:6]}, "
                     f"unknown: {sorted(set(clips) - set(CLIPS))[:6]}")


def encode(frames):
    """uint8 (T,...) -> first frame plus frame-to-frame differences modulo 256 (lossless)."""
    d = np.array(frames, np.uint8)
    d[1:] -= np.asarray(frames, np.uint8)[:-1]
    return d


def decode(d):
    return np.cumsum(d, axis=0, dtype=np.uint8)


def find_root(run=None):
    """Directory holding the PhysCut manifest.json."""
    given = (run or {}).get("root") or os.environ.get("PHYSCUT_ROOT")
    base = Path("/kaggle/input")
    cands = [Path(given)] if given else [base / SLUG, base / "datasets" / "anandrodriguezmenon" / SLUG,
                                         *(p.parent for p in base.rglob("manifest.json"))]
    for c in cands:
        m = c / "manifest.json"
        if m.exists() and json.loads(m.read_text()).get("physcut"):
            return c
    raise FileNotFoundError(f"no PhysCut manifest.json under {given or base}")


def scene_clips(root, scene):
    """Reassemble the 14 or 18 clips of one scene and check each against its manifest sha256."""
    where = f"{scene['property']}/{scene['seed']}"
    names = clip_names(scene["clips"], where)
    with np.load(Path(root) / scene["file"]) as z:
        packed = set(z.files)
        need = {p for p in PARTS if len(names) == len(CLIPS) or not p.endswith("_noscreen")}
        if packed != need:          # also catches a manifest that lists fewer clips than the file holds
            raise ValueError(f"PhysCut {where}: file and manifest disagree ({len(names)} clips listed; "
                             f"missing parts {sorted(need - packed)}, extra {sorted(packed - need)})")
        parts = {k: decode(z[k]) for k in need}
    out = {}
    for name in names:
        ctx, outcome, version = name[0], int(name[1]), name[3:]
        head, tail = SOURCES[version]
        frames = np.concatenate([parts[f"head_{ctx}_{head}"], parts[f"tail_{OUTCOME_SIM[outcome]}_{tail}"]])
        got = hashlib.sha256(frames.tobytes()).hexdigest()
        want = scene["clips"][name]["sha256"]
        if got != want:
            raise ValueError(f"PhysCut hash mismatch {where} {name}: {got} != {want}")
        out[name] = frames
    return out


def ordered_scenes(scenes, n_gpus):
    """Scenes cut into groups of n_gpus with equal clip counts; items go clip by clip across a group, so
    item i % n_gpus keeps a scene on one GPU. 18-clip scenes first, each kind sorted."""
    groups = []
    for n in (len(CLIPS), len(CLIPS_SCREENED)):
        kind = sorted((s for s in scenes if len(clip_names(s["clips"], f"{s['property']}/{s['seed']}")) == n),
                      key=lambda s: (s["property"], s["seed"]))
        if len(kind) % n_gpus:
            raise ValueError(f"{len(kind)} scenes with {n} clips cannot be split evenly over {n_gpus} GPUs")
        groups += [kind[i:i + n_gpus] for i in range(0, len(kind), n_gpus)]
    return groups


def half_scenes(scenes, half, n_gpus):
    """Half 1 or 2: the groups of ordered_scenes dealt alternately, so both halves mix the properties."""
    if half not in (1, 2):
        raise ValueError(f"half must be 1 or 2, not {half!r}")
    return [s for g in ordered_scenes(scenes, n_gpus)[half - 1::2] for s in g]


def physcut_items(run):
    root = find_root(run)
    man = json.loads((root / "manifest.json").read_text())
    n_gpus = run.get("n_gpus", 1)
    scenes = man["scenes"]
    if run.get("half") is not None:
        scenes = half_scenes(scenes, run["half"], n_gpus)
    groups = ordered_scenes(scenes, n_gpus)
    for s in scenes:                         # verify every clip of this run BEFORE anything is scored
        scene_clips(root, s)
    for group in groups:
        clips = [scene_clips(root, s) for s in group]
        for name in clip_names(group[0]["clips"], "group"):
            if run.get("versions") and name[3:] not in run["versions"]:
                continue                     # main set, random weights: only cam1 and cam2 are scored
            for s, c in zip(group, clips):
                meta = s["clips"][name]
                sid = f"{s['property']}/{s['seed']}"
                # a pair = the possible and the impossible clip that share outcome and version
                yield dict(video_id=f"{s['property']}_{s['seed']}_{name}", label=int(not meta["is_possible"]),
                           pair_id=f"physcut/{sid}/o{meta['outcome']}/{meta['version']}", scene_id=sid,
                           block=s["property"], frames=c[name])


# ------------------------------------------------------------------ latent copy control
def _last_context_tokens(mdl, pieces, ctx_len):
    """(batch, tokens, D): the last context tubelet, encoded by the target encoder from the context only."""
    torch = mdl.torch
    per_t = (mdl.res // mdl.patch) ** 2
    k, B = ctx_len // mdl.tub, pieces.shape[0]
    mask = torch.arange(k * per_t, device=mdl.device).unsqueeze(0).repeat(B, 1)
    with torch.autocast(device_type=mdl.device.type, dtype=mdl.amp_dtype or torch.float16,
                        enabled=mdl.amp_dtype is not None):
        hc = mdl.target_encoder(pieces, [mask])
        hc = hc[0] if isinstance(hc, list) else hc
        hc = torch.nn.functional.layer_norm(hc, (hc.size(-1),))
    return hc[:, (k - 1) * per_t:].float().clone()


def _copy_error(mdl, h, last, ctx_len):
    """(batch,) mean |copied token - target token| over the predicted tubelets."""
    per_t = (mdl.res // mdl.patch) ** 2
    k = ctx_len // mdl.tub
    future = h[:, k * per_t:].float()
    return (future - last.repeat(1, mdl.fpc // mdl.tub - k, 1)).abs().mean((1, 2))


class LatentCopyModel:
    """Model wrapper: same surprise(), and keeps the latent-copy grid of clips by frame hash (`wanted`:
    the hashes to do it for; None = all).

    The copied tokens depend only on the context pixels, which clips of a scene share before t*. They
    are reused only for a batch of windows whose context pixels are byte-identical to an earlier one of
    the same length and size, so the encoder would get exactly the same input again."""
    CACHE = 32                       # batches of last-tubelet tokens kept

    def __init__(self, mdl, store, frame_hash, wanted=None):
        self.mdl, self.store, self.frame_hash, self.wanted = mdl, store, frame_hash, wanted
        self.cache = OrderedDict()

    def __getattr__(self, name):
        return getattr(self.mdl, name)

    def surprise(self, frames, **kw):
        key = self.frame_hash(frames)
        if self.wanted is not None and key not in self.wanted:
            return self.mdl.surprise(frames, **kw)
        calls, done = {}, {}
        orig = self.mdl._window_losses
        sampled = np.asarray(frames)[::kw.get("frame_step", 2)]
        stride = kw.get("stride", 2)

        def window_losses(pieces, ctx_len, h=None):
            loss, h = orig(pieces, ctx_len, h)
            first = done.get(ctx_len, 0)                  # index of this batch's first window
            done[ctx_len] = first + len(pieces)
            # union of the batch's contexts (contiguous because ctx_len >= stride)
            seen = sampled[first * stride:(first + len(pieces) - 1) * stride + ctx_len]
            tag = (ctx_len, len(pieces), hashlib.sha256(seen.tobytes()).hexdigest())
            last = self.cache.get(tag)
            if last is None:
                last = self.cache[tag] = _last_context_tokens(self.mdl, pieces, ctx_len)
                while len(self.cache) > self.CACHE:
                    self.cache.popitem(last=False)
            else:
                self.cache.move_to_end(tag)
            calls.setdefault(ctx_len, []).append(_copy_error(self.mdl, h, last, ctx_len).detach().cpu().numpy())
            return loss, h

        self.mdl._window_losses = window_losses
        try:
            r = self.mdl.surprise(frames, **kw)
        finally:
            del self.mdl._window_losses
        self.store[key] = np.stack([np.concatenate(calls[c]) for c in kw["ctx"]], axis=1).astype(np.float32)
        return r


def install(run_lib):
    """Patch iter_items and run_one in place; idempotent."""
    if getattr(run_lib.iter_items, "_physcut", False):      # on the function: survives a module reload correctly
        return run_lib
    orig_items, orig_run_one = run_lib.iter_items, run_lib.run_one

    def iter_items(run, dev_root=None, ip2_root=None):
        if run.get("dataset") != "physcut":
            yield from orig_items(run, dev_root, ip2_root)
            return
        yield from physcut_items(run)

    def run_one(run, model, out_root, *args, **kw):
        if run.get("dataset") != "physcut" or not run.get("latent_copy"):
            return orig_run_one(run, model, out_root, *args, **kw)
        store, wanted = {}, None
        if run.get("latent_versions"):
            man = json.loads((find_root(run) / "manifest.json").read_text())
            wanted = {c["frame_hash"] for s in man["scenes"] for n, c in s["clips"].items()
                      if n[3:] in run["latent_versions"]}
        models = model if isinstance(model, (list, tuple)) else [model]
        status = orig_run_one(run, [LatentCopyModel(m, store, run_lib.amend.frame_hash, wanted) for m in models],
                              out_root, *args, **kw)
        if status == "done":
            out = Path(out_root) / run["run_id"]
            with np.load(out / "surprise.npz") as z:
                ids, hashes = z["video_ids"], z["video_hash"]
            keep = np.array([wanted is None or str(h) in wanted for h in hashes])
            np.savez_compressed(out / "latent_copy.npz", video_ids=ids[keep], video_hash=hashes[keep],
                                S=np.stack([store[str(h)] for h in hashes[keep]]))
        return status

    iter_items._physcut = True
    run_lib.iter_items = iter_items
    run_lib.run_one = run_one
    return run_lib
