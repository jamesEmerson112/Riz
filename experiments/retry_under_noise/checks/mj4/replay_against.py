"""Replays stored episodes under the installed MuJoCo and compares each to its stored record.

Usage: python replay_against.py <experiment_dir> <results_jsonl> <out_json>

Every record in results_jsonl that has no error is replayed. Replaying records written by the same MuJoCo
version checks determinism; replaying records written by another version measures how far the versions drift.
"""
import json
import sys
import time

exp, results_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, exp)
import mujoco   # noqa: E402
import plan     # noqa: E402,F401
import episode  # noqa: E402

TIMING = ("cpu_s", "wall_s", "part", "s")   # timings, plus the bookkeeping run.py adds

stored = []
for line in open(results_path, encoding="utf-8"):
    try:
        r = json.loads(line)
    except json.JSONDecodeError:
        continue
    if "error" not in r:
        stored.append(r)

report = {"mujoco": mujoco.__version__, "results": results_path, "episodes": 0, "match": 0,
          "held_same": 0, "mismatch": [], "copies": 0, "copies_unstable": 0, "main_unstable": 0}
t0 = time.time()
for s in stored:
    r = episode.run_episode(s["cond"], s["eseed"])
    a = {x: v for x, v in r.items() if x not in TIMING}
    b = {x: v for x, v in s.items() if x not in TIMING}
    same = json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    report["episodes"] += 1
    report["match"] += same
    report["held_same"] += r["held"] == s["held"]
    if not same:
        fields = sorted(x for x in set(a) | set(b)
                        if json.dumps(a.get(x), sort_keys=True) != json.dumps(b.get(x), sort_keys=True))
        report["mismatch"].append([plan.key(s["cond"], s["eseed"]), fields, s["held"], r["held"]])
    report["copies"] += sum(x["copies"] for x in r["rehearsals"])
    report["copies_unstable"] += sum(x["unstable"] for x in r["rehearsals"])
    report["main_unstable"] += r["main_unstable"]
report["wall_s"] = round(time.time() - t0)
open(out_path, "w", encoding="utf-8").write(json.dumps(report, indent=1))
print(json.dumps({k: v for k, v in report.items() if k != "mismatch"}), len(report["mismatch"]))
