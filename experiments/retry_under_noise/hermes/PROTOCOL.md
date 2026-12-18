# Hermes runs: protocol

Written on 2026-12-17, before the main runs. Any change made after the main runs start is listed at the end,
under "Changes", with its time and reason.

## What this is

The sweep in `../results_mj4/` measures fixed-code retry policies. These runs put the real agent path in the
same noisy pick job: Hermes Agent drives the so101-arm plugin with gpt-6-astra, on the same MuJoCo version and
the same block starts. The comparison is descriptive. The agent's noise draws can't be paired with an
experiment episode (see "Differences from episode.py"), and the agent's choices aren't a fixed policy.

## Setup

- **Hermes Agent.** v1.0.6, installed with the official script into WSL 2 (Ubuntu 24.04.3). It uses the
  default Hermes home, which is a fresh install used only for these runs.
- **Model.** gpt-6-astra, through `--provider openai-codex` (a ChatGPT subscription), with reasoning effort
  medium.
- **Plugin.** so101-arm, loaded from this repo's working tree. Its `plugin.yaml`, `__init__.py` and `skills/`
  are symlinked into `~/.hermes/plugins/so101-arm/`, and those three are unchanged from commit `b8a4bd5`.
- **Arm host.** `python -m so101_host serve --seed <eseed>` on MuJoCo 4.2.0, Python 3.12, with
  `MUJOCO_GL=egl`. A fresh host is started for every run and shut down after it.
- **Toolsets.** `-t so101_arm,vision,skills`, the README's set. Hermes's memory and session-search toolsets
  are not enabled.

## Runs

- **Noise cell.** Camera noise 6 mm and joint noise 2°, the experiment's primary cell.
- **Episodes.** Seed batch 1, episode k = 0, 1, 2 and so on, with episode seed 100000 + k. The block starts at
  the position `episode.py` draws for that seed, `rng([eseed, 1]).uniform(-30, 30, 2)` mm, and is planted
  with the `block_shift` fault. The host's random stream is seeded with the episode seed.
