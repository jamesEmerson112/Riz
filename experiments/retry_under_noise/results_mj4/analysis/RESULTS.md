# Retry under noise: results

Generated from 31600 episode records (0 errors) by `analyze.py`. Every analysis uses only whole seed batches, so its comparisons are paired.

## Primary comparison at 6 mm and 2°

Rule, fixed before the run: gain if B - A >= 10 points with a 95% interval above 0; no meaningful difference if the whole interval is within +-5 points; else inconclusive.

Seed batches used: 10 of 10, so 1000 episodes per condition.
Verdict: **no meaningful difference**.

| Condition | Success within 3 tries | Seed mean ± sd | Wilson 95% | First try | Mean tries | CPU s per episode | Rehearsals that changed the aim |
|---|---|---|---|---|---|---|---|
| A. Look again | 83.5% | 83.5 ± 2.55 | 81.07–85.67 | 56.2% | 1.679 | 0.807 | — |
| B. Riz rehearsal (5 aims x 3) | 82.7% | 82.7 ± 4.22 | 80.23–84.92 | 56.2% | 1.695 | 5.279 | 57.7 |
| C. 9 aims x 8 | 83.6% | 83.6 ± 2.72 | 81.18–85.77 | 56.2% | 1.681 | 25.064 | 68.14 |
| D. Averaged looks | 87.4% | 87.4 ± 2.67 | 85.2–89.31 | 56.2% | 1.643 | 0.991 | — |

| Comparison | Role | Difference (points) | 95% paired bootstrap | Seed sd (points) | Pairs | Only x held | Only y held |
|---|---|---|---|---|---|---|---|
| B - A | primary | -0.8 | -2.6 to 1.0 | 2.94 | 1000 | 38 | 46 |
| C - B | secondary | 0.9 | -1.3 to 3.0 | 4.38 | 1000 | 66 | 57 |
| D - A | secondary | 3.9 | 1.5 to 6.3 | 2.85 | 1000 | 97 | 58 |
| C - A | exploratory | 0.1 | -1.9 to 2.0 | 2.47 | 1000 | 51 | 50 |

Per-seed differences, seed batches 1 to 10 in order:

- B - A: 0, 3, 1, -6, -2, -4, 0, 0, -3, 3
- C - B: 4, -7, -2, 6, 3, 7, 1, 1, 0, -4
- D - A: 0, 6, 2, 0, 4, 8, 8, 3, 4, 4
- C - A: 4, -4, -1, 0, 1, 3, 1, 1, -3, -1

Second tries, where a policy and looking again see the same block and differ only in the aim:

| Policy | Pairs reaching try 2 | Aim changed | Changed: only policy held | Changed: only look again held | Changed: both held | Changed: neither | Aim kept | Kept but outcomes differ |
|---|---|---|---|---|---|---|---|---|
| Riz rehearsal (5 aims x 3) | 438 | 258 | 27 | 43 | 73 | 115 | 180 | 0 |
| 9 aims x 8 | 438 | 296 | 42 | 44 | 82 | 128 | 142 | 0 |
| Averaged looks | 438 | 437 | 101 | 65 | 131 | 140 | 1 | 0 |

## Noise grid

Success within three tries for looking again, and the paired differences, by cell.

