# PhysCut pilot: independent analysis against results/analysis/physcut_pilot.json

Mine: `verify/p13_physcut.py` -> `verify/p13_physcut_pilot.json`. It was written from the pre-registration and saved before the other output or script was opened (sha256 of that first save: 2b264b214862fcd3774977ba5f282c84bce9d1f058bc31c20ffba8502ec49027). Theirs: `results/analysis/physcut_pilot.json`, `scripts/physcut_analysis.py` (read afterwards, not changed). Pilot numbers only; nothing from the main set.

After the comparison I added to my script, without changing any earlier field: the other reading of K under secondary (b), the Holm variant with untested H3 = 1, handling of the main set's partial no-screen set, and two preflight checks. A rerun leaves every first-save value identical.

## Verdict

The two analyses agree on every pilot conclusion. 1176 point values compared, 1160 identical (rel. tolerance 1e-9), 16 differ, all K under secondary score (b). One adjusted p value differs through a Holm convention. Bootstrap intervals differ only by resampling noise (different generators).

## Disagreements

### 1. K under secondary score (b): 16 values
Theirs intersects the join windows with the informative windows. Mine used all join windows. The pre-registration defines secondary (b) as the mean over C on the informative windows, and K as taken on windows that contain the join; applying both restrictions is the composition of the two sentences. **Their reading follows the text better.** With the intersection my code reproduces their 16 values exactly (max difference 0; field `K_windows_join_within_informative_set`). K is descriptive only, so no verdict depends on it.

| model | scope | mine | theirs | difference |
|---|---|---|---|---|
| M1 | solidity | +0.02874 | +0.03413 | -0.005392 |
| M1 | support | +0.02655 | +0.03087 | -0.004322 |
| M1 | permanence | +0.03151 | +0.03739 | -0.005879 |
| M1 | pooled | +0.02765 | +0.0325 | -0.004857 |
| M1H | solidity | +0.02738 | +0.02993 | -0.002551 |
| M1H | support | +0.02572 | +0.02855 | -0.002832 |
| M1H | permanence | +0.03061 | +0.03366 | -0.003047 |
| M1H | pooled | +0.02655 | +0.02924 | -0.002691 |
| M0r | solidity | -7.32e-05 | -4.724e-05 | -2.596e-05 |
| M0r | support | -8.681e-06 | +1.007e-05 | -1.875e-05 |
| M0r | permanence | -8.608e-05 | -0.0001145 | +2.843e-05 |
| M0r | pooled | -4.094e-05 | -1.858e-05 | -2.235e-05 |
| M2 | solidity | +0.01916 | +0.02581 | -0.006647 |
| M2 | support | +0.0191 | +0.02366 | -0.004556 |
| M2 | permanence | +0.02101 | +0.02578 | -0.004774 |
| M2 | pooled | +0.01913 | +0.02473 | -0.005601 |

### 2. Holm with an untested H3
H3 is "tested only for a model that passes H1". Theirs puts p = 1 into the family of 9 for an untested H3 and keeps the real p for H2 ("interpreted only"). Mine put all 9 computed p values into Holm and gated afterwards. **Their reading follows the wording better** ("tested" for H3 against "interpreted" for H2) and is never less conservative. With it my code gives their adjusted p values exactly (field `p_holm_untested_H3_as_1`). Effect on the pilot: M1H H1 adjusted p is 0.0224 instead of 0.0168; significance and verdicts are unchanged. For the main set, read `p_holm_untested_H3_as_1`; if it and `p_holm` disagree on significance, report that.

### 3. Bootstrap intervals and printing
No sign of any interval differs. Largest endpoint difference relative to interval width: 0.081 (encoder change, support, R); median 0.0036. The pre-registration fixes no seed. **Neither side is wrong.** Theirs names the fallback `P/SD`, mine `P_cam1/SD`.

## Things present on one side only (no numeric conflict)
- Theirs reports `latent_copy_comparison` (model minus latent copy in P) and `K_minus_P0`. The first is not in the pre-registration and should be labelled exploratory if used.
- Theirs reports frame difference and copy-last-frame from the M2 run too. They differ from M1's because M2 runs at 256 px and M1 at 224 px. I recomputed their M2 point values: 42 identical.
- Mine checks the packed manifest against the source manifest hash and reads the pilot frames (540 of 540 match sha256 and run frame hash, checked separately).
- Theirs runs with missing runs (p = 1); mine refuses, as instructed.
- Theirs expects all `MAIN_*_h1/_h2` directories under one `--runs` directory; the kernels' outputs are under separate `results/raw/physcut_main_*/results/`. Mine searches those.

