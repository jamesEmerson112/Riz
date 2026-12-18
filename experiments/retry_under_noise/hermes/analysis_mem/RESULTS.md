# Hermes + gpt-6-astra on the noisy pick job

Noise cell: camera 6 mm, joints 2 degrees. Each run reuses one sweep episode's block start and seed. The comparison is descriptive: the agent's noise draws are not the episode's (PROTOCOL.md).

| | Runs | Held within 3 picks | 95% Wilson | Sweep A, same episodes | Sweep B, same episodes |
|---|---|---|---|---|---|
| t1 | 8 | 4 (50.0%) | 21.52 to 78.48 | 6/8 (75.0%) | 7/8 (87.5%) |

Sweep over all 1000 primary episodes: A 83.5% (81.07 to 85.67), B 82.7% (80.23 to 84.92).

## What the agent did

| | Held first pick | Held at all | Mean picks | Runs with a rehearsal | Runs past 3 picks | Mean looks | Mean tool calls | Mean tokens | Mean wall s | Holding at end | Released at end |
|---|---|---|---|---|---|---|---|---|---|---|---|
| t1 | 0 | 4 | 1.5 | 6 | 0 | 0.0 | 13.5 | 119916.25 | 58.11 | 4 | 0 |

## How each run ended

| | held on the first pick | held after a rehearsal | held after another retry | stopped: watchdog incident | stopped: servo alarm | stopped: block seen out of reach | stopped after misses | no attempt | Looked before the first pick |
|---|---|---|---|---|---|---|---|---|---|
| t1 | 0 | 4 | 0 | 1 | 0 | 3 | 0 | 0 | 0 |

Guard blocks, stop-retrying hints and skill or memory writes: t1: 0, 0, 0.

## Deviations

None.

Per-run rows are in results.csv and per-pick rows in attempts.csv.
