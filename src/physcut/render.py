"""Cameras, occluder geometry and schedule, and MuJoCo (EGL) rendering."""
from __future__ import annotations

import os

os.environ.setdefault("MUJOCO_GL", "egl")

import mujoco  # noqa: E402
import numpy as np  # noqa: E402

from .scenes import (FOVY, N_FRAMES, SCREEN_Y, SIZE, WALL_LEN, WALL_T, build_xml,  # noqa: E402
                     track_surface)

CONTEXTS_ = ("A", "B")

TAN = np.tan(np.radians(FOVY) / 2)
PARK = 50.0


def cam_vectors(cam: dict):
    az, el = np.radians(cam["azimuth"]), np.radians(cam["elevation"])
    f = np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])
    right = np.cross(f, [0, 0, 1.0])
    right /= np.linalg.norm(right)
    up = np.cross(right, f)
    return np.asarray(cam["lookat"]) - cam["distance"] * f, f, right, up


def project(cam: dict, pts) -> np.ndarray:
    """World points -> normalised image coords in [-1, 1] (u right, v up)."""
    pos, f, right, up = cam_vectors(cam)
    q = np.asarray(pts, float) - pos
    z = q @ f
    return np.stack([q @ right / z / TAN, q @ up / z / TAN], axis=1)


def box_corners(lo, hi):
    return np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])


def _camera(azimuth, elevation, radius, px, lookat):
    """Distance such that the ball is about `px` pixels across."""
    return dict(azimuth=90 + azimuth, elevation=-elevation, lookat=list(map(float, lookat)),
                distance=float(radius * SIZE / (TAN * px)))


def ball_pixels(cam: dict, radius: float, pts) -> np.ndarray:
    pos, f, _, _ = cam_vectors(cam)
    return radius * SIZE / (TAN * ((np.asarray(pts) - pos) @ f))


def layout(p: dict, sims: dict) -> dict:
    """Cameras, occluder panel and schedule, derived from geometry. Identical for all 8 clips."""
    d, prop, r = p["direction"], p["property"], p["radius"]
    top0 = track_surface(p)
    mirror = lambda lo, hi: (np.array([min(d * lo[0], d * hi[0]), lo[1], lo[2]]),
                             np.array([max(d * lo[0], d * hi[0]), hi[1], hi[2]]))
    box = lambda x0, x1, hy, z0, z1: mirror((x0, -hy, z0), (x1, hy, z1))
    bumper = box(p["bumper_x"] - .035, p["bumper_x"] + .035, .17, top0, top0 + .22)
    # `hidden` = what the panel has to hide; `landmarks` = what must be in both views
    if prop == "permanence":
        hidden = [box(p["hide_x"] - r - .03, p["hide_x"] + r + .03, r, 0, 2 * r)]
        landmarks = [bumper]
        lookat_z = .2
    elif prop == "solidity":
        wx, h, ang = p["wall_x"], p["wall_h"], np.radians(p["wall_angle"])
        ex = WALL_LEN / 2 * np.cos(ang) + WALL_T * np.sin(ang)
        ey = WALL_LEN / 2 * np.sin(ang) + WALL_T * np.cos(ang)
        wall = box(wx - ex, wx + ex, ey, 0, h)
        hidden = [wall, box(wx - r / np.sin(ang) - r, wx + .06, r, 0, 2 * r)]
        landmarks = [bumper, wall]
        for c in CONTEXTS_:                   # where each ball ends up
            end = sims[c]["qpos"][-1, :3]
            landmarks.append((end - r, end + r))
        lookat_z = .25
    else:
        H, (hy, ht), xg, g = p["track_h"], p["track_half"], p["gap_x"], p["gap"]
        gap = box(xg, xg + g, hy, H - 2 * ht, H)
        hidden = [gap, box(xg - r - .04, xg + g + .02, r, H, H + 2 * r)]
        rest = sims["B"]["qpos"][-1, :3]
        landmarks = [bumper, gap, (rest - r, rest + r)]
        lookat_z = .52
    lookat = [d * (.05 if prop == "solidity" else .12), .25 if prop == "solidity" else 0, lookat_z]   # a little towards the exits
    cam1 = _camera(p["azimuth"], p["elevation"], r, p["ball_px"], lookat)
    cam2 = _camera(p["azimuth"] + p["cam2_az"], p["elevation"] + p["cam2_el"], r, p["cam2_px"], lookat)

    pts = np.concatenate([box_corners(*b) for b in hidden])
    screen_y = SCREEN_Y
    hits = []
    for cam in (cam1, cam2):                  # shadow of the hidden boxes on the panel plane
        pos = cam_vectors(cam)[0]
        k = (screen_y - pos[1]) / (pts[:, 1] - pos[1])
        hits.append(pos + k[:, None] * (pts - pos))
    hits = np.concatenate(hits)
    x_lo, x_hi = hits[:, 0].min() - .025, hits[:, 0].max() + .025
    top = hits[:, 2].max() + .05
    # support: the panel stops under the track, so a falling ball shows below it
    bottom = hits[:, 2].min() - .04 if prop == "support" else 0.0
    screen = dict(cx=float((x_lo + x_hi) / 2), y=screen_y, hw=float((x_hi - x_lo) / 2),
                  hh=float((top - bottom) / 2), down_z=float((top + bottom) / 2))

    park = screen["down_z"]
    low = lambda z: np.array([[screen["cx"] + s * screen["hw"], screen_y, z - screen["hh"]] for s in (-1, 1)])
    while min(project(c, low(park))[:, 1].min() for c in (cam1, cam2)) < 1.02:
        park += 0.05
    screen["park_z"] = float(park)

    left = d * screen["cx"] - screen["hw"]    # un-mirrored x of the edge the ball reaches first
    # the screen is down only just before the ball arrives (permanence: the ball is in context A)
    first = sims["A" if prop == "permanence" else "B"]["qpos"][:, 0] * d
    down = int(np.argmax(first >= left + .5 * r))
    n = p["drop_frames"]
    a = np.clip((np.arange(N_FRAMES) - (down - n)) / n, 0, 1)
    z = screen["park_z"] + a * (screen["down_z"] - screen["park_z"])
    return dict(cam1=cam1, cam2=cam2, screen=screen, screen_z=z.tolist(), down=int(down), left_edge=float(left),
                landmarks=[[np.asarray(l).tolist(), np.asarray(h).tolist()] for l, h in landmarks])


