"""EXPLORATORY render-noise seam conditions (2026-12-23, after the prereg; not confirmatory). Same pattern as kaggle/expl:
bundled only into seam_* groups and patched into the imported run_lib; every other run is delegated unchanged.

IntPhys (2019) impossible clips join two renders whose render noise differs by 1-3 grey levels (reported, with the
fix below, by arXiv 2611.37579 App. H.4). For a matched pair, near = all channels |impossible - possible| <= TOL:
  mode "fix":  impossible' = possible where near, else impossible   (their v1.1 rule: visible content kept, noise seam gone)
  mode "only": impossible' = impossible where near, else possible   (possible content + noise seam; no visible violation)
The possible clip is never changed. Optional "blur": registry blur strength applied afterwards to both members.
"""
from __future__ import annotations

import numpy as np

TOL = 3


def near_mask(imp, pos, tol=TOL):
    d = np.abs(np.asarray(imp).astype(np.int16) - np.asarray(pos).astype(np.int16))
    return (d.max(-1) <= tol)[..., None]


def seam(imp, pos, mode, tol=TOL):
    near = near_mask(imp, pos, tol)
    if mode == "fix":
        return np.where(near, pos, imp).astype(np.uint8)
    if mode == "only":
        return np.where(near, imp, pos).astype(np.uint8)
    raise KeyError(mode)


def install(run_lib):
    """Patch iter_items / apply_run_edit in place; idempotent."""
    if getattr(run_lib, "_seam_installed", False):
        return run_lib
    orig_items, orig_edit = run_lib.iter_items, run_lib.apply_run_edit

    def iter_items(run, dev_root=None, ip2_root=None):
        e = run.get("edit") or {}
        if e.get("name") != "seam":
            yield from orig_items(run, dev_root, ip2_root)
            return
        members = run.get("members", "all")
        pos = None
        for it in orig_items(dict(run, members="all"), dev_root, ip2_root):   # possible member always precedes its impossible partner
            if it["label"] == 0:
                pos = it
                if members != "impossible":
                    yield it
            else:
                if pos is None or pos["pair_id"] != it["pair_id"]:
                    raise ValueError(f"unpaired impossible clip {it['video_id']}")
                yield dict(it, frames=seam(it["frames"], pos["frames"], e["mode"]))

    def apply_run_edit(item, edit, seed, matches=None):
        if edit and edit["name"] == "seam":
            if not edit.get("blur"):
                return item["frames"], 1
            return orig_edit(item, dict(name="blur", strength=edit["blur"]), seed, matches)
        return orig_edit(item, edit, seed, matches)

    run_lib.iter_items, run_lib.apply_run_edit, run_lib._seam_installed = iter_items, apply_run_edit, True
    return run_lib
