# Render-noise seam conditions (EXPLORATORY, 2026-12-23)

Written before any model result on these clips was seen. Not part of the frozen pre-registration.
Reason: arXiv 2611.37579 (App. H.4) reports that IntPhys impossible clips carry a render-noise switch at the splice.
Code: `kaggle/seam/seam_lib.py`. Groups: `seam_m1` (V-JEPA ViT-L, ViT-H), `seam_m2` (V-JEPA 2 ViT-L).

| Run tag | Impossible clip becomes | Question |
|---|---|---|
| seamfix | possible clip's pixels wherever within 3 grey levels | does the score survive without the noise seam? |
| seamonly | possible clip + noise seam, no visible violation | does noise alone raise surprise? |
| seamfix-blurmid | seamfix, then registry blur "mid" on both clips | is the V-JEPA 2 blur gain separate from the seam? |

Scores: strict pair accuracy and 4-clip (quadruplet) accuracy, 90-quadruplet bootstrap. `seamonly` is compared with the
possible clips of `seamfix`. Differences of 1e-4 or less are also reported as ties.

## Reading fixed in advance
- V-JEPA 2 seamfix-blurmid quadruplet >= 90% : the blur gain is not the seam. Build the paper around it, then test cut vs physics.
- V-JEPA 2 seamfix-blurmid <= 75% : the blur gain was the seam. Drop it as a headline.
- Between 75% and 90% : partly the seam; report the split, no headline claim.
- seamonly pair accuracy with a 95% interval above 50% : that model reads imperceptible render noise.
- None of these separates a visible cut from a physics violation. Only PhysCut can.

Known before this run: copy-last-frame falls from 93.3% to 60.0% (quadruplet) under seamfix; original-clip results per model;
blur results on original clips (V-JEPA 2: 70.0% clean, 100% at mid blur).
