# PhysCut (pilot)

Rendered test that sets a physics violation against harmless camera changes. No model has been run on it.

## Design
Contexts A, B x outcomes 1, 2 (A1, B2 possible; A2, B1 spliced). 100 frames, 288 px, 25 fps. 18 clips per scene:

| version | clips | frames before t* | frames from t* |
|---|---|---|---|
| cam1 | 4 | camera 1 | camera 1 |
| cam2 | 4 | camera 2 | camera 2 |
| cut | 4 | camera 1 | camera 2 |
| shift | 2 (A1, B2) | camera 1 | camera 1 moved sideways once, 0.5-2.4 px at the look-at point |
| noscreen | 4 | camera 1, screen removed | the same |

The join t* (and t*-1) lies inside full occlusion, where A and B are pixel-identical in both cameras. The screen (dark
grey, light border, well in front of the lane) comes down only just before the ball arrives, in all properties. The ball is
37-53 px across.

| property | context A / B | outcome 1 / 2 | t* |
|---|---|---|---|
| permanence | ball rolls in / empty lane | ball comes out / nothing does | 37-44 |
| solidity | angled brick wall on the lane / no wall | ball comes out turned, on the side lane / comes out straight | 37-41 |
| support | raised track whole / with a gap | ball comes out on the track / drops below the screen to the ground | 35-39 |

The shift size is solved per scene (`src/physcut/ideal.py`) so that an ideal pixel predictor has H = P(cam1) within 10%:
it knows the correct continuation and errs only on what its context has not revealed, over the score's 17 windows x 5 C at
224 px. Achieved ideal R = P/H: 0.990-1.010 (means: permanence 1.001, solidity 1.003, support 0.998). The manifest stores
P, H and R per scene.

## Disjoint context and outcome pixels
Check (288, 224 and 256 px; cam1, cam2 and cut): the pixels that ever differ between A and B before t* and the pixels that
ever differ between outcomes from t* on do not overlap (0 pixels in all 30 scenes). So a pixelwise copy predictor at a
fixed C has P = 0: exactly 0 in integer pixel sums for every screened version (largest float32 residual 4.5e-8). This does
not hold after min over C, hence the primary score is the mean over C.

## Checks (a failing scene is rejected and logged)
No seam; disjoint pixels; possible clips bit-identical to a fresh re-simulation and re-render; exact frame reuse; contexts
and outcomes differ visibly in every screened version; >=3 informative windows per screened version (>=2 differing context
frames, ball centre visible in >=2 of them in the contexts with a ball, >=2 differing outcome frames; ball and place from
segmentation renders); permanence: the place to be covered is seen empty in >=3 sampled context frames of >=2 informative
windows; ideal-predictor H = P within 10%; simulator state confirms the event; screen and landmarks in view; ball 35-60 px; final ball
positions clear of the screen (solidity: >=1.2 diameters apart); cut visible; no-screen join visible.

## Pilot (seeds from 1000)
| property | accepted | rejected |
|---|---|---|
| permanence | 10 | 0 |
| solidity | 10 | 3 (1002, 1008 ball ends behind screen; 1004 landmark out of view) |
| support | 10 | 1 (1000 too few informative windows) |

Informative windows per scene (min-max of 17): permanence cam1 4-5, cam2 and cut 4-6; solidity 3-4; support 4-5.

## CPU controls (`scripts/physcut_controls.py`, 224 px, primary score; pixel units, not comparable with S)
P(0), 95% interval, and 4-clip accuracy:

| control | solidity | support | permanence (object persistence) |
|---|---|---|---|
| nearest patch | 4.0e-7 [-5.8e-7, 1.3e-6], 0.55 | 3.2e-7 [-1.9e-7, 8.4e-7], 0.60 | 1.10e-4 [9.8e-5, 1.22e-4], 1.00 |
| constant velocity | 2.6e-5 [1.8e-5, 3.3e-5], 1.00 | 3.0e-6 [5.1e-7, 6.1e-6], 0.70 | 7.0e-5 [4.5e-5, 1.00e-4], 1.00 |

Constant velocity orders every solidity scene correctly without any notion of walls. Cause (the coordinator's independent
check): the wall disturbs the flow estimate beside the ball; with the same flow for A and B the effect is about 0. The effect
is tiny on the scale of a harmless change: R = 0.024 [0.015, 0.040] for solidity and 0.0034 [0.0005, 0.0067] for support (nearest patch: -0.0003
[-0.0064, 0.0046] and 0.0013 [0.0001, 0.0029]). So 4-clip accuracy, which ignores
size, is descriptive only, and models are compared with controls by R.

