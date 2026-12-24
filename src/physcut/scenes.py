"""Per-seed scene parameters, MuJoCo XML and simulation of the two contexts A and B.

Coordinates: x = direction of motion (mirrored by `direction`), y = depth (cameras sit at
negative y), z = up. Every property is a ball rolling behind a panel that
comes down and stays. Context A leads to outcome 1, context B to outcome 2:
permanence: ball / no ball -> comes out / nothing comes out
solidity:   angled wall / no wall -> comes out turned aside / comes out straight
support:    whole track / track with a gap -> comes out on the track / falls to the ground
"""
from __future__ import annotations

import colorsys

import mujoco
import numpy as np

PROPERTIES = ("permanence", "solidity", "support")
CONTEXTS = ("A", "B")
N_FRAMES, FPS, SIZE = 100, 25, 288
DT = 0.001
SUBSTEPS = int(round(1 / FPS / DT))
FOVY = 42.0
AWAY = (60.0, -60.0)          # absent objects are parked here, behind every camera
BALL_SOLREF = "0.006 1"
SCREEN_Y = -0.38                     # the screen stands well in front of the lane
SCREEN_RGB, BORDER_RGB = (0.22, 0.22, 0.22), (0.86, 0.86, 0.86)     # the same in every scene
BRICK_RGB, MORTAR_RGB = (0.68, 0.27, 0.18), (0.90, 0.80, 0.62)
WALL_LEN, WALL_T = 0.52, 0.035


def _rgb(h, s, v):
    return tuple(round(float(x), 3) for x in colorsys.hsv_to_rgb(h % 1.0, s, v))


def make_params(prop: str, seed: int) -> dict:
    r = np.random.default_rng([int(seed), PROPERTIES.index(prop), 90210])
    u = lambda a, b: round(float(r.uniform(a, b)), 4)
    sgn = lambda: int(r.choice([-1, 1]))
    hue = u(.14, .9)                  # never brick red
    p = dict(
        property=prop, seed=int(seed), direction=sgn(),
        colors=dict(
            obj=_rgb(hue, u(.75, .95), u(.8, .95)),
            aux=_rgb(hue + .66, u(.7, .9), u(.7, .9)),
            floor1=_rgb(u(0, 1), u(.22, .38), u(.62, .72)),     # nothing else is grey like the screen
            floor2=_rgb(u(0, 1), u(.25, .42), u(.45, .55)),
            sky1=_rgb(u(0, 1), u(.25, .4), u(.75, .9)),
            sky2=_rgb(u(0, 1), u(.25, .4), u(.35, .5)),
            platform=_rgb(u(0, 1), u(.3, .5), u(.82, .93)),
        ),
        floor_repeat=u(3, 7), obj_checker=int(r.integers(2, 4)),
        light_dir=(u(-.5, .5), u(.2, .8), -1.0), light=u(.35, .6), ambient=u(.3, .45),
        radius=u(.14, .16), speed=u(1.3, 1.5), drop_frames=7,
        ball_px=u(42, 46), cam2_px=u(42, 46), azimuth=u(-6, 6), elevation=u(17, 25),
        cam2_az=sgn() * u(13, 17), cam2_el=sgn() * u(4, 7), bumper_x=u(.88, .94),
    )
    if prop == "permanence":
        p.update(hide_x=u(-.06, .06), arrive_frame=int(r.integers(35, 42)))
    elif prop == "solidity":
        p.update(wall_x=u(-.14, -.09), wall_angle=u(35, 38), wall_h=u(.34, .37), stop_y=u(.8, .86),
                 arrive_frame=int(r.integers(29, 35)), speed=u(1.4, 1.55), radius=u(.152, .158), ball_px=u(45.8, 47), cam2_px=u(45.8, 47),
                 azimuth=u(-2.5, 2.5), elevation=u(29, 33), cam2_az=sgn() * u(11, 13), cam2_el=sgn() * u(3, 5),
                 bumper_x=u(.775, .815))
        p["branch"] = _branch(p)
    else:
        p.update(track_h=u(.66, .74), track_half=(.2, .04), gap_x=u(-.36, -.28), gap=u(.48, .52),
                 arrive_frame=int(r.integers(28, 34)), azimuth=u(-7, 7), elevation=u(13, 19), bumper_x=u(.8, .86),
                 cam2_az=sgn() * u(12, 15), cam2_el=sgn() * u(3, 5))
    # own generator, so that the draws above (and so the scenes) do not change
    p["shift_sign"] = float(np.random.default_rng([seed, PROPERTIES.index(prop), 5551]).choice([-1.0, 1.0]))
    return p


def _branch(p: dict) -> dict:
    """Where the deflected ball goes: simulate context A without the end stop of the side lane,
    then paint the lane along that path and put the stop on it (both identical in A and B)."""
    qa = simulate(p, "A")["qpos"]
    x, y = qa[:, 0] * p["direction"], qa[:, 1]
    far = int(np.argmax(y > p["stop_y"]))
    near = int(np.argmax(y > p["stop_y"] - .2))
    if far == 0 or near == 0 or far == near:
        return dict(stop=None, heading=0.0)
    heading = float(np.arctan2(y[far] - y[near], x[far] - x[near]))
    return dict(stop=[round(float(x[far]), 4), round(float(y[far]), 4)], heading=round(heading, 4))


