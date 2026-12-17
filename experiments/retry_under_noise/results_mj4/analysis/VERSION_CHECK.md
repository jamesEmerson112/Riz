# MuJoCo 3.17.0 against 4.2.0

Versions: {'results': '3.17.0', 'results_mj4': '4.2.0'}. Records: 36400 on 3.17.0 and 31600 on 4.2.0, with 0 and 0 errors. Episodes paired by condition and seed: 31600.

Outcomes that flipped between versions: 2513 of 31600 (7.95%).

| Part | Conditions | Paired episodes | Flipped | Flipped % |
|---|---|---|---|---|
| copies | 14 | 5600 | 594 | 10.61 |
| grid | 72 | 14800 | 720 | 4.86 |
| primary | 4 | 4000 | 427 | 10.68 |
| wrong_world | 18 | 7200 | 772 | 10.72 |

## The primary comparison on each version

Verdict on 3.17.0: no meaningful difference. Verdict on 4.2.0: no meaningful difference. Rule: gain if B - A >= 10 points with a 95% interval above 0; no meaningful difference if the whole interval is within +-5 points; else inconclusive.

| Comparison | 3.17.0 (95% CI) | 4.2.0 (95% CI) |
|---|---|---|
| B - A | 0.0 (-1.7 to 1.7) | -0.8 (-2.6 to 1.0) |
| C - B | -0.9 (-3.1 to 1.3) | 0.9 (-1.3 to 3.0) |
| D - A | 3.8 (1.4 to 6.2) | 3.9 (1.5 to 6.3) |
| C - A | -0.9 (-3.0 to 1.2) | 0.1 (-1.9 to 2.0) |

| Policy | 3.17.0 success % | 4.2.0 success % |
|---|---|---|
| A: Look again | 83.4 | 83.5 |
| B: Riz rehearsal (5 aims x 3) | 83.4 | 82.7 |
| C: 9 aims x 8 | 82.5 | 83.6 |
| D: Averaged looks | 87.2 | 87.4 |

## How far each contrast moved (4.2.0 minus 3.17.0, same episodes)

| Contrast | Pairs | 3.17.0 | 4.2.0 | Shift (95% CI) |
|---|---|---|---|---|
| B - A | 1000 | 0.0 | -0.8 | -0.8 (-2.7 to 1.1) |
| D - A | 1000 | 3.8 | 3.9 | 0.1 (-2.4 to 2.6) |
| C - A | 1000 | -0.9 | 0.1 | 1.0 (-1.2 to 3.2) |
| C - B | 1000 | -0.9 | 0.9 | 1.8 (-0.6 to 4.2) |

## Every reported contrast on both versions

Each paired contrast analyze.py reports, from each version's summary.json, in points with its 95% interval. 39 contrasts; the interval's side of 0 (above, below or spanning) is the same on both versions for 34 and differs for 5. The intervals are not adjusted for multiple comparisons, so among this many contrasts a few borderline ones crossing 0 is expected and is not by itself evidence of an engine effect.

