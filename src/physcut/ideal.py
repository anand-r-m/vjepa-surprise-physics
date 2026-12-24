"""Ideal pixel predictor, used to size the camera shift.

It knows the correct continuation and errs only on what its context has not revealed, over the
score's 17 windows x 5 context lengths (error averaged over C, then windows):
  P  the outcome difference in the predicted frames, only where the context shows a context
     difference and no outcome difference;
  H  the shift change in the predicted frames, only where the whole context lies before t*.
Inputs are per sampled frame (48 frames, native 0, 2, ... 94) mean absolute differences of frames at
model resolution, in [0,1]."""
from __future__ import annotations

import numpy as np

from vjepa_study.amend import to_model_res

CTX = (2, 4, 6, 8, 10)
N_WINDOWS, WINDOW, STRIDE, SKIP, N_SAMPLED = 17, 16, 2, 2, 48
SEEN = 0.0                # no cutoff: any pixel differing at all at model resolution reveals the difference
SAMPLED = np.arange(N_SAMPLED) * SKIP         # native frame of each sampled frame


def frame_diff(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Per frame mean |a - b| at model resolution; a, b uint8 (T,H,W,3)."""
    return np.abs(to_model_res(a) - to_model_res(b)).mean(axis=(1, 2, 3))


def _windows():
    for w in range(N_WINDOWS):
        s = w * STRIDE
        for c in CTX:
            yield np.arange(s, s + c), np.arange(s + c, s + WINDOW)


def ideal_p(outcome: np.ndarray, context: np.ndarray, t_star: int) -> float:
    saw_outcome = outcome > SEEN
    saw_context = (context > SEEN) & (SAMPLED < t_star)
    return float(sum(outcome[pred].mean() for ctx, pred in _windows()
                     if saw_context[ctx].any() and not saw_outcome[ctx].any()) / (N_WINDOWS * len(CTX)))


def shift_weights(t_star: int) -> np.ndarray:
    """H = weights @ shift change (H is linear in the per-frame change)."""
    w = np.zeros(N_SAMPLED)
    for ctx, pred in _windows():
        if SAMPLED[ctx[-1]] < t_star:
            w[pred] += 1 / len(pred)
    return w / (N_WINDOWS * len(CTX))


def ideal_h(change: np.ndarray, t_star: int) -> float:
    return float(shift_weights(t_star) @ change)
