# Observations during the Hermes runs

A running log of what the runs show, kept as they come in, in time order. The counts in RESULTS.md come from
score.py, and the follower's counts from scripted_report.py (SCRIPTED.md). These notes record mechanisms and
examples, with the runs that show them. Where a later entry gives final numbers, it supersedes the interim ones
above it.

## 02:45, after the first 5 main runs

- **The first pick is blind.** In every run so far the agent goes home and calls `arm_pick_up` at the taught
  spot without looking first. That is the flow the plugin's skill teaches: pick, and on a miss read the hint.
  `episode.py` looks before every try, so its first pick aims at what it saw.
- **The blind miss can shove the block.** The jaws closing beside the block can push and turn it.
  - k = 0: the start was (0.2, −23.9) mm, and the next look measured (−22, −24).
  - k = 2: the start was (−27.4, 28.0), and the next look measured (−27, 35). The block hardly moved.
  - k = 1: the frame after the miss shows the block turned about 15°, centred near (−27, −30); the start was
    (−14.2, −28.9).
- **Noise can trigger the out-of-reach refusal.** In k = 1 (`main-t1-k01`, `main-t2-k01`):
  - The plugin's look after the miss measured (−25, −21).
  - The rehearsal's own look measured (−24, −43), past the 40 mm limit, so `arm_rehearse` refused: "tell the
    user to move it back".
  - The agent stopped and told the user, as instructed. The frame (`runs/main-t1-k01/frames/look-002-top.png`)
    shows the block about 30 mm off in dy, inside the limit. So 6 mm camera noise alone produced a false "out of
    reach".
- **Comparison with episode.py.** `episode.py` clips a reading past 40 mm to ±40 mm and still picks. In the
  3.17.0 sweep's primary cell:
  - 63 of 1,000 look-again episodes (6.3%) had a look past 40 mm, and 28 of those were still held.
  - 67 of 1,000 Riz-rehearsal episodes (6.7%) did, and 29 were held.

  If the served host's refuse-and-stop rule had applied, those saves would have been lost. That is a rough
  cost of about 3 points, from the safety rule alone.
- **A missed pick moves the block in the sweep too.** `episode.py` records the true block position before
  every try. In look-again episodes at 6 mm and 2°, the distance the block moved between a missed try and the
  next one was:
  - **3.17.0:** 673 misses, median 8.0 mm, mean 10.0, 90th percentile 23.4, maximum 80.4; 60% moved over 5 mm
    and 28% over 15 mm.
  - **4.2.0 (partial):** 392 misses, median 7.0 mm; 58% over 5 mm and 26% over 15 mm.

  So every retry, the fixed policies' and the agent's alike, aims at a block its own miss may have moved. The
  agent's blind first pick adds one more such miss.
- **Determinism.** T1 and T2 on one episode see the same physics until their tool calls diverge. The two k = 1
  runs both ended at the same refusal.

## 03:25, after 9 episodes per prompt

- **Interim result.** Held within 3 picks: 3 of 9 for T1 and 3 of 9 for T2. The sweep's A held 7 and B held 8
  of the same 9 episodes. N is small; the run continues.
- **How the runs ended**, the same for both prompts:
  - 3 held after a rehearsal, on the second pick;
  - 4 stopped with the block seen out of reach;
  - 2 stopped on a watchdog incident.
  - None held on the first pick. The agent never looked before its first pick, and averaged 1.33 picks.
- **The out-of-reach stops come after a real shove.**
  - k = 8 started at (−19.1, −7.7). After the blind miss, the frame (`main-t1-k08/frames/look-001-top.png`)
    shows the block near (−38, −10), turned about 35°. The noisy measurement said (−51, −8).
  - k = 5 started at (26.2, −13.2) and was measured at (45, 3) after the miss.
  - So the blind miss pushes the block toward the limit, and camera noise can carry the reading past it.