| Part | Camera mm, joint deg | Contrast | Pairs | 3.17.0 | 4.2.0 | Side of 0 |
|---|---|---|---|---|---|---|
| primary | 6, 2 | B - A | 1000 | 0.0 (-1.7 to 1.7) | -0.8 (-2.6 to 1.0) | spans 0 |
| primary | 6, 2 | C - B | 1000 | -0.9 (-3.1 to 1.3) | 0.9 (-1.3 to 3.0) | spans 0 |
| primary | 6, 2 | D - A | 1000 | 3.8 (1.4 to 6.2) | 3.9 (1.5 to 6.3) | above 0 |
| primary | 6, 2 | C - A | 1000 | -0.9 (-3.0 to 1.2) | 0.1 (-1.9 to 2.0) | spans 0 |
| grid, pooled | all cells | B-A | 5000 | -0.18 (-0.76 to 0.38) | -0.22 (-0.8 to 0.36) | spans 0 |
| grid, pooled | all cells | D-A | 5000 | 1.74 (0.98 to 2.5) | 2.2 (1.42 to 2.98) | above 0 |
| copies | 4, 1.5 | 9 aims x 1 - look again | 400 | -0.5 (-1.75 to 0.75) | -2.0 (-3.5 to -0.75) | **spans 0 → below 0** |
| copies | 4, 1.5 | 9 aims x 2 - look again | 400 | 0.0 (-1.5 to 1.5) | -0.25 (-2.0 to 1.5) | spans 0 |
| copies | 4, 1.5 | 9 aims x 4 - look again | 400 | -1.0 (-2.5 to 0.25) | -1.75 (-3.5 to -0.25) | **spans 0 → below 0** |
| copies | 4, 1.5 | 9 aims x 8 - look again | 400 | 1.0 (-0.75 to 2.75) | -1.0 (-2.75 to 0.75) | spans 0 |
| copies | 4, 1.5 | 9 aims x 16 - look again | 400 | -0.25 (-2.25 to 1.75) | -1.25 (-3.25 to 0.5) | spans 0 |
| copies | 6, 2 | 9 aims x 1 - look again | 400 | 0.75 (-1.75 to 3.25) | -0.25 (-3.0 to 2.5) | spans 0 |
| copies | 6, 2 | 9 aims x 2 - look again | 400 | -1.75 (-4.5 to 1.0) | -2.25 (-4.75 to 0.25) | spans 0 |
| copies | 6, 2 | 9 aims x 4 - look again | 400 | -2.75 (-5.75 to 0.25) | -3.0 (-6.25 to 0.25) | spans 0 |
| copies | 6, 2 | 9 aims x 8 - look again | 400 | -1.5 (-4.75 to 1.5) | 0.75 (-2.25 to 3.75) | spans 0 |
| copies | 6, 2 | 9 aims x 16 - look again | 400 | 1.25 (-2.0 to 4.75) | -0.75 (-3.75 to 2.5) | spans 0 |
| copies | 8, 2.5 | 9 aims x 1 - look again | 400 | 0.75 (-2.5 to 4.0) | 2.0 (-1.25 to 5.25) | spans 0 |
| copies | 8, 2.5 | 9 aims x 2 - look again | 400 | -0.75 (-4.5 to 2.75) | 0.25 (-3.5 to 3.75) | spans 0 |
| copies | 8, 2.5 | 9 aims x 4 - look again | 400 | 2.25 (-1.5 to 6.0) | 4.25 (0.25 to 8.25) | **spans 0 → above 0** |
| copies | 8, 2.5 | 9 aims x 8 - look again | 400 | 1.5 (-2.5 to 5.75) | 3.25 (-1.0 to 7.5) | spans 0 |
| copies | 8, 2.5 | 9 aims x 16 - look again | 400 | 3.75 (-0.25 to 7.75) | 3.25 (-0.5 to 7.25) | spans 0 |
| wrong_world | 4, 1.5 | 9 aims x 4, copies assume noise x0.5 - right-world copies | 400 | 1.0 (-0.25 to 2.5) | 1.0 (-0.5 to 2.75) | spans 0 |
| wrong_world | 4, 1.5 | 9 aims x 4, copies assume noise x2 - right-world copies | 400 | -1.5 (-3.75 to 0.75) | -1.5 (-3.75 to 0.5) | spans 0 |
| wrong_world | 4, 1.5 | 9 aims x 4, copies assume mass x0.5 - right-world copies | 400 | 0.0 (-0.75 to 0.75) | 0.25 (0.0 to 0.75) | spans 0 |
| wrong_world | 4, 1.5 | 9 aims x 4, copies assume mass x1.5 - right-world copies | 400 | -0.5 (-1.25 to 0.0) | 0.0 (-1.0 to 1.0) | spans 0 |
| wrong_world | 4, 1.5 | 9 aims x 4, copies assume contact friction x0.5 - right-world copies | 400 | 0.0 (-1.0 to 1.0) | 0.25 (-0.5 to 1.25) | spans 0 |
| wrong_world | 4, 1.5 | 9 aims x 4, copies assume contact friction x1.5 - right-world copies | 400 | 0.0 (-0.75 to 0.75) | 0.0 (-1.0 to 1.0) | spans 0 |
| wrong_world | 6, 2 | 9 aims x 4, copies assume noise x0.5 - right-world copies | 400 | 2.25 (-0.75 to 5.5) | 3.75 (0.75 to 7.0) | **spans 0 → above 0** |
| wrong_world | 6, 2 | 9 aims x 4, copies assume noise x2 - right-world copies | 400 | -1.0 (-3.75 to 1.75) | -0.75 (-4.0 to 2.5) | spans 0 |
| wrong_world | 6, 2 | 9 aims x 4, copies assume mass x0.5 - right-world copies | 400 | -0.75 (-2.75 to 1.25) | 0.5 (-1.5 to 2.5) | spans 0 |
| wrong_world | 6, 2 | 9 aims x 4, copies assume mass x1.5 - right-world copies | 400 | 0.0 (-1.5 to 1.5) | 1.25 (-0.75 to 3.25) | spans 0 |
| wrong_world | 6, 2 | 9 aims x 4, copies assume contact friction x0.5 - right-world copies | 400 | 1.0 (-1.5 to 3.5) | 1.75 (-0.5 to 4.0) | spans 0 |
| wrong_world | 6, 2 | 9 aims x 4, copies assume contact friction x1.5 - right-world copies | 400 | -0.25 (-2.75 to 2.25) | 1.5 (-0.5 to 3.75) | spans 0 |
| wrong_world | 8, 2.5 | 9 aims x 4, copies assume noise x0.5 - right-world copies | 400 | -0.5 (-4.25 to 3.25) | -2.5 (-6.5 to 1.5) | spans 0 |
| wrong_world | 8, 2.5 | 9 aims x 4, copies assume noise x2 - right-world copies | 400 | -2.75 (-6.75 to 1.25) | -4.5 (-8.75 to -0.5) | **spans 0 → below 0** |
| wrong_world | 8, 2.5 | 9 aims x 4, copies assume mass x0.5 - right-world copies | 400 | 0.75 (-2.0 to 3.5) | -2.25 (-5.25 to 0.75) | spans 0 |
| wrong_world | 8, 2.5 | 9 aims x 4, copies assume mass x1.5 - right-world copies | 400 | 0.0 (-2.75 to 2.5) | 0.5 (-1.5 to 2.5) | spans 0 |
| wrong_world | 8, 2.5 | 9 aims x 4, copies assume contact friction x0.5 - right-world copies | 400 | 0.25 (-2.75 to 3.25) | -0.75 (-3.75 to 2.25) | spans 0 |
| wrong_world | 8, 2.5 | 9 aims x 4, copies assume contact friction x1.5 - right-world copies | 400 | 0.0 (-2.75 to 2.75) | -1.0 (-3.75 to 1.75) | spans 0 |

Per-condition numbers are in version_by_condition.csv.
