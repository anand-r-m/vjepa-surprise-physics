# PhysCut: readings of the frozen plan where its text is open (fixed 2026-12-24, before any main-set effect was computed)

The frozen file is unchanged. Two analyses were written separately (`scripts/physcut_analysis.py`, `verify/p13_physcut.py`) and agree on every pilot conclusion. For the main set:

- Holm: an H3 that is not tested counts as p = 1. An H2 that is not interpreted keeps its p value. The family stays 9.
- H1 needs a positive estimate as well as a Holm-adjusted p below 0.05 and the credit rule.
- H2 is tested on pooled mean H minus P(cam1); H3 on pooled P(0) minus P(1).
- Bootstrap seed 0. SD uses ddof 1. The R fallback is decided per property; if either property needs it, pooled R is not reported.
- Informative windows come from the manifest lists, intersected over cam1, cam2 and cut. K under secondary score (b) uses join windows that are also informative.
- Trained against random weights: "not larger" means the lower end of the 95% interval of the difference is 0 or below.
- Frame difference and copy-last-frame are taken from the M1 run (224 px). `latent_copy_comparison` in the script is not in the plan and is exploratory.
- Paper values come from the verifier's script. If the two ever disagree on a verdict, both are reported.