| Camera mm | Motor ° | Batches | Look again % | Riz rehearsal % | Averaged looks % | B − A (95%) | D − A (95%) |
|---|---|---|---|---|---|---|---|
| 0 | 0 | 5 | 100.0 | 100.0 | 100.0 | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) |
| 0 | 0.75 | 5 | 100.0 | 100.0 | 100.0 | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) |
| 0 | 1.5 | 5 | 99.0 | 97.5 | 99.0 | -1.5 (-3.5 to 0.0) | 0.0 (0.0 to 0.0) |
| 0 | 2 | 5 | 96.0 | 94.0 | 96.0 | -2.0 (-4.0 to -0.5) | 0.0 (0.0 to 0.0) |
| 0 | 2.5 | 5 | 84.5 | 83.0 | 84.5 | -1.5 (-5.0 to 2.0) | 0.0 (0.0 to 0.0) |
| 2 | 0 | 5 | 100.0 | 100.0 | 100.0 | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) |
| 2 | 0.75 | 5 | 100.0 | 100.0 | 100.0 | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) |
| 2 | 1.5 | 5 | 96.5 | 98.0 | 98.5 | 1.5 (0.0 to 3.5) | 2.0 (-0.5 to 5.0) |
| 2 | 2 | 5 | 91.5 | 91.5 | 90.0 | 0.0 (-2.5 to 2.5) | -1.5 (-5.5 to 2.5) |
| 2 | 2.5 | 5 | 90.5 | 87.5 | 86.5 | -3.0 (-7.0 to 1.0) | -4.0 (-9.0 to 1.0) |
| 4 | 0 | 5 | 100.0 | 100.0 | 100.0 | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) |
| 4 | 0.75 | 5 | 100.0 | 99.5 | 100.0 | -0.5 (-1.5 to 0.0) | 0.0 (0.0 to 0.0) |
| 4 | 1.5 | 5 | 95.5 | 93.5 | 96.0 | -2.0 (-4.0 to -0.5) | 0.5 (-3.5 to 4.5) |
| 4 | 2 | 5 | 88.0 | 90.0 | 90.5 | 2.0 (-0.5 to 5.0) | 2.5 (-1.5 to 7.0) |
| 4 | 2.5 | 5 | 87.5 | 87.5 | 86.0 | 0.0 (-4.5 to 4.5) | -1.5 (-7.0 to 4.0) |
| 6 | 0 | 5 | 99.0 | 99.5 | 98.5 | 0.5 (0.0 to 1.5) | -0.5 (-2.5 to 1.0) |
| 6 | 0.75 | 5 | 94.5 | 94.0 | 98.5 | -0.5 (-2.5 to 1.5) | 4.0 (1.0 to 7.0) |
| 6 | 1.5 | 5 | 87.5 | 87.5 | 93.5 | 0.0 (-4.0 to 4.0) | 6.0 (2.0 to 10.5) |
| 6 | 2 | 5 | 84.0 | 84.5 | 87.0 | 0.5 (-3.5 to 4.5) | 3.0 (-1.5 to 8.0) |
| 6 | 2.5 | 5 | 77.0 | 75.0 | 82.5 | -2.0 (-7.0 to 3.0) | 5.5 (-0.5 to 11.5) |
| 8 | 0 | 5 | 91.0 | 88.0 | 97.5 | -3.0 (-5.5 to -1.0) | 6.5 (2.0 to 11.0) |
| 8 | 0.75 | 5 | 89.0 | 90.0 | 94.0 | 1.0 (-2.0 to 4.0) | 5.0 (0.5 to 9.5) |
| 8 | 1.5 | 5 | 83.5 | 82.5 | 92.5 | -1.0 (-5.0 to 3.0) | 9.0 (4.5 to 14.0) |
| 8 | 2 | 5 | 78.5 | 80.5 | 86.0 | 2.0 (-2.0 to 6.0) | 7.5 (1.0 to 14.0) |
| 8 | 2.5 | 5 | 71.5 | 75.5 | 82.5 | 4.0 (-0.5 to 9.0) | 11.0 (5.0 to 17.0) |

Pooled over all 25 cells (exploratory), B-A: -0.22 points, 95% paired bootstrap -0.8 to 0.36, over 5000 pairs.

Pooled over all 25 cells (exploratory), D-A: 2.2 points, 95% paired bootstrap 1.42 to 2.98, over 5000 pairs.

## Copies per aim

At 4 mm and 1.5°, over 400 episodes per condition, looking again held 95.25% at 0.589 CPU s per episode.

| Copies per aim | Success % | Minus look again (95%) | CPU s per episode | Rehearsals that changed the aim % | No copy held % |
|---|---|---|---|---|---|
| 1 | 93.25 | -2.0 (-3.5 to -0.75) | 1.906 | 24.62 | 2.31 |
| 2 | 95.0 | -0.25 (-2.0 to 1.5) | 3.25 | 39.68 | 1.59 |
| 4 | 93.5 | -1.75 (-3.5 to -0.25) | 6.148 | 48.8 | 0.0 |
| 8 | 94.25 | -1.0 (-2.75 to 0.75) | 11.742 | 52.07 | 0.0 |
| 16 | 94.0 | -1.25 (-3.25 to 0.5) | 25.132 | 54.4 | 0.8 |

At 6 mm and 2°, over 400 episodes per condition, looking again held 83.25% at 0.795 CPU s per episode.

| Copies per aim | Success % | Minus look again (95%) | CPU s per episode | Rehearsals that changed the aim % | No copy held % |
|---|---|---|---|---|---|
| 1 | 83.0 | -0.25 (-3.0 to 2.5) | 3.429 | 40.36 | 2.18 |
| 2 | 81.0 | -2.25 (-4.75 to 0.25) | 6.39 | 56.2 | 1.46 |
| 4 | 80.25 | -3.0 (-6.25 to 0.25) | 12.876 | 60.51 | 1.45 |
| 8 | 84.0 | 0.75 (-2.25 to 3.75) | 25.183 | 68.61 | 0.0 |
| 16 | 82.5 | -0.75 (-3.75 to 2.5) | 53.543 | 68.13 | 0.0 |

At 8 mm and 2.5°, over 400 episodes per condition, looking again held 69.75% at 0.917 CPU s per episode.