## Hypotheses (primary score)
| model | test | mine est | theirs est | mine raw p | theirs raw p | mine Holm p | theirs Holm p | mine verdict | theirs supported |
|---|---|---|---|---|---|---|---|---|---|
| M1 | H1 | +5.722e-05 | +5.722e-05 | 0.0002 | 0.0002 | 0.0018 | 0.0018 | False | False |
| M1 | H2 | +0.004054 | +0.004054 | 0.0002 | 0.0002 | 0.0018 | 0.0018 | not interpreted (H1 false) | False |
| M1 | H3 | +3.1e-05 | +3.1e-05 | 0.0018 | 0.0018 | 0.0072 | untested | not testable (H1 false) | False |
| M1H | H1 | +2.756e-05 | +2.756e-05 | 0.0056 | 0.0056 | 0.0168 | 0.0224 | False | False |
| M1H | H2 | +0.005693 | +0.005693 | 0.0002 | 0.0002 | 0.0018 | 0.0018 | not interpreted (H1 false) | False |
| M1H | H3 | +2.139e-05 | +2.139e-05 | 0.0656 | 0.0656 | 0.0836 | untested | not testable (H1 false) | False |
| M2 | H1 | +0.0001183 | +0.0001183 | 0.0002 | 0.0002 | 0.0018 | 0.0018 | False | False |
| M2 | H2 | +0.001415 | +0.001415 | 0.0010 | 0.0010 | 0.0050 | 0.0050 | not interpreted (H1 false) | False |
| M2 | H3 | +3.178e-05 | +3.178e-05 | 0.0418 | 0.0418 | 0.0836 | untested | not testable (H1 false) | False |

No model passes H1 on either side. H2 is not interpreted and H3 not testable for all three. The no-screen gate passes for all three on both sides. Copy-last-frame, NaN, missing-clip and hash checks pass on both.

## Credit rule: difference in R (model minus control)
| model | control | property | measure | mine | mine 95% | theirs | theirs 95% | passes (mine / theirs) |
|---|---|---|---|---|---|---|---|---|
| M1 | const_velocity | solidity | R | -0.01809 | [-0.03111, -0.01185] | -0.01809 | [-0.03075, -0.01187] | False / False |
| M1 | const_velocity | support | R | +0.01144 | [+0.004518, +0.01963] | +0.01144 | [+0.004524, +0.01956] | True / True |
| M1 | nearest_patch | solidity | R | +0.006246 | [-0.001237, +0.01795] | +0.006246 | [-0.001304, +0.01808] | False / False |
| M1 | nearest_patch | support | R | +0.01354 | [+0.006237, +0.02373] | +0.01354 | [+0.006409, +0.02357] | True / True |
| M1 | latent_copy | solidity | R | +0.008787 | [-0.001665, +0.02218] | +0.008787 | [-0.001711, +0.02215] | False / False |
| M1 | latent_copy | support | R | -0.002903 | [-0.01309, +0.004468] | -0.002903 | [-0.01287, +0.004417] | False / False |
| M1H | const_velocity | solidity | R | -0.02271 | [-0.0363, -0.01438] | -0.02271 | [-0.03575, -0.01449] | False / False |
| M1H | const_velocity | support | R | +0.001974 | [-0.007721, +0.01061] | +0.001974 | [-0.007656, +0.01086] | False / False |
| M1H | nearest_patch | solidity | R | +0.001629 | [-0.006618, +0.01231] | +0.001629 | [-0.006724, +0.01263] | False / False |
| M1H | nearest_patch | support | R | +0.004075 | [-0.00315, +0.01061] | +0.004075 | [-0.003086, +0.0109] | False / False |
| M1H | latent_copy | solidity | R | +0.00781 | [-0.0009365, +0.01676] | +0.00781 | [-0.001159, +0.01662] | False / False |
| M1H | latent_copy | support | R | -0.0004639 | [-0.01129, +0.01008] | -0.0004639 | [-0.01123, +0.009903] | False / False |
| M2 | const_velocity | solidity | P_cam1/SD | -0.7094 | [-3.738, -0.1467] | -0.7094 | [-3.588, -0.1425] | False / False |
| M2 | const_velocity | support | R | +0.01466 | [-0.0149, +0.05526] | +0.01466 | [-0.01573, +0.05629] | False / False |
| M2 | nearest_patch | solidity | P_cam1/SD | +1.371 | [+0.3429, +2.608] | +1.371 | [+0.3498, +2.674] | True / True |
| M2 | nearest_patch | support | R | +0.01676 | [-0.01196, +0.0567] | +0.01676 | [-0.01253, +0.05734] | False / False |
| M2 | latent_copy | solidity | P_cam1/SD | -0.2669 | [-2.052, +0.6198] | -0.2669 | [-2.012, +0.6095] | False / False |
| M2 | latent_copy | support | R | +0.000396 | [-0.02774, +0.03426] | +0.000396 | [-0.02782, +0.03387] | False / False |

