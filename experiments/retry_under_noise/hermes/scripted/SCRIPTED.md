# The scripted follower: the plugin's flow without a model

Each episode: a fresh served host seeded with the episode seed, the sweep's block start, and the run's noise cell (camera 6 mm and joint 2 degrees unless the table says otherwise). The follower does what the skill and the tools' hints say (scripted.py). Each run is compared with the sweep on its own engine and cell, on the episodes both ran.

| Run | Camera mm, joint deg | Looks first | Episodes | Held within 3 picks | 95% Wilson | Held first pick | Mean picks | Episodes with an incident | Sweep A, same episodes | Sweep B, same episodes | Sweep D, same episodes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| mj4 | 6, 2 | no | 1000 | 651 (65.1%) | 62.09 to 67.99 | 278 | 1.62 | 283 | 83.5% | 82.7% | 87.4% |
| mj317 | 6, 2 | no | 860 | 541 (62.91%) | 59.63 to 66.07 | 235 | 1.58 | 257 | 82.67% | 82.91% | 86.98% |
| mj4-look | 6, 2 | yes | 1000 | 817 (81.7%) | 79.18 to 83.97 | 700 | 1.22 | 173 | 83.5% | 82.7% | 87.4% |
| mj4-c6m0 | 6, 0 | no | 500 | 337 (67.4%) | 63.17 to 71.36 | 142 | 1.59 | 112 | 99.0% | 99.5% | 98.5% |
| mj4-c0m2 | 0, 2 | no | 500 | 364 (72.8%) | 68.74 to 76.52 | 134 | 1.69 | 142 | 96.0% | 94.0% | 96.0% |
| mj4-c0m0 | 0, 0 | no | 500 | 450 (90.0%) | 87.06 to 92.33 | 142 | 1.69 | 72 | 100.0% | 100.0% | 100.0% |

## mj4: how episodes ended

- held after a rehearsal: 373
- held on the first pick: 278
- stopped: block seen out of reach: 139
- stopped: watchdog incident: 133
- stopped after misses: 63
- stopped: servo alarm: 14

Incidents raised, by kind: joint_stall 206, us_noisy 99, overload 94.
Against policy B on the same episodes: the follower alone held 98, B alone held 274, of 1000.
Paired difference, follower minus the sweep on the same episodes (points, 95% bootstrap): A -18.4 (-22.1 to -14.7); B -17.6 (-21.3 to -14.0); D -22.3 (-25.9 to -18.7).

## mj317: how episodes ended

- held after a rehearsal: 306
- held on the first pick: 235
- stopped: watchdog incident: 130
- stopped: block seen out of reach: 113
- stopped after misses: 62
- stopped: servo alarm: 13
- stopped: rehearsal failed: 1

Incidents raised, by kind: joint_stall 199, us_noisy 92, overload 71.
Against policy B on the same episodes: the follower alone held 78, B alone held 250, of 860.
Paired difference, follower minus the sweep on the same episodes (points, 95% bootstrap): A -19.77 (-23.6 to -15.81); B -20.0 (-23.84 to -16.05); D -24.07 (-27.91 to -20.23).

## mj4-look: how episodes ended

- held on the first pick: 700
- held after a rehearsal: 117
- stopped: block seen out of reach: 75
- stopped: watchdog incident: 61
- stopped after misses: 38
- stopped: servo alarm: 9

Incidents raised, by kind: joint_stall 153, overload 59, us_noisy 24.
Against policy B on the same episodes: the follower alone held 136, B alone held 146, of 1000.
Paired difference, follower minus the sweep on the same episodes (points, 95% bootstrap): A -1.8 (-5.1 to 1.4); B -1.0 (-4.3 to 2.3); D -5.7 (-8.9 to -2.6).

## mj4-c6m0: how episodes ended

- held after a rehearsal: 195
- held on the first pick: 142
- stopped: block seen out of reach: 87
- stopped: watchdog incident: 53
- stopped after misses: 23

Incidents raised, by kind: joint_stall 106, overload 23, us_noisy 23, us_residual 1.
Against policy B on the same episodes: the follower alone held 0, B alone held 59, of 200.
Paired difference, follower minus the sweep on the same episodes (points, 95% bootstrap): A -29.0 (-35.5 to -22.5); B -29.5 (-36.0 to -23.5); D -28.5 (-35.0 to -22.0).

## mj4-c0m2: how episodes ended

- held after a rehearsal: 230
- held on the first pick: 134
- stopped: watchdog incident: 47
- stopped: block seen out of reach: 41
- stopped after misses: 37
- stopped: servo alarm: 11

