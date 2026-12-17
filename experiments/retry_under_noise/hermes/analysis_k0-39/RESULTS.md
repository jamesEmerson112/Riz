# Hermes + gpt-6-astra on the noisy pick job

Noise cell: camera 6 mm, joints 2 degrees. Each run reuses one sweep episode's block start and seed. The comparison is descriptive: the agent's noise draws are not the episode's (PROTOCOL.md).

| | Runs | Held within 3 picks | 95% Wilson | Sweep A, same episodes | Sweep B, same episodes |
|---|---|---|---|---|---|
| t1 | 40 | 22 (55.0%) | 39.83 to 69.29 | 31/40 (77.5%) | 33/40 (82.5%) |
| t2 | 40 | 21 (52.5%) | 37.5 to 67.06 | 31/40 (77.5%) | 33/40 (82.5%) |

Sweep over all 1000 primary episodes: A 83.5% (81.07 to 85.67), B 82.7% (80.23 to 84.92).

## What the agent did

| | Held first pick | Held at all | Mean picks | Runs with a rehearsal | Runs past 3 picks | Mean looks | Mean tool calls | Mean tokens | Mean wall s | Holding at end | Released at end |
|---|---|---|---|---|---|---|---|---|---|---|---|
| t1 | 10 | 22 | 1.5 | 24 | 0 | 0.12 | 13.6 | 110693.43 | 136.32 | 21 | 0 |
| t2 | 9 | 21 | 1.45 | 24 | 0 | 0.12 | 14.78 | 122603.73 | 141.53 | 0 | 21 |

## How each run ended

| | held on the first pick | held after a rehearsal | held after another retry | stopped: watchdog incident | stopped: servo alarm | stopped: block seen out of reach | stopped after misses | no attempt | Looked before the first pick |
|---|---|---|---|---|---|---|---|---|---|
| t1 | 10 | 12 | 0 | 6 | 2 | 9 | 1 | 0 | 0 |
| t2 | 9 | 12 | 0 | 6 | 2 | 9 | 2 | 0 | 0 |

Guard blocks, stop-retrying hints and skill or memory writes: t1: 0, 3, 0; t2: 0, 3, 0.

## Deviations

- main-t1-k20: no pick attempt
- main-t1-k29: no pick attempt
- main-t1-k38: no pick attempt
- main-t2-k16: no pick attempt
- main-t2-k20: no pick attempt
- main-t2-k29: no pick attempt
- main-t2-k38: no pick attempt

Per-run rows are in results.csv and per-pick rows in attempts.csv.
