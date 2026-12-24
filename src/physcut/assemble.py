"""The 18 clips of a scene, joined at t* from its renders.

versions: cam1 / cam2 = one camera throughout; cut = camera 1 then camera 2; shift = camera 1 with
one small jump at t* (possible clips only); noscreen = the same event without the screen, camera 1."""
from __future__ import annotations

import numpy as np

OUTCOME_SIM = {1: "A", 2: "B"}
PAIRS = [("A", 1), ("A", 2), ("B", 1), ("B", 2)]
VERSIONS = ("cam1", "cam2", "cut", "shift", "noscreen")
SCREENED = ("cam1", "cam2", "cut")
# version -> (renders before t*, renders from t* on)
SOURCES = dict(cam1=("cam1", "cam1"), cam2=("cam2", "cam2"), cut=("cam1", "cam2"),
               shift=("cam1", "shift"), noscreen=("noscreen", "noscreen"))


def is_possible(ctx: str, outcome: int) -> bool:
    return OUTCOME_SIM[outcome] == ctx


CLIPS = [(c, o, v) for v in VERSIONS for c, o in PAIRS if v != "shift" or is_possible(c, o)]


def clip_name(ctx, outcome, version) -> str:
    return f"{ctx}{outcome}_{version}"


def assemble(renders: dict, t_star: int) -> dict:
    """renders[(sim, camera)] -> all 100 frames ("shift" may hold only the frames from t* on, as a
    100-frame array). Context = frames < t_star of sim `ctx`; outcome = frames from t_star of the
    outcome's sim."""
    out = {}
    for ctx, o, v in CLIPS:
        head, tail = SOURCES[v]
        out[(ctx, o, v)] = np.concatenate([renders[(ctx, head)][:t_star], renders[(OUTCOME_SIM[o], tail)][t_star:]])
    return out
