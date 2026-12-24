"""Latent ideal predictor (EXPLORATORY; definition: notes/PHYSCUT_LATENT_IDEAL.md).

d(x, y; w, C) is computed by the surprise score's own code: the wrapper's surprise() does the sampling,
preprocessing, windows and batches, its _window_losses() makes the layer-normed target features and the
L1 loss. Only the context encoder and the predictor are replaced: the "prediction" for clip x is the
target features of clip y. No predictor is run (except in the check against the stored scores)."""
from __future__ import annotations

import json
import os
import queue
import threading
import time
import traceback
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

import physcut_lib
from physcut import ideal
from vjepa_study import amend

CLIPS = ("A1_cam1", "A2_cam1", "B1_cam1", "B2_cam1", "A1_shift", "B2_shift")
PAIRS = (("A1_cam1", "A2_cam1"), ("B2_cam1", "B1_cam1"), ("A1_shift", "A1_cam1"), ("B2_shift", "B2_cam1"))
PAIR_NAMES = tuple(f"{x}|{y}" for x, y in PAIRS)
PROPERTIES = ("permanence", "solidity", "support")
CTX = ideal.CTX
CHECK_ATOL = 1e-3            # largest allowed |stored - recomputed| per (w, C): fp16 noise
warnings.filterwarnings("ignore", message="Using a target size")       # the unused loss while features are made broadcasts


# ------------------------------------------------------------------ features and d
class _Predictor:
    """Stands in for the predictor. `h` = target features of the other clip (same window batch), or None
    while the features themselves are being made (its loss is then not used)."""

    def __init__(self, mdl):
        self.mdl, self.h = mdl, None

    def __call__(self, *args, **kw):
        if self.h is None:
            out = [self.mdl.torch.zeros((1, 1, 1), device=self.mdl.device)]
        else:
            out = self.mdl.apply_masks(self.h, args[-1], concat=False)     # args[-1] = masks_pred in both wrappers
        return out if self.mdl.name != "M2" else out[0]                    # M1 indexes [0] itself


def drop_predictor(mdl):
    """Replace (and free) the context encoder and the predictor; the target encoder is untouched."""
    mdl.encoder = lambda *a, **k: None
    mdl.predictor = _Predictor(mdl)
    return mdl


def target_features(mdl, frames, on_batch=None):
    """[h per window batch], exactly the h that surprise() compares predictions with."""
    hs, orig = [], mdl._window_losses

    def window_losses(pieces, ctx_len, h=None):
        loss, h = orig(pieces, ctx_len, h)
        hs.append(h)
        if on_batch is not None:
            on_batch(pieces, h)
        return loss, h

    mdl._window_losses = window_losses
    try:
        mdl.surprise(frames, frame_step=ideal.SKIP, ctx=CTX[:1])
    finally:
        del mdl._window_losses
    return hs


def latent_d(mdl, hx, hy):
    """(17, 5) float32: mean |target features of x - of y| over the predicted positions."""
    torch, out = mdl.torch, []
    with torch.no_grad():
        for a, b in zip(hx, hy, strict=True):
            mdl.predictor.h = b
            pieces = torch.empty((a.shape[0], 0), device=mdl.device)    # with h given only its length is read
            try:
                out.append(np.stack([mdl._window_losses(pieces, c, a)[0].float().cpu().numpy() for c in CTX], axis=1))
            finally:
                mdl.predictor.h = None
    return np.concatenate(out).astype(np.float32)


def scene_d(mdl, clips):
    """(4, 17, 5): d for PAIRS."""
    h = {n: target_features(mdl, clips[n]) for n in CLIPS}
    return np.stack([latent_d(mdl, h[x], h[y]) for x, y in PAIRS])


