"""Build the human legibility check page (rules: notes/HUMAN_CHECK.md).

Writes page/index.html, page/clips/*.mp4 and key.json next to this script.
key.json is the answer key and must never be placed inside page/.

    .venv/bin/python results/human_check/make_page.py
"""
import json
import math
import random
import shutil
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

SEED = 20261224
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "data/physcut/pilot_v2"
PAGE = HERE / "page"
SIZE = 576  # source is 288 px; upscaled 2x with lanczos

PROPS = ["permanence", "solidity", "support"]
VERSIONS = ["cam1", "cam2", "cut"]
COMBOS = ["A1", "A2", "B1", "B2"]
POSSIBLE = {"A1": True, "B2": True, "A2": False, "B1": False}
VIEWERS = range(5)
PER_VIEWER = 20


# ---------------------------------------------------------------- assignment

def penalty(slots, seeds):
    """Lower is better. slots[v] = list of (prop, seed_index, version, combo)."""
    hard = soft = 0.0
    flat = [s for row in slots for s in row]

    def dev(counter, keys, target):
        return sum((counter[k] - target) ** 2 for k in keys)

    for row in slots:
        lab = Counter(POSSIBLE[c] for _, _, _, c in row)
        hard += (lab[True] - 10) ** 2
        prop = Counter(p for p, _, _, _ in row)
        ver = Counter(v for _, _, v, _ in row)
        for k, keys in ((prop, PROPS), (ver, VERSIONS)):
            hard += sum(max(0, 6 - k[x]) + max(0, k[x] - 7) for x in keys)
        scenes = Counter((p, s) for p, s, _, _ in row)
        hard += sum(n - 1 for n in scenes.values())
        # possible/impossible within property and within version
        for i, keys in ((0, PROPS), (2, VERSIONS)):
            for x in keys:
                d = sum(1 if POSSIBLE[s[3]] else -1 for s in row if s[i] == x)
                soft += 50 * max(0, abs(d) - 1)
        soft += 5 * dev(Counter(c for *_, c in row), COMBOS, 5)
        soft += 2 * dev(Counter((p, v) for p, _, v, _ in row),
                        [(p, v) for p in PROPS for v in VERSIONS], 20 / 9)

    # totals over all viewers: 34/33/33 and even possible/impossible
    for i, keys in ((0, PROPS), (2, VERSIONS)):
        total = Counter(s[i] for s in flat)
        soft += 20 * dev(total, keys, 100 / 3)
        for x in keys:
            d = sum(1 if POSSIBLE[s[3]] else -1 for s in flat if s[i] == x)
            soft += 20 * max(0, abs(d) - 1)

    clips = Counter((p, s, v, c) for p, s, v, c in flat)
    hard += sum(n - 1 for n in clips.values())  # 100 different clips

    soft += 10 * dev(Counter((p, v, POSSIBLE[c]) for p, _, v, c in flat),
                     [(p, v, y) for p in PROPS for v in VERSIONS
                      for y in (True, False)], 100 / 18)
    soft += 5 * dev(Counter((p, c) for p, _, _, c in flat),
                    [(p, c) for p in PROPS for c in COMBOS], 100 / 12)
    soft += 5 * dev(Counter((v, c) for _, _, v, c in flat),
                    [(v, c) for v in VERSIONS for c in COMBOS], 100 / 12)
    soft += 2 * dev(Counter((p, s) for p, s, _, _ in flat),
                    [(p, s) for p in PROPS for s in range(len(seeds[p]))], 100 / 30)
    return 1000 * hard + soft


