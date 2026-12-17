# Retry under noise

This experiment asks one question about Riz's rehearsal. When a pick misses because of camera and motor noise, does rehearsing the retry on simulated copies of the arm raise the success rate over looking again, and is the gain worth its compute? Every episode runs in the MuJoCo sim, on a CPU. No language model and no physical arm is involved.

## The policies

Each episode puts the block at a seeded random spot within 30 mm of its taught position and allows up to three picks. Every policy makes the same first pick from the same look. They differ only in how they aim a retry.
- **Look again (A)** takes a fresh look and aims at the measurement.
- **Riz rehearsal (B)** rehearses Riz's default of five aims with three copies each, and sends the best aim.
- **Large rehearsal (C)** uses nine aims with eight copies each.
- **Averaged looks (D)** takes five fresh looks and aims at their mean.

The run also varies the number of copies per aim. In a further set of conditions, the copies are wrong about the world: they assume half or double the true noise, a block of half or 1.5 times the true mass, or sliding friction half or 1.5 times the true friction in every contact. The main arm always has the true block.

## Files

- `plan.py` lists every condition, the seed batches, the order of the four parts and the trims the runner may apply.
- `episode.py` plays one episode and returns its record.
- `run.py` runs the queue in a process pool. It appends one JSON line per episode to `results/results.jsonl` and resumes after a crash, skipping finished episodes. It trims the queue if the projected finish passes its `--stop` time.
- `analyze.py` writes `results/analysis/`. That folder holds `RESULTS.md`, `summary.json`, the CSV tables, and the figures as PNG and PDF.

## Rerunning it

Use Python 3.12. From the repository root:

```sh
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e './host[sim]' matplotlib
.venv/bin/python -m so101_host fetch-model
cd experiments/retry_under_noise
../../.venv/bin/python run.py --stop 2030-01-01T00:00:00+00:00 --workers 10
../../.venv/bin/python analyze.py
```

On Windows the interpreter is `.venv\Scripts\python.exe`.

Use `--smoke` for a quick check: three episodes of the first seed batch of every part, at 6 mm and 2° only. Use `--out` to write somewhere other than `results/`.

The full queue is about 31,600 episodes. On an AMD Ryzen 5 2600X with 6 cores and 12 threads, about 7 CPU-seconds of work get done per second, and throughput stops improving at about 10 workers. The 2026-12-16 run's own versions, times and trims are in `results/env.json`.

## Determinism

An episode's seed fixes:
- where the block starts;
- every noise draw of the main arm;
- the seeds of every rehearsal copy.

Rerunning an episode reproduces its record exactly, apart from its timings, in any order and on any worker. Seed batches 1 to 10 use episode seeds of the form 100000 × batch + episode, which never meet the pilot's seeds 0 to 19.

MuJoCo occasionally reports a numerically unstable step for the block, and the records count these. Each rehearsal records `unstable` for its copies, and each episode records `main_unstable` for the main arm. A copy or arm counts as unstable when MuJoCo flagged a bad position, velocity or acceleration. The first launch counted only bad velocities, and only its mass variants recorded any. Its stderr log has no timestamps or condition labels, so it cannot say on its own which conditions raised its warnings.

The first launch had two bugs in the wrong-world copies, and each was fixed and rerun:
- **Mass.** It scaled the copies' block mass without calling `mj_setConst`, so the constants derived from the mass were stale and many of those copies went unstable. The fix recomputes them, and the mass conditions now carry `consts: "recomputed"`. Launch 2 reran them.
- **Friction.** It scaled only the block's own sliding friction. The jaws have contact priority 1 and the block 0, so a jaw contact takes the jaw's friction, and a floor contact takes the larger of the two. Friction x0.5 therefore changed no contact at all, and its records match the correct copies' exactly; x1.5 changed only the block on the floor. The fix scales the sliding friction of every geom in the copies' world, so every contact the block makes changes, and the friction conditions now carry `friction_on: "all_geoms"`. Launch 3 reran them.

The new fields give the reruns their own keys, while every other condition keeps its old key. The analysis leaves out the superseded records and reports how many it set aside. Each launch's code is kept in `results/code_launch1/`, `code_launch2/` and `code_launch3/`, with checksums.

## The MuJoCo 4.2.0 rerun and the agent path

On 2026-12-17 the whole queue ran again on MuJoCo 4.2.0, into `results_mj4/`. The code needed no changes for
4.2.0, and the host's `sim` extra now accepts MuJoCo 3.3 up to 4.x. To rerun on 4.2.0, install
`mujoco==4.2.0` into a separate venv and pass `--out results_mj4`.

- `compare_versions.py` pairs the two runs by condition and episode seed. It writes
  `results_mj4/analysis/VERSION_CHECK.md`, with the share of outcomes that flipped and each contrast's shift.
- `checks/mj4/` repeats the determinism and bug-fix checks on 4.2.0. It also holds `recount.py`, which recounts
  the primary results from the raw records without `analyze.py`.
- `hermes/` puts the real agent path on the primary cell: Hermes Agent driving the so101-arm plugin with
  gpt-6-astra, against a served host. A scripted follower runs the plugin's own flow without a model. Start
  with `hermes/README.md`.
- `make_figure.py` draws the four policies on both versions beside the agent path.
- `finalize.sh` rebuilds every analysis from the raw records and checks that `results/` is unchanged.
- `build_db.py` loads every raw record into one SQLite file, `retry_under_noise.sqlite`, for querying with SQL.
  That covers the sweep on both engines, the follower's runs, and the Hermes runs with every tool call. The
  file is derived, so it is not committed; rebuild it in about a minute. The table `tables` describes each
  table.

Three example queries:

```sql
-- Success of the four primary policies on each engine
SELECT engine, role, AVG(held) FROM v_sweep WHERE role IS NOT NULL GROUP BY engine, role;

-- Every decision-maker on the episodes Hermes ran
SELECT k, sweep_420_A, sweep_420_B, follower_mj4, follower_mj4_look, hermes_t1, hermes_t2
FROM v_side_by_side WHERE hermes_t1 IS NOT NULL;

-- How Hermes's picks failed, from the full tool results
SELECT json_extract(result, '$.failed_at') AS failed_at, COUNT(*)
FROM hermes_calls WHERE tool = 'arm_pick_up' GROUP BY failed_at;
```