def _box(name, pos, size, rgb, yaw=0.0, extra='contype="0" conaffinity="0"'):
    quat = f"{np.cos(yaw/2)} 0 0 {np.sin(yaw/2)}"
    return (f'<geom name="{name}" type="box" pos="{pos[0]} {pos[1]} {pos[2]}" size="{size[0]} {size[1]} {size[2]}" '
            f'quat="{quat}" rgba="{rgb[0]} {rgb[1]} {rgb[2]} 1" {extra}/>')


def brick_wall(h: float) -> str:
    """Geoms of the wall in its own frame (length along x). One invisible box collides; the
    visible mortar slab and bricks do not."""
    half = WALL_LEN / 2
    out = [f'<geom name="wall" type="box" size="{half} {WALL_T} {h/2}" group="4" priority="2" condim="3" '
           f'friction="0.05 0.001 0.0001" solref="{BALL_SOLREF}"/>',
           _box("mortar", (0, 0, 0), (half - .001, WALL_T - .006, h / 2 - .001), MORTAR_RGB)]
    rows, gap, blen = 4, 0.012, WALL_LEN / 3
    rh = h / rows
    for i in range(rows):
        x = -half - (blen / 2 if i % 2 else 0)
        k = 0
        while x < half - .02:
            x0, x1 = max(x, -half), min(x + blen, half)
            out.append(_box(f"brick{i}_{k}", ((x0 + x1) / 2, 0, -h / 2 + (i + .5) * rh),
                            ((x1 - x0 - gap) / 2, WALL_T, (rh - gap) / 2), BRICK_RGB))
            x += blen
            k += 1
    return "".join(out)


def _tex(name, rgb, checker=0):
    a = " ".join(map(str, rgb))
    b = " ".join(str(round(c * .65, 3)) for c in rgb)
    built = "checker" if checker else "flat"
    rep = f' texrepeat="{checker} {checker}"' if checker else ""
    return (f'<texture name="{name}" type="2d" builtin="{built}" rgb1="{a}" rgb2="{b if checker else a}" '
            f'width="128" height="128"/>\n<material name="{name}" texture="{name}"{rep} '
            f'specular="0.1" shininess="0.1" reflectance="0"/>\n')


def track_surface(p: dict) -> float:
    """Height of the surface the ball rolls on."""
    return p["track_h"] if p["property"] == "support" else 0.0


def screen_geoms(hw: float, hh: float) -> str:
    """Dark grey panel with a thin light border on its front face."""
    b = .016
    out = [_box("screen", (0, 0, 0), (hw, .01, hh), SCREEN_RGB)]
    for name, x, z, sx, sz in (("top", 0, hh - b, hw, b), ("bottom", 0, -hh + b, hw, b),
                               ("left", -hw + b, 0, b, hh), ("right", hw - b, 0, b, hh)):
        out.append(_box(f"border_{name}", (x, -.012, z), (sx, .004, sz), BORDER_RGB))
    return "".join(out)


