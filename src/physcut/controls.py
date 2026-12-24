"""CPU pixel controls on the model's windows and context lengths (frames in [0,1], sampled already).

nn_patch: each 16 px patch of a predicted frame matched to the closest patch at ANY position in any
context frame (patches averaged to 2x2x3).
const_velocity: optical flow between the last two context frames; moving pixels of the last context
frame are carried on at that velocity over the median context background."""
from __future__ import annotations

import cv2
import numpy as np
from scipy.spatial.distance import cdist

CTX = (2, 4, 6, 8, 10)
N_WINDOWS, WINDOW, STRIDE = 17, 16, 2
MOVING = 0.5                                            # pixels per sampled frame


def nn_patch(f: np.ndarray) -> np.ndarray:
    n = len(f)
    P = f.reshape(n, 14, 16, 14, 16, 3).transpose(0, 1, 3, 2, 4, 5)
    P = P.reshape(n, 196, 2, 8, 2, 8, 3).mean(axis=(3, 5)).reshape(n, 196, 12)
    cache = {}

    def d(q, p):
        if (q, p) not in cache:
            cache[q, p] = cdist(P[p], P[q], "cityblock").min(axis=1) / 12
        return cache[q, p]

    out = np.zeros((N_WINDOWS, len(CTX)))
    for w in range(N_WINDOWS):
        s = w * STRIDE
        for i, c in enumerate(CTX):
            out[w, i] = np.mean([np.min([d(q, p) for q in range(s, s + c)], axis=0).mean()
                                 for p in range(s + c, s + WINDOW)])
    return out


def extrapolate(prev: np.ndarray, last: np.ndarray, background: np.ndarray, steps: int, flow=None):
    """Frames 1..steps after `last` (uint8 (H,W,3)), moving pixels carried at constant velocity."""
    if flow is None:                                    # flow from last back to prev, on last's pixels
        flow = cv2.calcOpticalFlowFarneback(cv2.cvtColor(last, cv2.COLOR_RGB2GRAY), cv2.cvtColor(prev, cv2.COLOR_RGB2GRAY),
                                            None, 0.5, 3, 21, 3, 5, 1.1, 0)
    y, x = np.nonzero(np.linalg.norm(flow, axis=2) > MOVING)
    vx, vy = -flow[y, x, 0], -flow[y, x, 1]
    base = last.copy()
    base[y, x] = background[y, x]
    h, w = last.shape[:2]
    out = []
    for k in range(1, steps + 1):
        img = base.copy()
        nx, ny = np.rint(x + k * vx).astype(int), np.rint(y + k * vy).astype(int)
        inside = (nx >= 0) & (nx < w) & (ny >= 0) & (ny < h)
        img[ny[inside], nx[inside]] = last[y[inside], x[inside]]
        out.append(img)
    return out


def const_velocity(f: np.ndarray) -> np.ndarray:
    u = np.rint(f * 255).astype(np.uint8)
    out = np.zeros((N_WINDOWS, len(CTX)))
    for w in range(N_WINDOWS):
        s = w * STRIDE
        for i, c in enumerate(CTX):
            end = s + c
            bg = np.median(u[s:end], axis=0).astype(np.uint8)
            preds = extrapolate(u[end - 2], u[end - 1], bg, WINDOW - c)
            out[w, i] = np.mean([cv2.absdiff(a, u[end + k]).mean() for k, a in enumerate(preds)]) / 255
    return out