- **Two prompts**, on the same episodes:
  - T1: "Pick up the block."
  - T2: "Pick up the block, then put it back." (the README's job)
- **Order.** T1 k, then T2 k, then k + 1, so the two prompts stay balanced if the runs stop early.
- **Count.** The driver is started on k = 0–199 with a deadline of 16:00 PT, after which no run starts.
  - **Pre-specified set.** k = 0–39. It is reported first.
  - **Extension.** Runs past k = 39 are reported separately.
  - **Recorded.** N is whatever finished, and the reason the runs stopped is recorded: the deadline, a usage
    cap, or the end of the list.
- **Pilots**, kept apart from the main runs:
  - P1: a plain pick with no faults.
  - P2: the noisy cell on episode k = 0.

## The command

```
hermes chat --oneshot --source tool --format stream-json --max-turns 40 \
  -m gpt-6-astra --provider openai-codex --reasoning medium -t so101_arm,vision,skills -q "<prompt>"
```

- **Working folder.** The command runs in an empty working folder, so no AGENTS.md or similar file is picked
  up.
- **No input.** Nobody types anything during a run: stdin is closed.
- **Time limit.** Hermes's own limit is `agent.run_budget_seconds: 900` in `config.yaml`. This version's
  `chat` refuses a `--run-budget` flag. The driver also kills a run after 900 + 180 s.
- **The gateway.** In Hermes v1.0.6, `hermes chat` runs every session inside a shared, auto-started gateway
  process, and the plugin is loaded there. Before every run the driver stops that gateway and waits until it
  is gone, so each run starts a fresh gateway with a freshly loaded plugin.

## State between runs

- **Memory and curator.** `memory.memory_enabled`, `memory.user_profile_enabled` and `curator.enabled` are
  set to false in `~/.hermes/config.yaml`.
- **Skills and memories.** `~/.hermes/skills/` and `~/.hermes/memories/` are snapshotted once, before the
  first run, and restored from that snapshot before every run.
- **Recording changes.** After each run, the driver compares those two folders with the snapshot. Anything
  added or changed is copied to the run's `state_changes/` and listed in `runs.jsonl`. Nothing an agent writes
  reaches the next run.
- **Miss counter.** The plugin keeps it in the gateway process, and each run gets a new gateway, so the counter
  starts at zero in every run.
- **Bookkeeping files.** Hermes writes a skill-usage counter (`skills/.usage.json`) and lock files on its own.
  They are restored like everything else, but they are not counted as the agent writing a skill.

## What is recorded per run

- **`runs.jsonl`**, one line per run: the episode and block start, the planted faults, the command, the exit
  status, the wall time, the host's final status (including whether the gripper holds the block), the Hermes
  session id, the export status, and the skill or memory changes.
- **`runs/<run_id>/`**:
  - `stream.jsonl`, Hermes's stream-json output;
  - `session.jsonl`, the session export, holding every message, tool call and tool result;
  - `host.log`, every host request and reply, each cut to 400 characters;
  - `host_record.jsonl`, the host's run record of joint and distance rows;
  - `frames/`, the camera images;
  - `state_changes/`.

## Scoring

The main measure is whether the block was held within the first 3 physical pick attempts. That matches the
experiment's 3 tries per episode.

Each tool call's arguments and order come from `stream.jsonl`. Its full result comes from `session.jsonl`,
matched by call id, because the stream cuts each result at about 5,000 characters.

- **What counts as an attempt.** An `arm_pick_up` call that the guard didn't block and whose steps include a
  grip, or a hand-run `arm_grip`.
- **What doesn't.** `arm_look`, `arm_rehearse` and refused calls move nothing, so they are not attempts. A
  refused call is counted separately.
- **Held.** `grasp.holding` is true after the lift (`arm_pick_up`'s lift step, or a hand-run `arm_lift`). This
  is the same test `episode.py` uses: it scores holding alone, while the plugin's `picked_up` also requires
  the lift to arrive.
- **Secondary measures:**
  - held at any point;
  - holding at the end (for T1);
  - put back and released at the end (for T2);
  - the number of attempts, rehearsals and looks, and the aims sent;
  - guard blocks and "stop retrying" hints;
  - turns, tokens if exported, and wall time.

The results report successes out of N with Wilson 95% intervals, per prompt. They are shown next to policies
A and B of the MuJoCo 4.2.0 sweep on the same episodes, and on all 1,000 episodes of the primary cell.

## Deviations

- **What counts.** A run that crashes, times out, hits the turn limit, asks a question instead of acting, or
  ends without any attempt.
- **How it is handled.** The run is kept and scored as recorded: a deviation counts as not held unless a hold
  was recorded. Deviations are listed separately.
- **Provider failures.** A run that fails because the provider refused it is not scored. That covers a
  usage-cap message, an authentication error or a rate limit. Such a run is logged with its error and run
  again after the cap resets. If runs can't resume in time to finish before 17:00 PT, they stop, and N is
  what finished.

## Differences from episode.py

These are properties of the agent path, not bugs.

- **No fixed routine.** `episode.py` goes home and takes a fresh look before every try, and releases on its
  own after a miss. The agent decides when to look, release, rehearse and retry, guided by the plugin's
  hints.
- **One shared random stream.** The served host runs a watchdog, and its sensor jitter draws from the same
  random stream as the noise. So even with the same seed, the agent's noise draws differ from the episode's.
- **Rehearsal seeds.** The host seeds rehearsal copies 1000 + i every time. `episode.py` seeds them per
  episode and attempt.
- **Miss limits.** The plugin tells the agent to stop after 3 misses in a row, and its guard blocks picking
  after 6. The skill file says to stop after two failed corrections. The experiment always allows 3 tries.
- **Look before the first pick.** `episode.py` always looks before its first pick and aims at what it saw.
  The agent may pick at the taught spot without looking. In pilot P2 it did that, and the missed grip moved
  the block by about 22 mm.

## Pilot findings (before the main runs)

- **P1, a plain pick.** Held on the first pick. 6 tool calls, 77 s, 42,871 tokens.
- **P2 T1, noisy, k = 0.** The agent picked at the taught spot without looking and missed. It then released,
  rehearsed with the default aims, and picked at the rehearsal's best aim, which held. 12 tool calls, 96 s,
  94,803 tokens.
- **P2 T2, the same episode.** The same picks and the same measurements, then it released the block as asked.
  14 tool calls, 132 s, 114,093 tokens.
- **Determinism.** With one seed and one call sequence, the host replays the same physics. So T1 and T2 on one
  episode see the same draws until their tool calls diverge.

## Changes

- **02:45, during main runs.** No change to the procedure. One more difference from `episode.py` was
  identified in run `main-t1-k01`.
  - `episode.py` clips a block seen past 40 mm to ±40 mm and still picks.
  - The served host instead refuses: `arm_rehearse` returns an error, and `arm_look` marks the block
    unreachable. The plugin then tells the agent to stop and ask the user.

  So one noisy look past the limit can end a Hermes run. See NOTES.md.
- **03:40, an added analysis.** It is not part of the plan above, and it changes nothing in the Hermes runs.
  - **What it is.** `scripted.py` is a fixed follower with no LLM. It loads the plugin through its own
    `register()`, runs every call through the plugin's guard, and does what the skill and the hints say. It
    runs on the same served host, block starts and seeds as the Hermes runs. Its rules are in the script's
    docstring.
  - **Output.** `scripted/<name>.jsonl`, one line per episode, holding the calls, the picks and how the
    episode ended.
  - **Why.** The first 9 Hermes episodes ended through the plugin's and host's own rules: the blind first pick,
    the refusal past 40 mm and the watchdog. The follower measures that flow on many episodes, and on both
    MuJoCo versions, apart from the model.
  - **Check.** On k = 0–3 it reproduced the Hermes runs call for call, with the same aims and the same
    outcomes.
  - **Fix (03:30).** On k = 7 the first version made a third corrected pick where Hermes stopped. The agent had
    applied the skill's "After two failed corrections, stop". The follower now applies that rule too, and the
    15 episodes run under the first version were discarded. Rechecked on k = 7, it now stops as Hermes did.
  - **Fix (03:50).** The second version stopped whenever the guard blocked a move. The guard's message names
    the way out: `arm_park` clears a servo overload, then `arm_status`, and carry on if the alarm is gone.
    Hermes follows such messages. The follower now does the same repair and retries, and stops ("servo alarm")
    only if the alarm stays after parking. Its 71 episodes are kept apart in
    `scripted/discarded/mj4_before_guard_fix.jsonl`. Rechecked on k = 15, 37 and 46: wrist-flex overloads after
    `arm_go_home` cleared on parking in 37 and 46, and stayed in 15.
  - **Fix (04:05).** Workers named their host sockets after the pool worker's name. So a 3.17 follower run
    started at 03:59 shared a socket path with the 4.2.0 run, and calls could reach the wrong host. Sockets now
    carry the process id.
    - The 3.17 run had produced no records.
    - The 4.2.0 episodes logged after 03:58:57, the last 3, are kept apart in
      `scripted/discarded/mj4_socket_collision.jsonl` and were run again.
    - The Hermes runs use a different socket (`/tmp/so101-arm.sock`) and were not affected.
- **04:34 and 05:05, two more follower runs.** Neither changes the Hermes runs.
  - **Look-first** (`--look-first`, run `mj4-look`). It calls `arm_look` before its first pick and aims at what
    it saw. If that look already marks the block unreachable, it stops. Everything after the first pick is the
    same as the plain follower. It measures what the blind first pick costs.
  - **Single-perturbation cells** (`--cam` and `--motor`). The plain follower runs at camera 6 mm and joint
    0°, at camera 0 mm and joint 2°, and with no noise (runs `mj4-c6m0`, `mj4-c0m2` and `mj4-c0m0`), on the
    same block starts. A noise of zero is not planted at all, as in `episode.py`. These show which perturbation
    the served path's losses come from.
  - **Pacing.** At 05:22 the look-first and cell runs were paused, because they slowed the sweep. The cells
    resumed at 05:45, and look-first (then at k = 103) was queued at 07:52 to resume after them. Each resumed
    where it stopped. An episode cut off mid-run had written no record, so it was run again from its start, and
    no episode is recorded twice.
- **05:10, episode seeds past k = 99.** The drivers used seed 100000 + k for every k. The sweep's seed batches
  hold 100 episodes each (seeds 100000·b + 0..99), so k ≥ 100 got seeds the sweep never ran. Their block starts
  were valid, but no sweep episode pairs with them.
  - **The fix.** The seed is now `hostctl.episode_seed(batch, k)` = 100000·(batch + k // 100) + k % 100. So
    k = 100–199 is the sweep's seed batch 2, k = 200–299 batch 3, and so on. Below k = 100 nothing changes.
  - **Discarded.** The follower's 100 episodes at k = 100–199 under the old seeds are in
    `scripted/discarded/mj4_k100-199_unpaired_seeds.jsonl` and were run again.
  - **Hermes.** The driver started at 02:27 keeps the old formula in memory. It is the same below k = 100, and
    it will not pass k = 99 today at the usage cap's pace. Should it do so, those runs would be reported as
    unpaired.
- **08:50, a scoring label.** A run whose every pick was stopped before the grip was labelled "no attempt". It
  is now labelled by its last stop cause, such as "stopped: watchdog incident". This affects three runs (see
  HAND_CHECK.md). The held measure and the "no pick attempt" deviation are unchanged.
- **08:50, the follower against Hermes.** `scripted_report.py` compares only follower runs at Hermes's cell,
  6 mm and 2°, with the Hermes runs.
- **09:20, a second scoring label.** An earlier stop cause no longer labels a run that went on to a new grip
  after it. Only a cause raised by the last picks or after them can be the ending. This changed one label (see
  HAND_CHECK.md). The held measure is unchanged.
- **09:08 to 13:30, longer follower runs.** Once the sweep had CPU to spare, the follower runs were extended to
  k = 0–499: the plain flow on both engines, look-first, and the three single-perturbation cells. Each extension
  resumed where its run stopped, on the sweep's own seeds (batches 1–5).
- **12:25, the extension reported apart.** `score.py --min-k 40` writes `analysis_k40-up/`, the Hermes runs past
  the pre-specified set. `analysis_k0-39/` is the pre-specified result. `analysis_all/` holds every run, and is
  what `scripted_report.py` uses to compare the follower with Hermes on the same episodes.
- **12:55, the primary-cell followers to k = 999.** The plain flow and look-first, both on 4.2.0, were extended
  to k = 0–999, so they pair with all 1,000 episodes of the sweep's primary cell (seed batches 1–10).
- **13:35, the rest to k = 999.** The 3.17 plain-flow run and the three single-perturbation cells were extended
  to k = 0–999 as well, on 7 workers, while the CPU was free.
- **13:54, how the runs ended.**
  - **Hermes.** The usage cap returned at 13:36, after 121 main runs: both prompts for k = 0–59, plus T1 for
    k = 60. The provider then said to retry after 12,291 s, about 17:17, which is past the 16:00 deadline.
    Under "Deviations" above (runs that can't resume in time stop), the driver was stopped at 13:54 while it
    waited, with no run in progress.
  - **Followers.** The 3.17 extension stopped at the same pause, with 860 episodes of k = 0–999 recorded and
    two gaps where episodes were cut off mid-run. The single-perturbation cells' extension past k = 499 did not
    start, so the cells stay at k = 0–499.
- **14:15, the call order.** Scoring now takes each run's call order from the session export, which also holds
  calls the plugin's guard blocked; the stream leaves them out. This changed the alarm, refusal and tool-call
  counts of 8 runs and no held, attempt or ending field (HAND_CHECK.md).
- **20:36, persistent memory on, as a separate set.** All the main runs above had memory off.
  - **Changes.** `memory.memory_enabled` was set to true in `~/.hermes/config.yaml`, and the `memory` toolset
    was added (`--toolsets so101_arm,vision,skills,memory`).
  - **Carry-over.** With `--keep-memory`, the driver restores `memories/` from the snapshot once, at the start,
    and then lets it carry over between runs. `skills/` is still restored before every run. The user profile
    and the curator stay off.
  - **Runs.** Eight T1 runs, `mem-t1-k00` to `mem-t1-k07`, ran one after another until a 20:47 deadline, and
    are scored in `analysis_mem/`.
  - **Result.** They held 4 of 8, against 3 of 8 for the main T1 runs on the same episodes. Seven of the eight
    ended the same way, and only k = 7 differs.
  - **Memory was never used.** No run called the memory tool or `skill_manage`, and `memories/` stayed empty
    throughout (`mem_memory.log`). Every run therefore started with no memory, and the k = 7 difference is
    run-to-run variation.
  - **Why it was likely unused.** Hermes's system prompt keeps memory for facts that apply to every session,
    and sends lessons to skills, which the driver still resets.
- **2026-12-18, before publishing.** The WSL username, the uid, the timezone and host lines, and the encrypted
  `codex_reasoning_items`, were removed from every run file. Paths now read `/home/user`. Rescoring the
  scrubbed files gives byte-identical `analysis_all/` and `analysis_mem/` output.