Nearest patch: 16 px patches averaged to 2x2x3, each matched to any position in any context frame. Constant velocity:
Farneback flow between the last two context frames; moving pixels carried forward over the median context background.

Latent copy: the existing encoder-change control (B3) is frame-to-frame change of spatially pooled target features, so it
is not this. `kaggle/physcut/physcut_lib.py` computes it for M1, M1H, M2 (`latent_copy.npz`): L1 between the last context
tubelet's tokens, repeated, and the target tokens of the full window. The copied tokens come from the target encoder run on
the context only. It costs one extra context encoding per window and C. Tested with a fake model only.

## For people
`contact_sheet_<property>.png` (18 clips of one scene), `preview_<property>.mp4` (4 camera-1 clips, half speed, 3 loops).

## Known limits
- The ball enters from outside the first view. The screen comes down with no physical support; rendering is flat.
- In solidity the deflected ball is farther from the camera and so smaller than the straight one.
- In the no-screen set the impossible clips are plain jumps (the ball teleports or vanishes).

## Kaggle pilot (prepared, not pushed)
`scripts/pack_physcut.py` writes `kaggle/datasets/physcut-pilot/`; groups `kaggle/physcut_pilot_m1` (M1, M1H, M0r) and
`physcut_pilot_m2` (M2), 540 clips per run; `python kaggle/build_kernel.py <group>`;
`scripts/physcut_analysis.py --runs DIR` (without `--runs`: CPU controls only).

## Main set (prepared, not rendered)
`scripts/make_physcut.py main` writes `data/physcut/main/`: seeds from 0, first 100 accepted (solidity, support) and 50
(permanence), no-screen clips for the first 30 per property, at most 4 processes, resumable (one JSON per seed in
`scenes/`), rejects with reasons in `manifest.json`. It refuses unless the freeze block says "Frozen: yes". Then
`pack_physcut.py --src data/physcut/main --dst kaggle/datasets/physcut-main` and `physcut_controls.py --data
data/physcut/main`. Measured with 4 processes on seeds from 2000: 24 scenes in 121 s (about 5 s of wall time per accepted
scene, 14 s per scene in one process, 19 MB of clips per scene before the no-screen pruning).

Kernels: one per model and half, `kaggle/physcut_main_m1_{M1,M1H,M0r}_h{1,2}` and `physcut_main_m2_M2_h{1,2}`, run ids
`MAIN_<model>_physcut_s1_h<1|2>`; about 1930 clips each. They must be rebuilt after the freeze commit.
`physcut_analysis.py --runs DIR --prefix MAIN` joins the halves and stops unless every scene is there exactly once.

## Ideal-predictor threshold
None: a sampled frame reveals a difference if any pixel differs at all at 224 px. (A cutoff of 0.026 grey levels was used
before; pilot permanence 1003 showed it hid a visible 30 px sliver.) `data/physcut/pilot_v2/` is the pilot seeds rebuilt
with this rule; only its shift clips differ from `pilot/`, which is what the running Kaggle pilot uses.

## GPU cost in the main set
Latent copy is computed for cam1 and shift clips only; the random-weight model scores cam1 and cam2 clips only. The
analysis expects exactly these subsets under the prefix MAIN and stops on anything else missing. Context-token reuse for
byte-identical context batches saves about a fifth of the latent-copy encodings. Larger batches would change batch shape
and so possibly the fp16 numbers; not done.

## Analysis choices (the draft does not fix these)
- R fallback: a property whose 95% interval of mean H is not entirely above 0 uses mean P(cam1) / SD of P(cam1); the pooled
  value and each model-control difference then use it for both properties and both sides.
- A model passes H1 only if P(0) > 0 survives Holm and, in solidity and in support separately, R exceeds R of constant
  velocity, nearest patch and latent copy (same resampled scenes). A missing control means not passed. H2 keeps its p value
  in Holm but is interpreted only for a passing model; H3 is tested only for one, and otherwise enters Holm as p = 1.
- Scenes without no-screen clips are left out of P(noscreen) only. With none in a property, the pooled value is not reported
  and a null H1 is not interpreted.
- Ideal R (manifest): mean P / mean H per property, averaged over solidity and support; printed beside every R.
- Join windows (for K): native frames 4w..4w+30 with 4w < t* <= 4w+30.
- Bootstrap p as in the draft; seed 0.
- Random-weight rule: paired scene resampling; "not attributable" if the lower 95% limit of trained minus random is <= 0.
- Latent copy: the paired difference of P(0), model minus copy, is also reported.
- Copy-last-frame check: |P| > 1e-6 in any scene of cam1, cam2 or cut, in every run that stored B2.