## Trained against random weights: P(0)/SD difference
| model | mine | mine 95% | theirs | theirs 95% | attributable to training |
|---|---|---|---|---|---|
| M1 | +1.178 | [+0.43, +3] | +1.178 | [+0.43, +3] | True / True |
| M1H | +0.2568 | [-0.4355, +1.02] | +0.2568 | [-0.4355, +1.02] | False / False |
| M2 | +2.097 | [+1.37, +3.649] | +2.097 | [+1.37, +3.649] | True / True |

## Primary score, pooled (solidity and support)
| source | quantity | mine | theirs | difference | mine 95% | theirs 95% |
|---|---|---|---|---|---|---|
| M1 | P1 | +2.622e-05 | +2.622e-05 | +0 | [+9.277e-06, +4.374e-05] | [+9.277e-06, +4.374e-05] |
| M1 | P_cam2 | +7.059e-05 | +7.059e-05 | +0 | [+4.638e-05, +9.202e-05] | [+4.638e-05, +9.202e-05] |
| M1 | P0 | +5.722e-05 | +5.722e-05 | +0 | [+4.01e-05, +7.244e-05] | [+4.01e-05, +7.244e-05] |
| M1 | P_cam1 | +4.385e-05 | +4.385e-05 | +0 | [+2.573e-05, +6.109e-05] | [+2.573e-05, +6.109e-05] |
| M1 | K | +0.02765 | +0.02765 | +0 | [+0.02572, +0.02942] | [+0.02572, +0.02942] |
| M1 | P_noscreen | +0.00375 | +0.00375 | +0 | [+0.003365, +0.004135] | [+0.003365, +0.004135] |
| M1 | H | +0.004098 | +0.004098 | +0 | [+0.003258, +0.004942] | [+0.003258, +0.004942] |
| M1 | R | +0.01038 | +0.01038 | +0 | [+0.005851, +0.01659] | [+0.005759, +0.01651] |
| latent_M1 | P1 | +1.919e-05 | +1.919e-05 | +0 | [+1.121e-06, +3.597e-05] | [+1.121e-06, +3.597e-05] |
| latent_M1 | P_cam2 | +5.206e-05 | +5.206e-05 | +0 | [+2.239e-05, +8.229e-05] | [+2.239e-05, +8.229e-05] |
| latent_M1 | P0 | +3.887e-05 | +3.887e-05 | +0 | [+2.065e-05, +5.673e-05] | [+2.065e-05, +5.673e-05] |
| latent_M1 | P_cam1 | +2.568e-05 | +2.568e-05 | +0 | [+2.541e-06, +4.962e-05] | [+2.541e-06, +4.962e-05] |
| latent_M1 | K | +0.03164 | +0.03164 | +0 | [+0.03033, +0.03289] | [+0.03033, +0.03289] |
| latent_M1 | P_noscreen | +0.004764 | +0.004764 | +0 | [+0.004326, +0.005191] | [+0.004326, +0.005191] |
| latent_M1 | H | +0.002973 | +0.002973 | +0 | [+0.002378, +0.00357] | [+0.002378, +0.00357] |
| latent_M1 | R | +0.007443 | +0.007443 | +0 | [-0.0009029, +0.01754] | [-0.0008231, +0.01746] |
| M1H | P1 | +6.168e-06 | +6.168e-06 | +0 | [-1.103e-05, +2.504e-05] | [-1.103e-05, +2.504e-05] |
| M1H | P_cam2 | +3.488e-05 | +3.488e-05 | +0 | [+6.298e-06, +6.087e-05] | [+6.298e-06, +6.087e-05] |
| M1H | P0 | +2.756e-05 | +2.756e-05 | +0 | [+8.289e-06, +4.707e-05] | [+8.289e-06, +4.707e-05] |
| M1H | P_cam1 | +2.024e-05 | +2.024e-05 | +0 | [-7.141e-06, +4.471e-05] | [-7.141e-06, +4.471e-05] |
| M1H | K | +0.02655 | +0.02655 | +0 | [+0.02505, +0.02806] | [+0.02505, +0.02806] |
| M1H | P_noscreen | +0.003807 | +0.003807 | +0 | [+0.003501, +0.004116] | [+0.003501, +0.004116] |
| M1H | H | +0.005713 | +0.005713 | +0 | [+0.004832, +0.006584] | [+0.004832, +0.006584] |
| M1H | R | +0.003345 | +0.003345 | +0 | [-0.001146, +0.007972] | [-0.001168, +0.00811] |
| latent_M1H | P1 | +2.949e-06 | +2.949e-06 | +0 | [-1.877e-05, +2.605e-05] | [-1.877e-05, +2.605e-05] |
| latent_M1H | P_cam2 | +2.587e-05 | +2.587e-05 | +0 | [-1.343e-05, +6.408e-05] | [-1.343e-05, +6.408e-05] |
| latent_M1H | P0 | +1.385e-05 | +1.385e-05 | +0 | [-1.402e-05, +4.38e-05] | [-1.402e-05, +4.38e-05] |
| latent_M1H | P_cam1 | +1.833e-06 | +1.833e-06 | +0 | [-2.888e-05, +3.754e-05] | [-2.888e-05, +3.754e-05] |
| latent_M1H | K | +0.03261 | +0.03261 | +0 | [+0.03116, +0.03404] | [+0.03116, +0.03404] |
| latent_M1H | P_noscreen | +0.005352 | +0.005352 | +0 | [+0.004936, +0.005745] | [+0.004936, +0.005745] |
| latent_M1H | H | +0.005577 | +0.005577 | +0 | [+0.0046, +0.006522] | [+0.0046, +0.006522] |
| latent_M1H | R | -0.0003279 | -0.0003279 | +0 | [-0.00539, +0.00602] | [-0.005501, +0.006136] |
| M0r | P1 | +5.389e-08 | +5.389e-08 | +0 | [-4.064e-08, +1.387e-07] | [-4.064e-08, +1.387e-07] |
| M0r | P_cam2 | -1.438e-08 | -1.438e-08 | +0 | [-1.18e-07, +8.14e-08] | [-1.18e-07, +8.14e-08] |
| M0r | P0 | -9.055e-09 | -9.055e-09 | +0 | [-1.079e-07, +8.084e-08] | [-1.079e-07, +8.084e-08] |
| M0r | P_cam1 | -3.734e-09 | -3.734e-09 | +0 | [-1.096e-07, +9.968e-08] | [-1.096e-07, +9.968e-08] |
| M0r | K | -4.094e-05 | -4.094e-05 | +0 | [-8.708e-05, +9.765e-06] | [-8.708e-05, +9.765e-06] |
| M0r | P_noscreen | -3.406e-06 | -3.406e-06 | +0 | [-5.809e-06, -1.368e-06] | [-5.809e-06, -1.368e-06] |
| M0r | H | -1.319e-05 | -1.319e-05 | +0 | [-5.584e-05, +3.188e-05] | [-5.584e-05, +3.188e-05] |
| M0r | R | +0.343 | +0.343 | +0 | [-0.1649, +1.884] | [-0.166, +1.818] |
| M2 | P1 | +8.656e-05 | +8.656e-05 | +0 | [+5.685e-05, +0.0001139] | [+5.685e-05, +0.0001139] |
| M2 | P_cam2 | +0.0001606 | +0.0001606 | +0 | [+0.0001138, +0.0002079] | [+0.0001138, +0.0002079] |
| M2 | P0 | +0.0001183 | +0.0001183 | +0 | [+8.561e-05, +0.0001495] | [+8.561e-05, +0.0001495] |
| M2 | P_cam1 | +7.61e-05 | +7.61e-05 | +0 | [+3.469e-05, +0.0001124] | [+3.469e-05, +0.0001124] |
| M2 | K | +0.01913 | +0.01913 | +0 | [+0.01753, +0.02077] | [+0.01753, +0.02077] |
| M2 | P_noscreen | +0.002745 | +0.002745 | +0 | [+0.00254, +0.002938] | [+0.00254, +0.002938] |
| M2 | H | +0.001492 | +0.001492 | +0 | [+0.0007393, +0.002235] | [+0.0007393, +0.002235] |
| M2 | R | +0.8588 | +0.8588 | +0 | [+0.4793, +1.953] | [+0.4776, +2.024] |
| latent_M2 | P1 | +9.945e-05 | +9.945e-05 | +0 | [+6.841e-05, +0.0001294] | [+6.841e-05, +0.0001294] |
| latent_M2 | P_cam2 | +0.0001444 | +0.0001444 | +0 | [+0.0001008, +0.0001904] | [+0.0001008, +0.0001904] |
| latent_M2 | P0 | +0.0001227 | +0.0001227 | +0 | [+9.554e-05, +0.0001494] | [+9.554e-05, +0.0001494] |
| latent_M2 | P_cam1 | +0.0001009 | +0.0001009 | +0 | [+4.973e-05, +0.0001478] | [+4.973e-05, +0.0001478] |
| latent_M2 | K | +0.02234 | +0.02234 | +0 | [+0.02087, +0.02377] | [+0.02087, +0.02377] |
| latent_M2 | P_noscreen | +0.003867 | +0.003867 | +0 | [+0.003632, +0.004092] | [+0.003632, +0.004092] |
| latent_M2 | H | +0.001584 | +0.001584 | +0 | [+0.000813, +0.002352] | [+0.000813, +0.002352] |
| latent_M2 | R | +0.9713 | +0.9713 | +0 | [+0.534, +2.281] | [+0.5289, +2.262] |
| nearest_patch | P1 | -1.613e-06 | -1.613e-06 | +0 | [-2.746e-06, -5.581e-07] | [-2.746e-06, -5.581e-07] |
| nearest_patch | P_cam2 | +5.241e-07 | +5.241e-07 | +0 | [-1.493e-07, +1.199e-06] | [-1.493e-07, +1.199e-06] |
| nearest_patch | P0 | +3.599e-07 | +3.599e-07 | +0 | [-1.917e-07, +8.857e-07] | [-1.917e-07, +8.857e-07] |
| nearest_patch | P_cam1 | +1.957e-07 | +1.957e-07 | +0 | [-5.542e-07, +8.599e-07] | [-5.542e-07, +8.599e-07] |
| nearest_patch | K | +0.005015 | +0.005015 | +0 | [+0.004635, +0.00545] | [+0.004635, +0.00545] |
| nearest_patch | P_noscreen | +0.0003923 | +0.0003923 | +0 | [+0.0003544, +0.0004355] | [+0.0003544, +0.0004355] |
| nearest_patch | H | +0.0003059 | +0.0003059 | +0 | [+0.0002771, +0.0003366] | [+0.0002771, +0.0003366] |
| nearest_patch | R | +0.0004926 | +0.0004926 | +0 | [-0.002548, +0.002985] | [-0.002599, +0.00307] |
| const_velocity | P1 | +9.303e-06 | +9.303e-06 | +0 | [+6.038e-06, +1.224e-05] | [+6.038e-06, +1.224e-05] |
| const_velocity | P_cam2 | +1.665e-05 | +1.665e-05 | +0 | [+1.041e-05, +2.3e-05] | [+1.041e-05, +2.3e-05] |
| const_velocity | P0 | +1.432e-05 | +1.432e-05 | +0 | [+1.031e-05, +1.82e-05] | [+1.031e-05, +1.82e-05] |
| const_velocity | P_cam1 | +1.199e-05 | +1.199e-05 | +0 | [+8.47e-06, +1.517e-05] | [+8.47e-06, +1.517e-05] |
| const_velocity | K | +0.02253 | +0.02253 | +0 | [+0.02079, +0.02454] | [+0.02079, +0.02454] |
| const_velocity | P_noscreen | +0.001749 | +0.001749 | +0 | [+0.001591, +0.00191] | [+0.001591, +0.00191] |
| const_velocity | H | +0.001025 | +0.001025 | +0 | [+0.0008019, +0.001243] | [+0.0008019, +0.001243] |
| const_velocity | R | +0.01371 | +0.01371 | +0 | [+0.008857, +0.02213] | [+0.008868, +0.02191] |
| frame_diff | P1 | +2.41e-11 | +2.41e-11 | +0 | [+6.985e-12, +4.451e-11] | [+6.985e-12, +4.451e-11] |
| frame_diff | P_cam2 | -4.862e-12 | -4.862e-12 | +0 | [-1.404e-11, +3.219e-12] | [-1.404e-11, +3.219e-12] |
| frame_diff | P0 | -4.862e-12 | -4.862e-12 | +0 | [-1.305e-11, +2.157e-12] | [-1.305e-11, +2.157e-12] |
| frame_diff | P_cam1 | -4.862e-12 | -4.862e-12 | +0 | [-1.637e-11, +7.944e-12] | [-1.637e-11, +7.944e-12] |
| frame_diff | K | +0.005468 | +0.005468 | +0 | [+0.005127, +0.005842] | [+0.005127, +0.005842] |
| frame_diff | P_noscreen | +0.0002315 | +0.0002315 | +0 | [+0.0002123, +0.0002501] | [+0.0002123, +0.0002501] |
| frame_diff | H | +0.000133 | +0.000133 | +0 | [+0.0001209, +0.000145] | [+0.0001209, +0.000145] |
| frame_diff | R | -3.59e-08 | -3.59e-08 | +0 | [-1.187e-07, +6.067e-08] | [-1.196e-07, +6.172e-08] |
| copy_last | P1 | -6.464e-11 | -6.464e-11 | +0 | [-3.112e-10, +2.043e-10] | [-3.112e-10, +2.043e-10] |
| copy_last | P_cam2 | -9.368e-11 | -9.368e-11 | +0 | [-2.263e-10, +5.314e-11] | [-2.263e-10, +5.314e-11] |
| copy_last | P0 | -4.465e-11 | -4.465e-11 | +0 | [-1.315e-10, +5.725e-11] | [-1.315e-10, +5.725e-11] |
| copy_last | P_cam1 | +4.383e-12 | +4.383e-12 | +0 | [-1.233e-10, +1.49e-10] | [-1.233e-10, +1.49e-10] |
| copy_last | K | +0.01908 | +0.01908 | +0 | [+0.0171, +0.02122] | [+0.0171, +0.02122] |
| copy_last | P_noscreen | +0.00132 | +0.00132 | +0 | [+0.001234, +0.00141] | [+0.001234, +0.00141] |
| copy_last | H | +0.0004535 | +0.0004535 | +0 | [+0.0004092, +0.0004976] | [+0.0004092, +0.0004976] |
| copy_last | R | +2.405e-08 | +2.405e-08 | +0 | [-3.142e-07, +3.807e-07] | [-3.185e-07, +3.69e-07] |
| encoder_change_M1 | P1 | +4.363e-06 | +4.363e-06 | +0 | [-1.605e-05, +2.42e-05] | [-1.605e-05, +2.42e-05] |
| encoder_change_M1 | P_cam2 | +1.532e-05 | +1.532e-05 | +0 | [-1.936e-05, +4.764e-05] | [-1.936e-05, +4.764e-05] |
| encoder_change_M1 | P0 | +7.061e-06 | +7.061e-06 | +0 | [-1.4e-05, +3.068e-05] | [-1.4e-05, +3.068e-05] |
| encoder_change_M1 | P_cam1 | -1.203e-06 | -1.203e-06 | +0 | [-2.938e-05, +2.95e-05] | [-2.938e-05, +2.95e-05] |
| encoder_change_M1 | K | +0.01875 | +0.01875 | +0 | [+0.01666, +0.02073] | [+0.01666, +0.02073] |
| encoder_change_M1 | P_noscreen | +0.0004636 | +0.0004636 | +0 | [+0.0001589, +0.0007625] | [+0.0001589, +0.0007625] |
| encoder_change_M1 | H | +0.001395 | +0.001395 | +0 | [+0.0006614, +0.002103] | [+0.0006614, +0.002103] |
| encoder_change_M1 | R | +6.751e-05 | +6.751e-05 | +0 | [-0.04509, +0.02665] | [-0.04448, +0.02847] |
| encoder_change_M2 | P1 | +4.29e-05 | +4.29e-05 | +0 | [+1.08e-05, +7.666e-05] | [+1.08e-05, +7.666e-05] |
| encoder_change_M2 | P_cam2 | +1.439e-05 | +1.439e-05 | +0 | [-4.147e-05, +6.842e-05] | [-4.147e-05, +6.842e-05] |
| encoder_change_M2 | P0 | +2.422e-05 | +2.422e-05 | +0 | [-7.437e-06, +5.737e-05] | [-7.437e-06, +5.737e-05] |
| encoder_change_M2 | P_cam1 | +3.406e-05 | +3.406e-05 | +0 | [-7.768e-06, +7.898e-05] | [-7.768e-06, +7.898e-05] |
| encoder_change_M2 | K | -0.003811 | -0.003811 | +0 | [-0.004826, -0.002817] | [-0.004826, -0.002817] |
| encoder_change_M2 | P_noscreen | -0.0008051 | -0.0008051 | +0 | [-0.0009578, -0.0006321] | [-0.0009578, -0.0006321] |
| encoder_change_M2 | H | -0.0001136 | -0.0001136 | +0 | [-0.0006734, +0.0003808] | [-0.0006734, +0.0003808] |
| encoder_change_M2 | R | +0.3335 | +0.3335 | +0 | [-0.1499, +0.7921] | [-0.1754, +0.7955] |