def assign(rng, seeds):
    def scene(p):
        return rng.randrange(len(seeds[p]))

    def random_slot():
        p = rng.choice(PROPS)
        return (p, scene(p), rng.choice(VERSIONS), rng.choice(COMBOS))

    slots = [[random_slot() for _ in range(PER_VIEWER)] for _ in VIEWERS]
    best = penalty(slots, seeds)
    steps = 120_000
    for step in range(steps):
        temp = 40 * (0.001 ** (step / steps))
        v, i = rng.randrange(5), rng.randrange(PER_VIEWER)
        undo = [(v, i, slots[v][i])]
        p, s, ver, c = slots[v][i]
        move = rng.randrange(6)
        if move == 0:
            p = rng.choice(PROPS)
            s = scene(p)
        elif move == 1:
            s = scene(p)
        elif move == 2:
            ver = rng.choice(VERSIONS)
        elif move == 3:
            c = rng.choice(COMBOS)
        else:  # swap version or combination with another slot
            w, j = rng.randrange(5), rng.randrange(PER_VIEWER)
            if (w, j) == (v, i):
                continue
            q, t, ver2, c2 = slots[w][j]
            undo.append((w, j, slots[w][j]))
            if move == 4:
                slots[w][j] = (q, t, ver, c2)
                ver = ver2
            else:
                slots[w][j] = (q, t, ver2, c)
                c = c2
        slots[v][i] = (p, s, ver, c)
        new = penalty(slots, seeds)
        if new <= best or rng.random() < math.exp((best - new) / temp):
            best = new
        else:
            for w, j, old in undo:
                slots[w][j] = old
    assert best < 1000, f"a hard rule is broken (penalty {best})"
    return slots


# ---------------------------------------------------------------- clips

def encode(job):
    name, src = job
    frames = np.load(src)["frames"]
    assert frames.shape == (100, 288, 288, 3) and frames.dtype == np.uint8
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "288x288", "-r", "25", "-i", "-",
        "-vf", f"scale={SIZE}:{SIZE}:flags=lanczos:out_color_matrix=bt709:out_range=tv,"
               "format=yuv420p",
        "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-threads", "1",
        "-profile:v", "high", "-level", "3.1", "-g", "25",
        "-colorspace", "bt709", "-color_primaries", "bt709",
        "-color_trc", "bt709", "-color_range", "tv",
        "-map_metadata", "-1", "-metadata:s:v:0", "encoder=", "-fflags", "+bitexact", "-flags:v", "+bitexact",
        "-bsf:v", "filter_units=remove_types=6",  # drops the x264 settings string
        "-movflags", "+faststart", str(PAGE / "clips" / f"{name}.mp4"),
    ]
    subprocess.run(cmd, input=frames.tobytes(), check=True)


# ---------------------------------------------------------------- page

HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Ball clips</title>
<meta name="claude:search" content="A short viewing task with small video clips of a toy scene with a ball. Watch 20 clips and say whether each one could happen in real life. At the end you get a short code to send back.">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:,">
<style>
:root{--bg:#fbf6ee;--card:#fffdf9;--ink:#2d261f;--soft:#6f6357;--line:#e4d8c8;--accent:#b4532a;--on:#fff;color-scheme:light}
@media (prefers-color-scheme:dark){:root{--bg:#1d1916;--card:#28231f;--ink:#f3ebe0;--soft:#bcae9e;--line:#453d35;--accent:#e58a5c;--on:#231207;color-scheme:dark}}
:root[data-theme="light"]{--bg:#fbf6ee;--card:#fffdf9;--ink:#2d261f;--soft:#6f6357;--line:#e4d8c8;--accent:#b4532a;--on:#fff;color-scheme:light}
:root[data-theme="dark"]{--bg:#1d1916;--card:#28231f;--ink:#f3ebe0;--soft:#bcae9e;--line:#453d35;--accent:#e58a5c;--on:#231207;color-scheme:dark}
*{box-sizing:border-box}
html,body{margin:0;padding:0;background:var(--bg);color:var(--ink)}
body{font:17px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:460px;margin:0 auto;padding:16px}
[hidden]{display:none!important}
h1{font-size:28px;margin:8px 0 12px}
p{margin:0 0 12px}
button{font:inherit;font-weight:600;min-height:48px;border-radius:14px;border:2px solid var(--line);background:var(--card);color:var(--ink);padding:8px 14px;cursor:pointer;touch-action:manipulation;-webkit-tap-highlight-color:transparent}
button:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
button:disabled{opacity:.4;cursor:default}
.main{background:var(--accent);border-color:var(--accent);color:var(--on)}
.quiet{background:transparent;color:var(--soft)}
.nums{display:grid;grid-template-columns:repeat(5,1fr);gap:8px;margin-bottom:16px}
.nums button{min-height:52px;font-size:20px;padding:0}
.nums button[aria-pressed="true"]{border-color:var(--accent);background:var(--accent);color:var(--on)}
.wide{width:100%}
.count{text-align:center;color:var(--soft);margin:0 0 8px}
.bar{height:6px;background:var(--line);border-radius:3px;margin-bottom:12px;overflow:hidden}
.bar i{display:block;height:100%;background:var(--accent)}
.stage{position:relative;width:100%;max-width:max(240px,calc(100vh - 340px));margin:0 auto;aspect-ratio:1/1;border-radius:16px;overflow:hidden;background:#3a342e}
.stage video{display:block;width:100%;height:100%;object-fit:contain}
.tap{position:absolute;inset:0;width:100%;border:0;border-radius:0;background:rgba(20,14,10,.35);color:#fff;font-size:20px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px}
.tap b{width:72px;height:72px;border-radius:50%;background:var(--accent);display:flex;align-items:center;justify-content:center}
.tap b:after{content:"";border-style:solid;border-width:14px 0 14px 22px;border-color:transparent transparent transparent var(--on);margin-left:6px}
.replay{display:block;margin:10px auto;min-width:160px}
.hint{text-align:center;color:var(--soft);font-size:16px;min-height:24px;margin:0 0 8px}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.pair button{min-height:64px;line-height:1.25}
.pair button.on{background:var(--accent);border-color:var(--accent);color:var(--on)}
.back{margin-top:12px}
.code{display:block;width:100%;font:700 26px/1.3 ui-monospace,Menlo,Consolas,monospace;text-align:center;letter-spacing:1px;padding:16px 8px;margin:0 0 12px;border:2px dashed var(--accent);border-radius:14px;background:var(--card);color:var(--ink);overflow-wrap:anywhere;-webkit-user-select:all;user-select:all}
</style>
</head>
<body>
<main>
<section id="start">
<h1>Ball clips</h1>
<p>You will see 20 clips of about 4 seconds. Each shows a small toy scene with a ball. For each one, say whether what you see could happen in real life.</p>
<p>A grey panel may come down in front of the scene, and the camera may change its position: both are normal and do not count.</p>
<p>Go with your first impression; there is no score.</p>
<p><strong>Which number were you given?</strong></p>
<div class="nums" id="nums"></div>
<button type="button" class="main wide" id="go" disabled>Start</button>
</section>

<section id="clip" hidden>
<p class="count" id="count" aria-live="polite"></p>
<div class="bar"><i id="fill"></i></div>
<div class="stage">
<video id="vid" muted playsinline webkit-playsinline preload="auto" disablepictureinpicture disableremoteplayback></video>
<button type="button" class="tap" id="tap"><b></b><span id="taptext">Tap to play</span></button>
</div>
<button type="button" class="replay" id="replay" disabled>Replay</button>
<p class="hint" id="hint"></p>
<div class="pair">
<button type="button" id="yes" disabled>Could happen</button>
<button type="button" id="no" disabled>Could not happen</button>
</div>
<button type="button" class="quiet back" id="back">Back</button>
</section>

<section id="end" hidden>
<h1>All done, thank you!</h1>
<p>Your code:</p>
<output class="code" id="code"></output>
<button type="button" class="main wide" id="copy">Copy</button>
<p class="hint" id="copied" aria-live="polite"></p>
<p><strong>Send this code back to the person who gave you the link.</strong></p>
<button type="button" class="quiet back" id="endback">Back</button>
</section>
</main>
<script>
(function(){
"use strict";
var LISTS = __LISTS__;
var ABC = "0123456789ABCDEFGHJKMNPQRSTVWXYZ";
var STORE = "ballclips-1";
var state = {n:0, at:0, on:"start", picks:{}};
try {
  var saved = JSON.parse(localStorage.getItem(STORE));
  if (saved && saved.picks) state = saved;
} catch (e) {}
function save(){ try { localStorage.setItem(STORE, JSON.stringify(state)); } catch (e) {} }
function $(id){ return document.getElementById(id); }
var vid = $("vid"), seen = false, shownAt = 0;

function picks(){
  if (!state.picks[state.n]) state.picks[state.n] = [];
  return state.picks[state.n];
}
function done(){
  var p = picks();
  for (var i = 0; i < 20; i++) if (p[i] !== 0 && p[i] !== 1) return false;
  return true;
}
function makeCode(){
  var p = picks(), body = "", i, j, x;
  for (i = 0; i < 20; i += 5) {
    x = 0;
    for (j = 0; j < 5; j++) x = x * 2 + p[i + j];
    body += ABC.charAt(x);
  }
  var text = String(state.n) + body, h = 7;
  for (i = 0; i < text.length; i++) h = (h * 37 + ABC.indexOf(text.charAt(i))) % 1021;
  return state.n + "-" + body + "-" + ABC.charAt(Math.floor(h / 32)) + ABC.charAt(h % 32);
}

function show(){
  if (state.on !== "start" && !LISTS[state.n]) state.on = "start";
  if (state.on === "end" && !done()) state.on = "clip";
  $("start").hidden = state.on !== "start";
  $("clip").hidden = state.on !== "clip";
  $("end").hidden = state.on !== "end";
  if (state.on !== "clip") vid.pause();
  if (state.on === "start") {
    var b = $("nums").children;
    for (var i = 0; i < b.length; i++) b[i].setAttribute("aria-pressed", String(i + 1 === state.n));
    $("go").disabled = !LISTS[state.n];
  } else if (state.on === "clip") {
    load();
  } else {
    $("code").textContent = makeCode();
    $("copied").textContent = "";
  }
  save();
  window.scrollTo(0, 0);
}

function buttons(){
  var p = picks()[state.at];
  $("yes").disabled = $("no").disabled = !seen;
  $("replay").disabled = !seen;
  $("yes").className = p === 1 ? "on" : "";
  $("no").className = p === 0 ? "on" : "";
  $("yes").setAttribute("aria-pressed", String(p === 1));
  $("no").setAttribute("aria-pressed", String(p === 0));
}
function overlay(text){
  $("tap").hidden = !text;
  if (text) $("taptext").textContent = text;
}
function load(){
  var p = picks()[state.at];
  seen = p === 0 || p === 1;
  shownAt = Date.now();
  $("count").textContent = "clip " + (state.at + 1) + " of 20";
  $("fill").style.width = (state.at + 1) * 5 + "%";
  $("hint").textContent = seen ? "You can change your choice." : "Watch to the end, then choose.";
  vid.muted = true;
  vid.src = "clips/" + LISTS[state.n][state.at] + ".mp4";
  vid.load();
  overlay("Tap to play");
  buttons();
}
function play(){
  overlay("");
  vid.muted = true;
  var r = vid.play();
  if (r && r.catch) r.catch(function(){ overlay("Tap to play"); });
}

$("tap").onclick = function(){
  if (vid.error) vid.load();
  play();
};
$("replay").onclick = function(){
  try { vid.currentTime = 0; } catch (e) {}
  play();
};
vid.addEventListener("ended", function(){
  seen = true;
  $("hint").textContent = "Now choose.";
  buttons();
});
vid.addEventListener("pause", function(){
  if (!vid.ended && vid.currentTime > 0 && state.on === "clip") overlay("Tap to continue");
});
vid.addEventListener("error", function(){
  if (state.on === "clip" && vid.getAttribute("src")) overlay("Could not load. Tap to try again");
});

function choose(x){
  if (!seen || Date.now() - shownAt < 300) return;
  picks()[state.at] = x;
  if (state.at < 19) state.at++;
  else if (done()) state.on = "end";
  show();
}
$("yes").onclick = function(){ choose(1); };
$("no").onclick = function(){ choose(0); };
$("back").onclick = function(){
  if (state.at > 0) state.at--; else state.on = "start";
  show();
};
$("endback").onclick = function(){ state.on = "clip"; state.at = 19; show(); };

[1,2,3,4,5].forEach(function(n){
  var b = document.createElement("button");
  b.type = "button";
  b.textContent = n;
  b.onclick = function(){ state.n = n; show(); };
  $("nums").appendChild(b);
});
$("go").onclick = function(){
  var p = picks(), i = 0;
  while (i < 19 && (p[i] === 0 || p[i] === 1)) i++;
  state.at = i;
  state.on = done() ? "end" : "clip";
  show();
};

function selectCode(){
  var r = document.createRange();
  r.selectNodeContents($("code"));
  var s = window.getSelection();
  s.removeAllRanges();
  s.addRange(r);
}
function fallback(){
  selectCode();
  var ok = false;
  try { ok = document.execCommand("copy"); } catch (e) {}
  $("copied").textContent = ok ? "Copied." : "Press and hold the code to copy it.";
}
$("copy").onclick = function(){
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText($("code").textContent)
      .then(function(){ $("copied").textContent = "Copied."; }, fallback);
  } else fallback();
};

show();
})();
</script>
</body>
</html>
"""


def main():
    rng = random.Random(SEED)
    manifest = json.loads((DATA / "manifest.json").read_text())
    seeds = {p: sorted(s["seed"] for s in manifest["scenes"] if s["property"] == p)
             for p in PROPS}
    slots = assign(rng, seeds)

    names, jobs, key_clips, lists = set(), [], {}, {}
    for v, row in enumerate(slots):
        row = row[:]
        rng.shuffle(row)  # the viewer's fixed presentation order
        lists[str(v + 1)] = []
        for p, s, ver, c in row:
            name = f"{rng.getrandbits(48):012x}"
            assert name not in names
            names.add(name)
            src = DATA / f"{p}_{seeds[p][s]}_{c}_{ver}.npz"
            is_possible = bool(np.load(src)["is_possible"])
            assert is_possible == POSSIBLE[c], src
            lists[str(v + 1)].append(name)
            key_clips[name] = {"property": p, "scene": seeds[p][s], "combo": c,
                               "version": ver, "is_possible": is_possible,
                               "source": src.name}
            jobs.append((name, src))

    shutil.rmtree(PAGE, ignore_errors=True)
    (PAGE / "clips").mkdir(parents=True)
    with ThreadPoolExecutor(2) as pool:  # this process plus two ffmpeg at a time
        list(pool.map(encode, sorted(jobs)))
    (PAGE / "index.html").write_text(
        HTML.replace("__LISTS__", json.dumps(lists, separators=(",", ":"))))
    (HERE / "key.json").write_text(json.dumps(
        {"seed": SEED, "viewers": lists, "clips": key_clips}, indent=1))

    print_tables(lists, key_clips)


def print_tables(lists, clips):
    cols = [("possible", "is_possible", True), ("imposs", "is_possible", False)]
    cols += [(p[:5], "property", p) for p in PROPS]
    cols += [(v, "version", v) for v in VERSIONS]
    cols += [(c, "combo", c) for c in COMBOS]
    print("viewer n " + " ".join(f"{c[0]:>8}" for c in cols))
    groups = list(lists.items()) + [("all", [n for v in lists.values() for n in v])]
    for v, ns in groups:
        print(f"{v:>6} {len(ns):<3}" + " ".join(
            f"{sum(clips[n][k] == x for n in ns):>8}" for _, k, x in cols))
    print("\npossible/impossible within property and version")
    for v, ns in groups:
        for field, values in (("property", PROPS), ("version", VERSIONS)):
            print(f"{v:>6} " + "  ".join(
                f"{x} " + "/".join(str(sum(clips[n][field] == x and
                                           clips[n]["is_possible"] == y for n in ns))
                                   for y in (True, False)) for x in values))
    print("\ndistinct scenes per viewer:", [
        len({(clips[n]["property"], clips[n]["scene"]) for n in ns}) for ns in lists.values()])
    print("distinct clips:", len({clips[n]["source"] for n in clips}))
    use = Counter((c["property"], c["scene"]) for c in clips.values())
    print("uses per scene: min", min(use.values()), "max", max(use.values()), "scenes", len(use))


if __name__ == "__main__":
    main()
