"""Summarizes the scripted follower's runs and sets them beside the sweep and the Hermes runs, episode by episode.

Usage: python scripted_report.py [--runs mj4,mj317] [--hermes results.csv] [--sweep ../results_mj4] [--out scripted]

Writes scripted/SCRIPTED.md, scripted/scripted_summary.json and scripted/per_episode.csv (every decision-maker's
result on each episode of the primary cell, side by side).

APIs: main, load, summary, primary_cell, by_seed, per_episode, by_distance, on_hermes_episodes, cells, agreement, kind, report_md.
"""
import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import analyze  # noqa: E402
import plan  # noqa: E402


def main():
    """
    Description: Loads the follower's runs, the Hermes rows and the sweep, and writes the report.
    Inputs: none
    Outputs: none
    """
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--runs", default="mj4,mj317")
    p.add_argument("--hermes", default=str(HERE / "analysis_all" / "results.csv"))
    p.add_argument("--sweep", default=str(HERE.parent / "results_mj4"))
    p.add_argument("--sweep-old", default=str(HERE.parent / "results"))
    p.add_argument("--out", default=str(HERE / "scripted"))
    a = p.parse_args()
    runs = {n: load(HERE / "scripted" / f"{n}.jsonl") for n in a.runs.split(",")}
    runs = {n: r for n, r in runs.items() if r}
    hermes = {}
    if Path(a.hermes).exists():
        for row in csv.DictReader(open(a.hermes, encoding="utf-8")):
            hermes.setdefault(row["prompt"], {})[int(row["k"])] = row
    sweeps = {"4.2.0": analyze.load(Path(a.sweep) / "results.jsonl")[0],
              "3.17.0": analyze.load(Path(a.sweep_old) / "results.jsonl")[0]}
    s = {"runs": {n: summary(r, sweeps["3.17.0" if n.endswith("317") else "4.2.0"]) for n, r in runs.items()},
         "hermes_agreement": {f"{n} vs Hermes {pr}": agreement(r, h) for n, r in runs.items()
                              if not n.endswith("317") and primary_cell(r) for pr, h in sorted(hermes.items())}}
    if "mj4" in runs and "mj4-look" in runs:
        both = sorted(set(runs["mj4"]) & set(runs["mj4-look"]))
        s["look_first"] = {"episodes": len(both),
                           "look_minus_blind": analyze.paired(by_seed({k: runs["mj4-look"][k] for k in both}),
                                                              by_seed({k: runs["mj4"][k] for k in both})),
                           "look_only_held": sum(runs["mj4-look"][k]["held_within_3"] and not runs["mj4"][k]["held_within_3"]
                                                 for k in both),
                           "blind_only_held": sum(runs["mj4"][k]["held_within_3"] and not runs["mj4-look"][k]["held_within_3"]
                                                  for k in both)}
    if "mj4" in runs and "mj317" in runs:
        both = sorted(set(runs["mj4"]) & set(runs["mj317"]))
        s["versions"] = {"episodes": len(both),
                         "flips": sum(runs["mj4"][k]["held_within_3"] != runs["mj317"][k]["held_within_3"] for k in both),
                         "same_outcome": sum(runs["mj4"][k]["outcome"] == runs["mj317"][k]["outcome"] for k in both)}
    out = Path(a.out)
    out.mkdir(exist_ok=True)
    rows = per_episode(out / "per_episode.csv", runs, hermes, sweeps)
    cols = [c for c in ("sweep_4.2.0_A", "sweep_4.2.0_B", "mj4_held3", "mj4-look_held3", "hermes_t1_held3",
                        "hermes_t2_held3") if rows and c in rows[0]]
    s["by_distance"] = by_distance(rows, cols)
    s["on_hermes_episodes"] = on_hermes_episodes(rows, hermes)
    if "mj4" in runs:
        s["cells"] = cells(runs, sweeps["4.2.0"])
    (out / "scripted_summary.json").write_text(json.dumps(s, indent=1), encoding="utf-8")
    (out / "SCRIPTED.md").write_text(report_md(s), encoding="utf-8")
    for n, v in s["runs"].items():
        print(n, v["episodes"], "episodes; held within 3:", v["held_within_3"], f"({v['held_within_3_pct']}%)")


