# Retry under noise: results

Generated from 36400 episode records (0 errors) by `analyze.py`. Every analysis uses only whole seed batches, so its comparisons are paired.

## Primary comparison at 6 mm and 2°

Rule, fixed before the run: gain if B - A >= 10 points with a 95% interval above 0; no meaningful difference if the whole interval is within +-5 points; else inconclusive.

Seed batches used: 10 of 10, so 1000 episodes per condition.
Verdict: **no meaningful difference**.

| Condition | Success within 3 tries | Seed mean ± sd | Wilson 95% | First try | Mean tries | CPU s per episode | Rehearsals that changed the aim |
|---|---|---|---|---|---|---|---|
| A. Look again | 83.4% | 83.4 ± 3.47 | 80.97–85.58 | 56.9% | 1.673 | 0.862 | — |
| B. Riz rehearsal (5 aims x 3) | 83.4% | 83.4 ± 5.06 | 80.97–85.58 | 56.9% | 1.673 | 5.454 | 53.79 |
| C. 9 aims x 8 | 82.5% | 82.5 ± 3.47 | 80.02–84.73 | 56.9% | 1.677 | 26.349 | 66.47 |
| D. Averaged looks | 87.2% | 87.2 ± 2.2 | 84.99–89.13 | 56.9% | 1.638 | 1.099 | — |

| Comparison | Role | Difference (points) | 95% paired bootstrap | Seed sd (points) | Pairs | Only x held | Only y held |
|---|---|---|---|---|---|---|---|
| B - A | primary | 0.0 | -1.7 to 1.7 | 3.83 | 1000 | 38 | 38 |
| C - B | secondary | -0.9 | -3.1 to 1.3 | 4.04 | 1000 | 58 | 67 |
| D - A | secondary | 3.8 | 1.4 to 6.2 | 3.61 | 1000 | 93 | 55 |
| C - A | exploratory | -0.9 | -3.0 to 1.2 | 3.31 | 1000 | 53 | 62 |

Per-seed differences, seed batches 1 to 10 in order:

- B - A: 0, 0, 3, -4, 4, 1, -1, 5, -8, 0
- C - B: 2, -8, -1, 2, -5, 0, 1, -2, 6, -4
- D - A: -1, 2, 3, 2, 12, 7, 5, 3, 4, 1
- C - A: 2, -8, 2, -2, -1, 1, 0, 3, -2, -4

Second tries, where a policy and looking again see the same block and differ only in the aim:

| Policy | Pairs reaching try 2 | Aim changed | Changed: only policy held | Changed: only look again held | Changed: both held | Changed: neither | Aim kept | Kept but outcomes differ |
|---|---|---|---|---|---|---|---|---|
| Riz rehearsal (5 aims x 3) | 431 | 246 | 29 | 29 | 81 | 107 | 185 | 0 |
| 9 aims x 8 | 431 | 279 | 35 | 39 | 78 | 127 | 152 | 0 |
| Averaged looks | 431 | 431 | 91 | 56 | 133 | 151 | 0 | 0 |

## Noise grid

Success within three tries for looking again, and the paired differences, by cell.