# ------------------------------------------------------------------ masks (from the clips' pixels)
def pixel_masks(clips, t_star):
    """dict of (17,5) masks and the pixel ideal predictor's P and H, with src/physcut/ideal.py.
    P_A / P_B: the (w, C) that ideal_p counts for context A / B; H: those that ideal_h counts."""
    s = {n: clips[n][ideal.SAMPLED] for n in CLIPS}
    before = ideal.SAMPLED < t_star
    diff = lambda a, b: ideal.frame_diff(s[a], s[b])
    out, P = {}, []
    for ctx, (x, y), (c1, c2) in (("A", PAIRS[0], ("A1_cam1", "B1_cam1")), ("B", PAIRS[1], ("B2_cam1", "A2_cam1"))):
        outcome = np.where(before, 0.0, diff(x, y))
        context = np.where(before, diff(c1, c2), 0.0)
        if diff(x, y)[before].any() or diff(c1, c2)[~before].any():
            raise ValueError("clips do not share context before the join and outcome after it")
        # the condition of ideal_p, kept per (w, C); checked against ideal_p's own sum below
        mask = np.zeros((ideal.N_WINDOWS, len(CTX)), bool)
        saw_outcome, saw_context = outcome > ideal.SEEN, (context > ideal.SEEN) & before
        per_wc = np.array([outcome[pred].mean() for _, pred in ideal._windows()]).reshape(mask.shape)
        for i, (seen, _) in enumerate(ideal._windows()):
            mask[divmod(i, len(CTX))] = saw_context[seen].any() and not saw_outcome[seen].any()
        out[f"P_{ctx}"] = mask
        P.append(ideal.ideal_p(outcome, context, t_star))
        if not np.isclose(per_wc[mask].sum() / mask.size, P[-1], rtol=1e-6):
            raise ValueError("the mask does not reproduce ideal_p")
    h_mask = np.zeros((ideal.N_WINDOWS, len(CTX)), bool)
    for i, (seen, _) in enumerate(ideal._windows()):
        h_mask[divmod(i, len(CTX))] = ideal.SAMPLED[seen[-1]] < t_star
    out["H"] = h_mask
    change = (diff(*PAIRS[2]) + diff(*PAIRS[3])) / 2
    return out, float(np.mean(P)), ideal.ideal_h(change, t_star)


def ideal_values(d, masks):
    """(P, H) of one scene from d (4,17,5) and the masks."""
    n = ideal.N_WINDOWS * len(CTX)
    d = np.asarray(d, np.float64)
    return (float((d[0][masks["P_A"]].sum() + d[1][masks["P_B"]].sum()) / 2 / n),
            float((d[2][masks["H"]].sum() + d[3][masks["H"]].sum()) / 2 / n))


# ------------------------------------------------------------------ scenes
def scene_order(scenes):
    """Seed order within a property, properties taking turns."""
    by = [sorted((s for s in scenes if s["property"] == p), key=lambda s: s["seed"]) for p in PROPERTIES]
    return [b[k] for k in range(max(map(len, by))) for b in by if k < len(b)]


def load_scene(root, scene):
    """The six clips (every clip of the scene hash-checked by scene_clips), masks and pixel P, H."""
    clips = physcut_lib.scene_clips(root, scene)
    clips = {n: clips[n] for n in CLIPS}
    hashes = [amend.frame_hash(clips[n]) for n in CLIPS]
    want = [scene["clips"][n]["frame_hash"] for n in CLIPS]
    if hashes != want:
        raise ValueError(f"frame hash mismatch in {scene['property']}/{scene['seed']}")
    masks, P, H = pixel_masks(clips, scene["t_star"])
    return clips, hashes, masks, P, H


# ------------------------------------------------------------------ checks on the GPU
def check_against_stored(mdl, frames, S, copy, log, what):
    """The unmodified wrapper must give the stored surprise; the features made without the predictor must be
    the same tensors, and must give the stored latent-copy error. Raises otherwise. Leaves mdl without
    encoder and predictor."""
    torch, full, orig = mdl.torch, [], mdl._window_losses

    def window_losses(pieces, ctx_len, h=None):
        loss, h = orig(pieces, ctx_len, h)
        if ctx_len == CTX[0]:
            full.append(h)
        return loss, h

    mdl._window_losses = window_losses
    try:
        got = mdl.surprise(frames, frame_step=ideal.SKIP, ctx=CTX)["S"]
    finally:
        del mdl._window_losses
    drop_predictor(mdl)
    torch.cuda.empty_cache()
    errs = []

    def copy_error(pieces, h):
        with torch.no_grad():
            errs.append(np.stack([physcut_lib._copy_error(mdl, h, physcut_lib._last_context_tokens(mdl, pieces, c), c)
                                  .cpu().numpy() for c in CTX], axis=1))

    mine = target_features(mdl, frames, copy_error)
    again = target_features(mdl, frames)
    r = dict(what=what, device=str(mdl.device), S_max_abs_diff=float(np.abs(got - S).max()),
             S_mean_diff=float((got - S).mean()),
             latent_copy_max_abs_diff=float(np.abs(np.concatenate(errs) - copy).max()),
             features_equal_full_pipeline=all(torch.equal(a, b) for a, b in zip(full, mine, strict=True)),
             d_clip_with_itself=float(np.abs(latent_d(mdl, mine, again)).max()))
    log("CHECK", json.dumps(r))
    if not (r["S_max_abs_diff"] <= CHECK_ATOL and r["latent_copy_max_abs_diff"] <= CHECK_ATOL
            and r["features_equal_full_pipeline"] and r["d_clip_with_itself"] == 0.0):
        raise RuntimeError(f"check against the stored scores failed: {r}")
    return r


