# P12: seam runs, verifier vs results/analysis (EXPLORATORY)

Tolerance: accuracies/differences 0.1 pp, interval ends 1.5 pp. Verifier bootstrap is block-stratified (seed 20261015); the analysis script is unstratified (seed 0). Per-block values are printed as integers (tolerance 0.5). Their paired differences exist only as printed output of seam_paired_check.py (re-run in memory, nothing written).

94 numbers compared, 0 mismatches.

| number | verifier | analysis | diff | max end diff | verdict |
|---|---|---|---|---|---|
| acc.M1.original.pair.strict | 81.11 [76.11, 86.11] | 81.10 [76.10, 86.10] | +0.00 | 0.00 | match |
| acc.M1.original.quad.strict | 94.44 [88.89, 98.89] | 94.40 [88.90, 98.90] | +0.00 | 0.00 | match |
| ties.M1.original.pair | 7.00 | 7.00 | +0.00 |  | match |
| acc.M1.original_blurmid.pair.strict | 70.56 [65.56, 75.56] | 70.60 [65.60, 75.60] | +0.00 | 0.00 | match |
| acc.M1.original_blurmid.quad.strict | 96.67 [93.33, 100.00] | 96.70 [92.20, 100.00] | +0.00 | 1.10 | match |
| ties.M1.original_blurmid.pair | 20.00 | 20.00 | +0.00 |  | match |
| acc.M1.seamfix.pair.strict | 66.11 [61.11, 71.11] | 66.10 [60.60, 71.10] | +0.00 | 0.50 | match |
| acc.M1.seamfix.quad.strict | 85.56 [77.78, 92.22] | 85.60 [77.80, 92.20] | +0.00 | 0.00 | match |
| ties.M1.seamfix.pair | 43.00 | 43.00 | +0.00 |  | match |
| acc.M1.seamonly.pair.strict | 86.11 [80.56, 91.11] | 86.10 [80.60, 91.10] | +0.00 | 0.00 | match |
| acc.M1.seamonly.quad.strict | 91.11 [84.44, 96.67] | 91.10 [84.40, 96.70] | +0.00 | 0.00 | match |
| ties.M1.seamonly.pair | 13.00 | 13.00 | +0.00 |  | match |
| acc.M1.seamfix_blurmid.pair.strict | 64.44 [59.44, 69.44] | 64.40 [59.40, 69.40] | +0.00 | 0.00 | match |
| acc.M1.seamfix_blurmid.quad.strict | 86.67 [80.00, 93.33] | 86.70 [78.90, 93.30] | +0.00 | 1.10 | match |
| ties.M1.seamfix_blurmid.pair | 38.00 | 38.00 | +0.00 |  | match |
| acc.B2_M1runs.original.pair.strict | 76.11 [71.11, 81.11] | 76.10 [71.10, 81.10] | +0.00 | 0.00 | match |
| acc.B2_M1runs.original.quad.strict | 93.33 [87.78, 97.78] | 93.30 [87.80, 97.80] | +0.00 | 0.00 | match |
| ties.B2_M1runs.original.pair | 59.00 | 59.00 | +0.00 |  | match |
| acc.B2_M1runs.original_blurmid.pair.strict | 71.11 [66.11, 76.11] | 71.10 [66.10, 76.10] | +0.00 | 0.00 | match |
| acc.B2_M1runs.original_blurmid.quad.strict | 81.11 [73.33, 88.89] | 81.10 [72.20, 88.90] | +0.00 | 1.10 | match |
| ties.B2_M1runs.original_blurmid.pair | 90.00 | 90.00 | +0.00 |  | match |
| acc.B2_M1runs.seamfix.pair.strict | 58.33 [53.89, 62.78] | 58.30 [53.90, 62.80] | +0.00 | 0.00 | match |
| acc.B2_M1runs.seamfix.quad.strict | 55.56 [45.56, 65.56] | 55.60 [45.60, 65.60] | +0.00 | 0.00 | match |
| ties.B2_M1runs.seamfix.pair | 90.00 | 90.00 | +0.00 |  | match |
| acc.B2_M1runs.seamonly.pair.strict | 99.44 [98.33, 100.00] | 99.40 [98.30, 100.00] | +0.00 | 0.00 | match |
| acc.B2_M1runs.seamonly.quad.strict | 100.00 [100.00, 100.00] | 100.00 [100.00, 100.00] | +0.00 | 0.00 | match |
| ties.B2_M1runs.seamonly.pair | 121.00 | 121.00 | +0.00 |  | match |
| acc.B2_M1runs.seamfix_blurmid.pair.strict | 57.22 [52.78, 61.67] | 57.20 [52.80, 61.70] | +0.00 | 0.00 | match |
| acc.B2_M1runs.seamfix_blurmid.quad.strict | 48.89 [38.89, 58.89] | 48.90 [38.90, 58.90] | +0.00 | 0.00 | match |
| ties.B2_M1runs.seamfix_blurmid.pair | 93.00 | 93.00 | +0.00 |  | match |
| acc.M1H.original.pair.strict | 87.78 [83.33, 91.67] | 87.80 [83.30, 92.20] | +0.00 | 0.50 | match |
| acc.M1H.original.quad.strict | 98.89 [96.67, 100.00] | 98.90 [96.70, 100.00] | +0.00 | 0.00 | match |
| ties.M1H.original.pair | 3.00 | 3.00 | +0.00 |  | match |
| acc.M1H.seamfix.pair.strict | 72.22 [66.67, 77.22] | 72.20 [66.10, 78.30] | +0.00 | 1.10 | match |
| acc.M1H.seamfix.quad.strict | 83.33 [75.56, 91.11] | 83.30 [75.60, 90.00] | +0.00 | 1.10 | match |
| ties.M1H.seamfix.pair | 23.00 | 23.00 | +0.00 |  | match |
| acc.M1H.seamonly.pair.strict | 94.44 [90.00, 97.78] | 94.40 [90.00, 97.80] | +0.00 | 0.00 | match |
| acc.M1H.seamonly.quad.strict | 95.56 [91.11, 98.89] | 95.60 [91.10, 98.90] | +0.00 | 0.00 | match |
| ties.M1H.seamonly.pair | 4.00 | 4.00 | +0.00 |  | match |
| acc.M1H.seamfix_blurmid.pair.strict | 73.89 [68.89, 78.89] | 73.90 [68.30, 79.40] | +0.00 | 0.60 | match |
| acc.M1H.seamfix_blurmid.quad.strict | 86.67 [80.00, 93.33] | 86.70 [78.90, 93.30] | +0.00 | 1.10 | match |
| ties.M1H.seamfix_blurmid.pair | 24.00 | 24.00 | +0.00 |  | match |
| acc.M2.original.pair.strict | 60.56 [53.89, 66.67] | 60.60 [53.90, 67.20] | +0.00 | 0.50 | match |
| acc.M2.original.quad.strict | 70.00 [61.11, 78.89] | 70.00 [60.00, 78.90] | +0.00 | 1.10 | match |
| ties.M2.original.pair | 16.00 | 16.00 | +0.00 |  | match |
| acc.M2.original_blurmid.pair.strict | 79.44 [74.44, 84.44] | 79.40 [74.40, 84.40] | +0.00 | 0.00 | match |
| acc.M2.original_blurmid.quad.strict | 100.00 [100.00, 100.00] | 100.00 [100.00, 100.00] | +0.00 | 0.00 | match |
| ties.M2.original_blurmid.pair | 15.00 | 15.00 | +0.00 |  | match |
| acc.M2.seamfix.pair.strict | 58.33 [53.33, 63.33] | 58.30 [53.30, 63.30] | +0.00 | 0.00 | match |
| acc.M2.seamfix.quad.strict | 55.56 [45.56, 64.44] | 55.60 [45.60, 65.60] | +0.00 | 1.20 | match |
| ties.M2.seamfix.pair | 14.00 | 14.00 | +0.00 |  | match |
| acc.M2.seamonly.pair.strict | 65.56 [57.22, 73.89] | 65.60 [57.20, 73.30] | +0.00 | 0.60 | match |
| acc.M2.seamonly.quad.strict | 64.44 [54.44, 74.44] | 64.40 [54.40, 74.40] | +0.00 | 0.00 | match |
| ties.M2.seamonly.pair | 21.00 | 21.00 | +0.00 |  | match |
| acc.M2.seamfix_blurmid.pair.strict | 61.67 [56.67, 67.22] | 61.70 [56.10, 67.20] | +0.00 | 0.60 | match |
| acc.M2.seamfix_blurmid.quad.strict | 76.67 [68.89, 84.44] | 76.70 [67.80, 85.60] | +0.00 | 1.20 | match |
| ties.M2.seamfix_blurmid.pair | 18.00 | 18.00 | +0.00 |  | match |
| acc.B2_M2runs.original.pair.strict | 76.11 [71.11, 81.11] | 76.10 [71.10, 81.10] | +0.00 | 0.00 | match |
| acc.B2_M2runs.original.quad.strict | 92.22 [86.67, 96.67] | 92.20 [86.70, 97.80] | +0.00 | 1.10 | match |
| ties.B2_M2runs.original.pair | 58.00 | 58.00 | +0.00 |  | match |
| acc.B2_M2runs.original_blurmid.pair.strict | 71.11 [66.11, 76.11] | 71.10 [66.10, 76.10] | +0.00 | 0.00 | match |
| acc.B2_M2runs.original_blurmid.quad.strict | 81.11 [73.33, 88.89] | 81.10 [72.20, 88.90] | +0.00 | 1.10 | match |
| ties.B2_M2runs.original_blurmid.pair | 90.00 | 90.00 | +0.00 |  | match |
| acc.B2_M2runs.seamfix.pair.strict | 58.33 [53.89, 62.78] | 58.30 [53.90, 62.80] | +0.00 | 0.00 | match |
| acc.B2_M2runs.seamfix.quad.strict | 56.67 [46.67, 66.67] | 56.70 [46.70, 66.70] | +0.00 | 0.00 | match |
| ties.B2_M2runs.seamfix.pair | 89.00 | 89.00 | +0.00 |  | match |
| acc.B2_M2runs.seamonly.pair.strict | 100.00 [100.00, 100.00] | 100.00 [100.00, 100.00] | +0.00 | 0.00 | match |
| acc.B2_M2runs.seamonly.quad.strict | 100.00 [100.00, 100.00] | 100.00 [100.00, 100.00] | +0.00 | 0.00 | match |
| ties.B2_M2runs.seamonly.pair | 121.00 | 121.00 | +0.00 |  | match |
| acc.B2_M2runs.seamfix_blurmid.pair.strict | 56.67 [52.22, 61.11] | 56.70 [52.20, 61.10] | +0.00 | 0.00 | match |
| acc.B2_M2runs.seamfix_blurmid.quad.strict | 44.44 [34.44, 54.44] | 44.40 [34.40, 54.40] | +0.00 | 0.00 | match |
| ties.B2_M2runs.seamfix_blurmid.pair | 93.00 | 93.00 | +0.00 |  | match |
| diff.M2.original_minus_seamfix.quad.strict | 14.44 [5.56, 24.44] | 14.40 [4.40, 24.40] | +0.00 | 1.20 | match |
| diff.M2.original_minus_seamfix.pair.strict | 2.22 [-3.33, 7.78] | 2.20 [-3.30, 7.80] | +0.00 | 0.00 | match |
| diff.M2.blurgain_original.quad.strict | 30.00 [21.11, 38.89] | 30.00 [21.10, 40.00] | +0.00 | 1.10 | match |
| diff.M2.blurgain_original.pair.strict | 18.89 [12.78, 25.56] | 18.90 [12.20, 25.60] | +0.00 | 0.60 | match |
| diff.M2.blurmid_minus_seamfix.quad.strict | 21.11 [12.22, 30.00] | 21.10 [12.20, 30.00] | +0.00 | 0.00 | match |
| diff.M2.blurmid_minus_seamfix.pair.strict | 3.33 [-2.22, 8.89] | 3.30 [-2.20, 8.90] | +0.00 | 0.00 | match |
| diff.M2.blur_orig_minus_blur_seamfix.quad.strict | 23.33 [15.56, 31.11] | 23.30 [14.40, 32.20] | +0.00 | 1.20 | match |
| diff.M2.blur_orig_minus_blur_seamfix.pair.strict | 17.78 [11.67, 23.89] | 17.80 [11.70, 23.90] | +0.00 | 0.00 | match |
| diff.M2.model_minus_copylast_blurmid.quad.strict | 32.22 [18.89, 45.56] | 32.20 [18.90, 45.60] | +0.00 | 0.00 | match |
| diff.M2.model_minus_copylast_blurmid.pair.strict | 5.00 [0.00, 10.56] | 5.00 [-0.60, 10.60] | +0.00 | 0.60 | match |
| block.M2.original.O1.quad.strict | 83.33 | 83.00 | +0.30 |  | match |
| block.M2.seamfix.O1.quad.strict | 76.67 | 77.00 | -0.30 |  | match |
| block.M2.original_blurmid.O1.quad.strict | 100.00 | 100.00 | +0.00 |  | match |
| block.M2.seamfix_blurmid.O1.quad.strict | 90.00 | 90.00 | +0.00 |  | match |
| block.M2.original.O2.quad.strict | 53.33 | 53.00 | +0.30 |  | match |
| block.M2.seamfix.O2.quad.strict | 33.33 | 33.00 | +0.30 |  | match |
| block.M2.original_blurmid.O2.quad.strict | 100.00 | 100.00 | +0.00 |  | match |
| block.M2.seamfix_blurmid.O2.quad.strict | 53.33 | 53.00 | +0.30 |  | match |
| block.M2.original.O3.quad.strict | 73.33 | 73.00 | +0.30 |  | match |
| block.M2.seamfix.O3.quad.strict | 56.67 | 57.00 | -0.30 |  | match |
| block.M2.original_blurmid.O3.quad.strict | 100.00 | 100.00 | +0.00 |  | match |
| block.M2.seamfix_blurmid.O3.quad.strict | 86.67 | 87.00 | -0.30 |  | match |

## Against the note (notes/SEAM_EXPLORATORY.md, "known before this run")

| copy-last seamfix quadruplet | verifier 55.56 (M1 input), 56.67 (M2 input) | note 60.0 | MISMATCH |

Verifier-only numbers (tie-half version, M1/M1H differences, most model-minus-copy-last differences) have nothing to compare with; they are in VERIFIED.json with status info-only.