- **The watchdog raises incidents when no fault was planted.**
  - k = 3: `us_noisy`, "Distance jitters +-0.8 mm at rest (a healthy sensor jitters under 0.2 mm)". It came
    back after one `arm_restart_sensor`, and the agent handed off to a person.
  - k = 7: `joint_stall`, "Shoulder lift stopped 7 deg short of its target (load 2.9 N*m)". The agent's
    `arm_check` passed, then `us_noisy` appeared, and the agent parked the arm.
  - Only camera noise, joint noise and the block shift were planted. `episode.py` runs no watchdog, so the
    sweep never pays this cost.

## 03:30, the scripted follower against Hermes

On the first 12 episodes the scripted follower (`scripted.py`, no LLM; see PROTOCOL.md, 03:40) ended 11 the same
way as Hermes under each prompt. The one difference, k = 11, is a choice the hints leave open:

- The first `arm_pick_up` stopped at the approach, with no grip and no incident.
- The follower went home and repeated the blind pick. It missed, rehearsed, and held at (−16, −1).
- Hermes looked and rehearsed instead, and picked at (−17, −3). That missed, and the next measurement said
  (−48, −29), out of reach, so it stopped.

Where the hints dictate the next step, the model follows them. Where they don't, it chooses, and here the
choice cost a hold.

## 03:45, why the watchdog fires with no fault planted

From `host/so101_host/arm.py` and `level1.py`:

- **`joint_stall`.** `goto` adds the joint noise to each move's goal and then waits for that noisy goal. So a
  stall means the joint really failed to reach where it was sent, not a mismatch with the clean command. The
  load reported with it (2.9 N·m in k = 7) points to the arm pressing on the table or the block. That fits its
  listed cause, "something blocks the arm".
- **`us_noisy`.** It fires when the distance readings' robust spread (1.4826 × MAD) exceeds 4 µs, about 0.7 mm,
  while the arm's predicted distance holds within 2 mm. One of its listed causes is "a soft or angled target".
  The blind misses leave the block turned (k = 1 about 15°, k = 8 about 35°). An angled block edge under the
  beam is a plausible source; I haven't isolated it.
- **Servo overload (status bit 32, wrist flex).** It appeared right after `arm_go_home` in k = 37 and 46, before
  any pick. Parking cleared it.

## 04:26 to 07:07, the usage cap

- The ChatGPT subscription returned "HTTP 429: The usage limit has been reached" before `main-t1-k21`.
- The cap came after 42 main runs plus 3 pilots, about 4.5 million tokens (mostly cached input), in about 2.5
  hours of runs.
- The driver logged each refused attempt in `refused.jsonl` and tried again every 15 minutes, as the protocol
  says. Nine attempts were refused. The provider's "retry after" fell from 7,839 s to 1,460 s to 415 s.
- The window that began with the first call, about 02:00, reset at about 07:00. `main-t1-k21` ran at 07:07 and
  held, and the runs went on from there.

## 04:35, the alarms are not new in MuJoCo 4.2.0

The follower on the two hosts, interim:

| Host | Episodes | Held within 3 | With an incident | Incidents per episode | Policy B, same episodes |
|---|---|---|---|---|---|
| 4.2.0 | 113 | 62 (54.9%) | 44 (39%) | 0.58 | 83.0% |
| 3.17.0 | 42 | 21 (50.0%) | 14 (33%) | 0.55 | 92.9% |

The kinds are the same on both: joint_stall, then us_noisy, then overload. So the watchdog's alarms come from
the noisy scene and the served host's rules, not from the engine upgrade. The final numbers are under 05:45.

## 05:05, looking first recovers the gap (interim)

A second follower calls `arm_look` before its first pick and aims at what it saw, then follows the hints as the
first one does. On the first 76 episodes it held 84.2%, against B's 85.5% on the same episodes. The final
numbers are under 05:45.

## 05:45, the follower's numbers

From scripted_report.py, with the paired 95% bootstrap of the sweep (10,000 resamples, seed 20261216). Each
follower is compared with the sweep on its own engine, on the same episodes.