# ------------------------------------------------------------------ run
def save(path, rows, meta):
    rows = sorted(rows, key=lambda r: r["order"])
    arr = {k: np.array([r[k] for r in rows]) for k in ("order", "property", "seed", "scene_id", "t_star",
                                                       "pixel_P", "pixel_H", "device")}
    tmp = path.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, **arr, d=np.stack([r["d"] for r in rows]).astype(np.float32),
                        frame_hash=np.array([r["hashes"] for r in rows]), clips=np.array(CLIPS),
                        pairs=np.array(PAIR_NAMES), context_lengths=np.array(CTX),
                        **{f"mask_{k}": np.stack([r["masks"][k] for r in rows]) for k in ("P_A", "P_B", "H")})
    os.replace(tmp, path)
    path.with_name("meta.json").write_text(json.dumps(meta, indent=1, default=str))


def run(models, root, out_root, soft_deadline, log, limit=None, loaders=3, meta=None):
    """models: {name: [wrapper per GPU]} (already checked, predictor dropped). Each worker (one per GPU)
    takes the next scene and runs every model on it, so all models get the same scenes. No scene is
    started after soft_deadline (time.time())."""
    man = json.loads((Path(root) / "manifest.json").read_text())
    todo = scene_order(man["scenes"])[:limit]
    n_gpus = len(next(iter(models.values())))
    rows, errors, lock, stop = {m: [] for m in models}, [], threading.Lock(), threading.Event()
    ready, t0 = queue.Queue(maxsize=2), time.time()

    def flush():
        for m, r in rows.items():
            if r:
                p = Path(out_root) / f"LATENT_IDEAL_{m}" / "latent_ideal.npz"
                p.parent.mkdir(parents=True, exist_ok=True)
                save(p, r, dict(model=m, n_scenes=len(r), n_total=len(todo), masks="from the clips' pixels",
                                elapsed_s=time.time() - t0, stopped_by_time=stop.is_set(), **(meta or {})))

    def feed():
        with ThreadPoolExecutor(loaders) as pool:
            pending, it = [], iter(enumerate(todo))
            while not stop.is_set() and not errors:
                while len(pending) < loaders + 1 and (nxt := next(it, None)) is not None:
                    pending.append((*nxt, pool.submit(load_scene, root, nxt[1])))
                if not pending:
                    break
                i, s, f = pending.pop(0)
                item = (i, s, *f.result())
                while not stop.is_set() and not errors:
                    try:
                        ready.put(item, timeout=1)
                        break
                    except queue.Full:
                        pass
            for x in pending:
                x[2].cancel()

    def feeder():
        try:
            feed()
        except Exception:
            errors.append(traceback.format_exc())
        finally:
            done_feeding.set()

    def worker(g):
        try:
            while not errors:
                if time.time() > soft_deadline:
                    stop.set()
                    return
                try:
                    i, s, clips, hashes, masks, P, H = ready.get(timeout=1)
                except queue.Empty:
                    if done_feeding.is_set() and ready.empty():
                        return
                    continue
                t, new = time.time(), {}
                for m, w in models.items():
                    new[m] = scene_d(w[g], clips)
                    if not np.isfinite(new[m]).all():
                        raise FloatingPointError(f"non-finite d: {m} {s['property']}/{s['seed']}")
                with lock:
                    for m, d in new.items():
                        rows[m].append(dict(order=i, property=s["property"], seed=s["seed"], t_star=s["t_star"],
                                            scene_id=f"{s['property']}/{s['seed']}", d=d, masks=masks, hashes=hashes,
                                            pixel_P=P, pixel_H=H, device=g))
                    n = len(rows[m])
                    log(f"[{n}/{len(todo)}] {s['property']}_{s['seed']} gpu={g} scene={time.time()-t:.1f}s "
                        f"elapsed={time.time()-t0:.0f}s")
                    if n % 10 == 0:
                        flush()
        except Exception:
            errors.append(traceback.format_exc())

    done_feeding = threading.Event()
    threads = [threading.Thread(target=feeder, daemon=True)] + [
        threading.Thread(target=worker, args=(g,), daemon=True) for g in range(n_gpus)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    flush()
    if errors:
        raise RuntimeError(errors[0])
    log(f"scenes done {len(rows[next(iter(rows))])}/{len(todo)}; stopped by time: {stop.is_set()}")
    return rows
