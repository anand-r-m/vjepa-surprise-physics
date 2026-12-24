"""Validity checks (pixels and simulator state) and scene construction with rejection."""
from __future__ import annotations

import numpy as np
import cv2

from .assemble import SCREENED, SOURCES, assemble
from .ideal import SAMPLED, frame_diff, ideal_h, ideal_p, shift_weights
from vjepa_study.amend import to_model_res

from .render import SceneRenderer, ball_pixels, box_corners, layout, project
from .scenes import CONTEXTS, N_FRAMES, WALL_LEN, WALL_T, make_params, simulate

CTX_LENGTHS = (2, 4, 6, 8, 10)          # sampled frames
WINDOW, STRIDE, N_WINDOWS, SKIP = 16, 2, 17, 2
DIFF_LEVEL, DIFF_PIXELS, MODEL_RES = 10, 50, 224


class Rejected(Exception):
    pass


def require(cond, reason):
    if not cond:
        raise Rejected(reason)


def differ_visibly(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Per frame: > 50 pixels differ by > 10 grey levels, at model resolution."""
    out = []
    for x, y in zip(a, b):
        x = cv2.resize(x, (MODEL_RES, MODEL_RES), interpolation=cv2.INTER_LINEAR)
        y = cv2.resize(y, (MODEL_RES, MODEL_RES), interpolation=cv2.INTER_LINEAR)
        out.append(int((cv2.absdiff(x, y).max(axis=2) > DIFF_LEVEL).sum()) > DIFF_PIXELS)
    return np.array(out)


def informative(vis: np.ndarray, t_star: int, ball: np.ndarray) -> list[tuple[int, int]]:
    """(window, C) with >= 2 sampled context frames (before t*) that differ visibly AND >= 2 in which
    the ball centre is visible in every context that has a ball (`ball`), and >= 2 differing
    predicted frames from t* on."""
    out = []
    for w in range(N_WINDOWS):
        idx = (w * STRIDE + np.arange(WINDOW)) * SKIP
        for c in CTX_LENGTHS:
            ctx, pred = idx[:c], idx[c:]
            ctx = ctx[ctx < t_star]
            if vis[ctx].sum() >= 2 and ball[ctx].sum() >= 2 and vis[pred[pred >= t_star]].sum() >= 2:
                out.append((w, c))
    return out


def empty_place_windows(pairs, empty: np.ndarray, t_star: int) -> int:
    """Informative windows with >= 3 sampled context frames that show the hidden place still empty."""
    good = set()
    for w, c in pairs:
        ctx = (w * STRIDE + np.arange(c)) * SKIP
        if empty[ctx[ctx < t_star]].sum() >= 3:
            good.add(w)
    return len(good)


def find_join(equal: np.ndarray, vis: np.ndarray) -> int:
    """Middle of the longest run of exactly-equal frames that has a visible difference both
    before and after it."""
    best, t = None, 0
    while t < N_FRAMES:
        if not equal[t]:
            t += 1
            continue
        e = t
        while e < N_FRAMES and equal[e]:
            e += 1
        if e - t >= 2 and vis[:t].sum() >= 2 and vis[e:].sum() >= 2 and (best is None or e - t > best[1] - best[0]):
            best = (t, e)
        t = e
    require(best is not None, "no_full_occlusion")
    s, e = best
    return max(s + 1, (s + e) // 2)


def state_checks(p: dict, sims: dict, lay: dict) -> dict:
    d, prop, r = p["direction"], p["property"], p["radius"]
    qa, qb = sims["A"]["qpos"], sims["B"]["qpos"]
    xa, xb = qa[:, 0] * d, qb[:, 0] * d
    if prop == "permanence":
        require(xa[-1] > lay["left_edge"] + r, "ball_did_not_come_out")
        require(bool((np.abs(qb[:, 0]) > 30).all()), "absent_ball_present")
        return dict(x_end=float(xa[-1]))
    if prop == "solidity":
        require(p["branch"]["stop"] is not None, "no_deflected_path")
        ang = np.radians(p["wall_angle"])
        ya, yb = qa[:, 1], qb[:, 1]
        # distance of ball A from the wall's centre line: never closer than its radius + half thickness
        dist = np.abs((xa - p["wall_x"]) * np.sin(ang) - ya * np.cos(ang))
        along = (xa - p["wall_x"]) * np.cos(ang) + ya * np.sin(ang)
        near = np.abs(along) <= WALL_LEN / 2
        pen = float((r + WALL_T - dist[near]).max())
        require(pen < 0.012, "wall_penetrated")
        require(ya[-1] > 0.4, "ball_not_deflected")
        require(float(np.abs(yb).max()) < 0.03 and xb[-1] > p["wall_x"] + .3, "ball_did_not_go_straight")
        require(abs(sims["A"]["mocap"][0][0][0] - d * p["wall_x"]) < 1e-9, "wall_missing_in_A")
        require(abs(sims["B"]["mocap"][0][0][0]) > 30, "wall_present_in_B")
        return dict(penetration_m=max(pen, 0.0), end_deflected=[float(xa[-1]), float(ya[-1])],
                    end_straight=[float(xb[-1]), float(yb[-1])])
    H = p["track_h"]
    za, zb = qa[:, 2], qb[:, 2]
    require(za.min() > H + r - 0.02 and xa[-1] > p["gap_x"] + p["gap"], "ball_did_not_stay_on_track")
    speed = float(np.abs(sims["B"]["qvel"][-1][:3]).max())
    require(abs(zb[-1] - r) < 0.01 and speed < 0.03, "ball_not_resting_on_ground")
    return dict(z_end_track=float(za[-1]), z_end_fallen=float(zb[-1]), x_end_fallen=float(xb[-1]))


def view_check(p: dict, lay: dict):
    """Landmarks and panel inside both views."""
    for name in ("cam1", "cam2"):
        cam = lay[name]
        for lo, hi in lay["landmarks"]:
            require(np.abs(project(cam, box_corners(lo, hi))).max() < 0.99, f"landmark_out_of_view")
        s = lay["screen"]
        pts = box_corners([s["cx"] - s["hw"], s["y"], max(0.0, s["down_z"] - s["hh"])],
                          [s["cx"] + s["hw"], s["y"], s["down_z"] + s["hh"]])
        require(np.abs(project(cam, pts)).max() < 0.99, "occluder_out_of_view")


def size_check(p: dict, lay: dict, sims: dict, first: int) -> dict:
    """The ball is 35-60 px across at 288 wherever it is in view, in both cameras."""
    sizes = {}
    for name in ("cam1", "cam2"):
        cam, px = lay[name], []
        for sim in sims.values():
            c = sim["qpos"][first:, :3]
            c = c[np.abs(c[:, 0]) < 30]
            if len(c):
                c = c[np.abs(project(cam, c)).max(axis=1) < 1]
                px.extend(ball_pixels(cam, p["radius"], c))
        require(min(px) >= 35 and max(px) <= 60, "ball_size_out_of_range")
        sizes[name] = [float(min(px)), float(max(px))]
    return sizes


def exit_check(p: dict, lay: dict, sims: dict) -> dict:
    """The two final ball positions are clear of the screen; in solidity they are also well apart."""
    s, r = lay["screen"], p["radius"]
    out = {}
    for name in ("cam1", "cam2"):
        cam = lay[name]
        to_px = lambda pts: ((project(cam, pts) * [1, -1] + 1) * 144).astype(np.float32)
        quad = to_px([[s["cx"] + sx * s["hw"], s["y"], s["down_z"] + sz * s["hh"]]
                      for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        ends = []
        for c in CONTEXTS:
            pos = sims[c]["qpos"][-1, :3]
            if abs(pos[0]) > 30:
                continue
            centre = to_px([pos])[0]
            rad = float(ball_pixels(cam, r, [pos])[0]) / 2
            clear = -cv2.pointPolygonTest(quad, (float(centre[0]), float(centre[1])), True) - rad
            require(clear > -2, "ball_ends_behind_screen")
            ends.append((centre, rad))
        if p["property"] == "solidity":
            gap = float(np.linalg.norm(ends[0][0] - ends[1][0]) / (ends[0][1] + ends[1][1]))
            require(gap >= 1.2, "exit_paths_look_alike")
            out[name] = gap
    return out


def overlap_pixels(renders: dict, t_star: int) -> dict:
    """Pixels that differ (by anything) both between the contexts (before t*) and between the
    outcomes (from t*), for every screened version; at 288 px and both model resolutions."""
    out = {}
    for res in (288, MODEL_RES, 256):      # 256 = V-JEPA 2 input
        mask = {}
        for cam in ("cam1", "cam2"):
            a, b = (to_model_res(renders[(c, cam)], res) for c in CONTEXTS)
            mask[cam] = (a != b).any(axis=3)
        for v in SCREENED:
            head, tail = SOURCES[v]
            out[f"{res}_{v}"] = int((mask[head][:t_star].any(axis=0) & mask[tail][t_star:].any(axis=0)).sum())
    return out


def ball_and_place(R, p, lay, sims, t_star):
    """From segmentation renders of the context frames: per camera, whether the ball centre is visible
    in every context that has a ball and (permanence) whether the place to be hidden is seen empty."""
    with_ball = ("A",) if p["property"] == "permanence" else CONTEXTS
    ball, empty = {}, {}
    for cam in ("cam1", "cam2"):
        c = lay[cam]
        seg = {k: R.render(sims[k], cam, range(t_star), segmentation=True) for k in CONTEXTS}
        ok = np.zeros(N_FRAMES, bool)
        ok[:t_star] = True
        for k in with_ball:
            uv = project(c, sims[k]["qpos"][:t_star, :3])
            px = np.floor((uv * [1, -1] + 1) * 144).astype(int)
            for t, (x, y) in enumerate(px):
                ok[t] &= bool(0 <= x < 288 and 0 <= y < 288 and seg[k][t, y, x] == R.ball_geom)
        ball[cam] = ok
        if p["property"] == "permanence":
            q = [p["direction"] * p["hide_x"], 0.0, p["radius"]]
            u, v = project(c, [q])[0]
            rad = float(ball_pixels(c, p["radius"], [q])[0])
            yy, xx = np.mgrid[0:288, 0:288]
            disc = (xx - (u + 1) * 144) ** 2 + (yy - (1 - v) * 144) ** 2 <= rad ** 2
            blocked = [R.ball_geom, *R.screen_geoms]
            e = np.zeros(N_FRAMES, bool)
            e[:t_star] = [not any(np.isin(seg[k][t][disc], blocked).any() for k in CONTEXTS)
                          for t in range(t_star)]
            empty[cam] = e
    return ball, empty


def solve_shift(R, p, sims, renders, t_star):
    """Sideways camera jump at t* sized so that the ideal pixel predictor (ideal.py) has
    H = P(cam1) within 10%."""
    a, b = (renders[(c, "cam1")][SAMPLED] for c in CONTEXTS)
    before = SAMPLED < t_star
    outcome = np.where(before, 0.0, frame_diff(a, b))
    target = ideal_p(outcome, np.where(before, frame_diff(a, b), 0.0), t_star)
    require(target > 0, "ideal_predictor_sees_no_violation")
    weights = shift_weights(t_star)
    used = np.flatnonzero((weights > 0) & ~before)      # sampled frames that H depends on

    def h(delta):
        change = np.zeros(len(SAMPLED))
        for c in CONTEXTS:
            moved = R.render(sims[c], "cam1", SAMPLED[used], shift=p["shift_sign"] * delta)
            change[used] += frame_diff(moved, renders[(c, "cam1")][SAMPLED[used]]) / 2
        return float(weights @ change)

    lo, hi = 0.0, 0.02
    while h(hi) < target:
        lo, hi = hi, hi * 2
        require(hi < 1.0, "shift_not_matched")
    for _ in range(14):
        delta = (lo + hi) / 2
        got = h(delta)
        if abs(got - target) <= 0.01 * target:
            break
        lo, hi = (delta, hi) if got < target else (lo, delta)
    require(abs(got - target) <= 0.1 * target, "shift_not_matched")

    frames = range(t_star, N_FRAMES)
    tails, change = {}, np.zeros(len(SAMPLED))
    for c in CONTEXTS:
        full = np.zeros_like(renders[(c, "cam1")])
        full[t_star:] = R.render(sims[c], "cam1", frames, shift=p["shift_sign"] * delta)
        tails[c] = full
        change[~before] += frame_diff(full[SAMPLED[~before]], renders[(c, "cam1")][SAMPLED[~before]]) / 2
    H = ideal_h(change, t_star)
    require(abs(H - target) <= 0.1 * target, "shift_not_matched")
    px = delta * 144 / (np.tan(np.radians(21)) * R.lay["cam1"]["distance"])
    return (tails, dict(world=float(delta), pixels_at_lookat=float(px)),
            dict(P=target, H=H, R=target / H))


def build_scene(prop: str, seed: int) -> dict:
    """Simulate, render and check one scene. Raises Rejected(reason)."""
    p = make_params(prop, seed)
    sims = {c: simulate(p, c) for c in CONTEXTS}
    lay = layout(p, sims)
    view_check(p, lay)
    R = SceneRenderer(p, lay)
    try:
        return _check_scene(R, p, sims, lay)
    finally:
        R.close()


def _check_scene(R, p, sims, lay):
    prop = p["property"]
    renders = {(c, k): R.render(sims[c], k) for c in CONTEXTS for k in ("cam1", "cam2")}

    # no seam: exact equality in both cameras at t*-1 and t*
    maxdiff = {k: np.array([int(cv2.absdiff(renders[("A", k)][t], renders[("B", k)][t]).max())
                            for t in range(N_FRAMES)]) for k in ("cam1", "cam2")}
    equal = (maxdiff["cam1"] == 0) & (maxdiff["cam2"] == 0)
    vis = {k: differ_visibly(renders[("A", k)], renders[("B", k)]) for k in ("cam1", "cam2")}
    t_star = find_join(equal, vis["cam1"])
    require(equal[t_star - 1] and equal[t_star], "seam")

    sizes = size_check(p, lay, sims, 0)
    stats = state_checks(p, sims, lay)
    exits = exit_check(p, lay, sims)
    overlap = overlap_pixels(renders, t_star)
    require(not any(overlap.values()), "context_outcome_overlap")

    ball, empty = ball_and_place(R, p, lay, sims, t_star)
    seen, info, empty_windows = {}, {}, {}
    for v in SCREENED:
        head, tail = SOURCES[v]
        seen[v] = np.concatenate([vis[head][:t_star], vis[tail][t_star:]])
        info[v] = informative(seen[v], t_star, ball[head])
        require(seen[v][:t_star].sum() >= 2, "contexts_look_alike")
        require(seen[v][t_star:].sum() >= 2, "outcomes_look_alike")
        require(len({w for w, _ in info[v]}) >= 3, "too_few_informative_windows")
        if prop == "permanence":
            empty_windows[v] = empty_place_windows(info[v], empty[head], t_star)
            require(empty_windows[v] >= 2, "empty_place_not_seen")

    tails, shift, ideal = solve_shift(R, p, sims, renders, t_star)
    for c in CONTEXTS:
        renders[(c, "shift")] = tails[c]
        renders[(c, "noscreen")] = R.render(sims[c], "cam1", visible=True)
    require(differ_visibly(renders[("A", "noscreen")][t_star:t_star + 1],
                           renders[("B", "noscreen")][t_star:t_star + 1])[0], "noscreen_join_not_visible")

    clips = assemble(renders, t_star)
    cut_jump = float(np.abs(renders[("A", "cam2")][t_star].astype(int) - renders[("A", "cam1")][t_star]).mean())
    require(cut_jump > 3, "cut_not_visible")

    # straight re-simulation and re-render: possible clips must be bit-identical to it
    S = SceneRenderer(p, lay)
    for c, o in (("A", 1), ("B", 2)):
        sim = simulate(p, c)
        one, two = S.render(sim, "cam1"), S.render(sim, "cam2")
        for v, want in (("cam1", one), ("cam2", two), ("cut", np.concatenate([one[:t_star], two[t_star:]]))):
            require(np.array_equal(clips[(c, o, v)], want), "straight_render_mismatch")
    S.close()
    # frame reuse: shared context before t*, shared outcome from t* on, within a version
    for v in ("cam1", "cam2", "cut", "noscreen"):
        for c in CONTEXTS:
            require(np.array_equal(clips[(c, 1, v)][:t_star], clips[(c, 2, v)][:t_star]), "context_reuse")
        for o in (1, 2):
            require(np.array_equal(clips[("A", o, v)][t_star:], clips[("B", o, v)][t_star:]), "outcome_reuse")

    # frames for the contact sheet: ball in view before the screen; (support) half-way through the fall
    x = sims["A"]["qpos"][:, 0] * p["direction"]
    before = np.flatnonzero(x[:t_star] < lay["left_edge"] - .5 * p["radius"])
    keys = dict(ball_before=int(before.max()) if len(before) else 0)
    if prop == "support":
        keys["falling"] = int(np.argmax(sims["B"]["qpos"][:, 2] < p["track_h"] * .65))
    checks = dict(
        seam_maxdiff={k: [int(v[t_star - 1]), int(v[t_star])] for k, v in maxdiff.items()},
        full_equal_frames=[int(t) for t in np.flatnonzero(equal)],
        context_outcome_overlap_px=overlap, ball_px=sizes, exit_separation_diameters=exits,
        visible_context_frames={v: int(s[:t_star].sum()) for v, s in seen.items()},
        visible_outcome_frames={v: int(s[t_star:].sum()) for v, s in seen.items()},
        informative={v: [list(x) for x in q] for v, q in info.items()},
        informative_windows={v: len({w for w, _ in q}) for v, q in info.items()},
        empty_place_windows=empty_windows, shift=shift, ideal=ideal,
        cut_jump_mean_abs=cut_jump, straight_render_identical=True, frame_reuse_exact=True, state=stats,
        key_frames=keys)
    return dict(params=p, layout=lay, sims=sims, t_star=t_star, clips=clips, checks=checks)
