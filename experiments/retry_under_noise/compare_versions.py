"""Compares the MuJoCo 3.17.0 run with the MuJoCo 4.2.0 rerun, episode by episode.

Usage: python compare_versions.py [--old results] [--new results_mj4] [--out results_mj4/analysis]

Both runs use the same experiment code, conditions and episode seeds, so every episode pairs across versions by
its condition and seed. The engine version is then one more perturbation: how many outcomes flip, whether each
condition's success moves, and whether the pre-registered verdict changes. It reuses analyze.py's loading,
statistics and primary analysis, and it can run while the rerun is still going.

APIs: main, per_condition, contrast_shift, every_contrast, same, version_md.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import analyze  # noqa: E402

CONTRASTS = (("B - A", analyze.B, analyze.A), ("D - A", analyze.D, analyze.A), ("C - A", analyze.C, analyze.A),
             ("C - B", analyze.C, analyze.B))


def main():
    """
    Description: Loads both runs, compares them and writes VERSION_CHECK.md, version_check.json and
    version_by_condition.csv.
    Inputs: none
    Outputs: none
    """
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--old", default=str(HERE / "results"))
    p.add_argument("--new", default=str(HERE / "results_mj4"))
    p.add_argument("--out", default=None)
    a = p.parse_args()
    old_dir, new_dir = Path(a.old), Path(a.new)
    out = Path(a.out) if a.out else new_dir / "analysis"
    out.mkdir(parents=True, exist_ok=True)
    old, n_old, e_old = analyze.load(old_dir / "results.jsonl")
    new, n_new, e_new = analyze.load(new_dir / "results.jsonl")
    env = {d.name: json.loads((d / "env.json").read_text(encoding="utf-8")).get("mujoco")
           for d in (old_dir, new_dir) if (d / "env.json").exists()}
    rows = per_condition(old, new)
    pairs = sum(r["pairs"] for r in rows)
    flips = sum(r["flip_to_held"] + r["flip_to_missed"] for r in rows)
    by_part = {}
    for r in rows:
        b = by_part.setdefault(r["part"], {"pairs": 0, "flips": 0, "conditions": 0})
        b["pairs"] += r["pairs"]
        b["flips"] += r["flip_to_held"] + r["flip_to_missed"]
        b["conditions"] += 1
    for b in by_part.values():
        b["flip_pct"] = analyze.pct(b["flips"], b["pairs"])
    summary = {"versions": env, "records": {"old": n_old, "new": n_new}, "errors": {"old": e_old, "new": e_new},
               "paired_episodes": pairs, "flips": flips, "flip_pct": analyze.pct(flips, pairs), "by_part": by_part,
               "primary_old": analyze.primary(old), "primary_new": analyze.primary(new),
               "contrast_shifts": [contrast_shift(name, x, y, old, new) for name, x, y in CONTRASTS],
               "every_contrast": every_contrast(old_dir / "analysis" / "summary.json", out / "summary.json"),
               "conditions": rows}
    (out / "version_check.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    analyze.write_csv(out / "version_by_condition.csv", rows)
    (out / "VERSION_CHECK.md").write_text(version_md(summary), encoding="utf-8")
    print(f"{pairs} paired episodes, {flips} flipped ({summary['flip_pct']}%); verdict 3.17 "
          f"{summary['primary_old']['verdict']!r}, 4.x {summary['primary_new']['verdict']!r}")


def per_condition(old, new):
    """
    Description: For every condition in both runs, success on each version over the episodes both have, the
    paired difference new - old, and how many episodes flipped each way.
    Inputs:
    - old, new: records by condition id, then by episode seed.
    Outputs: a list of flat dicts, one per condition.
    """
    rows = []
    for c in sorted(set(old) & set(new)):
        seeds = sorted(set(old[c]) & set(new[c]))
        if not seeds:
            continue
        o = {s: old[c][s] for s in seeds}
        n = {s: new[c][s] for s in seeds}
        ho = sum(o[s]["held"] for s in seeds)
        hn = sum(n[s]["held"] for s in seeds)
        d = analyze.paired(n, o)
        rows.append({"label": analyze.label(json.loads(c)), **json.loads(c), "part": o[seeds[0]].get("part"),
                     "pairs": len(seeds), "old_pct": analyze.pct(ho, len(seeds)),
                     "new_pct": analyze.pct(hn, len(seeds)), "new_minus_old_pts": d["diff_pts"],
                     "ci_low_pts": d["ci_low_pts"], "ci_high_pts": d["ci_high_pts"],
                     "flip_to_held": d.get("x_only_held", 0), "flip_to_missed": d.get("y_only_held", 0),
                     "same_record_pct": analyze.pct(sum(same(o[s], n[s]) for s in seeds), len(seeds))})
    return rows


def contrast_shift(name, x, y, old, new):
    """
    Description: How much a paired contrast x - y moved between versions, over the episode seeds that all four
    records share, with a 95% bootstrap interval from resampling those episodes.
    Inputs:
    - name: the contrast's name, e.g. "B - A".
    - x, y: the two condition dicts.
    - old, new: records by condition id, then by episode seed.
    Outputs: a dict with the contrast on each version and the shift new - old.
    """
    cx, cy = analyze.cid(x), analyze.cid(y)
    if not all(c in idx for c in (cx, cy) for idx in (old, new)):
        return {"contrast": name, "pairs": 0}
    seeds = sorted(set(old[cx]) & set(old[cy]) & set(new[cx]) & set(new[cy]))
    if not seeds:
        return {"contrast": name, "pairs": 0}
    def diff(idx):
        return np.array([float(idx[cx][s]["held"]) - float(idx[cy][s]["held"]) for s in seeds])
    d_old, d_new = diff(old), diff(new)
    shift = d_new - d_old
    rng = np.random.default_rng(analyze.BOOT_SEED)
    boots = shift[rng.integers(0, len(shift), size=(analyze.BOOTSTRAP, len(shift)))].mean(axis=1)
    return {"contrast": name, "pairs": len(seeds), "old_pts": round(100 * d_old.mean(), 2),
            "new_pts": round(100 * d_new.mean(), 2), "shift_pts": round(100 * shift.mean(), 2),
            "ci_low_pts": round(100 * float(np.percentile(boots, 2.5)), 2),
            "ci_high_pts": round(100 * float(np.percentile(boots, 97.5)), 2)}


def every_contrast(old_path, new_path):
    """
    Description: Every paired contrast analyze.py reports, on both versions side by side, from each version's
    summary.json: the primary comparisons, the grid's pooled B - A and D - A, each copies condition minus looking
    again, and each wrong-world condition minus right-world copies. Each contrast is marked by where its 95%
    interval lies: above 0, below 0, or spanning 0. Wrong-world "look again minus right-world copies" is left out,
    because it is the copies part's "9 aims x 4 minus look again" with the sign flipped, on the same records.
    Inputs:
    - old_path, new_path: the two summary.json files written by analyze.py.
    Outputs: a list of dicts, or an empty list when either file is missing.
    """
    if not (old_path.exists() and new_path.exists()):
        return []
    so, sn = (json.loads(p.read_text(encoding="utf-8")) for p in (old_path, new_path))

    def items(s):
        out = {}
        for d in s["primary"]["differences"]:
            out[("primary", "6, 2", d["comparison"])] = d
        for name, d in s["grid"]["pooled"].items():
            out[("grid, pooled", "all cells", name)] = d
        for part, key in (("copies", "vs_look"), ("wrong_world", "vs_right")):
            for r in s[part]["rows"]:
                if part == "wrong_world" and r.get("policy") == "look":
                    continue                   # look again minus right-world copies mirrors a copies-part row
                if (r.get(key) or {}).get("diff_pts") is not None:
                    out[(part, f"{r['cam']:g}, {r['motor']:g}", r["label"] + (" - look again" if key == "vs_look"
                                                                           else " - right-world copies"))] = r[key]
        return out

    def side(d):
        return "above 0" if d["ci_low_pts"] > 0 else "below 0" if d["ci_high_pts"] < 0 else "spans 0"

    io, inew = items(so), items(sn)
    rows = []
    for k in [k for k in io if k in inew]:
        o, n = io[k], inew[k]
        rows.append({"part": k[0], "cell": k[1], "contrast": k[2], "pairs": n.get("pairs"),
                     "old_pts": o["diff_pts"], "old_ci": [o["ci_low_pts"], o["ci_high_pts"]], "old_side": side(o),
                     "new_pts": n["diff_pts"], "new_ci": [n["ci_low_pts"], n["ci_high_pts"]], "new_side": side(n)})
    return rows


def same(a, b):
    """
    Description: Whether two records of one episode agree in everything but timings and bookkeeping.
    Inputs:
    - a, b: the two records.
    Outputs: True or False.
    """
    skip = ("cpu_s", "wall_s", "part", "s")
    return (json.dumps({k: v for k, v in a.items() if k not in skip}, sort_keys=True)
            == json.dumps({k: v for k, v in b.items() if k not in skip}, sort_keys=True))


def version_md(s):
    """
    Description: The comparison as Markdown.
    Inputs:
    - s: the summary dict from main.
    Outputs: the text.
    """
    po, pn = s["primary_old"], s["primary_new"]
    lines = ["# MuJoCo 3.17.0 against 4.2.0", "",
             f"Versions: {s['versions']}. Records: {s['records']['old']} on 3.17.0 and {s['records']['new']} on "
             f"4.2.0, with {s['errors']['old']} and {s['errors']['new']} errors. "
             f"Episodes paired by condition and seed: {s['paired_episodes']}.", "",
             f"Outcomes that flipped between versions: {s['flips']} of {s['paired_episodes']} "
             f"({s['flip_pct']}%).", "", "| Part | Conditions | Paired episodes | Flipped | Flipped % |",
             "|---|---|---|---|---|"]
    for part, b in sorted(s["by_part"].items(), key=lambda kv: str(kv[0])):
        lines.append(f"| {part} | {b['conditions']} | {b['pairs']} | {b['flips']} | {b['flip_pct']} |")
    lines += ["", "## The primary comparison on each version", "",
              f"Verdict on 3.17.0: {po['verdict']}. Verdict on 4.2.0: {pn['verdict']}. Rule: {pn['rule']}.", "",
              "| Comparison | 3.17.0 (95% CI) | 4.2.0 (95% CI) |", "|---|---|---|"]
    for do, dn in zip(po["differences"], pn["differences"]):
        lines.append(f"| {do['comparison']} | {do['diff_pts']} ({do['ci_low_pts']} to {do['ci_high_pts']}) | "
                     f"{dn['diff_pts']} ({dn['ci_low_pts']} to {dn['ci_high_pts']}) |")
    lines += ["", "| Policy | 3.17.0 success % | 4.2.0 success % |", "|---|---|---|"]
    for ro, rn in zip(po["conditions"], pn["conditions"]):
        lines.append(f"| {ro['role']}: {ro['label']} | {ro['success_pct']} | {rn['success_pct']} |")
    lines += ["", "## How far each contrast moved (4.2.0 minus 3.17.0, same episodes)", "",
              "| Contrast | Pairs | 3.17.0 | 4.2.0 | Shift (95% CI) |", "|---|---|---|---|---|"]
    for c in s["contrast_shifts"]:
        if c["pairs"]:
            lines.append(f"| {c['contrast']} | {c['pairs']} | {c['old_pts']} | {c['new_pts']} | {c['shift_pts']} "
                         f"({c['ci_low_pts']} to {c['ci_high_pts']}) |")
    ev = s.get("every_contrast") or []
    if ev:
        moved = [r for r in ev if r["old_side"] != r["new_side"]]
        lines += ["", "## Every reported contrast on both versions", "",
                  f"Each paired contrast analyze.py reports, from each version's summary.json, in points with its 95% "
                  f"interval. {len(ev)} contrasts; the interval's side of 0 (above, below or spanning) is the same on "
                  f"both versions for {len(ev) - len(moved)} and differs for {len(moved)}. The intervals are not adjusted for "
                  f"multiple comparisons, so among this many contrasts a few borderline ones crossing 0 is expected and "
                  f"is not by itself evidence of an engine effect.", "",
                  "| Part | Camera mm, joint deg | Contrast | Pairs | 3.17.0 | 4.2.0 | Side of 0 |", "|---|---|---|---|---|---|---|"]
        for r in ev:
            sides = r["new_side"] if r["old_side"] == r["new_side"] else f"**{r['old_side']} → {r['new_side']}**"
            lines.append(f"| {r['part']} | {r['cell']} | {r['contrast']} | {r['pairs']} | {r['old_pts']} "
                         f"({r['old_ci'][0]} to {r['old_ci'][1]}) | {r['new_pts']} ({r['new_ci'][0]} to "
                         f"{r['new_ci'][1]}) | {sides} |")
    lines += ["", "Per-condition numbers are in version_by_condition.csv.", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    main()