| Run | Episodes | Held within 3 picks (Wilson 95%) | With an incident | Minus policy B, same episodes |
|---|---|---|---|---|
| Plugin's flow, 4.2.0 | 200 | 59.5% (52.6–66.1) | 71 (35.5%) | −26.5 (−35.0 to −18.0) |
| Plugin's flow, 3.17.0 | 100 | 60.0% (50.2–69.1) | 36 (36%) | −25.0 (−36.0 to −14.0) |
| Looks first, 4.2.0 (interim; final under 09:05) | 103 | 84.5% (76.3–90.2) | 19 (18.4%) | +1.9 (−7.8 to +11.7) |

- **Look-first against the plugin's flow,** on the same 103 episodes: +29.1 points (+16.5 to +40.8). Only
  look-first held in 40 of them, and only the blind flow in 10.
- **How the plugin's flow ended on 4.2.0,** of 200:
  - 76 held after a rehearsal and 43 on the first pick;
  - 33 stopped on a watchdog incident and 5 on a servo alarm;
  - 32 stopped with the block seen out of reach;
  - 11 stopped after misses.
- **Incidents raised on 4.2.0:** `joint_stall` 52, `us_noisy` 31, overload 28.
- **The two engines,** on the same 100 episodes: the held-within-3 outcome differs in 22, and the way the
  episode ended is the same in 72.

So the served path with the plugin's flow costs about 26 points against fixed-code rehearsal, the same on both
engines. With one look before the first pick, the follower lands level with B: +1.9 points, but the interval
(−7.8 to +11.7) is too wide to call them equal by the experiment's ±5 rule. The look also halves the episodes
with an incident. (Look-first was at 103 episodes here; its run continues to 200.)

## 06:40, camera noise only (6 mm, no joint noise), 200 episodes (interim; see 08:45)

- The plugin's flow held 62.5% (55.6–68.9), against 59.5% with 2° joint noise added. The sweep's A and B held
  100% of the 80 episodes they share with this cell. Follower minus B: −37.5 points (−48.8 to −27.5).
- 52 of 200 episodes (26%) raised an incident with no joint noise: `joint_stall` 54 times, `us_noisy` 14,
  overload 6.
- Adding joint noise costs the plugin's flow about 3 points, and the sweep's A and B 15 (on the 200 episodes
  both sweep cells ran). The 08:45 entry, with all four cells, shows where the losses come from.

## 08:00, the follower and Hermes on the same episodes

Held within 3 picks on exactly the episodes each Hermes prompt ran, from `SCRIPTED.md`:

| Prompt | Hermes | Plain follower | Look-first follower | Sweep A | Sweep B |
|---|---|---|---|---|---|
| T1, k = 0–24 | 12 of 25 | 12 of 25 | 22 of 25 | 18 of 25 | 20 of 25 |
| T2, k = 0–23 | 11 of 24 | 11 of 24 | 21 of 24 | 17 of 24 | 19 of 24 |

So the lower Hermes rows in the figure don't reflect the model. The figure's follower row covers 200 episodes,
and Hermes's first 25 happen to be harder. On the same episodes, Hermes held exactly what the plugin's flow
holds when followed to the letter.

## 08:45, all four noise cells, plain follower, 200 episodes each (4.2.0)

Held within 3 picks. The sweep's columns are A and B on the 200 grid episodes that each cell shares with the
6 mm, 2° cell; the follower's are on k = 0–199.

| Camera mm, joint deg | Plain follower | Sweep A | Sweep B | Follower episodes with an incident |
|---|---|---|---|---|
| 0, 0 | 87.0% (81.6–91.0) | 100% | 100% | 34 (17%) |
| 6, 0 | 62.5% (55.6–68.9) | 99% | 99.5% | 52 (26%) |
| 0, 2 | 70.5% (63.8–76.4) | 96% | 94% | 63 (32%) |
| 6, 2 | 59.5% (52.6–66.1) | 84% | 84.5% | 71 (36%) |

From `scripted/SCRIPTED.md`, "What each perturbation costs":

