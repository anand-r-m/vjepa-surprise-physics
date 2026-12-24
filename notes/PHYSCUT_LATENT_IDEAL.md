# Latent ideal predictor: definition and reading (24 December 2026, fixed before it is run)

EXPLORATORY. Listed in the frozen plan as a planned exploratory analysis, "only if quota allows". It was started after the main-set results were known (no model passes H1), so it cannot change any verdict on H1, H2 or H3.

## Question
R = 1 is defined in pixels. Could the models' R be near 0 only because a violation is small, and a camera shift large, in their feature space?

## Definition
For each model, with its own target features (same encoder, same normalisation, same windows and context lengths as the surprise score):
- d(x, y; w, C) = mean absolute difference between the target features of clips x and y over the predicted positions of window w with context length C.
- P_ideal = for context A: sum of d(A1, A2) over the (w, C) in which the context frames have revealed the difference between contexts A and B (before the join) and have not yet revealed the outcome; the same for context B with d(B2, B1); mean of the two; divided by 85. These are exactly the (w, C) that the pixel ideal predictor uses (`src/physcut/ideal.py`). All on cam1.
- H_ideal = sum of d(shift, cam1) over the (w, C) whose context lies before the join, divided by 85, mean of A1 and B2.
- Share = mean P(cam1) of the model / mean P_ideal, per property, scenes in both. R_ideal = mean P_ideal / mean H_ideal.
Bootstrap: 10,000 resamples of scenes within a property, seed 0. Pooled = mean of solidity and support.

## Scenes
All 250 if they fit in the quota. Otherwise scenes in seed order, properties taking turns, up to a time limit set in the kernel. The number is not chosen by looking at results.

## Reading, fixed now
- R_ideal is clearly above the model's R (intervals do not overlap): the feature space has room for a larger effect, so its scale alone does not explain the low R.
- R_ideal overlaps the model's R: a low R says little for that model, and the paper must say so.
- Share is reported as a description, whatever it is. No threshold.
