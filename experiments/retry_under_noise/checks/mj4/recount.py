"""Recounts the primary cell's headline numbers straight from a results.jsonl, without analyze.py or plan.py.

Usage: python recount.py <results.jsonl>

Policies at camera 6 mm and motor 2 degrees, all other fields at their defaults:
A look again, B rehearse cross x3, C rehearse around x8, D average. Prints held/episodes per policy and B - A,
over the episode seeds that all four have.
"""
import json
import sys

WANT = {
    "A": {"policy": "look"},
    "B": {"policy": "rehearse", "aims": "cross", "copies": 3},
    "C": {"policy": "rehearse", "aims": "around", "copies": 8},
    "D": {"policy": "average"},
}
DEFAULTS = {"assume": 1.0, "mass": 1.0, "friction": 1.0}

held = {k: {} for k in WANT}
for line in open(sys.argv[1], encoding="utf-8"):
    try:
        r = json.loads(line)
    except json.JSONDecodeError:
        continue
    c = r["cond"]
    if c.get("cam") != 6.0 or c.get("motor") != 2.0 or "error" in r:
        continue
    if any(c.get(f, d) != d for f, d in DEFAULTS.items()) or c.get("consts"):
        continue
    for name, w in WANT.items():
        if all(c.get(f) == v for f, v in w.items()) and (name not in ("A", "D") or not c.get("aims")):
            held[name].setdefault(r["eseed"], bool(r["held"]))
common = set.intersection(*(set(v) for v in held.values()))
out = {name: [sum(v[s] for s in common), len(common)] for name, v in held.items()}
out["B-A_pts"] = round(100 * (out["B"][0] - out["A"][0]) / len(common), 2) if common else None
out["D-A_pts"] = round(100 * (out["D"][0] - out["A"][0]) / len(common), 2) if common else None
print(json.dumps(out))