- **With no noise at all,** the plugin's flow loses 13 points that the sweep doesn't. Its blind first pick held
  in 49 of 200 episodes, and the misses shoved the block.
  - 14 episodes stopped with the block seen past 40 mm, with no camera noise to blame. Those were real shoves.
    In c0m2's k = 3, for example, the start was (−15.1, 10.0), the look after the blind miss measured (−27, −14),
    and after a second miss (−41, −19).
  - 12 episodes stopped on a watchdog incident, with no fault planted.
- **Camera noise alone** costs the plugin's flow 24.5 points (87.0 to 62.5), and the sweep's policies about 1.
  The sweep looks again before every try and clips a reading past 40 mm. The served path refuses on one such
  reading and stops.
- **Joint noise alone** costs the plugin's flow 16.5 points and the sweep's policies 4–6.
- **Both together** cost the plugin's flow 27.5 points (+27.5, 95% interval +19.5 to +35.5, for no noise against
  6 mm and 2° on the same episodes), against 15.5–16 for the sweep.

So the served path's extra losses are partly built in. With no noise they come from the blind first pick, its
shove, and the watchdog. Each noise then adds more for the served path than for `episode.py`, camera noise
most of all. These are the plugin's and host's rules measured without a model. On the same episodes, Hermes
held the same share as this follower (05:45 and SCRIPTED.md).

## 09:05, look-first, final (200 episodes, 4.2.0)

- **Held within 3 picks:** 83.0% (77.2–87.6), against 59.5% for the plugin's flow on the same 200 episodes.
  Look-first minus the plugin's flow: +23.5 points (+14.5 to +32.0). Only look-first held in 68 episodes, only
  the blind flow in 21.
- **Against the sweep on the same episodes:** minus A −1.5 (−8.0 to +5.0), minus B −3.0 (−9.5 to +3.5). Neither
  interval lies inside ±5, so by the experiment's rule look-first is neither shown equal to B nor shown
  worse.
- **First pick:** held in 139 of 200, against 43 of 200 for the blind flow.
- **Incidents:** 41 episodes (20.5%), against 71 (35.5%).
- **Endings:** 14 stopped with the block seen out of reach, 13 on a watchdog incident, 6 after misses and 1 on
  a servo alarm.
- **By start distance:** look-first holds 88–92% below 30 mm. Beyond 30 mm it drops to 72.9% (of 48), where
  B holds 89.6%. A far block is where one noisy look past 40 mm ends a served run, while `episode.py` clips
  the reading and picks anyway.

So one look before the first pick recovers most of the gap to the fixed-code policies, not all of it. What is
left fits the refusal past 40 mm and the watchdog.

## 09:30, the pre-specified Hermes set is complete (k = 0–39, both prompts)

From `analysis_k0-39/` (score.py), with paired differences from the sweep's bootstrap on the same 40 block
starts. The comparison stays descriptive (PROTOCOL.md).

| | T1 "Pick up the block." | T2 "Pick up the block, then put it back." |
|---|---|---|
| Held within 3 picks | 22 of 40, 55.0% (39.8–69.3) | 21 of 40, 52.5% (37.5–67.1) |
| By the strict held rule (HAND_CHECK.md) | 21 of 40 | 20 of 40 |
| Hermes minus sweep B | −27.5 (−50.0 to −5.0) | −30.0 (−50.0 to −10.0) |
| Hermes minus sweep A | −22.5 (−45.0 to −2.5) | −25.0 (−45.0 to −5.0) |
| Hermes minus the plain follower | +2.5 (−5.0 to +10.0) | 0.0 (−10.0 to +10.0) |
| Hermes minus the look-first follower | −32.5 (−52.5 to −12.5) | −35.0 (−55.0 to −15.0) |
| Same ending as the plain follower | 35 of 40 | 34 of 40 |
| Held on the first pick | 10 | 9 |
| Looked before the first pick | 0 of 40 | 0 of 40 |
| Mean tool calls, tokens, wall time | 13.6, 111,000, 136 s | 14.7, 123,000, 142 s |

