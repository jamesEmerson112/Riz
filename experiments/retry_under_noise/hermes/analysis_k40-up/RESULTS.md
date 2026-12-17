# Hermes + gpt-6-astra on the noisy pick job

Noise cell: camera 6 mm, joints 2 degrees. Each run reuses one sweep episode's block start and seed. The comparison is descriptive: the agent's noise draws are not the episode's (PROTOCOL.md).

| | Runs | Held within 3 picks | 95% Wilson | Sweep A, same episodes | Sweep B, same episodes |
|---|---|---|---|---|---|
| t1 | 21 | 14 (66.67%) | 45.37 to 82.81 | 20/21 (95.24%) | 20/21 (95.24%) |
| t2 | 20 | 13 (65.0%) | 43.29 to 81.88 | 19/20 (95.0%) | 19/20 (95.0%) |

Sweep over all 1000 primary episodes: A 83.5% (81.07 to 85.67), B 82.7% (80.23 to 84.92).

## What the agent did

| | Held first pick | Held at all | Mean picks | Runs with a rehearsal | Runs past 3 picks | Mean looks | Mean tool calls | Mean tokens | Mean wall s | Holding at end | Released at end |
|---|---|---|---|---|---|---|---|---|---|---|---|
| t1 | 4 | 14 | 1.76 | 15 | 0 | 0.14 | 16.0 | 136396.62 | 105.24 | 12 | 0 |
| t2 | 4 | 13 | 1.7 | 13 | 0 | 0.15 | 16.65 | 141888.15 | 101.75 | 0 | 11 |

## How each run ended

| | held on the first pick | held after a rehearsal | held after another retry | stopped: watchdog incident | stopped: servo alarm | stopped: block seen out of reach | stopped after misses | no attempt | Looked before the first pick |
|---|---|---|---|---|---|---|---|---|---|
| t1 | 4 | 10 | 0 | 3 | 0 | 1 | 3 | 0 | 0 |
| t2 | 4 | 9 | 0 | 3 | 1 | 2 | 1 | 0 | 0 |

Guard blocks, stop-retrying hints and skill or memory writes: t1: 0, 1, 0; t2: 0, 1, 0.

## Deviations

- main-t1-k48: no pick attempt
- main-t1-k54: no pick attempt
- main-t2-k48: no pick attempt
- main-t2-k54: no pick attempt

Per-run rows are in results.csv and per-pick rows in attempts.csv.
