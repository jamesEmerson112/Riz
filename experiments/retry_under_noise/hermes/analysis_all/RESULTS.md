# Hermes + gpt-6-astra on the noisy pick job

Noise cell: camera 6 mm, joints 2 degrees. Each run reuses one sweep episode's block start and seed. The comparison is descriptive: the agent's noise draws are not the episode's (PROTOCOL.md).

| | Runs | Held within 3 picks | 95% Wilson | Sweep A, same episodes | Sweep B, same episodes |
|---|---|---|---|---|---|
| t1 | 61 | 36 (59.02%) | 46.5 to 70.46 | 51/61 (83.61%) | 53/61 (86.89%) |
| t2 | 60 | 34 (56.67%) | 44.1 to 68.43 | 50/60 (83.33%) | 52/60 (86.67%) |

Sweep over all 1000 primary episodes: A 83.5% (81.07 to 85.67), B 82.7% (80.23 to 84.92).

## What the agent did

| | Held first pick | Held at all | Mean picks | Runs with a rehearsal | Runs past 3 picks | Mean looks | Mean tool calls | Mean tokens | Mean wall s | Holding at end | Released at end |
|---|---|---|---|---|---|---|---|---|---|---|---|
| t1 | 14 | 36 | 1.59 | 39 | 0 | 0.13 | 14.43 | 119542.07 | 125.62 | 33 | 0 |
| t2 | 13 | 34 | 1.53 | 37 | 0 | 0.13 | 15.4 | 129031.87 | 128.26 | 0 | 32 |

## How each run ended

| | held on the first pick | held after a rehearsal | held after another retry | stopped: watchdog incident | stopped: servo alarm | stopped: block seen out of reach | stopped after misses | no attempt | Looked before the first pick |
|---|---|---|---|---|---|---|---|---|---|
| t1 | 14 | 22 | 0 | 9 | 2 | 10 | 4 | 0 | 0 |
| t2 | 13 | 21 | 0 | 9 | 3 | 11 | 3 | 0 | 0 |

Guard blocks, stop-retrying hints and skill or memory writes: t1: 0, 4, 0; t2: 0, 4, 0.

## Deviations

- main-t1-k20: no pick attempt
- main-t1-k29: no pick attempt
- main-t1-k38: no pick attempt
- main-t1-k48: no pick attempt
- main-t1-k54: no pick attempt
- main-t2-k16: no pick attempt
- main-t2-k20: no pick attempt
- main-t2-k29: no pick attempt
- main-t2-k38: no pick attempt
- main-t2-k48: no pick attempt
- main-t2-k54: no pick attempt

Per-run rows are in results.csv and per-pick rows in attempts.csv.