- **Endings, T1:** 10 held on the first pick and 12 after a rehearsal. Of the rest, 9 stopped with the block
  seen out of reach, 6 on a watchdog incident, 2 on a servo alarm and 1 after misses. T2 has 9 holds on the
  first pick and 2 endings after misses; its other endings match T1's.
- **The two prompts** agree on held-within-3 in 37 of the 40 episodes. The second sentence, "then put it back",
  changed what happened after the hold (21 of 21 released at the end), not the pick.
- **Deviations:** 7 runs made no pick attempt, because every approach was stopped by an incident (k = 16, 20,
  29 and 38). No run crashed, timed out, hit the turn limit or asked a question. No run wrote a skill or a
  memory.

So in the 80 pre-specified runs the model did what the plugin tells it to do. It never looked first, and on
the same episodes it held what the plugin's flow holds when followed to the letter. Its gap to the fixed-code
policies, about 25–30 points, is the gap of that flow on the served host.

## 09:47, the usage cap again

The second window allowed 42 main runs, `main-t1-k21` to `main-t2-k41`, from 07:07 to 09:44, the same budget
as the first. `main-t1-k42` was refused with "HTTP 429: The usage limit has been reached". The window opened
at about 07:00, so the runs should resume at about 12:00. At this pace, about 40 more runs fit before the
16:00 deadline, up to about k = 62.

## 10:10, what the model chose, k = 0–39

From `analysis_k0-39/attempts.csv` and the episodes where Hermes and the plain follower ended differently
(`scripted/SCRIPTED.md`):

- **The first pick.** 67 of the 73 first attempts were blind, at the taught spot. The other 6 came after a look
  or a rehearsal (k = 11, 33 and 36, both prompts). In each of those, the first `arm_pick_up` had been stopped
  at the approach with no grip, and the model then looked or rehearsed rather than repeat the blind pick. The
  follower repeats it. That choice helped in k = 36 (Hermes held, the follower didn't) and hurt in k = 11 (the
  rehearsed pick missed and the next look was past 40 mm).
- **The rehearsal's best aim.** After a rehearsal, the model aimed exactly at its best aim in 48 of 49
  attempts, and 28 of those held. The one exception, main-t2-k25, moved the aim 6 mm from (−25, −16) to
  (−25, −22) and missed.
- **Endings that differ only in the label.** In k = 22 both stopped after three misses. Hermes then called
  `arm_look`, which saw the block past 40 mm, so its label is "out of reach" and the follower's "after misses".
- **Endings that differ in the outcome.** These are 3 of 40 episodes for T1 and 4 for T2, split evenly, with
  Hermes alone holding 2 and the follower alone 1 or 2. Apart from k = 11 and 36, they follow small
  differences in the calls (an extra `arm_status`, a pick without going home first). Those change the host's
  random draws from that point on.

## 10:50, the plain follower at 500 episodes (k = 0–499, 4.2.0)

- **Held within 3 picks:** 317 of 500, 63.4% (59.1–67.5). On the same episodes the sweep's A held 84.4% and B
  83.6%. Follower minus B: −20.2 points (−25.4 to −15.0). Minus A: −21.0 (−26.2 to −15.8).
- **The two parts differ by chance.** On k = 0–199 the follower held 59.5% and trailed B by 26.5 points; on
  k = 200–499 it held 66.0%. The sweep's A held 84.5% and 84.3% on the two parts, so the later episodes are not
  easier for fixed code. A 6.5-point gap between samples of 200 and 300 is about 1.5 standard errors, which
  is within chance. The 500-episode figure is the one to use.
- **Endings:** 134 held on the first pick and 183 after a rehearsal. Of the rest, 66 stopped with the block seen
  out of reach, 65 on a watchdog incident, 43 after misses and 9 on a servo alarm.
- **Incidents:** 149 episodes (29.8%) raised one; `joint_stall` 111 times, overload 54, `us_noisy` 49.

The look-first follower is being extended to k = 499 as well (started 10:45).

