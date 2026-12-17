"""Replays stored episodes with the widened instability counter and compares them to the stored records.

Usage: python replay.py <experiment_dir> <which> <out_json>
which: "wrong_world" (friction and assume variants, 8 mm and 2.5 degrees, seed batch 1, 40 episodes each)
       "primary"     (primary part, policies B and C, seed batch 1, episodes 0 to 39)
"""
import json
import sys
import time

exp = sys.argv[1]
sys.path.insert(0, exp)
import plan     # noqa: E402
import episode  # noqa: E402

which, out_path = sys.argv[2], sys.argv[3]
if which == "wrong_world":
    conds = [plan.condition(8.0, 2.5, **plan.nine(4), **v)
             for v in ({"friction": 0.5}, {"friction": 1.5}, {"assume": 0.5}, {"assume": 2.0})]
    ks = range(40)
else:
    conds = [plan.condition(*plan.PRIMARY, **plan.RIZ), plan.condition(*plan.PRIMARY, **plan.nine(8))]
    ks = range(40)
wanted = {plan.key(c, plan.episode_seed(1, k)) for c in conds for k in ks}

stored = {}
for line in open(f"{exp}/results/results.jsonl", encoding="utf-8"):
    try:
        r = json.loads(line)
    except json.JSONDecodeError:
        continue
    k = plan.key(r["cond"], r["eseed"])
    if k in wanted:
        stored[k] = r

TIMING = ("cpu_s", "wall_s", "part", "s")   # timings, plus the bookkeeping run.py adds
report = {"which": which, "episodes": 0, "missing": 0, "match": 0, "mismatch": [], "copies": 0,
          "copies_unstable": 0, "main_unstable": 0}
t0 = time.time()
for c in conds:
    for k in ks:
        eseed = plan.episode_seed(1, k)
        key = plan.key(c, eseed)
        if key not in stored:
            report["missing"] += 1
            continue
        r = episode.run_episode(c, eseed)
        s = stored[key]
        a = {x: v for x, v in r.items() if x not in TIMING}
        b = {x: v for x, v in s.items() if x not in TIMING}
        same = json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
        report["episodes"] += 1
        report["match"] += same
        if not same:
            report["mismatch"].append([key, sorted(x for x in set(a) | set(b) if json.dumps(a.get(x), sort_keys=True) != json.dumps(b.get(x), sort_keys=True))])
        report["copies"] += sum(x["copies"] for x in r["rehearsals"])
        report["copies_unstable"] += sum(x["unstable"] for x in r["rehearsals"])
        report["main_unstable"] += r["main_unstable"]
report["wall_s"] = round(time.time() - t0)
open(out_path, "w", encoding="utf-8").write(json.dumps(report, indent=1))
print(json.dumps({k: v for k, v in report.items() if k != "mismatch"}), len(report["mismatch"]))
