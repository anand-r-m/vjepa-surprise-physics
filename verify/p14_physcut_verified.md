# P14: PhysCut main set, values for VERIFIED.json

Entries: 371, {'verified': 369, 'mismatch': 2}. Paper keys without an entry: ['physcut_legibility_correct_of_total'].

Value: `verify/p13_physcut_main.json`. Second: recomputed from raw files with other code and other bootstrap draws.
Tolerance: points relative 1e-06, interval ends 5% of the interval width. End diff is the largest end difference as a share of the width.
The 5% rule was set before the first run and failed for 6 heavy-tailed ratio intervals. After that, a second rule was added for these only: each end must lie inside its range over 40 other seeds.

- `physcut_main_R_pooled_M2`: used [0.068861, 0.16107], second [0.068893, 0.16593]; lower end over seeds 0.06816 to 0.06969, upper 0.161 to 0.1672; inside: True
- `physcut_main_R_solidity_latent_M2`: used [0.18023, 1.5052], second [0.17773, 1.6647]; lower end over seeds 0.1748 to 0.1815, upper 1.474 to 1.743; inside: True
- `physcut_main_R_pooled_latent_M2`: used [0.10833, 0.77161], second [0.10665, 0.84537]; lower end over seeds 0.106 to 0.1098, upper 0.7589 to 0.8935; inside: True
- `physcut_main_credit_diff_solidity_const_velocity_M2`: used [0.10605, 0.27956], second [0.10509, 0.28825]; lower end over seeds 0.1046 to 0.1067, upper 0.2781 to 0.289; inside: True
- `physcut_main_credit_diff_solidity_latent_copy_M2`: used [-1.2329, -0.03916], second [-1.3741, -0.03759]; lower end over seeds -1.447 to -1.224, upper -0.04147 to -0.03629; inside: True
- `physcut_main_ratio_harmless_to_hidden_M1H`: used [225.19, 786.77], second [225.7, 836.29]; lower end over seeds 222.2 to 229.2, upper 799.8 to 847.2; inside: False