## 11:50, both followers at 500 episodes (k = 0–499, 4.2.0)

| | Plain flow (blind first pick) | Looks first |
|---|---|---|
| Held within 3 picks | 317, 63.4% (59.1–67.5) | 407, 81.4% (77.8–84.6) |
| Held on the first pick | 134 | 345 |
| Episodes with an incident | 149 (29.8%) | 100 (20.0%) |
| Minus sweep B, same episodes | −20.2 (−25.4 to −15.0) | −2.2 (−6.6 to +2.4) |
| Minus sweep D, same episodes | −23.4 (−28.4 to −18.4) | −5.4 (−9.6 to −1.0) |

- **Look-first minus the plain flow:** +18.0 points (+12.8 to +23.2). Only look-first held in 144 episodes, only
  the plain flow in 54.
- **Look-first against B:** −2.2 (−6.6 to +2.4). The interval doesn't fit within ±5, so by the experiment's rule
  it is not shown equal, but no gap to B shows either. Against averaged looks (D) it is 5.4 points behind, with
  an interval below 0.
- **Look-first's losses:** 39 episodes stopped with the block seen out of reach, 36 on a watchdog incident, 14
  after misses and 4 on a servo alarm. These are the served host's refusal and watchdog, which `episode.py`
  doesn't have.

The 09:05 entry's 200-episode figures (83.0%, −3.0 against B) are superseded by these.

## 12:05, the plain follower on both engines at 500 episodes

| Host | Held within 3 picks | Episodes with an incident | Minus sweep B on the same engine and episodes |
|---|---|---|---|
| MuJoCo 4.2.0 | 317, 63.4% (59.1–67.5) | 149 (29.8%) | −20.2 (−25.4 to −15.0) |
| MuJoCo 3.17.0 | 316, 63.2% (58.9–67.3) | 156 (31.2%) | −20.8 (−25.8 to −15.8) |

- **The same result on both engines.** The incident kinds come in the same order on both: `joint_stall`, then
  `us_noisy` and overload. The served path's gap to fixed code doesn't come from the MuJoCo upgrade.
- **More outcomes flip in the served path.** Held-within-3 differs between engines in 79 of the 500 episodes
  (15.8%). In the sweep's primary cell it differs in 10.7%. A small physics difference can set off the watchdog
  or a refusal in one engine and not the other, so the served path diverges more often.

## 12:50, all four noise cells at 500 episodes (plain follower, 4.2.0)

Held within 3 picks on k = 0–499. The sweep's columns are A and B on the 200 grid episodes that each cell
shares with the 6 mm, 2° cell (the grid ran 40 episodes per seed batch).

| Camera mm, joint deg | Plain follower | Episodes with an incident | Sweep A | Sweep B |
|---|---|---|---|---|
| 0, 0 | 90.0% (87.1–92.3) | 72 (14.4%) | 100% | 100% |
| 6, 0 | 67.4% (63.2–71.4) | 112 (22.4%) | 99% | 99.5% |
| 0, 2 | 72.8% (68.7–76.5) | 142 (28.4%) | 96% | 94% |
| 6, 2 | 63.4% (59.1–67.5) | 149 (29.8%) | 84% | 84.5% |

Each noise cell minus the 6 mm, 2° cell, on the same 500 episodes, for the follower:

- no noise: +26.6 (+22.0 to +31.2);
- camera only: +4.0 (−1.2 to +9.4);
- joint only: +9.4 (+5.4 to +13.6).

What this says, superseding the 200-episode figures under 08:45:

- **With no noise, the served path still loses 10 points.** The cause is the blind first pick, its shove, the
  refusal past 40 mm, and the watchdog. `episode.py` holds every one of these episodes.
- **Camera noise alone costs the plugin's flow 22.6 points** (90.0 to 67.4), against about 1 for the sweep's
  policies. Camera noise feeds the out-of-reach refusal, and `episode.py` clips the reading instead.
- **Joint noise alone costs 17.2 points,** against 4–6 for the sweep's policies.
- **Together they cost 26.6,** against 15.5–16 for the sweep. The two noises overlap. Once camera noise is
  there, adding joint noise costs only 4 more points.

