# Is latent surprise about physics? V-JEPA / V-JEPA 2

Two studies of the same question: when a video model's prediction error ("surprise") goes up, is that physics or something simpler?

1. **PhysCut** (December 2026): a rendered test that sets physics violations against harmless camera changes.
2. **October study** (2026): invariance, positive controls and specificity on IntPhys.

Install: `pip install -e ".[dev]"` (Python 3.10 or later). The generator and its tests also need `pip install mujoco==4.2.0` and an EGL-capable machine. The commands below are run from the repository root.

# 1. PhysCut

Main result: none of the three models (V-JEPA ViT-L, V-JEPA ViT-H, V-JEPA 2 ViT-L) passes the frozen test for a physics signal (H1). All numbers are in `results/VERIFIED.json`, keys `physcut_main_*`.

## Frozen plan
`docs/PREREGISTRATION_PHYSCUT.md` was frozen on 2026-12-23, before any main clip was rendered or scored. The pilot scores had been read by then, as the plan says.
- Freeze commit: `76a2cac`. It refers to the development repository, which is not published (see Provenance below), so it cannot be looked up here.
- Generator sha256: `862b3b731f272f9fca13fc93096320430f7e150dcde3f9bdcedfc4dc83ad901e`. Check it with `cat src/physcut/*.py scripts/make_physcut.py | sha256sum`.
- `notes/PHYSCUT_READINGS.md` fixes how open points of the plan are read. It was written before any main-set effect was computed.

## Files
- `src/physcut/`, `scripts/make_physcut.py`: generator. `notes/PHYSCUT.md`: design, checks and known limits.
- `kaggle/physcut*`, `kaggle/seam*`, `kaggle/latent_ideal*`: GPU kernel sources.
- `results/raw/physcut_*`: scores of every clip (`surprise.npz`, `latent_copy.npz`) and `meta.json`, for the pilot and the main set.
- `data/physcut/{main,pilot}/`: generator manifests and CPU control scores. `kaggle/datasets/physcut-{main,pilot}/manifest.json`: manifests with frame hashes.
- `scripts/physcut_analysis.py` -> `results/analysis/physcut_{main,pilot}.json`. `verify/p13_physcut.py`: a second analysis, written from the plan alone -> `verify/p13_physcut_{main,pilot}.json` (paths in these two files were made relative; nothing else was changed).

## Rerun the analysis (CPU, no clips needed)
```bash
mkdir -p runs_flat && ln -sfn "$PWD"/results/raw/physcut_*/results/*_physcut_s1* runs_flat/
python scripts/physcut_analysis.py --runs runs_flat --prefix MAIN  --out runs_flat/main.json
python scripts/physcut_analysis.py --runs runs_flat --prefix PILOT --out runs_flat/pilot.json
cmp runs_flat/main.json  results/analysis/physcut_main.json
cmp runs_flat/pilot.json results/analysis/physcut_pilot.json
```

## Rerun the independent verification
```bash
python verify/p13_physcut.py --set main  --out runs_flat/p13_main.json
python verify/p13_physcut.py --set pilot --out runs_flat/p13_pilot.json
```
Compare with `verify/p13_physcut_{main,pilot}.json`; only `inputs.runs` (local paths) differs. `verify/p14_physcut_make_verified.py` recomputes the main numbers once more with other code. It needs the main clips in `data/physcut/main/` (next section).

Tests: `python -m pytest tests/test_physcut*.py tests/test_latent_ideal.py tests/test_seam.py`. Tests that need rendered clips or MuJoCo are skipped if these are missing.

## Regenerate the clips
The clips (about 4 GB) are not stored here. The generator is deterministic, and the manifest holds two hashes per clip, so anyone can check a new rendering:
```bash
python scripts/check_physcut_clips.py --regenerate 1                      # first scene per property, in memory, under a minute
python scripts/make_physcut.py main --out data/physcut/rerun              # all 250 scenes, about 15 minutes with 4 processes
python scripts/check_physcut_clips.py --clips data/physcut/rerun
cp data/physcut/rerun/*_[AB][12]_*.npz data/physcut/main/                 # only for verify/p14
```
Do not use `data/physcut/main` as `--out`: the generator replaces the manifest there. The hashes were made with mujoco 4.2.0, numpy 2.5.3 and opencv-python-headless 5.0.0.93 on one machine; another graphics driver may give slightly different pixels.

The pilot used shift clips from an earlier version of the ideal predictor (see the plan). The frozen generator therefore reproduces `data/physcut/pilot_v2/manifest.json`; 18 of the 60 pilot shift clips differ from `data/physcut/pilot/manifest.json`.