## Pre-registration ambiguities

- Bootstrap seed not fixed: seed 0, numpy default_rng; one index matrix per property shared by every quantity (paired).
- 'P(0) > 0 (Holm)': two-sided p of the pooled P(0); passing needs Holm rejection and a positive estimate.
- H2 test statistic: pooled mean H - mean P(cam1) (the literal 'H > P(cam1)'); pooled R - 1 (mean of per-property ratios) is shown beside it.
- H3 test statistic: pooled P(0) - P(1).
- Holm family: all 9 p values are computed and enter Holm; gating (H2, H3 read only after H1) is applied afterwards. A missing run counts p = 1. The alternative (p = 1 for gated-off tests) is also reported.
- Window rule (secondary b): a window counts for a version if the manifest lists (window, C) for any C; the scene's set is the intersection over cam1, cam2 and cut, and is applied to every version including shift and noscreen. All 5 C are averaged.
- Secondary (a): minimum over C per window, then mean over windows.
- K 'windows that contain the join': first sampled native frame < t* <= last sampled native frame; score averaged over C first. For secondary (b), join windows are not intersected with the informative set.
- R fallback: P(cam1)/SD = mean / SD (ddof 1) of per-scene P(cam1) within property, recomputed in each resample; used on both sides of a comparison in a property if either side's 95% interval of mean H is not entirely above 0.
- Pooled R when one property needs the fallback: R not reported pooled; pooled mean/SD given instead.
- Trained vs random: P(0)/SD(ddof 1) per property, averaged; 'not larger' = lower bound of the 95% interval of (trained - random) is <= 0. Read for each confirmatory model against the ViT-L random-weight run.
- Stop checks: 'interpretation stopped' is flagged; the H verdicts are still printed next to the flag.
- 'Scores above' in the cut share is strict (>), with no tie tolerance.
- 4-clip accuracy pooled = mean of the solidity and support shares.
- Frame difference and copy-last-frame values are taken from the M1 run and compared with the M2 run's (M1H and M0r store none). Encoder change is reported for M1 and M2 only.
- No-screen gate uses the primary score; 'above 0' = lower bound of the 95% interval of pooled P > 0.
- Whether K under secondary (b) keeps only informative join windows (item 1 above).
- Whether an untested H3 enters Holm as p = 1 (item 2 above).
- The main set has the no-screen set for 30 scenes per property only; its bootstrap resamples those 30.
- 'Differing' context and outcome in the window rule has no threshold in the pre-registration; both analyses use the manifest's lists (the generator's visibility threshold).