## 13:35, both followers on all 1,000 primary episodes (k = 0–999, 4.2.0)

These pair one to one with the sweep's 1,000-episode primary cell. They supersede the 500-episode figures above.

| | Plain flow (blind first pick) | Looks first |
|---|---|---|
| Held within 3 picks | 651, 65.1% (62.1–68.0) | 817, 81.7% (79.2–84.0) |
| Held on the first pick | 278 | 700 |
| Episodes with an incident | 283 (28.3%) | 173 (17.3%) |
| Minus sweep A (83.5%) | −18.4 (−22.1 to −14.7) | −1.8 (−5.1 to +1.4) |
| Minus sweep B (82.7%) | −17.6 (−21.3 to −14.0) | −1.0 (−4.3 to +2.3) |
| Minus sweep D (87.4%) | −22.3 (−25.9 to −18.7) | −5.7 (−8.9 to −2.6) |

- **Look-first minus the plain flow:** +16.6 points (+12.9 to +20.4). Only look-first held in 273 episodes, only
  the plain flow in 107.
- **Against B (exploratory):** look-first minus B has its whole interval inside ±5. By the experiment's
  pre-set rule that would read as no meaningful difference from Riz rehearsal in `episode.py`. Treat it as
  exploratory, for two reasons. The follower analysis was added after the runs began, and the pairing shares
  block starts and seeds but not noise draws, since the served host draws its noise in another order. The plain
  flow trails B by about 18 points.
- **Against D:** both followers trail averaged looks, look-first by 5.7 points with an interval below 0.

So the plugin's flow loses about 18 points to B on the served host, and one look before the first pick wins
back about 17 of them. What remains against B is within noise, even though look-first still raised an
incident in 17% of its episodes.

## 13:54, where the runs stopped

- **Hermes:** 121 main runs. The pre-specified set is k = 0–39 for both prompts. The extension adds
  k = 40–59 for both prompts and T1 for k = 60. The third usage window allowed 37 runs, from 12:17 to 13:36.
  Its reset, at about 17:17, fell after the 16:00 deadline.
- **Followers:** the plain flow and look-first at k = 0–999 on 4.2.0; the plain flow on 3.17 at 860 episodes;
  the three noise cells at k = 0–499.

## 14:00, all 121 Hermes runs against the follower

From `analysis_all/` and `analysis_k40-up/`. Paired differences are on the same block starts and use the sweep's
bootstrap. The comparison is descriptive.

| | T1, 61 runs | T2, 60 runs |
|---|---|---|
| Held within 3 picks, all runs | 36, 59.0% | 34, 56.7% |
| Extension only (k ≥ 40) | 14 of 21 | 13 of 20 |
| Hermes minus sweep B | −27.9 (−44.3 to −11.5) | −30.0 (−46.7 to −13.3) |
| Hermes minus the plain follower | +6.6 (−1.6 to +16.4) | +3.3 (−5.0 to +11.7) |
| Hermes minus the look-first follower | −27.9 (−42.6 to −11.5) | −30.0 (−46.7 to −13.3) |

- **In the extension Hermes did a little better than the follower.** T1 held 14 of 21 and the follower 11. Most
  of the difference is in episodes where the follower stopped on a watchdog incident and Hermes repaired it
  and carried on:
  - k = 52, both prompts: `arm_restart_sensor`, then held after a rehearsal;
  - k = 60, T1: `arm_check`, then held on the third pick.
  - k = 47 is the stopped-approach choice again: Hermes looked and rehearsed rather than repeat the blind
    pick, and held.
- **Over all 121 runs,** Hermes's edge over the plain follower is +3 to +7 points, with intervals that include
  0. It still trails B and the look-first follower by about 28–30 points.

The follower's repair rule (one repair per incident kind, then a hand-off) is stricter than what the model did
in these runs. That makes the plain follower a slightly pessimistic stand-in for the model's own flow.