| Camera mm | Motor ° | Batches | Look again % | Riz rehearsal % | Averaged looks % | B − A (95%) | D − A (95%) |
|---|---|---|---|---|---|---|---|
| 0 | 0 | 5 | 100.0 | 100.0 | 100.0 | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) |
| 0 | 0.75 | 5 | 100.0 | 100.0 | 100.0 | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) |
| 0 | 1.5 | 5 | 98.0 | 97.5 | 98.0 | -0.5 (-1.5 to 0.0) | 0.0 (0.0 to 0.0) |
| 0 | 2 | 5 | 96.0 | 94.5 | 96.0 | -1.5 (-4.0 to 0.5) | 0.0 (0.0 to 0.0) |
| 0 | 2.5 | 5 | 83.0 | 83.0 | 83.0 | 0.0 (-4.0 to 4.0) | 0.0 (0.0 to 0.0) |
| 2 | 0 | 5 | 100.0 | 100.0 | 100.0 | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) |
| 2 | 0.75 | 5 | 100.0 | 100.0 | 100.0 | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) |
| 2 | 1.5 | 5 | 96.5 | 97.5 | 98.5 | 1.0 (0.0 to 2.5) | 2.0 (0.5 to 4.0) |
| 2 | 2 | 5 | 91.0 | 93.0 | 89.5 | 2.0 (0.0 to 4.5) | -1.5 (-5.5 to 2.5) |
| 2 | 2.5 | 5 | 88.5 | 86.5 | 89.0 | -2.0 (-5.5 to 1.5) | 0.5 (-5.0 to 6.0) |
| 4 | 0 | 5 | 100.0 | 100.0 | 100.0 | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) |
| 4 | 0.75 | 5 | 99.5 | 99.5 | 100.0 | 0.0 (0.0 to 0.0) | 0.5 (0.0 to 1.5) |
| 4 | 1.5 | 5 | 97.0 | 94.5 | 96.5 | -2.5 (-5.5 to 0.5) | -0.5 (-4.0 to 3.0) |
| 4 | 2 | 5 | 90.0 | 91.0 | 92.0 | 1.0 (-2.0 to 4.0) | 2.0 (-2.0 to 6.0) |
| 4 | 2.5 | 5 | 88.0 | 87.5 | 86.0 | -0.5 (-4.5 to 3.5) | -2.0 (-8.0 to 4.0) |
| 6 | 0 | 5 | 98.0 | 97.5 | 98.0 | -0.5 (-1.5 to 0.0) | 0.0 (-1.5 to 1.5) |
| 6 | 0.75 | 5 | 95.5 | 94.0 | 97.0 | -1.5 (-4.0 to 1.0) | 1.5 (-1.5 to 5.0) |
| 6 | 1.5 | 5 | 90.5 | 91.5 | 94.0 | 1.0 (-3.0 to 5.0) | 3.5 (-0.5 to 8.0) |
| 6 | 2 | 5 | 85.5 | 87.5 | 88.5 | 2.0 (-1.5 to 5.5) | 3.0 (-2.0 to 8.0) |
| 6 | 2.5 | 5 | 79.0 | 75.0 | 82.0 | -4.0 (-8.5 to 0.0) | 3.0 (-3.0 to 9.0) |
| 8 | 0 | 5 | 93.0 | 93.0 | 97.0 | 0.0 (-2.5 to 2.5) | 4.0 (0.5 to 8.0) |
| 8 | 0.75 | 5 | 88.5 | 88.0 | 93.0 | -0.5 (-3.0 to 2.0) | 4.5 (0.5 to 8.5) |
| 8 | 1.5 | 5 | 86.0 | 86.0 | 93.0 | 0.0 (-4.5 to 4.5) | 7.0 (2.0 to 12.0) |
| 8 | 2 | 5 | 82.0 | 82.5 | 88.0 | 0.5 (-3.0 to 4.5) | 6.0 (-0.5 to 12.0) |
| 8 | 2.5 | 5 | 73.0 | 74.5 | 83.0 | 1.5 (-3.5 to 6.5) | 10.0 (3.5 to 16.5) |

Pooled over all 25 cells (exploratory), B-A: -0.18 points, 95% paired bootstrap -0.76 to 0.38, over 5000 pairs.

Pooled over all 25 cells (exploratory), D-A: 1.74 points, 95% paired bootstrap 0.98 to 2.5, over 5000 pairs.

## Copies per aim

At 4 mm and 1.5°, over 400 episodes per condition, looking again held 96.5% at 0.689 CPU s per episode.

| Copies per aim | Success % | Minus look again (95%) | CPU s per episode | Rehearsals that changed the aim % | No copy held % |
|---|---|---|---|---|---|
| 1 | 96.0 | -0.5 (-1.75 to 0.75) | 1.941 | 20.0 | 3.48 |
| 2 | 96.5 | 0.0 (-1.5 to 1.5) | 3.082 | 33.64 | 2.73 |
| 4 | 95.5 | -1.0 (-2.5 to 0.25) | 5.851 | 46.43 | 1.79 |
| 8 | 97.5 | 1.0 (-0.75 to 2.75) | 10.827 | 57.55 | 0.0 |
| 16 | 96.25 | -0.25 (-2.25 to 1.75) | 22.981 | 61.26 | 0.0 |

At 6 mm and 2°, over 400 episodes per condition, looking again held 84.75% at 0.831 CPU s per episode.

| Copies per aim | Success % | Minus look again (95%) | CPU s per episode | Rehearsals that changed the aim % | No copy held % |
|---|---|---|---|---|---|
| 1 | 85.5 | 0.75 (-1.75 to 3.25) | 3.507 | 38.04 | 3.53 |
| 2 | 83.0 | -1.75 (-4.5 to 1.0) | 6.572 | 55.34 | 1.53 |
| 4 | 82.0 | -2.75 (-5.75 to 0.25) | 12.856 | 62.88 | 1.14 |
| 8 | 83.25 | -1.5 (-4.75 to 1.5) | 25.916 | 65.4 | 1.14 |
| 16 | 86.0 | 1.25 (-2.0 to 4.75) | 53.054 | 67.82 | 0.77 |

At 8 mm and 2.5°, over 400 episodes per condition, looking again held 71.25% at 1.045 CPU s per episode.

| Copies per aim | Success % | Minus look again (95%) | CPU s per episode | Rehearsals that changed the aim % | No copy held % |
|---|---|---|---|---|---|
| 1 | 72.0 | 0.75 (-2.5 to 4.0) | 5.032 | 54.57 | 4.57 |
| 2 | 70.5 | -0.75 (-4.5 to 2.75) | 9.535 | 61.81 | 1.51 |
| 4 | 73.5 | 2.25 (-1.5 to 6.0) | 18.427 | 65.97 | 0.52 |
| 8 | 72.75 | 1.5 (-2.5 to 5.75) | 38.478 | 73.74 | 0.51 |
| 16 | 75.0 | 3.75 (-0.25 to 7.75) | 77.484 | 74.81 | 0.52 |