def load(path):
    """
    Description: The follower's records by episode index.
    Inputs:
    - path: a scripted/<name>.jsonl file.
    Outputs: {k: record}.
    """
    recs = {}
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        recs.setdefault(r["k"], r)
    return recs


def summary(recs, sweep):
    """
    Description: Success, how episodes ended, incidents, and the sweep's A and B on the same episodes.
    Inputs:
    - recs: the follower's records by k.
    - sweep: the sweep's records by condition id, then episode seed.
    Outputs: a dict.
    """
    n = len(recs)
    k3 = sum(r["held_within_3"] for r in recs.values())
    lo, hi = analyze.wilson(k3, n)
    first = next(iter(recs.values()))
    cell = (float(first.get("cam_mm", 6.0)), float(first.get("motor_deg", 2.0)))
    conds = {"A": plan.condition(*cell, **plan.LOOK), "B": plan.condition(*cell, **plan.RIZ),
             "D": plan.condition(*cell, **plan.AVERAGE)}
    same = {}
    for name, cond in conds.items():
        idx = sweep.get(analyze.cid(cond), {})
        got = [idx[r["eseed"]]["held"] for r in recs.values() if r["eseed"] in idx]
        same[name] = {"episodes": len(got), "held": sum(got), "pct": analyze.pct(sum(got), len(got))}
    b = sweep.get(analyze.cid(conds["B"]), {})
    pairs = [(r["held_within_3"], b[r["eseed"]]["held"]) for r in recs.values() if r["eseed"] in b]
    mine = by_seed(recs)
    paired = {name: analyze.paired(mine, sweep.get(analyze.cid(c), {})) for name, c in conds.items()}
    return {"cell": cell, "look_first": bool(first.get("look_first")),
            "episodes": n, "held_within_3": k3, "held_within_3_pct": analyze.pct(k3, n), "wilson": [lo, hi],
            "held_first": sum(r["held_first"] for r in recs.values()),
            "mean_picks": round(sum(r["picks"] for r in recs.values()) / n, 2) if n else None,
            "outcomes": dict(Counter(r["outcome"] for r in recs.values()).most_common()),
            "incident_kinds": dict(Counter(i for r in recs.values() for i in r["incidents"]).most_common()),
            "episodes_with_incident": sum(bool(r["incidents"]) for r in recs.values()),
            "sweep_same_episodes": same, "follower_minus_sweep": paired,
            "vs_B": {"pairs": len(pairs), "follower_only": sum(x and not y for x, y in pairs),
                     "B_only": sum(y and not x for x, y in pairs)}}


def primary_cell(recs):
    """
    Description: Whether a follower run is at the primary noise cell, camera 6 mm and joint 2 degrees, the cell
    Hermes ran.
    Inputs:
    - recs: the follower's records by k.
    Outputs: True or False.
    """
    first = next(iter(recs.values()), None)
    return bool(first) and float(first.get("cam_mm", 6.0)) == 6.0 and float(first.get("motor_deg", 2.0)) == 2.0


def by_seed(recs):
    """
    Description: Follower records keyed by episode seed, with "held" meaning held within 3 picks, the shape
    analyze.paired takes.
    Inputs:
    - recs: the follower's records by k.
    Outputs: {eseed: {"held": bool}}.
    """
    return {r["eseed"]: {"held": r["held_within_3"]} for r in recs.values()}


