# Hand check of the scorer against transcripts

Each run below was read from its `session.jsonl`: every arm tool result in order, with `grasp.holding` taken
from the lift step. That reading is compared with score.py's row. Runs are listed in the order they were
checked.

| Run | What the transcript shows | score.py | Agrees |
|---|---|---|---|
| main-t1-k00 | Blind pick missed at the grip, measured (−22, −24). Release, rehearse (best −25, −21), pick at the best aim; the lift holds. | held after a rehearsal, 2 picks, first hold on pick 2 | yes |
| main-t1-k01 | Blind pick missed, measured (−25, −21). Release; the rehearsal refused (seen at (−24, −43), past 40 mm). Stopped. | stopped: block seen out of reach, 1 pick | yes |
| main-t1-k03 | Blind pick missed. Rehearse, pick at (−38, −8): the approach was stopped by `us_noisy`. Restart sensor, pick again: `us_noisy` again. Handed off. | stopped: watchdog incident, 1 pick | yes |
| main-t1-k07 | Blind pick missed. Rehearse, pick at (−36, 32): `joint_stall`. Check, pick again: `us_noisy`. Restart sensor, park, stop. | stopped: watchdog incident, 1 pick | yes |
| main-t2-k04 | Blind pick missed. Release, rehearse, pick held (the lift holds). Release, home. | held after a rehearsal, 2 picks, released at end | yes |
| main-t2-k05 | Blind pick missed, measured 45 mm forward. Release, home, stopped. | stopped: block seen out of reach, 1 pick | yes, after a fix (below) |
| main-t1-k21 | The first `arm_pick_up` stopped at the approach on a `joint_stall`, with no grip. `arm_check` verified and resolved it. Home, blind pick at the taught spot: the lift holds. | held on the first pick, 1 pick | yes: a pick stopped before the grip is not an attempt |
| main-t1-k22 | Blind pick missed at the grip, measured (24, −15). Rehearse, pick at (32, −20): it gripped, then slipped at the lift. Rehearse, pick at (35, −14): missed, with "3 missed picks in a row: stop retrying". `arm_look` then saw (54, −20), unreachable. Stopped. | stopped: block seen out of reach, 3 picks, not held | yes on held and picks. The label takes the last cause, the out-of-reach look, though the stop hint came first. |
| main-t2-k23 | Blind pick missed, measured (21, 2); the start was (14.7, 24.7). Release, rehearse (best 7, −9). `arm_go_home` refused on a wrist-flex overload; park, status clear, home. Pick at (7, −9): the lift holds. Release, home. | held after a rehearsal, 2 picks, released at end | yes |
| main-t1-k24 | Blind pick at the taught spot; the start was (1.2, 20.3). The lift holds. | held on the first pick, 1 pick | yes |
| main-t1-k31 | Blind pick missed, measured (−6, 25). Rehearse, pick at the best aim (−12, 3): missed, measured (−12, 2). Rehearse again, pick at the best aim (−18, 13): the lift holds. | held after a rehearsal, 3 picks, first hold on pick 3 | yes |
| main-t2-k25 | The first `arm_pick_up` stopped at the approach on a `joint_stall`; `arm_check` verified it. Blind pick missed, measured (−30, −12). Rehearse (best −25, −16); a pick there without going home first was stopped at the approach ("the arm is parked"), with no grip. Home, pick at (−25, −22), the agent's own change of aim: missed. Park, stop, "two corrected attempts failed". | first: stopped: watchdog incident, 2 picks; now: stopped after misses, 2 picks | yes on held and picks. The label was wrong and is fixed (below). |
| main-t1-k09 | Blind pick missed, measured (−32, −3). Rehearse, pick at the best aim (−40, −8): it gripped, and the lift stopped 2° short on a wrist-flex `joint_stall` with the block in the jaws (`holding: true`). The watchdog parked the arm, torque off, and the block dropped. `arm_check` verified. Pick again at (−40, −8): missed, "stop retrying". | held after a rehearsal, 3 picks, first hold on pick 2 | yes by the protocol's rule (below) |

## Fixes the check led to

- **The "released at end" flag.** main-t2-k05 never held the block, but the scorer marked it "released at end",
  because its last release opened an empty gripper. The flag now requires a hold before the release.
- **Stops before any grip (08:50).** In main-t2-k16, main-t1-k20 and main-t2-k20, every `arm_pick_up` was
  stopped at the approach by a watchdog incident or a servo overload, so no grip happened. The scorer labelled
  them "no attempt". The follower labels the same ending by its cause. The scorer now keeps the last cause for a
  run with no attempt: k16 is "stopped: watchdog incident", and both k20 runs "stopped: servo alarm". The
  "no pick attempt" deviation is still recorded. Held counts don't change.
- **A cause the run went past (09:20).** In main-t2-k25 the only incident came before any grip, and `arm_check`
  resolved it. The agent then made two more picks and stopped after they missed. The scorer kept the
  incident as the ending. It now drops an earlier cause when the run goes on to a new grip, so only a cause
  raised by that pick or after it can be the ending. This changed one label, main-t2-k25, to "stopped after
  misses". No held count changed.

## An edge case of the held rule

The protocol scores a pick as held when `grasp.holding` is true after the lift step, the rule `episode.py`
uses. On the served host the watchdog can stop a lift partway with the block in the jaws, park the arm and
drop it, as in main-t1-k09. `episode.py` runs no watchdog, so there the lift would have finished. The
protocol's rule counts such a pick as held. A stricter rule, the lift arrived and the gripper holds, counts
it as missed. The difference is small:

- **Hermes, k = 0–39:** main-t1-k09 and main-t2-k09. T1 is 22 of 40 by the protocol and 21 by the strict rule;
  T2 is 21 and 20.
- **The follower:** at most 2 episodes in 200 per run.

The results use the protocol's rule.
- **Calls the guard blocked (14:15).** The stream output leaves out a call that the plugin's guard blocked,
  but the session export has it. 8 of the 121 main runs had one such call, all servo-overload blocks:
  main-t1-k23, main-t1-k37, main-t1-k46, main-t1-k49, main-t2-k23, main-t2-k37, main-t2-k46 and main-t2-k49.
  The scorer now takes the call order from the session export when the export holds every call the stream
  has. In those 8 runs this adds the blocked call: one more servo-alarm message, sometimes one more refused
  call, and one more tool call. No held count, attempt count or ending changed.