## Wrong-world copies

2400 records of copies with a changed block mass come from the first launch, whose copies kept the true block's derived constants (no `mj_setConst`) and went numerically unstable. They stay in results.jsonl but are left out here; the mass rows below are the rerun.

2400 records of copies with a changed friction come from the first launch, which scaled only the block's own friction. The jaws outrank the block in contact priority, so that never reached the grasp: x0.5 changed no contact at all and x1.5 changed only the block on the floor. They stay in results.jsonl but are left out here; the friction rows below are the rerun, which scales the sliding friction of every geom in the copies' world, so every contact the block makes changes.

At 4 mm and 1.5°, 400 episodes per condition.

| Condition | Success % | Minus correct copies, points (95% interval) | Unstable copies |
|---|---|---|---|
| Look again | 96.5 | 1.0 (-0.25 to 2.5) | 0 of 0 |
| 9 aims x 4 | 95.5 | — | 0 of 4032 |
| 9 aims x 4, copies assume noise x0.5 | 96.5 | 1.0 (-0.25 to 2.5) | 0 of 4068 |
| 9 aims x 4, copies assume noise x2 | 94.0 | -1.5 (-3.75 to 0.75) | 0 of 4212 |
| 9 aims x 4, copies assume mass x0.5 | 95.5 | 0.0 (-0.75 to 0.75) | 0 of 4068 |
| 9 aims x 4, copies assume mass x1.5 | 95.0 | -0.5 (-1.25 to 0.0) | 0 of 3996 |
| 9 aims x 4, copies assume contact friction x0.5 | 95.5 | 0.0 (-1.0 to 1.0) | 0 of 4068 |
| 9 aims x 4, copies assume contact friction x1.5 | 95.5 | 0.0 (-0.75 to 0.75) | 0 of 3996 |

At 6 mm and 2°, 400 episodes per condition.

| Condition | Success % | Minus correct copies, points (95% interval) | Unstable copies |
|---|---|---|---|
| Look again | 84.75 | 2.75 (-0.25 to 5.75) | 0 of 0 |
| 9 aims x 4 | 82.0 | — | 0 of 9504 |
| 9 aims x 4, copies assume noise x0.5 | 84.25 | 2.25 (-0.75 to 5.5) | 0 of 9324 |
| 9 aims x 4, copies assume noise x2 | 81.0 | -1.0 (-3.75 to 1.75) | 0 of 9828 |
| 9 aims x 4, copies assume mass x0.5 | 81.25 | -0.75 (-2.75 to 1.25) | 0 of 9612 |
| 9 aims x 4, copies assume mass x1.5 | 82.0 | 0.0 (-1.5 to 1.5) | 0 of 9648 |
| 9 aims x 4, copies assume contact friction x0.5 | 83.0 | 1.0 (-1.5 to 3.5) | 0 of 9612 |
| 9 aims x 4, copies assume contact friction x1.5 | 81.75 | -0.25 (-2.75 to 2.25) | 0 of 9720 |

At 8 mm and 2.5°, 400 episodes per condition.

| Condition | Success % | Minus correct copies, points (95% interval) | Unstable copies |
|---|---|---|---|
| Look again | 71.25 | -2.25 (-6.0 to 1.5) | 0 of 0 |
| 9 aims x 4 | 73.5 | — | 0 of 13860 |
| 9 aims x 4, copies assume noise x0.5 | 73.0 | -0.5 (-4.25 to 3.25) | 0 of 13752 |
| 9 aims x 4, copies assume noise x2 | 70.75 | -2.75 (-6.75 to 1.25) | 0 of 14148 |
| 9 aims x 4, copies assume mass x0.5 | 74.25 | 0.75 (-2.0 to 3.5) | 0 of 14040 |
| 9 aims x 4, copies assume mass x1.5 | 73.5 | 0.0 (-2.75 to 2.5) | 0 of 13788 |
| 9 aims x 4, copies assume contact friction x0.5 | 73.75 | 0.25 (-2.75 to 3.25) | 0 of 13644 |
| 9 aims x 4, copies assume contact friction x1.5 | 73.5 | 0.0 (-2.75 to 2.75) | 0 of 13788 |

## For the reproducibility statement

- Python 3.12.10, MuJoCo 3.17.0, NumPy 2.5.5, Pillow 11.3.0.
- Riz commit `b8a4bd5` with uncommitted changes; MuJoCo Menagerie commit `98a70c5`.
- Machine: AMD64 Family 23 Model 8 Stepping 2, AuthenticAMD, 12 logical CPUs, Windows-11-10.0.26300-SP0.
- Launches: 3; 2026-12-16T01:29:00 to 2026-12-16T09:33:14, 31600 episodes, 69.58 CPU-hours, 10 workers; 2026-12-16T09:38:12 to 2026-12-16T10:49:42, 2400 episodes, 8.28 CPU-hours, 10 workers; 2026-12-16T10:50:00 to 2026-12-16T11:51:02, 2400 episodes, 8.14 CPU-hours, 10 workers.
- Trims: none.