To score clips again: `python scripts/pack_physcut.py --src data/physcut/main --dst kaggle/datasets/physcut-main`, then `python kaggle/build_kernel.py <group>` (needs the official `jepa-intuitive-physics` and `vjepa2` code under `external/`) and a GPU.

## Exploratory parts
- Render noise in IntPhys: `notes/SEAM_EXPLORATORY.md`, `scripts/seam_exploratory.py`, `results/analysis/seam_exploratory.json`, `verify/p12_*`, `verify/p15_*`; keys `seam_*` in `results/VERIFIED.json`.
- Latent ideal predictor: how large P and H would be in each model's own feature space for a predictor that knows the correct continuation. Exploratory, planned in the frozen plan, run after the main results were known. Definition: `notes/PHYSCUT_LATENT_IDEAL.md`; kernels: `kaggle/latent_ideal*`; stored distances: `results/raw/physcut_latent_ideal_*`. Rerun on the CPU:
  ```bash
  python scripts/physcut_latent_ideal.py --out runs_flat/latent_ideal.json
  cmp runs_flat/latent_ideal.json results/analysis/physcut_latent_ideal.json
  ```

## Small human check
Four adult volunteers, not told the purpose, each judged 20 pilot clips: 71 of 80 answers were correct. They accepted all 40 possible clips and also 9 of the 40 impossible ones. Protocol, written before any answer came in: `notes/HUMAN_CHECK.md` (one sentence about who agreed to the check is left out here). No personal data were collected.
```bash
python results/human_check/score_codes.py results/human_check/codes.txt
```
`results/human_check/key.json` holds the clip lists and the right answers. `verify/p18_human_check.py` is the independent count; it needs the pilot clips. Keys `human_check_*` in `results/VERIFIED.json`.

## Not included, and why
- PhysCut clips: large, and the generator reproduces them.
- IntPhys and IntPhys 2 videos or frames: their licences do not allow redistribution.
- Score arrays of the IntPhys render-noise runs and of the October runs they are compared with: the October arrays are too large. So `scripts/seam_exploratory.py`, `verify/p12_*` and `verify/p15_paper_audit.py` can be read but not run from this repository alone; `p15` also needs the paper's table sources.
- Model weights: download from the official Meta releases.
- Project-management files (`state/`) that some notes and the frozen plan mention.

# 2. October study

Code, pre-registration, analysis outputs and verification scripts for the ESCI 2027 submission.

### Contents
- `src/`, `scripts/`, `tests/`, `configs/`: edits, model wrappers (V-JEPA, V-JEPA 2, baselines), analysis, figure scripts, unit tests. Install with `pip install -e .`.
- `docs/PREREGISTRATION.md`: the frozen pre-registration (v3.3.2); `docs/PROJECT_SPEC.md`: the specification.
- `kaggle/`: kernel sources and run lists (`runs.json`, `matches.json`) used for every GPU run. Dataset folders are not included.
- `results/analysis/`: analysis outputs; `results/VERIFIED.json`: independently recomputed numbers that the paper uses.
- `results/raw/`: per-run `meta.json` and logs only.
- `verify/`: the independent verifier's recomputation scripts and audit notes. `notes/`: result write-ups.
- `paper/`: LaTeX sources, number-trace table, figure scripts' outputs.

### Not included
- Model weights (V-JEPA ViT-L/16, V-JEPA 2 ViT-L, ViT-H): download from the official Meta releases.
- IntPhys dev-set videos (licence restricts redistribution): obtain from the IntPhys authors.
- `results/analysis/g1prime/released_tensor_scene0_video1.npy`, used by `scripts/g1prime_check.py`: it holds IntPhys frames.
- Raw per-video surprise arrays (`surprise.npz`, about 4.4 GB). They are available on request and can be mirrored on an archive such as Zenodo.

### Provenance
The pre-registration was frozen at commit `ee63aee` (tag `prereg-frozen`) in the original development repository. That history is not published here, because it contains a large checkpoint file. This folder is a snapshot of the final state. Commit hashes quoted in `results/` and the paper refer to that development repository.

### Licence
Code: MIT (see `LICENSE`). The kernel files `kaggle/*/run.py` embed code from `facebookresearch/jepa-intuitive-physics` (CC BY-NC 4.0) and `facebookresearch/vjepa2`; that code keeps its own licences. IntPhys videos and model weights keep their own licences and are not included.

Note: the frozen `docs/PREREGISTRATION.md` is reproduced unchanged and so refers to project-management files (`state/`, `reviews/`) that are not part of this release.