def build_xml(p: dict, screen: dict) -> str:
    """`screen` = dict(cx, y, hw, hh): the occluder panel (kinematic, never collides)."""
    c, d, prop, rad = p["colors"], p["direction"], p["property"], p["radius"]
    mats = _tex("obj", c["obj"], p["obj_checker"]) + _tex("aux", c["aux"]) + _tex("platform", c["platform"])
    top = track_surface(p)
    ball = (f'<body name="obj" pos="0 0 {top+rad}"><freejoint/><geom name="obj" type="sphere" size="{rad}" '
            f'material="obj" solref="{BALL_SOLREF}" condim="6" friction="0.9 0.005 0.002" priority="1"/></body>')
    body = [ball, f'<geom name="bumper" type="box" size="0.035 0.17 0.11" pos="{d*p["bumper_x"]} 0 {top+0.11}" '
                  f'material="platform" solref="{BALL_SOLREF}"/>']
    floor_extra = 'friction="0.9 0.005 0.0001"'
    if prop == "solidity":
        wx, h, yaw = p["wall_x"], p["wall_h"], d * np.radians(p["wall_angle"])
        body.append(f'<body name="wall" mocap="true" pos="{d*wx} 0 {h/2}" quat="{np.cos(yaw/2)} 0 0 {np.sin(yaw/2)}">'
                    f'{brick_wall(h)}</body>')
        br = p.get("branch")
        if br and br["stop"]:
            (sx, sy), th = br["stop"], br["heading"]
            ux, uy = np.cos(th), np.sin(th)
            y0 = .05
            x0 = sx - (sy - y0) * ux / uy
            length = (sy - y0) / uy
            th_m = th if d > 0 else np.pi - th
            plat = c["platform"]
            body.append(_box("branch", (d * (x0 + sx) / 2, (y0 + sy) / 2, .0015), (length / 2, rad * .7, .0015),
                             plat, th_m))
            body.append(_box("branch_stop", (d * (sx + ux * (rad + .035)), sy + uy * (rad + .035), .11),
                             (.035, .17, .11), plat, th_m, extra=f'solref="{BALL_SOLREF}"'))
    if prop == "support":
        hy, ht = p["track_half"]
        xg, g, end = p["gap_x"], p["gap"], p["bumper_x"] + .06
        z = top - ht

        def seg(name, x0, x1, tag="geom"):
            return (f'<geom name="{name}" type="box" size="{(x1-x0)/2} {hy} {ht}" '
                    f'pos="{d*(x0+x1)/2} 0 {z}" material="aux"/>')

        body.append(seg("track_left", -2.5, xg))
        body.append(seg("track_right", xg + g, end))
        body.append(f'<body name="filler" mocap="true" pos="{d*(xg+g/2)} 0 {z}"><geom name="filler" type="box" '
                    f'size="{g/2} {hy} {ht}" material="aux"/></body>')
        for i, px in enumerate((-.82, p["bumper_x"])):
            body.append(f'<geom name="post{i}" type="box" size="0.035 0.05 {z/2}" pos="{d*px} 0.08 {z/2}" '
                        f'material="platform"/>')
        # the ball stops soon after it lands on the ground
        floor_extra = 'friction="0.9 0.05 0.06" condim="6" priority="2" solref="0.008 1"'
    else:
        body.append(f'<geom name="lane" type="box" size="1.6 {rad*.7} 0.002" pos="0 0 0.002" material="platform" '
                    f'contype="0" conaffinity="0"/>')
    ld = " ".join(map(str, p["light_dir"]))
    fl, am = p["light"], p["ambient"]
    return f"""<mujoco>
<option timestep="{DT}" integrator="implicitfast"/>
<statistic extent="3" center="0 0 0.3"/>
<visual><global offwidth="{SIZE}" offheight="{SIZE}" fovy="{FOVY}"/>
<quality shadowsize="0" offsamples="4"/><map znear="0.02" zfar="40"/>
<headlight ambient="{am} {am} {am}" diffuse="0.25 0.25 0.25" specular="0 0 0"/></visual>
<asset>
<texture type="skybox" builtin="gradient" rgb1="{' '.join(map(str, c['sky1']))}" rgb2="{' '.join(map(str, c['sky2']))}" width="256" height="256"/>
<texture name="floor" type="2d" builtin="checker" rgb1="{' '.join(map(str, c['floor1']))}" rgb2="{' '.join(map(str, c['floor2']))}" width="300" height="300"/>
<material name="floor" texture="floor" texrepeat="{p['floor_repeat']} {p['floor_repeat']}" texuniform="false" reflectance="0"/>
{mats}</asset>
<worldbody>
<light directional="true" dir="{ld}" diffuse="{fl} {fl} {fl}" specular="0 0 0" castshadow="false"/>
<geom name="floor" type="plane" size="8 8 0.1" material="floor" {floor_extra}/>
{chr(10).join(body)}
<body name="screen" mocap="true" pos="{screen['cx']} {screen['y']} 50">{screen_geoms(screen['hw'], screen['hh'])}</body>
</worldbody></mujoco>"""


def start_x(p: dict) -> float:
    """Un-mirrored start position: the ball centre is near the panel's left part at `arrive_frame`."""
    anchor = {"permanence": lambda: p["hide_x"],
              "solidity": lambda: p["wall_x"] - p["radius"] / np.sin(np.radians(p["wall_angle"])) - .1,
              "support": lambda: p["gap_x"] - .2}[p["property"]]()
    return anchor - p["speed"] * p["arrive_frame"] / FPS


def simulate(p: dict, ctx: str) -> dict:
    """Run MuJoCo for one context. Returns per-frame qpos, qvel, mocap_pos (panel excluded)."""
    m = mujoco.MjModel.from_xml_string(build_xml(p, dict(cx=0, y=-1, hw=.1, hh=.1)))
    data = mujoco.MjData(m)
    prop, d = p["property"], p["direction"]
    vx = d * p["speed"]
    data.qpos[0] = d * start_x(p)
    data.qvel[0] = vx
    data.qvel[4] = vx / p["radius"]                  # rolling without slipping
    if prop == "permanence" and ctx == "B":
        data.qpos[0:2] = AWAY
        data.qvel[:] = 0
    if prop == "solidity" and ctx == "B":
        data.mocap_pos[m.body("wall").mocapid[0]][:2] = AWAY
    if prop == "support" and ctx == "B":
        data.mocap_pos[m.body("filler").mocapid[0]][:2] = AWAY
    qpos, qvel, mocap = [], [], []
    for t in range(N_FRAMES):
        qpos.append(data.qpos.copy())
        qvel.append(data.qvel.copy())
        mocap.append(data.mocap_pos.copy())
        for _ in range(SUBSTEPS):
            mujoco.mj_step(m, data)
    return dict(qpos=np.array(qpos), qvel=np.array(qvel), mocap=np.array(mocap))
