# Pre-registration: PhysCut

Drafted 2026-12-23, before any model was run on any PhysCut clip. The October pre-registration (`docs/PREREGISTRATION.md`) is separate and unchanged. This file is frozen only when the freeze block at the end is filled in.

## Question
When a video predictor's surprise goes up, does that show a physics violation, or any abrupt change, such as a harmless camera cut?

## Stimuli
- Generator `src/physcut`, checks and layouts in `notes/PHYSCUT.md`. Three properties: solidity, support, permanence.
- Each scene has contexts A, B x outcomes 1, 2 (A1, B2 possible; A2, B1 impossible), filmed in these versions, 14 clips in all:
  - `cam1`: camera 1 throughout (4 clips); `cam2`: camera 2 throughout (4 clips); `cut`: camera 1 before the join, camera 2 after it (4 clips).
  - `shift`: camera 1, with one small camera jump at the join, A1 and B2 only (2 clips). Its size is set per scene with an **ideal pixel predictor**, which knows the correct continuation and errs only on what its context has not revealed (a context reveals a difference if any pixel in it differs at all, at model resolution): for that predictor, over the same 17 windows and 5 context lengths as the score, H equals P(cam1) within 10%.
- Sensitivity set: the same events with no screen, camera 1, 4 clips per scene, first 30 scenes per property.
- Guaranteed for every scene with a screen: the join is hidden and pixel-identical; pixels that differ between contexts never differ between outcomes. So for a pixel copy at a fixed context length the physics effect below is exactly 0.
- The screen covers the key place only just before the ball arrives, in all properties.
- Pilot: seeds from 1000, 10 scenes per property. Main: seeds from 0, the first 100 accepted scenes for solidity and for support, 50 for permanence. No main clip is rendered or scored before the freeze. Pilot scenes are never pooled with main scenes.

## Score
- S(clip) = L1 prediction error, 16-frame windows, skip 2, 17 windows, C in {2,4,6,8,10}.
- **Primary: mean over C, then mean over windows.** Reason, fixed before any model run: the zero guarantee for copying holds at fixed C and under averaging, but not under the minimum over C.
- Secondary, two separate scores: (a) minimum over C (the released protocol); (b) mean over C on only those windows that contain both differing context and differing outcome in all screened versions, with the ball centre visible in at least 2 sampled context frames where a ball is present.

## Effects, per scene
- Physics effect P(v) = [S(A2) + S(B1) - S(A1) - S(B2)] / 2 for version v. P(0) = mean of P(cam1) and P(cam2). P(1) = P(cut).
- Harmless-change effect H = mean over A1, B2 of S(shift) - S(cam1), compared with P(cam1).
- Cut effect K = mean over A1, B2 of S(cut) - [S(cam1) + S(cam2)] / 2, on windows that contain the join.
- **Relative physics effect R = mean P(cam1) / mean H** (R = 1 for the ideal pixel predictor, 0 for pixel copying), over scenes within property, then averaged over solidity and support. It puts the violation on the scale of a harmless change of the same pixel size, so models and pixel controls can be compared. If the 95% interval of mean H is not entirely above 0, R is not reported and P(cam1) / SD is used instead, on both sides of a comparison.
- 4-clip accuracy = share of scenes with P > 0; ties count 0.5, where a tie is |P| <= 1e-6 (float copy scores differ by about 1e-8). Descriptive only: it ignores size, and tiny consistent artefacts can reach 100%.

## Hypotheses (per model)
Solidity and support pooled with equal weight. Permanence is reported separately as "object persistence", because matching patches or extrapolating motion can solve it without any physics.
- H1, physics signal: P(0) > 0 (Holm), **and** the credit rule: in solidity and in support separately, R of the model is larger than R of constant velocity, of nearest patch, and of the latent copy (95% interval of each difference above 0, same resampled scenes on both sides). A model passes H1 only if both hold.
- H2, specificity: H > P(cam1), that is R < 1. A harmless change raises surprise more than a violation that would cost an ideal predictor the same error. Interpreted only for a model that passes H1, since a predictor with no physics passes it trivially.
- H3, robustness: P(1) < P(0). Tested only for a model that passes H1; otherwise reported as not testable.
- Report for every model whatever the outcome. H1 false means no evidence of physics on this test, and is interpreted only if P on the no-screen set is above 0 (95% interval, solidity and support pooled). That gate shows only that the score can register the event; a pixel copy passes it too. H1 true and H2 false would support surprise as a physics signal.
- Descriptive only: K against P(0) (a full cut changes far more pixels, so K > P(0) alone proves nothing); share of scenes in which a possible clip with a cut scores above the impossible clip with the same outcome filmed by camera 1 throughout (two comparisons per scene, averaged); all effects per property.

## Models
- Confirmatory: V-JEPA ViT-L, V-JEPA ViT-H, V-JEPA 2 ViT-L. fp16, same code path as October.
- Controls: random-weight ViT-L, frame difference, copy-last-frame, encoder change (V-JEPA ViT-L and V-JEPA 2 only), nearest-patch matching, constant-velocity extrapolation, and copying the last context token in latent space (same units as S). To save GPU time, the latent copy is computed only on the cam1 and shift clips, which are all R needs, and random weights are run only on cam1 and cam2, which are all P(0) needs.