class SceneRenderer:
    def __init__(self, p: dict, lay: dict):
        self.lay = lay
        self.model = mujoco.MjModel.from_xml_string(build_xml(p, lay["screen"]))
        self.data = mujoco.MjData(self.model)
        self.r = mujoco.Renderer(self.model, SIZE, SIZE)
        self.screen_id = self.model.body("screen").mocapid[0]
        geoms = range(self.model.ngeom)
        self.ball_geom = self.model.geom("obj").id
        screen_body = self.model.body("screen").id
        self.screen_geoms = [i for i in geoms if self.model.geom_bodyid[i] == screen_body]

    def camera(self, camname: str, shift: float = 0.0):
        """`shift` moves the camera sideways (world units), for the one small jump of the shift version."""
        c = self.lay[camname]
        cam = mujoco.MjvCamera()
        cam.type = mujoco.mjtCamera.mjCAMERA_FREE
        cam.lookat[:] = np.asarray(c["lookat"]) + shift * cam_vectors(c)[2]
        cam.distance, cam.azimuth, cam.elevation = c["distance"], c["azimuth"], c["elevation"]
        return cam

    def render(self, sim: dict, camname: str, frames=range(N_FRAMES), visible=False, shift=0.0,
               segmentation=False) -> np.ndarray:
        """RGB frames, or (segmentation=True) the geom id seen at every pixel (-1 = sky)."""
        cam = self.camera(camname, shift)
        if segmentation:
            self.r.enable_segmentation_rendering()
        out = []
        for t in frames:
            self.data.qpos[:] = sim["qpos"][t]
            self.data.mocap_pos[:] = sim["mocap"][t]
            s = self.lay["screen"]
            z = PARK if visible else self.lay["screen_z"][t]
            self.data.mocap_pos[self.screen_id] = (s["cx"], s["y"], z)
            mujoco.mj_forward(self.model, self.data)
            self.r.update_scene(self.data, camera=cam)
            self.r.scene.flags[mujoco.mjtRndFlag.mjRND_SHADOW] = 0
            self.r.scene.flags[mujoco.mjtRndFlag.mjRND_REFLECTION] = 0
            img = self.r.render()
            out.append(img[..., 0].copy() if segmentation else img.copy())
        if segmentation:
            self.r.disable_segmentation_rendering()
        return np.stack(out)

    def close(self):
        self.r.close()