| Copies per aim | Success % | Minus look again (95%) | CPU s per episode | Rehearsals that changed the aim % | No copy held % |
|---|---|---|---|---|---|
| 1 | 71.75 | 2.0 (-1.25 to 5.25) | 4.788 | 54.48 | 4.23 |
| 2 | 70.0 | 0.25 (-3.5 to 3.75) | 9.057 | 60.05 | 0.75 |
| 4 | 74.0 | 4.25 (0.25 to 8.25) | 17.888 | 73.91 | 0.51 |
| 8 | 73.0 | 3.25 (-1.0 to 7.5) | 38.342 | 76.17 | 0.25 |
| 16 | 73.0 | 3.25 (-0.5 to 7.25) | 77.308 | 73.59 | 0.0 |

## Wrong-world copies

At 4 mm and 1.5°, 400 episodes per condition.

| Condition | Success % | Minus correct copies, points (95% interval) | Unstable copies |
|---|---|---|---|
| Look again | 95.25 | 1.75 (0.25 to 3.5) | 0 of 0 |
| 9 aims x 4 | 93.5 | — | 0 of 4500 |
| 9 aims x 4, copies assume noise x0.5 | 94.5 | 1.0 (-0.5 to 2.75) | 0 of 4500 |
| 9 aims x 4, copies assume noise x2 | 92.0 | -1.5 (-3.75 to 0.5) | 0 of 4644 |
| 9 aims x 4, copies assume mass x0.5 | 93.75 | 0.25 (0.0 to 0.75) | 0 of 4536 |
| 9 aims x 4, copies assume mass x1.5 | 93.5 | 0.0 (-1.0 to 1.0) | 0 of 4644 |
| 9 aims x 4, copies assume contact friction x0.5 | 93.75 | 0.25 (-0.5 to 1.25) | 0 of 4500 |
| 9 aims x 4, copies assume contact friction x1.5 | 93.5 | 0.0 (-1.0 to 1.0) | 0 of 4464 |

At 6 mm and 2°, 400 episodes per condition.

| Condition | Success % | Minus correct copies, points (95% interval) | Unstable copies |
|---|---|---|---|
| Look again | 83.25 | 3.0 (-0.25 to 6.25) | 0 of 0 |
| 9 aims x 4 | 80.25 | — | 0 of 9936 |
| 9 aims x 4, copies assume noise x0.5 | 84.0 | 3.75 (0.75 to 7.0) | 0 of 9612 |
| 9 aims x 4, copies assume noise x2 | 79.5 | -0.75 (-4.0 to 2.5) | 0 of 10116 |
| 9 aims x 4, copies assume mass x0.5 | 80.75 | 0.5 (-1.5 to 2.5) | 0 of 10116 |
| 9 aims x 4, copies assume mass x1.5 | 81.5 | 1.25 (-0.75 to 3.25) | 0 of 9864 |
| 9 aims x 4, copies assume contact friction x0.5 | 82.0 | 1.75 (-0.5 to 4.0) | 0 of 9792 |
| 9 aims x 4, copies assume contact friction x1.5 | 81.75 | 1.5 (-0.5 to 3.75) | 0 of 10008 |

At 8 mm and 2.5°, 400 episodes per condition.

| Condition | Success % | Minus correct copies, points (95% interval) | Unstable copies |
|---|---|---|---|
| Look again | 69.75 | -4.25 (-8.25 to -0.25) | 0 of 0 |
| 9 aims x 4 | 74.0 | — | 0 of 14076 |
| 9 aims x 4, copies assume noise x0.5 | 71.5 | -2.5 (-6.5 to 1.5) | 0 of 14220 |
| 9 aims x 4, copies assume noise x2 | 69.5 | -4.5 (-8.75 to -0.5) | 0 of 14400 |
| 9 aims x 4, copies assume mass x0.5 | 71.75 | -2.25 (-5.25 to 0.75) | 0 of 14220 |
| 9 aims x 4, copies assume mass x1.5 | 74.5 | 0.5 (-1.5 to 2.5) | 0 of 14076 |
| 9 aims x 4, copies assume contact friction x0.5 | 73.25 | -0.75 (-3.75 to 2.25) | 0 of 14112 |
| 9 aims x 4, copies assume contact friction x1.5 | 73.0 | -1.0 (-3.75 to 1.75) | 0 of 13968 |

## For the reproducibility statement

- Python 3.12.10, MuJoCo 4.2.0, NumPy 2.5.5, Pillow 11.3.0.
- Riz commit `b8a4bd5` with uncommitted changes; MuJoCo Menagerie commit `98a70c5`.
- Machine: AMD64 Family 23 Model 8 Stepping 2, AuthenticAMD, 12 logical CPUs, Windows-11-10.0.26300-SP0.
- Launches: 1; 2026-12-17T02:04:58 to 2026-12-17T11:32:58, 31600 episodes, 69.12 CPU-hours, 9 workers.
- Trims: none.