## Statistics
- Unit = scene. 10,000 bootstrap resamples of scenes within property; 95% percentile intervals; two-sided p = min(1, 2 x min((1 + #[b <= 0]) / 10001, (1 + #[b >= 0]) / 10001)).
- Holm correction over 9 tests (3 hypotheses x 3 models), alpha 0.05. The count stays 9 if a run is missing.

## Checks that stop interpretation
- Copy-last-frame has |P| above 1e-6 in any scene in any screened version under the primary score (checked in the M1 and M2 runs, which store it).
- P(0) divided by its SD over scenes (computed within property, then averaged over solidity and support) is not larger for the trained model than for random weights (95% interval of the difference includes 0). Then H1 is reported as not attributable to training.
- Any NaN, missing clip, or hash mismatch with the manifest.

## What the pilot may change
- Only faults (crash, wrong label, object out of view) and the number of main scenes, up or down, for precision or GPU quota. Not the score, effects, hypotheses, or layouts. Any change is listed here with its reason before the freeze.

## Changes made to this draft before the freeze
- 2026-12-23, before any model run: solidity layout replaced (angled wall, two visible outcomes), because a human viewer took the screen for the wall and a missing ball could be read as stopped by the screen. All screens made the same neutral grey, in front of the lane. Permanence and support layouts kept.
- 2026-12-23, before any model run: tie tolerance, p formula, window rule and check scope spelled out.
- Clip legibility gate: 4 AI reviewers without labels, each seeing one clip per scene as 16 still frames, must reach 90% correct per property for the right reason. They are told that the panel is only a screen and that camera switches are ordinary. This is not human validation.

- 2026-12-23, before any model run, after a critic review: permanence taken out of the primary pool; its screen now drops late; camera-2 versions, the matched camera shift, the no-screen sensitivity set and three controls added; H2 moved from the full cut to the matched shift; K limited to windows with the join; H3 gated on H1; random-weight rule made relative.

- 2026-12-23, before any model run: R added. On the pilot, constant-velocity extrapolation ordered 10 of 10 solidity scenes correctly without any notion of walls. Cause, checked: the wall disturbs the optical-flow estimate beside the ball; with the same flow given to both contexts the effect falls to about 0. Its size is R = 0.014 (solidity) and 0.003 (support).

- 2026-12-23, before any model run, after a second critic review: shift size matched with the ideal pixel predictor instead of raw pixel change after the join, because an ideal physics predictor would itself have shown H > P(cam1) (R = 0.50 and 0.73); credit rule made part of H1, per property; H2 read only after H1.

- 2026-12-23, before any PhysCut score was seen: ideal predictor made parameter-free (it had a visibility cutoff that missed a 30-pixel sliver in one scene); latent copy and random weights limited to the clips their rules use. No blurred arm: on IntPhys with the render noise removed, blurred V-JEPA 2 reached 76.7%, in the band fixed beforehand as "no headline claim".

## Limits, stated in advance
- Detectable effect: about 0.25 SD for 200 scenes (80% power, strictest Holm step).
- The empty lane in permanence is guaranteed in at least 2 informative windows, while the score averages all windows.
- R = 1 is defined in pixels. A model's features may weigh a whole-picture shift and a local event differently.
- A wall next to the ball can also disturb a model's own motion estimate. Comparing R with the constant-velocity control bounds this, but does not exclude it.
- In permanence, a ball that does not come out could have stopped behind the screen.
- The size is matched in H2, but a shift touches the whole picture and an outcome only part of it.
- The secondary score averages all context lengths, including uninformative ones.
- Synthetic scenes, one renderer, three properties, short hidden intervals.

## Pilot outcome, seen before the freeze
- All four pilot runs finished: 540 clips each, no NaN, copy-last-frame effect 0. The pilot scores were computed and read before this freeze (`results/analysis/physcut_pilot.json`). With 10 scenes per property, no model met the credit rule of H1. No score, effect, hypothesis, layout or rule was changed after they were read.
- The pilot used the shift clips made before the ideal predictor became parameter-free (18 of 60 shift clips differ in the final generator). The final generator was checked again on the pilot seeds: ideal R 0.97 to 1.01 in every scene.
- GPU time measured: about 19 h for the main set, 23 h of quota left. The number of main scenes stays 100, 100 and 50.

## Planned exploratory analysis (not a hypothesis, run only if quota allows)
- Latent ideal predictor: the L1 distance between the target features of the two outcomes, on the same windows and context lengths. It shows how large the physics effect could be in each model's own feature space, which the pixel ideal cannot.

## Freeze block
Frozen: yes. Date: 2026-12-23. Commit: the commit that sets this line, hash recorded in `state/DECISIONS.md`. Generator sha256 (`cat src/physcut/*.py scripts/make_physcut.py | sha256sum`): 862b3b731f272f9fca13fc93096320430f7e150dcde3f9bdcedfc4dc83ad901e.
