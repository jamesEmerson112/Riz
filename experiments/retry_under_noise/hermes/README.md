# Hermes + gpt-6-astra on the retry-under-noise job

The sweep one folder up measures fixed-code retry policies with `episode.py`. This folder puts the real agent
path on the same job: Hermes Agent drives the so101-arm plugin with gpt-6-astra, against a served arm host on
MuJoCo 4.2.0. A scripted follower runs the plugin's own flow without a model.

Read PROTOCOL.md first. It sets out the design, the scoring rules and every change made after the runs began.

The Hermes runs are 121 main runs on 2026-12-17: both prompts for k = 0–39, the pre-specified set, and an
extension of both prompts for k = 40–59 plus T1 for k = 60. They stopped at the provider's usage cap. The
results are in `analysis_k0-39/RESULTS.md`, `analysis_k40-up/` and `analysis_all/`. The follower's are in
`scripted/SCRIPTED.md`, and what the runs showed is in NOTES.md.

All 121 main runs had Hermes's persistent memory off. A later, separate set of 8 T1 runs, `mem-t1-k00` to
`mem-t1-k07`, turned it on and let it carry over from run to run. Those are scored in `analysis_mem/`, and
PROTOCOL.md's Changes describe them. The agent never wrote to memory in any of the 8.

Before publishing, the WSL username, the uid, the timezone and host lines and the encrypted reasoning items
were removed from the run files. Paths read `/home/user`. Scoring the scrubbed files gives byte-identical
analysis output.

## Files

| File | What it is |
|---|---|
| PROTOCOL.md | The design, written before the main runs, with a time-stamped list of changes after they began |
| NOTES.md | Observations as the runs came in: mechanisms and the runs that show them |
| HAND_CHECK.md | Runs read by hand from their transcripts and compared with score.py |
| run_hermes.py | The driver: one fresh seeded host per run, plants the episode's block start and noise, runs Hermes one-shot, saves everything |
| hostctl.py | Starts, plants and stops one arm host |
| host_smoke.py | Checks that a host starts on a seed, takes the faults, and renders the camera |
| score.py | Scores the Hermes runs from their stream and session export |
| scripted.py | The scripted follower: the plugin's tools, through its guard, following the skill and the hints |
| scripted_report.py | Summarizes the follower's runs against the sweep and Hermes, episode by episode |
| view_run.py | Prints one Hermes run's arm calls straight from its transcript, for hand checks |
| runs.jsonl | One line per Hermes run: settings, exit, wall time, final status, tokens, session id |
| runs/<run_id>/ | Per run: stream.jsonl, session.jsonl (the full transcript), host.log, host_record.jsonl, frames/, state_changes/ |
| refused.jsonl, refused/ | Runs the provider refused, such as a usage cap; not scored, and run again |
| setup_failures/ | The first pilot attempt, which failed on a command-line flag before reaching the model |
| analysis_k0-39/, analysis_k40-up/, analysis_all/ | score.py output for the pre-specified episodes, for the extension episodes, and for every episode run |
| analysis_mem/, mem_driver.log, mem_memory.log | The memory-on set: its score, the driver's output, and a log of every change to Hermes's memory folder during it (there were none) |
| scripted/ | The follower's runs, one JSONL file each (listed below); `SCRIPTED.md` and `scripted_summary.json`, the report; `per_episode.csv`, every decision-maker's result on each primary-cell episode side by side; and `discarded/`, runs from superseded versions |

The follower's runs, all on the sweep's own block starts and seeds (k = 0–99 is seed batch 1, k = 100–199 batch 2, and so on):

| Run | Host | Camera mm, joint deg | Flow |
|---|---|---|---|
| mj4 | MuJoCo 4.2.0 | 6, 2 | the plugin's flow, blind first pick; k = 0–999 |
| mj317 | MuJoCo 3.17.0 | 6, 2 | the same; 860 episodes of k = 0–999 (stopped at the pause) |
| mj4-look | MuJoCo 4.2.0 | 6, 2 | looks before the first pick, then the same; k = 0–999 |
| mj4-c6m0, mj4-c0m2, mj4-c0m0 | MuJoCo 4.2.0 | 6, 0; 0, 2; 0, 0 | the plugin's flow; k = 0–499 |

## Rerunning

In WSL, with a Linux venv that has `so101_host[sim]` and `mujoco==4.2.0`, Hermes installed and signed in, and
the plugin symlinked into `~/.hermes/plugins/so101-arm/`:

```
python run_hermes.py --name main --ks 0-199 --tasks t1,t2 --deadline <ISO time>
python scripted.py --name mj4 --ks 0-999 --workers 4 --py <venv python>
python scripted.py --name mj4-look --ks 0-999 --workers 4 --look-first --py <venv python>
python scripted.py --name mj4-c6m0 --ks 0-499 --workers 4 --cam 6 --motor 0 --py <venv python>
```

Then on any machine with the experiment's venv:

```
python score.py --prefix main --max-k 39 --out analysis_k0-39
python score.py --prefix main --out analysis_all
python scripted_report.py --runs mj4,mj317,mj4-look,mj4-c6m0,mj4-c0m2,mj4-c0m0
```

`../finalize.sh` runs all of this, the sweep's analysis and the checks in one go.

A hand check of one run:

```
python view_run.py runs/main-t1-k22 --brief
```

## Watching it live

`watch.py` plays episodes in MuJoCo's viewer, in a window on the Windows desktop through WSLg, while the
experiment keeps running. Each episode gets its own host (`serve --view --realtime`) on `/tmp/riz-watch.sock`
with its files under `~/riz-watch/`, so it never touches the experiment's sockets or folders. The scripted
follower drives the arm, and the terminal prints each tool call, the episode's outcome, and the sim time and joint
angles a few times a second while the arm moves. From PowerShell or Git Bash:

```
wsl.exe -e bash -lc 'cd /mnt/e/GitHub/Riz/experiments/retry_under_noise/hermes && ~/riz-mj4/bin/python watch.py --ks 0-4 --pause 3 --gpu'
```

`--gpu` draws the window on the GPU. Without it, WSLg's software renderer redraws the window only about once a
second while the experiment loads the CPU. With it the camera renders on the GPU too, so its pixels differ from the
experiment's. `--look-first`, `--cam` and `--motor` work as in `scripted.py`. The window stays up for `--pause` seconds after
each episode, then closes, and the next episode opens a new one. `--replay main-t1-k23` replays a Hermes run's arm
calls in order on that run's seed and faults. A replay may diverge from the original run, because the viewer and
realtime pacing are not tested for determinism, so each result prints beside the original's. `watch.py` writes no
records.