Incidents raised, by kind: joint_stall 98, overload 63, us_noisy 47.
Against policy B on the same episodes: the follower alone held 6, B alone held 42, of 200.
Paired difference, follower minus the sweep on the same episodes (points, 95% bootstrap): A -20.0 (-26.5 to -13.5); B -18.0 (-24.5 to -11.5); D -20.0 (-26.5 to -13.5).

## mj4-c0m0: how episodes ended

- held after a rehearsal: 308
- held on the first pick: 142
- stopped: block seen out of reach: 31
- stopped: watchdog incident: 18
- stopped after misses: 1

Incidents raised, by kind: joint_stall 57, overload 21, us_noisy 19, us_residual 1.
Against policy B on the same episodes: the follower alone held 0, B alone held 17, of 200.
Paired difference, follower minus the sweep on the same episodes (points, 95% bootstrap): A -8.5 (-12.5 to -5.0); B -8.5 (-12.5 to -5.0); D -8.5 (-12.5 to -5.0).

## By how far the block started from its taught spot (6 mm, 2 degrees)

| Start distance | Episodes | sweep_4.2.0_A | sweep_4.2.0_B | mj4_held3 | mj4-look_held3 | hermes_t1_held3 | hermes_t2_held3 |
|---|---|---|---|---|---|---|---|
| 0-10 mm | 88 | 81.82% of 88 | 80.68% of 88 | 86.36% of 88 | 85.23% of 88 | 100.0% of 3 | 100.0% of 3 |
| 10-20 mm | 257 | 82.49% of 257 | 84.44% of 257 | 67.7% of 257 | 84.82% of 257 | 64.29% of 14 | 53.85% of 13 |
| 20-30 mm | 439 | 85.88% of 439 | 82.46% of 439 | 61.05% of 439 | 83.83% of 439 | 58.06% of 31 | 51.61% of 31 |
| 30-43 mm | 216 | 80.56% of 216 | 81.94% of 216 | 61.57% of 216 | 72.22% of 216 | 46.15% of 13 | 61.54% of 13 |

## On exactly the episodes Hermes ran (held within 3 picks)

- Prompt t1: hermes_t1 36 of 61 (59.02%); sweep_4.2.0_A 51 of 61 (83.61%); sweep_4.2.0_B 53 of 61 (86.89%); mj4 32 of 61 (52.46%); mj317 35 of 61 (57.38%); mj4-look 53 of 61 (86.89%).
- Prompt t2: hermes_t2 34 of 60 (56.67%); sweep_4.2.0_A 50 of 60 (83.33%); sweep_4.2.0_B 52 of 60 (86.67%); mj4 32 of 60 (53.33%); mj317 34 of 60 (56.67%); mj4-look 52 of 60 (86.67%).

## What each perturbation costs (4.2.0)

Each row: the cell minus the 6 mm, 2 degree cell, in points, on the episodes both ran (95% paired bootstrap).

| Run | Camera mm, joint deg | Plain follower | Episodes | Sweep A | Sweep B | Sweep episodes |
|---|---|---|---|---|---|---|
| mj4-c6m0 | 6, 0 | 4.0 (-1.2 to 9.4) | 500 | 15.0 (10.0 to 20.5) | 15.0 (10.0 to 20.0) | 200 |
| mj4-c0m2 | 0, 2 | 9.4 (5.4 to 13.6) | 500 | 12.0 (6.5 to 18.0) | 9.5 (4.0 to 15.5) | 200 |
| mj4-c0m0 | 0, 0 | 26.6 (22.0 to 31.2) | 500 | 16.0 (11.0 to 21.5) | 15.5 (10.5 to 20.5) | 200 |

## Looking before the first pick, same episodes

1000 episodes: only the look-first follower held in 273, only the plugin's flow (blind first pick) held in 107. Paired difference, look-first minus blind: 16.6 points (12.9 to 20.4).

## MuJoCo 3.17.0 against 4.2.0, same episodes

860 episodes: the held-within-3 outcome differs in 121, and the way the episode ended is the same in 669.

## The follower against Hermes, same episodes

- mj4 vs Hermes t1: 61 episodes, same ending 49, same held-within-3 53; Hermes alone held 6, the follower alone 2.
- mj4 vs Hermes t2: 60 episodes, same ending 50, same held-within-3 54; Hermes alone held 4, the follower alone 2.
- mj4-look vs Hermes t1: 61 episodes, same ending 12, same held-within-3 32; Hermes alone held 6, the follower alone 23.
- mj4-look vs Hermes t2: 60 episodes, same ending 10, same held-within-3 30; Hermes alone held 6, the follower alone 24.