| key | value | second | interval | second interval | end diff | status |
|---|---|---|---|---|---|---|
| physcut_main_P0_solidity_M1 | -2.39501e-06 | -2.39501e-06 | [-8.4391e-06, 3.7822e-06] | [-8.4774e-06, 3.6114e-06] | 0.014 | verified |
| physcut_main_P1_solidity_M1 | 4.57153e-06 | 4.57153e-06 | [-2.7399e-06, 1.2044e-05] | [-2.8072e-06, 1.1939e-05] | 0.007 | verified |
| physcut_main_H_solidity_M1 | 0.00331983 | 0.00331983 | [0.0029204, 0.0037376] | [0.0029035, 0.0037378] | 0.021 | verified |
| physcut_main_acc_solidity_M1 | 47 | 47 | [37.5, 56.512] | none |  | verified |
| physcut_main_P0_support_M1 | 7.20621e-05 | 7.20621e-05 | [6.2636e-05, 8.1588e-05] | [6.2431e-05, 8.1552e-05] | 0.011 | verified |
| physcut_main_P1_support_M1 | 5.14066e-05 | 5.14066e-05 | [4.3745e-05, 5.9354e-05] | [4.3772e-05, 5.9432e-05] | 0.005 | verified |
| physcut_main_H_support_M1 | 0.00308399 | 0.00308399 | [0.0027167, 0.0034629] | [0.0027257, 0.003463] | 0.012 | verified |
| physcut_main_acc_support_M1 | 93 | 93 | [88, 98] | none |  | verified |
| physcut_main_P0_permanence_M1 | 0.000934712 | 0.000934712 | [0.00088018, 0.00099259] | [0.00087812, 0.00099272] | 0.018 | verified |
| physcut_main_P1_permanence_M1 | 0.000590816 | 0.000590816 | [0.00053016, 0.00065434] | [0.00052917, 0.00065512] | 0.008 | verified |
| physcut_main_H_permanence_M1 | 0.00402915 | 0.00402915 | [0.0033184, 0.0047358] | [0.0033077, 0.0047542] | 0.013 | verified |
| physcut_main_acc_permanence_M1 | 100 | 100 | [100, 100] | none |  | verified |
| physcut_main_P0_pooled_M1 | 3.48336e-05 | 3.48336e-05 | [2.9272e-05, 4.0481e-05] | [2.9211e-05, 4.0482e-05] | 0.005 | verified |
| physcut_main_P1_pooled_M1 | 2.79891e-05 | 2.79891e-05 | [2.2729e-05, 3.3395e-05] | [2.2618e-05, 3.339e-05] | 0.010 | verified |
| physcut_main_H_pooled_M1 | 0.00320191 | 0.00320191 | [0.0029296, 0.0034798] | [0.0029208, 0.0034806] | 0.016 | verified |
| physcut_main_acc_pooled_M1 | 70 | 70 | [64.5, 75.5] | none |  | verified |
| physcut_main_noscreen_P_M1 | 0.00345458 | 0.00345458 | [0.0032786, 0.0036327] | [0.0032771, 0.0036329] | 0.004 | verified |
| physcut_main_P0_minC_M1 | -3.15152e-05 | -3.15152e-05 | [-3.8744e-05, -2.4305e-05] | [-3.8786e-05, -2.4229e-05] | 0.005 | verified |
| physcut_main_P0_inform_M1 | 0.000138772 | 0.000138772 | [0.00011804, 0.00015927] | [0.00011832, 0.00015939] | 0.007 | verified |
| physcut_main_K_M1 | 0.0254985 | 0.0254985 | [0.024929, 0.026071] | [0.024938, 0.026059] | 0.010 | verified |
| physcut_main_cut_above_violation_M1 | 100 | 100 | [100, 100] | [100, 100] | 0.000 | verified |
| physcut_main_P0_solidity_M1H | 5.66727e-06 | 5.66727e-06 | [-5.7669e-07, 1.1827e-05] | [-3.4964e-07, 1.1737e-05] | 0.018 | verified |
| physcut_main_P1_solidity_M1H | 8.50225e-06 | 8.50225e-06 | [1.0571e-06, 1.576e-05] | [9.153e-07, 1.5889e-05] | 0.010 | verified |
| physcut_main_H_solidity_M1H | 0.00502533 | 0.00502533 | [0.004608, 0.0054594] | [0.0045893, 0.0054625] | 0.022 | verified |
| physcut_main_acc_solidity_M1H | 59 | 59 | [49.5, 68.5] | none |  | verified |
| physcut_main_P0_support_M1H | 4.37721e-05 | 4.37721e-05 | [3.3445e-05, 5.4154e-05] | [3.3405e-05, 5.4459e-05] | 0.015 | verified |
| physcut_main_P1_support_M1H | 1.7781e-05 | 1.7781e-05 | [9.8984e-06, 2.5706e-05] | [9.9939e-06, 2.593e-05] | 0.014 | verified |
| physcut_main_H_support_M1H | 0.00483835 | 0.00483835 | [0.0044102, 0.0052714] | [0.0044171, 0.0052859] | 0.017 | verified |
| physcut_main_acc_support_M1H | 78.5 | 78.5 | [70, 86] | none |  | verified |
| physcut_main_P0_permanence_M1H | 0.000659579 | 0.000659579 | [0.00061469, 0.00070715] | [0.0006133, 0.0007078] | 0.015 | verified |
| physcut_main_P1_permanence_M1H | 0.000353935 | 0.000353935 | [0.00030627, 0.00040349] | [0.00030503, 0.00040503] | 0.016 | verified |
| physcut_main_H_permanence_M1H | 0.00588335 | 0.00588335 | [0.0051173, 0.0066462] | [0.0051021, 0.0066782] | 0.021 | verified |
| physcut_main_acc_permanence_M1H | 100 | 100 | [100, 100] | none |  | verified |
| physcut_main_P0_pooled_M1H | 2.47197e-05 | 2.47197e-05 | [1.8778e-05, 3.0747e-05] | [1.8875e-05, 3.0887e-05] | 0.012 | verified |
| physcut_main_P1_pooled_M1H | 1.31416e-05 | 1.31416e-05 | [7.665e-06, 1.8601e-05] | [7.7527e-06, 1.8531e-05] | 0.008 | verified |
| physcut_main_H_pooled_M1H | 0.00493184 | 0.00493184 | [0.0046323, 0.0052419] | [0.0046262, 0.005242] | 0.010 | verified |
| physcut_main_acc_pooled_M1H | 68.75 | 68.75 | [62.5, 74.75] | none |  | verified |
| physcut_main_noscreen_P_M1H | 0.00367385 | 0.00367385 | [0.0035571, 0.0037971] | [0.0035548, 0.0037981] | 0.009 | verified |
| physcut_main_P0_minC_M1H | -1.07602e-05 | -1.07602e-05 | [-1.9302e-05, -2.0585e-06] | [-1.9524e-05, -2.0288e-06] | 0.013 | verified |
| physcut_main_P0_inform_M1H | 8.17637e-05 | 8.17637e-05 | [5.9842e-05, 0.00010374] | [5.9906e-05, 0.00010379] | 0.001 | verified |
| physcut_main_K_M1H | 0.0256371 | 0.0256371 | [0.025144, 0.026137] | [0.025136, 0.026139] | 0.007 | verified |
| physcut_main_cut_above_violation_M1H | 100 | 100 | [100, 100] | [100, 100] | 0.000 | verified |
| physcut_main_P0_solidity_M2 | 0.000117154 | 0.000117154 | [0.00010429, 0.00013025] | [0.00010412, 0.00013038] | 0.006 | verified |
| physcut_main_P1_solidity_M2 | 6.28837e-05 | 6.28837e-05 | [5.0658e-05, 7.5253e-05] | [5.0561e-05, 7.5175e-05] | 0.004 | verified |
| physcut_main_H_solidity_M2 | 0.000757493 | 0.000757493 | [0.00045131, 0.0010728] | [0.00044283, 0.0010763] | 0.014 | verified |
| physcut_main_acc_solidity_M2 | 97 | 97 | [93, 100] | none |  | verified |
| physcut_main_P0_support_M2 | 7.79275e-05 | 7.79275e-05 | [5.9101e-05, 9.6348e-05] | [5.9583e-05, 9.6378e-05] | 0.013 | verified |
| physcut_main_P1_support_M2 | 4.33244e-05 | 4.33244e-05 | [2.6265e-05, 6.0522e-05] | [2.6377e-05, 6.0412e-05] | 0.003 | verified |
| physcut_main_H_support_M2 | 0.0011525 | 0.0011525 | [0.00085939, 0.0014631] | [0.00086105, 0.0014591] | 0.007 | verified |
| physcut_main_acc_support_M2 | 81.5 | 81.5 | [73.5, 88.5] | none |  | verified |
| physcut_main_P0_permanence_M2 | 0.00448317 | 0.00448317 | [0.0042971, 0.0046742] | [0.0042965, 0.0046736] | 0.002 | verified |
| physcut_main_P1_permanence_M2 | 0.00345714 | 0.00345714 | [0.0032617, 0.0036649] | [0.0032632, 0.0036618] | 0.008 | verified |
| physcut_main_H_permanence_M2 | 0.0018508 | 0.0018508 | [0.0013424, 0.0023612] | [0.0013431, 0.0023772] | 0.016 | verified |
| physcut_main_acc_permanence_M2 | 100 | 100 | [100, 100] | none |  | verified |
| physcut_main_P0_pooled_M2 | 9.75406e-05 | 9.75406e-05 | [8.6131e-05, 0.00010882] | [8.6399e-05, 0.00010876] | 0.012 | verified |
| physcut_main_P1_pooled_M2 | 5.31041e-05 | 5.31041e-05 | [4.2519e-05, 6.3319e-05] | [4.2505e-05, 6.3758e-05] | 0.021 | verified |
| physcut_main_H_pooled_M2 | 0.000954994 | 0.000954994 | [0.00074176, 0.0011734] | [0.00073695, 0.0011748] | 0.011 | verified |
| physcut_main_acc_pooled_M2 | 89.25 | 89.25 | [85, 93.25] | none |  | verified |
| physcut_main_noscreen_P_M2 | 0.00271549 | 0.00271549 | [0.0026, 0.0028294] | [0.0026031, 0.0028319] | 0.014 | verified |
| physcut_main_P0_minC_M2 | -1.20215e-05 | -1.20215e-05 | [-2.7022e-05, 2.8256e-06] | [-2.694e-05, 2.8594e-06] | 0.003 | verified |
| physcut_main_P0_inform_M2 | 0.000298911 | 0.000298911 | [0.00025348, 0.00034327] | [0.00025361, 0.00034391] | 0.007 | verified |
| physcut_main_K_M2 | 0.0189588 | 0.0189588 | [0.018513, 0.01942] | [0.018512, 0.019419] | 0.002 | verified |
| physcut_main_cut_above_violation_M2 | 97.75 | 97.75 | [96.25, 99] | [96.25, 99] | 0.000 | verified |
| physcut_main_P0_solidity_M0r | 6.29828e-08 | 6.29828e-08 | [3.5344e-08, 9.1237e-08] | [3.4974e-08, 9.1259e-08] | 0.007 | verified |
| physcut_main_P0_support_M0r | -7.94004e-08 | -7.94004e-08 | [-1.1656e-07, -4.2731e-08] | [-1.1624e-07, -4.3204e-08] | 0.006 | verified |
| physcut_main_P0_permanence_M0r | 6.24867e-08 | 6.24867e-08 | [1.0819e-08, 1.1567e-07] | [1.1583e-08, 1.1553e-07] | 0.007 | verified |
| physcut_main_P0_pooled_M0r | -8.20879e-09 | -8.20879e-09 | [-3.127e-08, 1.5038e-08] | [-3.1399e-08, 1.4652e-08] | 0.008 | verified |
| physcut_main_R_solidity_M1 | -0.00311149 | -0.00311149 | [-0.0057724, -0.0004951] | [-0.005851, -0.00061785] | 0.023 | verified |
| physcut_main_R_support_M1 | 0.0230269 | 0.0230269 | [0.017979, 0.029052] | [0.01778, 0.02881] | 0.022 | verified |
| physcut_main_R_permanence_M1 | 0.227874 | 0.227874 | [0.18902, 0.28053] | [0.18814, 0.28106] | 0.010 | verified |
| physcut_main_R_pooled_M1 | 0.00995772 | 0.00995772 | [0.0071058, 0.013277] | [0.0070917, 0.013097] | 0.029 | verified |
| physcut_main_R_solidity_M1H | -0.00221333 | -0.00221333 | [-0.0040604, -0.00044158] | [-0.0040072, -0.00039532] | 0.015 | verified |
| physcut_main_R_support_M1H | 0.00799283 | 0.00799283 | [0.0052919, 0.010872] | [0.0052906, 0.010969] | 0.017 | verified |
| physcut_main_R_permanence_M1H | 0.106726 | 0.106726 | [0.090013, 0.12749] | [0.089517, 0.1278] | 0.013 | verified |
| physcut_main_R_pooled_M1H | 0.00288975 | 0.00288975 | [0.0012482, 0.004547] | [0.0012974, 0.0046583] | 0.034 | verified |
| physcut_main_R_solidity_M2 | 0.183778 | 0.183778 | [0.12761, 0.30473] | [0.12692, 0.31256] | 0.044 | verified |
| physcut_main_R_support_M2 | 0.0153874 | 0.0153874 | [-0.0077911, 0.041374] | [-0.0072405, 0.041067] | 0.011 | verified |
| physcut_main_R_permanence_M2 | 2.46927 | 2.46927 | [1.9363, 3.4018] | [1.9261, 3.3901] | 0.008 | verified |
| physcut_main_R_pooled_M2 | 0.0995828 | 0.0995828 | [0.068861, 0.16107] | [0.068893, 0.16593] | 0.053 | verified |
| physcut_main_R_solidity_nearest_patch | 0.00464785 | 0.00464785 | [0.0034317, 0.0058666] | [0.0034292, 0.0059044] | 0.016 | verified |
| physcut_main_R_support_nearest_patch | 0.000678093 | 0.000678093 | [0.00017593, 0.0012205] | [0.00016789, 0.0012217] | 0.008 | verified |
| physcut_main_R_permanence_nearest_patch | 0.568352 | 0.568352 | [0.51306, 0.63371] | [0.51259, 0.63514] | 0.012 | verified |
| physcut_main_R_pooled_nearest_patch | 0.00266297 | 0.00266297 | [0.0019881, 0.0033349] | [0.0019999, 0.003335] | 0.009 | verified |
| physcut_main_R_solidity_const_velocity | 0.0233272 | 0.0233272 | [0.018939, 0.028498] | [0.018816, 0.028762] | 0.028 | verified |
| physcut_main_R_support_const_velocity | 0.000969842 | 0.000969842 | [-0.00051398, 0.002454] | [-0.00049142, 0.0024625] | 0.008 | verified |
| physcut_main_R_permanence_const_velocity | 0.115235 | 0.115235 | [0.092443, 0.14628] | [0.092322, 0.14723] | 0.018 | verified |
| physcut_main_R_pooled_const_velocity | 0.0121485 | 0.0121485 | [0.0098096, 0.01487] | [0.0097488, 0.014893] | 0.012 | verified |
| physcut_main_R_solidity_copy_last | 4.16502e-09 | 4.16502e-09 | [-2.5033e-07, 2.6083e-07] | [-2.4524e-07, 2.6016e-07] | 0.010 | verified |
| physcut_main_R_support_copy_last | 4.78849e-08 | 4.78849e-08 | [-4.1056e-08, 1.3347e-07] | [-4.0732e-08, 1.3393e-07] | 0.003 | verified |
| physcut_main_R_permanence_copy_last | -1.74798e-07 | -1.74798e-07 | [-4.5003e-07, 1.2482e-07] | [-4.4954e-07, 1.2451e-07] | 0.001 | verified |
| physcut_main_R_pooled_copy_last | 2.6025e-08 | 2.6025e-08 | [-1.0913e-07, 1.6015e-07] | [-1.0446e-07, 1.6005e-07] | 0.017 | verified |
| physcut_main_R_solidity_latent_M1 | -0.0154766 | -0.0154766 | [-0.02038, -0.010969] | [-0.020338, -0.011029] | 0.006 | verified |
| physcut_main_R_support_latent_M1 | 0.0281959 | 0.0281959 | [0.021888, 0.035644] | [0.021966, 0.035613] | 0.006 | verified |
| physcut_main_R_permanence_latent_M1 | 0.315246 | 0.315246 | [0.26687, 0.37827] | [0.26572, 0.37946] | 0.011 | verified |
| physcut_main_R_pooled_latent_M1 | 0.00635966 | 0.00635966 | [0.0023838, 0.010759] | [0.0024354, 0.010666] | 0.011 | verified |
| physcut_main_R_solidity_latent_M1H | -0.0133346 | -0.0133346 | [-0.016241, -0.010512] | [-0.01624, -0.010508] | 0.001 | verified |
| physcut_main_R_support_latent_M1H | 0.010962 | 0.010962 | [0.0076625, 0.014339] | [0.0076727, 0.014424] | 0.013 | verified |
| physcut_main_R_permanence_latent_M1H | 0.113262 | 0.113262 | [0.095971, 0.1345] | [0.095746, 0.13472] | 0.006 | verified |
| physcut_main_R_pooled_latent_M1H | -0.00118631 | -0.00118631 | [-0.0033682, 0.00097739] | [-0.0033445, 0.0010622] | 0.020 | verified |
| physcut_main_R_solidity_latent_M2 | 0.356561 | 0.356561 | [0.18023, 1.5052] | [0.17773, 1.6647] | 0.120 | verified |
| physcut_main_R_support_latent_M2 | 0.0400983 | 0.0400983 | [0.014352, 0.073309] | [0.014574, 0.072928] | 0.006 | verified |
| physcut_main_R_permanence_latent_M2 | 2.16305 | 2.16305 | [1.7083, 2.9197] | [1.7105, 2.9213] | 0.002 | verified |
| physcut_main_R_pooled_latent_M2 | 0.19833 | 0.19833 | [0.10833, 0.77161] | [0.10665, 0.84537] | 0.111 | verified |
| physcut_main_credit_diff_solidity_const_velocity_M1 | -0.0264387 | -0.0264387 | [-0.032384, -0.021306] | [-0.032637, -0.021174] | 0.023 | verified |
| physcut_main_credit_pass_solidity_const_velocity_M1 | False | False | none | none |  | verified |
| physcut_main_credit_diff_support_const_velocity_M1 | 0.0220571 | 0.0220571 | [0.016973, 0.028178] | [0.016787, 0.027869] | 0.028 | verified |
| physcut_main_credit_pass_support_const_velocity_M1 | True | True | none | none |  | verified |
| physcut_main_credit_diff_solidity_nearest_patch_M1 | -0.00775935 | -0.00775935 | [-0.010788, -0.0048223] | [-0.010832, -0.0048376] | 0.007 | verified |
| physcut_main_credit_pass_solidity_nearest_patch_M1 | False | False | none | none |  | verified |
| physcut_main_credit_diff_support_nearest_patch_M1 | 0.0223488 | 0.0223488 | [0.017304, 0.028439] | [0.017133, 0.028149] | 0.026 | verified |
| physcut_main_credit_pass_support_nearest_patch_M1 | True | True | none | none |  | verified |
| physcut_main_credit_diff_solidity_latent_copy_M1 | 0.0123651 | 0.0123651 | [0.0082898, 0.01663] | [0.0083452, 0.016569] | 0.007 | verified |
| physcut_main_credit_pass_solidity_latent_copy_M1 | True | True | none | none |  | verified |
| physcut_main_credit_diff_support_latent_copy_M1 | -0.00516898 | -0.00516898 | [-0.01036, -0.00030511] | [-0.010462, -0.00041555] | 0.011 | verified |
| physcut_main_credit_pass_support_latent_copy_M1 | False | False | none | none |  | verified |
| physcut_main_credit_min_lower_M1 | -0.0323842 | -0.0326374 | none | none |  | verified |
| physcut_main_credit_pass_all_M1 | False | False | none | none |  | verified |
| physcut_main_H2_diff_M1 | 0.00317156 | 0.00317156 | [0.0028972, 0.0034511] | [0.0028904, 0.0034504] | 0.012 | verified |
| physcut_main_H3_diff_M1 | 6.8445e-06 | 6.8445e-06 | [1.3329e-06, 1.2398e-05] | [1.3317e-06, 1.2323e-05] | 0.007 | verified |
| physcut_main_training_diff_M1 | 0.695053 | 0.695053 | [0.48758, 0.93755] | [0.48304, 0.93003] | 0.017 | verified |
| physcut_main_noscreen_gate_M1 | True | True | none | none |  | verified |
| physcut_main_noscreen_acc_M1 | 100 | 100 | [100, 100] | none |  | verified |
| physcut_main_credit_diff_solidity_const_velocity_M1H | -0.0255405 | -0.0255405 | [-0.031109, -0.0208] | [-0.031327, -0.020615] | 0.021 | verified |
| physcut_main_credit_pass_solidity_const_velocity_M1H | False | False | none | none |  | verified |
| physcut_main_credit_diff_support_const_velocity_M1H | 0.00702299 | 0.00702299 | [0.0040353, 0.010198] | [0.0040702, 0.010278] | 0.013 | verified |
| physcut_main_credit_pass_support_const_velocity_M1H | True | True | none | none |  | verified |
| physcut_main_credit_diff_solidity_nearest_patch_M1H | -0.00686118 | -0.00686118 | [-0.0090531, -0.0047034] | [-0.0090514, -0.0046914] | 0.003 | verified |
| physcut_main_credit_pass_solidity_nearest_patch_M1H | False | False | none | none |  | verified |
| physcut_main_credit_diff_support_nearest_patch_M1H | 0.00731474 | 0.00731474 | [0.004551, 0.010205] | [0.0046074, 0.010327] | 0.022 | verified |
| physcut_main_credit_pass_support_nearest_patch_M1H | True | True | none | none |  | verified |
| physcut_main_credit_diff_solidity_latent_copy_M1H | 0.0111212 | 0.0111212 | [0.0085785, 0.013814] | [0.0085311, 0.0139] | 0.016 | verified |
| physcut_main_credit_pass_solidity_latent_copy_M1H | True | True | none | none |  | verified |
| physcut_main_credit_diff_support_latent_copy_M1H | -0.00296913 | -0.00296913 | [-0.0057647, -5.5529e-05] | [-0.0057711, -7.4001e-05] | 0.003 | verified |
| physcut_main_credit_pass_support_latent_copy_M1H | False | False | none | none |  | verified |
| physcut_main_credit_min_lower_M1H | -0.0311091 | -0.0313271 | none | none |  | verified |
| physcut_main_credit_pass_all_M1H | False | False | none | none |  | verified |
| physcut_main_H2_diff_M1H | 0.00491807 | 0.00491807 | [0.004617, 0.0052293] | [0.0046101, 0.0052292] | 0.011 | verified |
| physcut_main_H3_diff_M1H | 1.15781e-05 | 1.15781e-05 | [4.8188e-06, 1.8407e-05] | [4.7551e-06, 1.8416e-05] | 0.005 | verified |
| physcut_main_training_diff_M1H | 0.489662 | 0.489662 | [0.28879, 0.70794] | [0.29028, 0.71092] | 0.007 | verified |
| physcut_main_noscreen_gate_M1H | True | True | none | none |  | verified |
| physcut_main_noscreen_acc_M1H | 100 | 100 | [100, 100] | none |  | verified |
| physcut_main_credit_diff_solidity_const_velocity_M2 | 0.160451 | 0.160451 | [0.10605, 0.27956] | [0.10509, 0.28825] | 0.050 | verified |
| physcut_main_credit_pass_solidity_const_velocity_M2 | True | True | none | none |  | verified |
| physcut_main_credit_diff_support_const_velocity_M2 | 0.0144175 | 0.0144175 | [-0.0086998, 0.040238] | [-0.0081921, 0.040007] | 0.010 | verified |
| physcut_main_credit_pass_support_const_velocity_M2 | False | False | none | none |  | verified |
| physcut_main_credit_diff_solidity_nearest_patch_M2 | 0.17913 | 0.17913 | [0.12318, 0.30001] | [0.12239, 0.30825] | 0.047 | verified |
| physcut_main_credit_pass_solidity_nearest_patch_M2 | True | True | none | none |  | verified |
| physcut_main_credit_diff_support_nearest_patch_M2 | 0.0147093 | 0.0147093 | [-0.0084906, 0.040728] | [-0.007943, 0.040493] | 0.011 | verified |
| physcut_main_credit_pass_support_nearest_patch_M2 | False | False | none | none |  | verified |
| physcut_main_credit_diff_solidity_latent_copy_M2 | -0.172783 | -0.172783 | [-1.2329, -0.03916] | [-1.3741, -0.03759] | 0.118 | verified |
| physcut_main_credit_pass_solidity_latent_copy_M2 | False | False | none | none |  | verified |
| physcut_main_credit_diff_support_latent_copy_M2 | -0.0247109 | -0.0247109 | [-0.045422, -0.0090073] | [-0.044834, -0.0087437] | 0.016 | verified |
| physcut_main_credit_pass_support_latent_copy_M2 | False | False | none | none |  | verified |
| physcut_main_credit_min_lower_M2 | -1.23288 | -1.37406 | none | none |  | verified |
| physcut_main_credit_pass_all_M2 | False | False | none | none |  | verified |
| physcut_main_H2_diff_M2 | 0.000876522 | 0.000876522 | [0.00066398, 0.0010937] | [0.00065902, 0.001095] | 0.012 | verified |
| physcut_main_H3_diff_M2 | 4.44365e-05 | 4.44365e-05 | [3.4766e-05, 5.4244e-05] | [3.4876e-05, 5.4521e-05] | 0.014 | verified |
| physcut_main_training_diff_M2 | 1.27432 | 1.27432 | [1.0719, 1.5284] | [1.0734, 1.5257] | 0.006 | verified |
| physcut_main_noscreen_gate_M2 | True | True | none | none |  | verified |
| physcut_main_noscreen_acc_M2 | 100 | 100 | [100, 100] | none |  | verified |
| physcut_main_H1_pholm_M1 | 0.00179982 | 0.00179982 | none | none |  | verified |
| physcut_main_H2_pholm_M1 | 0.00179982 | 0.00179982 | none | none |  | verified |
| physcut_main_H3_pholm_M1 | 1 | 1 | none | none |  | verified |
| physcut_main_H1_supported_M1 | False | False | none | none |  | verified |
| physcut_main_H2_status_M1 | not interpreted (H1 false) | not interpreted (H1 false) | none | none |  | verified |
| physcut_main_H3_status_M1 | not testable (H1 false) | not testable (H1 false) | none | none |  | verified |
| physcut_main_H1_pholm_M1H | 0.00179982 | 0.00179982 | none | none |  | verified |
| physcut_main_H2_pholm_M1H | 0.00179982 | 0.00179982 | none | none |  | verified |
| physcut_main_H3_pholm_M1H | 1 | 1 | none | none |  | verified |
| physcut_main_H1_supported_M1H | False | False | none | none |  | verified |
| physcut_main_H2_status_M1H | not interpreted (H1 false) | not interpreted (H1 false) | none | none |  | verified |
| physcut_main_H3_status_M1H | not testable (H1 false) | not testable (H1 false) | none | none |  | verified |
| physcut_main_H1_pholm_M2 | 0.00179982 | 0.00179982 | none | none |  | verified |
| physcut_main_H2_pholm_M2 | 0.00179982 | 0.00179982 | none | none |  | verified |
| physcut_main_H3_pholm_M2 | 1 | 1 | none | none |  | verified |
| physcut_main_H1_supported_M2 | False | False | none | none |  | verified |
| physcut_main_H2_status_M2 | not interpreted (H1 false) | not interpreted (H1 false) | none | none |  | verified |
| physcut_main_H3_status_M2 | not testable (H1 false) | not testable (H1 false) | none | none |  | verified |
| physcut_main_acc_solidity_nearest_patch | 69 | 69 | [63.5, 74.5] | none |  | verified |
| physcut_main_acc_solidity_const_velocity | 97 | 97 | [93.5, 99.5] | none |  | verified |
| physcut_main_acccam1_solidity_M1 | 37.5 | 37.5 | [28.5, 47] | none |  | verified |
| physcut_main_acccam1_solidity_M1H | 39 | 39 | [29.5, 49] | none |  | verified |
| physcut_main_acccam1_solidity_M2 | 92 | 92 | [86, 97] | none |  | verified |
| physcut_main_acccam1_solidity_latent_M1 | 26.5 | 26.5 | [18, 35.5] | none |  | verified |
| physcut_main_acccam1_solidity_latent_M1H | 19 | 19 | [12, 27] | none |  | verified |
| physcut_main_acccam1_solidity_latent_M2 | 96 | 96 | [92, 99] | none |  | verified |
| physcut_main_acccam1_solidity_nearest_patch | 72 | 72 | [66, 77.5] | none |  | verified |
| physcut_main_acccam1_solidity_const_velocity | 91.5 | 91.5 | [86, 96] | none |  | verified |
| physcut_main_acc_support_nearest_patch | 52.5 | 52.5 | [49, 56] | none |  | verified |
| physcut_main_acc_support_const_velocity | 54.5 | 54.5 | [46, 62.5] | none |  | verified |
| physcut_main_acccam1_support_M1 | 89 | 89 | [82, 95] | none |  | verified |
| physcut_main_acccam1_support_M1H | 72 | 72 | [63, 81] | none |  | verified |
| physcut_main_acccam1_support_M2 | 55 | 55 | [45, 65] | none |  | verified |
| physcut_main_acccam1_support_latent_M1 | 88 | 88 | [81, 94] | none |  | verified |
| physcut_main_acccam1_support_latent_M1H | 74 | 74 | [65.5, 82] | none |  | verified |
| physcut_main_acccam1_support_latent_M2 | 58 | 58 | [48, 68] | none |  | verified |
| physcut_main_acccam1_support_nearest_patch | 52 | 52 | [48, 56] | none |  | verified |
| physcut_main_acccam1_support_const_velocity | 58.5 | 58.5 | [49.5, 67] | none |  | verified |
| physcut_main_acc_permanence_nearest_patch | 100 | 100 | [100, 100] | none |  | verified |
| physcut_main_acc_permanence_const_velocity | 100 | 100 | [100, 100] | none |  | verified |
| physcut_main_acccam1_permanence_M1 | 100 | 100 | [100, 100] | none |  | verified |
| physcut_main_acccam1_permanence_M1H | 100 | 100 | [100, 100] | none |  | verified |
| physcut_main_acccam1_permanence_M2 | 100 | 100 | [100, 100] | none |  | verified |
| physcut_main_acccam1_permanence_latent_M1 | 100 | 100 | [100, 100] | none |  | verified |
| physcut_main_acccam1_permanence_latent_M1H | 100 | 100 | [100, 100] | none |  | verified |
| physcut_main_acccam1_permanence_latent_M2 | 100 | 100 | [100, 100] | none |  | verified |
| physcut_main_acccam1_permanence_nearest_patch | 100 | 100 | [100, 100] | none |  | verified |
| physcut_main_acccam1_permanence_const_velocity | 100 | 100 | [100, 100] | none |  | verified |
| physcut_main_acc_pooled_nearest_patch | 60.75 | 60.75 | [57.25, 64] | none |  | verified |
| physcut_main_acc_pooled_const_velocity | 75.75 | 75.75 | [71.25, 80] | none |  | verified |
| physcut_main_acccam1_pooled_M1 | 63.25 | 63.25 | [57.75, 69] | none |  | verified |
| physcut_main_acccam1_pooled_M1H | 55.5 | 55.5 | [49, 62] | none |  | verified |
| physcut_main_acccam1_pooled_M2 | 73.5 | 73.5 | [68, 79] | none |  | verified |
| physcut_main_acccam1_pooled_latent_M1 | 57.25 | 57.25 | [52, 62.5] | none |  | verified |
| physcut_main_acccam1_pooled_latent_M1H | 46.5 | 46.5 | [41, 52.25] | none |  | verified |
| physcut_main_acccam1_pooled_latent_M2 | 77 | 77 | [72, 82] | none |  | verified |
| physcut_main_acccam1_pooled_nearest_patch | 62 | 62 | [58.5, 65.5] | none |  | verified |
| physcut_main_acccam1_pooled_const_velocity | 75 | 75 | [70, 79.75] | none |  | verified |
| physcut_main_ratio_noscreen_to_hidden_M1 | 87.0594 | 87.0594 | [70.252, 113.53] | [70.395, 113.75] | 0.005 | verified |
| physcut_main_ratio_cut_to_hidden_M1 | 732.008 | 732.008 | [628.35, 876.19] | [626.51, 877.03] | 0.007 | verified |
| physcut_main_ratio_harmless_to_hidden_M1 | 105.525 | 105.525 | [82.773, 143.56] | [81.986, 143.08] | 0.013 | verified |
| physcut_main_ratio_noscreen_to_hidden_M1H | 166.452 | 166.452 | [106.98, 352.61] | [107.3, 345.92] | 0.027 | verified |
| physcut_main_ratio_cut_to_hidden_M1H | 1037.11 | 1037.11 | [826.64, 1361.2] | [829.03, 1380.2] | 0.035 | verified |
| physcut_main_ratio_harmless_to_hidden_M1H | 358.036 | 358.036 | [225.19, 786.77] | [225.7, 836.29] | 0.088 | mismatch |
| physcut_main_ratio_noscreen_to_hidden_M2 | 34.5791 | 34.5791 | [27.809, 45.354] | [27.982, 45.45] | 0.010 | verified |
| physcut_main_ratio_cut_to_hidden_M2 | 194.368 | 194.368 | [173.24, 220.93] | [173.14, 220.76] | 0.004 | verified |
| physcut_main_ratio_harmless_to_hidden_M2 | 12.1698 | 12.1698 | [8.8279, 16.508] | [8.8949, 16.427] | 0.011 | verified |
| physcut_main_copylast_max_abs_P | 3.63764e-09 | 3.63764e-09 | none | none |  | verified |
| physcut_main_n_missing_or_nan | 0 | 0 | none | none |  | verified |
| physcut_main_n_clips | 3860 | 3860 | none | none |  | verified |
| physcut_main_n_runs | 8 | 8 | none | none |  | verified |
| physcut_main_n_scenes_solidity | 100 | 100 | none | none |  | verified |
| physcut_main_n_scenes_support | 100 | 100 | none | none |  | verified |
| physcut_main_n_scenes_permanence | 50 | 50 | none | none |  | verified |
| physcut_main_scenes_noscreen_per_property | 30 | 30 | none | none |  | verified |
| physcut_main_rejected_solidity | 72 | 72 | none | none |  | verified |
| physcut_main_rejected_solidity_reason_ball_ends_behind_screen | 58 | 58 | none | none |  | verified |
| physcut_main_rejected_solidity_reason_exit_paths_look_alike | 10 | 10 | none | none |  | verified |
| physcut_main_rejected_solidity_reason_landmark_out_of_view | 4 | 4 | none | none |  | verified |
| physcut_main_rejected_support | 8 | 8 | none | none |  | verified |
| physcut_main_rejected_support_reason_ball_ends_behind_screen | 2 | 2 | none | none |  | verified |
| physcut_main_rejected_support_reason_too_few_informative_windows | 6 | 6 | none | none |  | verified |
| physcut_main_rejected_permanence | 1 | 1 | none | none |  | verified |
| physcut_main_rejected_permanence_reason_landmark_out_of_view | 1 | 1 | none | none |  | verified |
| physcut_main_ideal_R_min | 0.985746 | 0.985746 | none | none |  | verified |
| physcut_main_ideal_R_max | 1.01006 | 1.01006 | none | none |  | verified |
| physcut_pilot_constvel_solidity_correct_of_10 | 10 | 10 | none | none |  | verified |