def per_episode(path, runs, hermes, sweeps):
    """
    Description: One row per episode of the primary cell, with every decision-maker's result side by side: the
    sweep's policies on both engines, each follower run at 6 mm and 2 degrees, and Hermes under each prompt.
    Inputs:
    - path: the CSV to write.
    - runs: follower records by run name, then k.
    - hermes: Hermes rows by prompt, then k.
    - sweeps: sweep records by engine label, then condition id, then episode seed.
    Outputs: none
    """
    primary = [n for n, r in runs.items() if primary_cell(r)]
    ks = sorted(set().union(*(set(runs[n]) for n in primary), *(set(h) for h in hermes.values())))
    rows = []
    for k in ks:
        eseed = 100000 * (1 + k // 100) + k % 100
        start = next((runs[n][k]["start_mm"] for n in primary if k in runs[n]), None)
        row = {"k": k, "eseed": eseed,
               "start_dx": round(start[0], 1) if start else None, "start_dy": round(start[1], 1) if start else None}
        for eng, idx in sweeps.items():
            for name, cond in (("A", analyze.A), ("B", analyze.B), ("C", analyze.C), ("D", analyze.D)):
                r = idx.get(analyze.cid(cond), {}).get(eseed)
                row[f"sweep_{eng}_{name}"] = None if r is None else int(r["held"])
        for n in primary:
            r = runs[n].get(k)
            row[f"{n}_held3"] = None if r is None else int(r["held_within_3"])
            row[f"{n}_outcome"] = None if r is None else r["outcome"]
        for pr, h in sorted(hermes.items()):
            r = h.get(k)
            row[f"hermes_{pr}_held3"] = None if r is None else int(r["held_within_3"] == "True")
            row[f"hermes_{pr}_outcome"] = None if r is None else r["outcome"]
        rows.append(row)
    analyze.write_csv(path, rows)
    return rows


def by_distance(rows, cols, edges=(0, 10, 20, 30, 43)):
    """
    Description: Held-within-3 rates by how far the block started from its taught spot.
    Inputs:
    - rows: per_episode rows.
    - cols: the columns to rate, each 0/1 or None.
    - edges: the distance bins, in mm.
    Outputs: a list of {"bin", "episodes", col: pct, ...}.
    """
    out = []
    for lo, hi in zip(edges, edges[1:]):
        sel = [r for r in rows if r["start_dx"] is not None and lo <= (r["start_dx"] ** 2 + r["start_dy"] ** 2) ** 0.5 < hi]
        row = {"bin": f"{lo}-{hi} mm", "episodes": len(sel)}
        for c in cols:
            vals = [r[c] for r in sel if r.get(c) is not None]
            row[c] = f"{analyze.pct(sum(vals), len(vals))}% of {len(vals)}" if vals else "-"
        out.append(row)
    return out


def on_hermes_episodes(rows, hermes):
    """
    Description: Held-within-3 rates on exactly the episodes each Hermes prompt ran, for Hermes, the sweep's A and
    B, and each follower run at 6 mm and 2 degrees, so the follower and Hermes are compared on the same block
    starts.
    Inputs:
    - rows: per_episode rows.
    - hermes: Hermes rows by prompt, then k.
    Outputs: {prompt: {column: {"held", "episodes", "pct"}}}.
    """
    out = {}
    for pr, h in sorted(hermes.items()):
        sel = [r for r in rows if r["k"] in h]
        cols = [f"hermes_{pr}_held3", "sweep_4.2.0_A", "sweep_4.2.0_B"] + \
               [c for c in (rows[0] if rows else {}) if c.endswith("_held3") and not c.startswith("hermes_")]
        out[pr] = {}
        for c in cols:
            vals = [r[c] for r in sel if r.get(c) is not None]
            out[pr][c] = {"held": sum(vals), "episodes": len(vals), "pct": analyze.pct(sum(vals), len(vals))}
    return out


def cells(runs, sweep):
    """
    Description: What each perturbation costs. For every plain-follower run in another noise cell, the paired
    difference from the 6 mm, 2 degree run on the same episodes, beside the same difference for the sweep's A and
    B on the episodes both sweep cells ran.
    Inputs:
    - runs: follower records by run name, then k.
    - sweep: the MuJoCo 4.2.0 sweep's records by condition id, then episode seed.
    Outputs: {run name: {"cell", "follower", "A", "B"}}, each difference as analyze.paired returns it.
    """
    out = {}
    base = runs["mj4"]
    for n, recs in runs.items():
        first = next(iter(recs.values()))
        cell = (float(first.get("cam_mm", 6.0)), float(first.get("motor_deg", 2.0)))
        if first.get("look_first") or cell == (6.0, 2.0) or n.endswith("317"):
            continue
        ks = sorted(set(recs) & set(base))
        row = {"cell": cell, "follower": analyze.paired(by_seed({k: recs[k] for k in ks}),
                                                        by_seed({k: base[k] for k in ks}))}
        for name, pol in (("A", plan.LOOK), ("B", plan.RIZ)):
            row[name] = analyze.paired(sweep.get(analyze.cid(plan.condition(*cell, **pol)), {}),
                                       sweep.get(analyze.cid(plan.condition(6, 2, **pol)), {}))
        out[n] = row
    return out


def agreement(recs, hermes):
    """
    Description: How often the follower and Hermes ended an episode the same way.
    Inputs:
    - recs: the follower's records by k.
    - hermes: Hermes rows for one prompt, by k.
    Outputs: a dict of counts.
    """
    ks = sorted(set(recs) & set(hermes))
    held = [(recs[k]["held_within_3"], hermes[k]["held_within_3"] == "True") for k in ks]
    same = [k for k in ks if kind(recs[k]["outcome"]) == kind(hermes[k]["outcome"])]
    return {"episodes": len(ks), "same_outcome": len(same),
            "same_held": sum(x == y for x, y in held), "hermes_only_held": sum(y and not x for x, y in held),
            "follower_only_held": sum(x and not y for x, y in held),
            "differing": [[k, recs[k]["outcome"], hermes[k]["outcome"]] for k in ks if k not in same][:40]}


def kind(outcome):
    """
    Description: An ending for comparing the follower with Hermes. A servo-alarm stop and a watchdog stop are
    one kind, a safety stop, since an agent may hand off a persistent alarm or just report it.
    Inputs:
    - outcome: the ending's label.
    Outputs: the label to compare.
    """
    return "stopped: safety stop" if outcome in ("stopped: servo alarm", "stopped: watchdog incident") else outcome


def report_md(s):
    """
    Description: The summary as Markdown.
    Inputs:
    - s: the summary dict.
    Outputs: the text.
    """
    lines = ["# The scripted follower: the plugin's flow without a model", "",
             "Each episode: a fresh served host seeded with the episode seed, the sweep's block start, and the run's "
             "noise cell (camera 6 mm and joint 2 degrees unless the table says otherwise). The follower does what "
             "the skill and the tools' hints say (scripted.py). Each run is compared with the sweep on its own engine "
             "and cell, on the episodes both ran.", "",
             "| Run | Camera mm, joint deg | Looks first | Episodes | Held within 3 picks | 95% Wilson | Held first pick | "
             "Mean picks | Episodes with an incident | Sweep A, same episodes | Sweep B, same episodes | "
             "Sweep D, same episodes |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for n, v in s["runs"].items():
        sa, sb, sd = (v["sweep_same_episodes"][x] for x in "ABD")
        lines.append(f"| {n} | {v['cell'][0]:g}, {v['cell'][1]:g} | {'yes' if v['look_first'] else 'no'} | "
                     f"{v['episodes']} | {v['held_within_3']} ({v['held_within_3_pct']}%) | {v['wilson'][0]} to "
                     f"{v['wilson'][1]} | {v['held_first']} | {v['mean_picks']} | {v['episodes_with_incident']} | "
                     f"{sa['pct']}% | {sb['pct']}% | {sd['pct']}% |")
    for n, v in s["runs"].items():
        lines += ["", f"## {n}: how episodes ended", ""]
        lines += [f"- {o}: {c}" for o, c in v["outcomes"].items()]
        lines += ["", "Incidents raised, by kind: " + (", ".join(f"{k} {c}" for k, c in v["incident_kinds"].items())
                                                      or "none") + "."]
        lines += [f"Against policy B on the same episodes: the follower alone held {v['vs_B']['follower_only']}, B alone "
                  f"held {v['vs_B']['B_only']}, of {v['vs_B']['pairs']}."]
        lines += ["Paired difference, follower minus the sweep on the same episodes (points, 95% bootstrap): " +
                  "; ".join(f"{x} {d['diff_pts']} ({d['ci_low_pts']} to {d['ci_high_pts']})"
                            for x, d in v["follower_minus_sweep"].items() if d.get("pairs")) + "."]
    if s.get("by_distance"):
        cols = [c for c in s["by_distance"][0] if c not in ("bin", "episodes")]
        lines += ["", "## By how far the block started from its taught spot (6 mm, 2 degrees)", "",
                  "| Start distance | Episodes | " + " | ".join(cols) + " |", "|---|---|" + "---|" * len(cols)]
        for r in s["by_distance"]:
            lines.append(f"| {r['bin']} | {r['episodes']} | " + " | ".join(str(r[c]) for c in cols) + " |")
    if s.get("on_hermes_episodes"):
        lines += ["", "## On exactly the episodes Hermes ran (held within 3 picks)", ""]
        for pr, cols in s["on_hermes_episodes"].items():
            lines.append(f"- Prompt {pr}: " + "; ".join(f"{c.replace('_held3', '')} {v['held']} of {v['episodes']} "
                                                       f"({v['pct']}%)" for c, v in cols.items() if v["episodes"]) + ".")
    if s.get("cells"):
        lines += ["", "## What each perturbation costs (4.2.0)", "",
                  "Each row: the cell minus the 6 mm, 2 degree cell, in points, on the episodes both ran (95% paired "
                  "bootstrap).", "",
                  "| Run | Camera mm, joint deg | Plain follower | Episodes | Sweep A | Sweep B | Sweep episodes |",
                  "|---|---|---|---|---|---|---|"]
        for n, v in s["cells"].items():
            f, a, b = v["follower"], v["A"], v["B"]
            lines.append(f"| {n} | {v['cell'][0]:g}, {v['cell'][1]:g} | {f['diff_pts']} ({f['ci_low_pts']} to "
                         f"{f['ci_high_pts']}) | {f['pairs']} | {a['diff_pts']} ({a['ci_low_pts']} to {a['ci_high_pts']}) "
                         f"| {b['diff_pts']} ({b['ci_low_pts']} to {b['ci_high_pts']}) | {a['pairs']} |")
    if s.get("look_first"):
        v = s["look_first"]
        lines += ["", "## Looking before the first pick, same episodes", "",
                  f"{v['episodes']} episodes: only the look-first follower held in {v['look_only_held']}, only the "
                  f"plugin's flow (blind first pick) held in {v['blind_only_held']}. Paired difference, look-first minus "
                  f"blind: {v['look_minus_blind']['diff_pts']} points ({v['look_minus_blind']['ci_low_pts']} to "
                  f"{v['look_minus_blind']['ci_high_pts']})."]
    if s.get("versions"):
        v = s["versions"]
        lines += ["", "## MuJoCo 3.17.0 against 4.2.0, same episodes", "",
                  f"{v['episodes']} episodes: the held-within-3 outcome differs in {v['flips']}, and the way the episode "
                  f"ended is the same in {v['same_outcome']}."]
    if s.get("hermes_agreement"):
        lines += ["", "## The follower against Hermes, same episodes", ""]
        for name, g in s["hermes_agreement"].items():
            lines.append(f"- {name}: {g['episodes']} episodes, same ending {g['same_outcome']}, same held-within-3 "
                         f"{g['same_held']}; Hermes alone held {g['hermes_only_held']}, the follower alone "
                         f"{g['follower_only_held']}.")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
