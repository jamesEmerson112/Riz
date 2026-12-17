"""Turns results.jsonl into the run's tables, figures and a results summary, using whole seeds only.

Usage: python analyze.py [--results results] [--out results/analysis]

It can run at any point during the run: every analysis keeps only the seed batches in which every one of
its conditions has all its episodes, so its comparisons stay paired and balanced, and it says how many
batches that left.

Contents:
- main: loads the results, runs the four analyses and writes summary.json, the CSV tables, the figures and
  RESULTS.md
- primary, grid, copies_curve, wrong_world: the four analyses, matching the run's four parts
- figures: fig_primary, fig_grid, fig_copies, fig_wrong_world
- statistics: describe, paired, wilson
- helpers: load, cid, label, whole_seeds, episodes, write_csv, pct, results_md
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import plan  # noqa: E402

BOOTSTRAP = 10_000            # paired bootstrap resamples, as fixed in the run plan
BOOT_SEED = 20261216
GAIN_POINTS, NULL_BAND = 10.0, 5.0   # the primary decision rule, in percentage points

A = plan.condition(*plan.PRIMARY, **plan.LOOK)
B = plan.condition(*plan.PRIMARY, **plan.RIZ)
C = plan.condition(*plan.PRIMARY, **plan.nine(8))
D = plan.condition(*plan.PRIMARY, **plan.AVERAGE)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--results", default="results")
    p.add_argument("--out", default=None)
    args = p.parse_args()
    rdir = (HERE / args.results).resolve()
    out = Path(args.out).resolve() if args.out else rdir / "analysis"
    out.mkdir(parents=True, exist_ok=True)
    index, n_records, n_errors = load(rdir / "results.jsonl")
    env = json.loads((rdir / "env.json").read_text(encoding="utf-8")) if (rdir / "env.json").exists() else {}

    superseded = {}                         # records whose condition plan.condition no longer builds that way
    for k, v in index.items():
        c = json.loads(k)
        now = plan.condition(c["cam"], c["motor"], c["policy"], c["aims"], c["copies"], c["assume"], c["mass"], c["friction"])
        if c != now:
            what = "mass" if c["mass"] != 1.0 else "friction" if c["friction"] != 1.0 else "other"
            superseded[what] = superseded.get(what, 0) + len(v)
    summary = {"records": n_records, "errors": n_errors, "env": env, "superseded_records": superseded,
               "primary": primary(index), "grid": grid(index), "copies": copies_curve(index),
               "wrong_world": wrong_world(index)}
    summary["conditions"] = [describe(index[k], k) for k in sorted(index)]
    (out / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    write_csv(out / "conditions.csv", summary["conditions"])
    for name in ("grid", "copies", "wrong_world"):
        write_csv(out / f"{name}.csv", summary[name]["rows"])
    write_csv(out / "primary.csv", summary["primary"]["conditions"] + summary["primary"]["differences"])

    import matplotlib
    matplotlib.use("Agg")
    fig_primary(summary["primary"], out)
    fig_grid(summary["grid"], out)
    fig_copies(summary["copies"], out)
    fig_wrong_world(summary["wrong_world"], out)
    (out / "RESULTS.md").write_text(results_md(summary), encoding="utf-8")
    print(f"{n_records} records, {n_errors} errors; wrote {out}")


# ---- the four analyses -------------------------------------------------------------------------

def primary(index):
    """
    Description: The pre-registered comparison at 6 mm and 2 degrees: B - A, with C - B and D - A as the
    secondary comparisons, over every whole seed batch of the primary part.
    Inputs:
    - index: records by condition id, then by episode seed.
    Outputs: a dict with the seeds used, each condition's description, each difference, and the verdict.
    """
    conds = [A, B, C, D]
    seeds = whole_seeds(index, conds, range(1, 11), 100)
    eps = episodes(index, conds, seeds, 100)
    rows = [{**describe(eps[cid(c)], cid(c)), "role": r} for c, r in zip(conds, "ABCD")]
    diffs = []
    for name, x, y, role in (("B - A", B, A, "primary"), ("C - B", C, B, "secondary"),
                             ("D - A", D, A, "secondary"), ("C - A", C, A, "exploratory")):
        per_seed = [100.0 * np.mean([eps[cid(x)][e]["held"] - eps[cid(y)][e]["held"]
                                     for e in eps[cid(x)] if e // 100_000 == s]) for s in seeds]
        diffs.append({"comparison": name, "role": role, **paired(eps[cid(x)], eps[cid(y)]),
                      "seed_diffs_pts": [round(v, 1) for v in per_seed],
                      "seed_sd_pts": round(float(np.std(per_seed, ddof=1)), 2) if len(per_seed) > 1 else None})
    second = [{"policy": label(x), **second_try(eps[cid(x)], eps[cid(A)])} for x in (B, C, D)] if seeds else []
    verdict = "not enough data"
    if seeds:
        d = diffs[0]
        if d["diff_pts"] >= GAIN_POINTS and d["ci_low_pts"] > 0:
            verdict = "rehearsal earns its cost"
        elif d["ci_low_pts"] >= -NULL_BAND and d["ci_high_pts"] <= NULL_BAND:
            verdict = "no meaningful difference"
        else:
            verdict = "inconclusive"
    return {"cell": list(plan.PRIMARY), "seeds": seeds, "episodes_per_condition": len(seeds) * 100,
            "conditions": rows, "differences": diffs, "second_try": second, "verdict": verdict,
            "rule": f"gain if B - A >= {GAIN_POINTS:g} points with a 95% interval above 0; no meaningful "
                    f"difference if the whole interval is within +-{NULL_BAND:g} points; else inconclusive"}


def grid(index):
    """
    Description: The noise grid: each policy's success in every cell, and B - A and D - A per cell.
    Inputs:
    - index: records by condition id, then by episode seed.
    Outputs: a dict with the cells, the seeds used per cell and one row per cell and policy.
    """
    rows, cells = [], []
    pool = {"A": {}, "B": {}, "D": {}}                     # every cell's episodes, keyed by cell and seed
    for cam, motor in plan.GRID:
        conds = [plan.condition(cam, motor, **pol) for pol in (plan.LOOK, plan.RIZ, plan.AVERAGE)]
        seeds = whole_seeds(index, conds, range(1, 6), 40)
        if not seeds:
            continue
        eps = episodes(index, conds, seeds, 40)
        a, b, d = (eps[cid(c)] for c in conds)
        for name, recs in (("A", a), ("B", b), ("D", d)):
            pool[name].update({(cam, motor, e): r for e, r in recs.items()})
        ba, da = paired(b, a), paired(d, a)
        cells.append({"cam": cam, "motor": motor, "seeds": seeds,
                      "A": describe(a, cid(conds[0]))["success_pct"], "B": describe(b, cid(conds[1]))["success_pct"],
                      "D": describe(d, cid(conds[2]))["success_pct"],
                      "B-A": ba["diff_pts"], "B-A_ci": [ba["ci_low_pts"], ba["ci_high_pts"]],
                      "D-A": da["diff_pts"], "D-A_ci": [da["ci_low_pts"], da["ci_high_pts"]]})
        for c in conds:
            rows.append({"cam": cam, "motor": motor, "seeds": len(seeds), **describe(eps[cid(c)], cid(c))})
    pooled = {"B-A": paired(pool["B"], pool["A"]), "D-A": paired(pool["D"], pool["A"])} if cells else {}
    return {"cells": cells, "rows": rows, "pooled": pooled}


def copies_curve(index):
    """
    Description: Success and cost against copies per aim, at the three noisiest cells, beside looking again.
    Inputs:
    - index: records by condition id, then by episode seed.
    Outputs: a dict with one entry per cell and one row per cell and policy.
    """
    out, rows = [], []
    for cam, motor in plan.NOISY:
        look = plan.condition(cam, motor, **plan.LOOK)
        nines = [plan.condition(cam, motor, **plan.nine(n)) for n in (1, 2, 4, 8, 16)]
        look_seeds = whole_seeds(index, [look], range(1, 11), 40)
        if not look_seeds:
            continue
        entry = {"cam": cam, "motor": motor, "seeds": look_seeds,
                 "look": describe(episodes(index, [look], look_seeds, 40)[cid(look)], cid(look)), "curve": []}
        for c in nines:                                    # each point is paired with looking again on its own batches
            seeds = whole_seeds(index, [look, c], range(1, 11), 40)
            if not seeds:
                continue
            eps = episodes(index, [look, c], seeds, 40)
            row = {**describe(eps[cid(c)], cid(c)), "batches": len(seeds)}
            row["vs_look"] = paired(eps[cid(c)], eps[cid(look)])
            row["second_try"] = second_try(eps[cid(c)], eps[cid(look)])
            entry["curve"].append(row)
            rows.append({"cam": cam, "motor": motor, **row, "diff_vs_look_pts": row["vs_look"]["diff_pts"],
                         "ci_low_pts": row["vs_look"]["ci_low_pts"], "ci_high_pts": row["vs_look"]["ci_high_pts"]})
        rows.append({"cam": cam, "motor": motor, **entry["look"], "batches": len(look_seeds)})
        out.append(entry)
    return {"cells": out, "rows": rows}


def wrong_world(index):
    """
    Description: Rehearsal with copies that are wrong about the world, against correct copies and looking
    again, at whichever noisy cells ran.
    Inputs:
    - index: records by condition id, then by episode seed.
    Outputs: a dict with one entry per cell and one row per cell and variant.
    """
    out, rows = [], []
    for cam, motor in plan.NOISY:
        right = plan.condition(cam, motor, **plan.nine(4))
        look = plan.condition(cam, motor, **plan.LOOK)
        wrong = [plan.condition(cam, motor, **plan.nine(4), **v) for v in plan.WRONG_WORLD]
        right_seeds = whole_seeds(index, [look, right], range(1, 11), 40)
        if not right_seeds or not any(cid(c) in index for c in wrong):
            continue
        base = episodes(index, [look, right], right_seeds, 40)
        entry = {"cam": cam, "motor": motor, "seeds": right_seeds, "bars": []}
        for c in (look, right):
            entry["bars"].append({**describe(base[cid(c)], cid(c)), "batches": len(right_seeds),
                                  "vs_right": paired(base[cid(c)], base[cid(right)]) if c is look else None})
        for c in wrong:                                    # each variant is paired with correct copies on its own batches
            seeds = whole_seeds(index, [right, c], range(1, 11), 40)
            if not seeds:
                continue
            eps = episodes(index, [right, c], seeds, 40)
            entry["bars"].append({**describe(eps[cid(c)], cid(c)), "batches": len(seeds),
                                  "vs_right": paired(eps[cid(c)], eps[cid(right)])})
        for b in entry["bars"]:
            rows.append({"cam": cam, "motor": motor, **b,
                         "diff_vs_right_pts": b["vs_right"]["diff_pts"] if b["vs_right"] else None})
        out.append(entry)
    return {"cells": out, "rows": rows}


# ---- figures ------------------------------------------------------------------------------------

def fig_primary(res, out):
    """
    Description: The primary and secondary paired differences with their 95% intervals.
    Inputs:
    - res: the primary analysis.
    - out: the output folder.
    Outputs: none; writes fig_primary.png and .pdf.
    """
    import matplotlib.pyplot as plt
    if not res["seeds"]:
        return
    diffs = res["differences"]
    fig, ax = plt.subplots(figsize=(6.4, 2.8))
    ys = np.arange(len(diffs))[::-1]
    for y, d in zip(ys, diffs):
        colour = {"primary": "#1d4ed8", "secondary": "#0e7490", "exploratory": "#6b7280"}[d["role"]]
        ax.errorbar(d["diff_pts"], y, xerr=[[d["diff_pts"] - d["ci_low_pts"]], [d["ci_high_pts"] - d["diff_pts"]]],
                    fmt="o", color=colour, capsize=4)
    ax.axvspan(-NULL_BAND, NULL_BAND, color="#e5e7eb", zorder=0, label=f"within ±{NULL_BAND:g} points")
    ax.axvline(0, color="#111827", lw=0.8)
    ax.axvline(GAIN_POINTS, color="#b91c1c", lw=0.8, ls="--", label=f"{GAIN_POINTS:g}-point gain")
    ax.set_yticks(ys, [f"{d['comparison']} ({d['role']})" for d in diffs])
    ax.set_xlabel("Difference in success within three tries (percentage points)")
    ax.set_title(f"Paired differences at 6 mm, 2°: {res['episodes_per_condition']} episodes, "
                 f"{len(res['seeds'])} seed batches", fontsize=10)
    ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.25), ncol=2, frameon=False)
    save(fig, out, "fig_primary")


def fig_grid(res, out):
    """
    Description: Heat maps over camera noise and motor noise: success when looking again, and the
    differences B - A and D - A.
    Inputs:
    - res: the grid analysis.
    - out: the output folder.
    Outputs: none; writes fig_grid.png and .pdf.
    """
    import matplotlib.pyplot as plt
    if not res["cells"]:
        return
    cams, motors = (0.0, 2.0, 4.0, 6.0, 8.0), (0.0, 0.75, 1.5, 2.0, 2.5)
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.9), constrained_layout=True)
    for ax, field, title, cmap, lim in ((axes[0], "A", "Look again: success within 3 tries (%)", "viridis", (0, 100)),
                                        (axes[1], "B-A", "Riz rehearsal − look again (points)", "RdBu", (-20, 20)),
                                        (axes[2], "D-A", "Averaged looks − look again (points)", "RdBu", (-20, 20))):
        m = np.full((5, 5), np.nan)
        for c in res["cells"]:
            m[cams.index(c["cam"]), motors.index(c["motor"])] = c[field]
        im = ax.imshow(m, origin="lower", cmap=cmap, vmin=lim[0], vmax=lim[1])
        for i in range(5):
            for j in range(5):
                if not np.isnan(m[i, j]):
                    v = m[i, j] + 0.0                       # + 0.0 turns -0.0 into 0.0
                    text = f"{v:g}" if field == "A" else ("0" if v == 0 else f"{v:+.1f}")
                    ax.text(j, i, text, ha="center", va="center", fontsize=8,
                            color="white" if (field == "A" and m[i, j] < 60) else "black")
        ax.set_xticks(range(5), [f"{v:g}" for v in motors])
        ax.set_yticks(range(5), [f"{v:g}" for v in cams])
        ax.set_xlabel("Motor noise (degrees)")
        ax.set_ylabel("Camera noise (mm)")
        ax.set_title(title, fontsize=10)
        fig.colorbar(im, ax=ax, shrink=0.8)
    save(fig, out, "fig_grid")


def fig_copies(res, out):
    """
    Description: Success and CPU cost against copies per aim, with looking again as a reference, and how
    often rehearsal changed the aim.
    Inputs:
    - res: the copies analysis.
    - out: the output folder.
    Outputs: none; writes fig_copies.png and .pdf.
    """
    import matplotlib.pyplot as plt
    if not res["cells"]:
        return
    colours = ["#0e7490", "#1d4ed8", "#b91c1c"]
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.6), constrained_layout=True)
    for colour, cell in zip(colours, res["cells"]):
        name = f"{cell['cam']:g} mm, {cell['motor']:g}°"
        xs = [r["copies"] for r in cell["curve"]]
        ys = [r["success_pct"] for r in cell["curve"]]
        lo = [r["success_pct"] - r["wilson_low_pct"] for r in cell["curve"]]
        hi = [r["wilson_high_pct"] - r["success_pct"] for r in cell["curve"]]
        axes[0].errorbar(xs, ys, yerr=[lo, hi], marker="o", color=colour, capsize=3, label=name)
        axes[0].axhline(cell["look"]["success_pct"], color=colour, ls="--", lw=1)
        axes[1].plot(xs, [r["cpu_s_mean"] for r in cell["curve"]], marker="o", color=colour, label=name)
        axes[1].axhline(cell["look"]["cpu_s_mean"], color=colour, ls="--", lw=1)
        axes[2].plot(xs, [r["rehearsal_changed_pct"] for r in cell["curve"]], marker="o", color=colour, label=name)
    for ax, ylabel in zip(axes, ("Success within 3 tries (%)", "CPU seconds per episode",
                                 "Rehearsals that changed the aim (%)")):
        ax.set_xscale("log", base=2)
        ax.set_xticks([1, 2, 4, 8, 16], ["1", "2", "4", "8", "16"])
        ax.set_xlabel("Copies per aim (nine aims)")
        ax.set_ylabel(ylabel)
    axes[1].set_yscale("log")                          # cost grows in step with copies: a straight line here
    axes[1].set_yticks([0.5, 1, 2, 5, 10, 20, 50, 100], ["0.5", "1", "2", "5", "10", "20", "50", "100"])
    axes[1].minorticks_off()
    axes[0].set_title("Dashed: looking again", fontsize=10)
    axes[1].set_title("Dashed: looking again (log scale)", fontsize=10)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncol=3, fontsize=9, frameon=False)
    save(fig, out, "fig_copies")


def fig_wrong_world(res, out):
    """
    Description: Looking again and each wrong-world variant minus correct copies (9 aims x 4), as paired
    differences with 95% intervals, one panel per noise cell.
    Inputs:
    - res: the wrong-world analysis.
    - out: the output folder.
    Outputs: none; writes fig_wrong_world.png and .pdf.
    """
    import matplotlib.pyplot as plt
    if not res["cells"]:
        return
    cells = res["cells"]
    fig, axes = plt.subplots(1, len(cells), figsize=(3.2 * len(cells), 3.0), sharex=True, sharey=True,
                             constrained_layout=True, squeeze=False)
    counts = set()
    for ax, cell in zip(axes[0], cells):
        bars = [b for b in cell["bars"] if b["vs_right"]]
        ys = np.arange(len(bars))[::-1]
        for y, b in zip(ys, bars):
            v = b["vs_right"]
            ax.errorbar(v["diff_pts"], y, xerr=[[v["diff_pts"] - v["ci_low_pts"]], [v["ci_high_pts"] - v["diff_pts"]]],
                        fmt="o", color=short_label(b)[1], capsize=3, ms=4)
            counts.add(b["episodes"])
        ax.axvline(0, color="#111827", lw=0.8)
        ax.set_yticks(ys, [short_label(b)[0] for b in bars])
        ax.set_title(f"{cell['cam']:g} mm, {cell['motor']:g}°", fontsize=10)
        ax.set_xlabel("Minus correct copies (points)", fontsize=9)
    n = f"{min(counts)} episodes" if len(counts) == 1 else f"{min(counts)} to {max(counts)} episodes"
    fig.suptitle(f"Wrong-world copies (9 aims x 4) against correct copies: paired 95% intervals, {n} per point",
                 fontsize=10)
    save(fig, out, "fig_wrong_world")


def short_label(bar):
    """
    Description: The short name and colour of one wrong-world bar, for the figure.
    Inputs:
    - bar: one bar of a wrong-world cell, with its condition's fields.
    Outputs: (name, colour).
    """
    if bar["policy"] == "look":
        return "Look again", "#6b7280"
    for field, name, colour in (("assume", "Noise", "#1d4ed8"), ("mass", "Mass", "#0e7490"), ("friction", "Friction", "#b45309")):
        if bar[field] != 1.0:
            return f"{name} x{bar[field]:g}", colour
    return "Correct copies", "#111827"


def save(fig, out, name):
    """
    Description: Saves a figure as PNG for viewing and PDF for the report, then closes it.
    Inputs:
    - fig: the figure.
    - out: the output folder.
    - name: the file name without extension.
    Outputs: none.
    """
    import matplotlib.pyplot as plt
    fig.savefig(out / f"{name}.png", dpi=160, bbox_inches="tight")
    fig.savefig(out / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


# ---- statistics -------------------------------------------------------------------------------

def describe(recs, condition_id):
    """
    Description: One condition's numbers: success, first-try success, tries, cost, where misses stopped,
    and what its rehearsals did.
    Inputs:
    - recs: the condition's episode records, a dict by episode seed or a list.
    - condition_id: the condition's id.
    Outputs: a flat dict of the numbers.
    """
    recs = list(recs.values()) if isinstance(recs, dict) else list(recs)
    cond = json.loads(condition_id)
    n = len(recs)
    held = sum(r["held"] for r in recs)
    by_seed = {}
    for r in recs:
        by_seed.setdefault(r["eseed"] // 100_000, []).append(r["held"])
    rates = [100.0 * np.mean(v) for v in by_seed.values()]
    lo, hi = wilson(held, n)
    stops = {}
    for r in recs:
        for t in r["tries"]:
            if not t["held"]:
                stops[t["failed_at"]] = stops.get(t["failed_at"], 0) + 1
    rh = [x for r in recs for x in r["rehearsals"]]
    cpu = sum(r["cpu_s"] for r in recs)
    return {"label": label(cond), **cond, "episodes": n, "seed_batches": len(by_seed),
            "success_pct": pct(held, n), "seed_mean_pct": round(float(np.mean(rates)), 2) if rates else None,
            "seed_sd_pct": round(float(np.std(rates, ddof=1)), 2) if len(rates) > 1 else None,
            "wilson_low_pct": lo, "wilson_high_pct": hi,
            "first_try_pct": pct(sum(r["held_first"] for r in recs), n),
            "mean_tries": round(float(np.mean([r["n_tries"] for r in recs])), 3) if n else None,
            "cpu_s_mean": round(cpu / n, 3) if n else None, "cpu_s_per_success": round(cpu / held, 3) if held else None,
            "misses_at_approach": stops.get("approach", 0), "misses_at_grip": stops.get("grip", 0),
            "misses_at_lift": stops.get("lift", 0), "misses_no_block_seen": stops.get("no block seen", 0),
            "rehearsals": len(rh), "rehearsal_changed_pct": pct(sum(x["changed"] for x in rh), len(rh)),
            "rehearsal_none_held_pct": pct(sum(x["best_none"] for x in rh), len(rh)),
            "unstable_copies": sum(x.get("unstable", 0) for x in rh),
            "copies_run": sum(x["copies"] for x in rh),
            "main_unstable": sum(r.get("main_unstable", 0) for r in recs),
            "errors": sum("error" in r for r in recs)}


def paired(x, y):
    """
    Description: The paired difference x - y in success within three tries, over the episode seeds both
    have, with a 95% bootstrap interval from resampling those episodes.
    Inputs:
    - x, y: two conditions' records by episode seed.
    Outputs: a dict with the difference, its interval, the episodes used and how many pairs disagree.
    """
    seeds = sorted(set(x) & set(y))
    if not seeds:
        return {"pairs": 0, "diff_pts": None, "ci_low_pts": None, "ci_high_pts": None}
    d = np.array([float(x[s]["held"]) - float(y[s]["held"]) for s in seeds])
    rng = np.random.default_rng(BOOT_SEED)
    boots = d[rng.integers(0, len(d), size=(BOOTSTRAP, len(d)))].mean(axis=1)
    return {"pairs": len(d), "diff_pts": round(100 * d.mean(), 2),
            "ci_low_pts": round(100 * float(np.percentile(boots, 2.5)), 2),
            "ci_high_pts": round(100 * float(np.percentile(boots, 97.5)), 2),
            "x_only_held": int((d > 0).sum()), "y_only_held": int((d < 0).sum())}


def second_try(x, y):
    """
    Description: The cleanest test of a retry policy x against looking again y. Up to the second try the two
    episodes draw the same noise, so they see the same block and differ only in the aim. Among pairs that
    both reached a second try, it counts outcomes separately for aims x changed and aims it kept.
    Inputs:
    - x: the retry policy's records by episode seed.
    - y: looking again's records by episode seed.
    Outputs: a dict of counts. With the aim kept, the two outcomes must agree; "kept_disagree" checks that.
    """
    out = {"pairs": 0, "changed": 0, "changed_x_only": 0, "changed_y_only": 0, "changed_both": 0,
           "changed_neither": 0, "kept": 0, "kept_disagree": 0, "seen_differs": 0}
    for s in sorted(set(x) & set(y)):
        tx, ty = x[s]["tries"], y[s]["tries"]
        if len(tx) < 2 or len(ty) < 2:
            continue
        out["pairs"] += 1
        if tx[1]["seen"] != ty[1]["seen"]:
            out["seen_differs"] += 1
            continue
        hx, hy = tx[1]["held"], ty[1]["held"]
        if [round(v, 1) for v in tx[1]["aim"]] != [round(v, 1) for v in ty[1]["aim"]]:
            out["changed"] += 1
            out["changed_x_only" if hx and not hy else "changed_y_only" if hy and not hx else
                "changed_both" if hx else "changed_neither"] += 1
        else:
            out["kept"] += 1
            out["kept_disagree"] += hx != hy
    return out


def wilson(k, n, z=1.959964):
    """
    Description: The Wilson 95% interval for k successes in n trials.
    Inputs:
    - k, n: successes and trials.
    Outputs: (low, high) in percent, or (None, None) when n is 0.
    """
    if not n:
        return None, None
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return round(100 * (centre - half), 2), round(100 * (centre + half), 2)


# ---- helpers ------------------------------------------------------------------------------------

def load(path):
    """
    Description: Reads results.jsonl into records by condition id and episode seed. A half-written last line
    is skipped, and a repeated episode keeps its first record.
    Inputs:
    - path: the results file.
    Outputs: (the index, the number of records, the number of error records).
    """
    index, n, errors = {}, 0, 0
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        n += 1
        errors += "error" in r
        index.setdefault(cid(r["cond"]), {}).setdefault(r["eseed"], r)
    return index, n, errors


def cid(cond):
    """
    Description: A condition's id: its fields as sorted JSON, the same as plan.key without the seed.
    Inputs:
    - cond: a condition dict.
    Outputs: the id string.
    """
    return json.dumps(cond, sort_keys=True)


def label(cond):
    """
    Description: A short readable name for a condition's policy and copies.
    Inputs:
    - cond: a condition dict.
    Outputs: the name.
    """
    if cond["policy"] == "look":
        return "Look again"
    if cond["policy"] == "average":
        return "Averaged looks"
    base = "Riz rehearsal (5 aims x 3)" if cond["aims"] == "cross" else f"9 aims x {cond['copies']}"
    wrong = []
    if cond["assume"] != 1.0:
        wrong.append(f"noise x{cond['assume']:g}")
    if cond["mass"] != 1.0:
        wrong.append(f"mass x{cond['mass']:g}")
    if cond["friction"] != 1.0:
        wrong.append(f"contact friction x{cond['friction']:g}")
    return base + (", copies assume " + ", ".join(wrong) if wrong else "")


def whole_seeds(index, conds, seeds, per_seed):
    """
    Description: The seed batches in which every condition has all of its episodes.
    Inputs:
    - index: records by condition id, then by episode seed.
    - conds: the conditions an analysis compares.
    - seeds: the candidate batches.
    - per_seed: episodes per batch.
    Outputs: the list of whole batches.
    """
    return [s for s in seeds
            if all(all(plan.episode_seed(s, k) in index.get(cid(c), {}) for k in range(per_seed)) for c in conds)]


def episodes(index, conds, seeds, per_seed):
    """
    Description: Each condition's records over the given batches, keyed by episode seed.
    Inputs:
    - index: records by condition id, then by episode seed.
    - conds: the conditions.
    - seeds: the whole batches.
    - per_seed: episodes per batch.
    Outputs: {condition id: {episode seed: record}}.
    """
    want = [plan.episode_seed(s, k) for s in seeds for k in range(per_seed)]
    return {cid(c): {e: index[cid(c)][e] for e in want} for c in conds}


def write_csv(path, rows):
    """
    Description: Writes rows of flat dicts as CSV, with the union of their keys as columns.
    Inputs:
    - path: the CSV file.
    - rows: the rows.
    Outputs: none.
    """
    rows = [{k: v for k, v in r.items() if not isinstance(v, (dict, list))} for r in rows]
    cols = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def pct(k, n):
    """
    Description: k of n as a percentage, rounded to two places.
    Inputs:
    - k, n: the count and the total.
    Outputs: the percentage, or None when n is 0.
    """
    return round(100.0 * k / n, 2) if n else None


def results_md(s):
    """
    Description: The results summary in Markdown, with every number the figures show and where it came from.
    Inputs:
    - s: the full summary.
    Outputs: the Markdown text.
    """
    p = s["primary"]
    lines = ["# Retry under noise: results", "",
             f"Generated from {s['records']} episode records ({s['errors']} errors) by `analyze.py`. "
             "Every analysis uses only whole seed batches, so its comparisons are paired.", "",
             "## Primary comparison at 6 mm and 2°", "",
             f"Rule, fixed before the run: {p['rule']}.", "",
             f"Seed batches used: {len(p['seeds'])} of 10, so {p['episodes_per_condition']} episodes per condition.",
             f"Verdict: **{p['verdict']}**.", "",
             "| Condition | Success within 3 tries | Seed mean ± sd | Wilson 95% | First try | Mean tries | CPU s per episode | Rehearsals that changed the aim |",
             "|---|---|---|---|---|---|---|---|"]
    for r in p["conditions"]:
        lines.append(f"| {r['role']}. {r['label']} | {r['success_pct']}% | {r['seed_mean_pct']} ± {r['seed_sd_pct']} | "
                     f"{r['wilson_low_pct']}–{r['wilson_high_pct']} | {r['first_try_pct']}% | {r['mean_tries']} | "
                     f"{r['cpu_s_mean']} | {r['rehearsal_changed_pct'] if r['rehearsals'] else '—'} |")
    lines += ["", "| Comparison | Role | Difference (points) | 95% paired bootstrap | Seed sd (points) | Pairs | Only x held | Only y held |",
              "|---|---|---|---|---|---|---|---|"]
    for d in p["differences"]:
        lines.append(f"| {d['comparison']} | {d['role']} | {d['diff_pts']} | {d['ci_low_pts']} to {d['ci_high_pts']} | "
                     f"{d.get('seed_sd_pts', '')} | {d['pairs']} | {d.get('x_only_held', '')} | {d.get('y_only_held', '')} |")
    lines += ["", "Per-seed differences, seed batches 1 to 10 in order:", ""]
    for d in p["differences"]:
        lines.append(f"- {d['comparison']}: {', '.join(f'{v:g}' for v in d.get('seed_diffs_pts', []))}")
    if p.get("second_try"):
        lines += ["", "Second tries, where a policy and looking again see the same block and differ only in the aim:", "",
                  "| Policy | Pairs reaching try 2 | Aim changed | Changed: only policy held | Changed: only look again held | Changed: both held | Changed: neither | Aim kept | Kept but outcomes differ |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for t in p["second_try"]:
            lines.append(f"| {t['policy']} | {t['pairs']} | {t['changed']} | {t['changed_x_only']} | {t['changed_y_only']} | "
                         f"{t['changed_both']} | {t['changed_neither']} | {t['kept']} | {t['kept_disagree']} |")
    lines += ["", "## Noise grid", "", "Success within three tries for looking again, and the paired differences, by cell.", "",
              "| Camera mm | Motor ° | Batches | Look again % | Riz rehearsal % | Averaged looks % | B − A (95%) | D − A (95%) |",
              "|---|---|---|---|---|---|---|---|"]
    for c in s["grid"]["cells"]:
        lines.append(f"| {c['cam']:g} | {c['motor']:g} | {len(c['seeds'])} | {c['A']} | {c['B']} | {c['D']} | "
                     f"{c['B-A']} ({c['B-A_ci'][0]} to {c['B-A_ci'][1]}) | {c['D-A']} ({c['D-A_ci'][0]} to {c['D-A_ci'][1]}) |")
    for name, v in s["grid"].get("pooled", {}).items():
        lines.append(f"\nPooled over all {len(s['grid']['cells'])} cells (exploratory), {name}: {v['diff_pts']} points, "
                     f"95% paired bootstrap {v['ci_low_pts']} to {v['ci_high_pts']}, over {v['pairs']} pairs.")
    lines += ["", "## Copies per aim", ""]
    for c in s["copies"]["cells"]:
        lines += [f"At {c['cam']:g} mm and {c['motor']:g}°, over {len(c['seeds']) * 40} episodes per condition, "
                  f"looking again held {c['look']['success_pct']}% at {c['look']['cpu_s_mean']} CPU s per episode.", "",
                  "| Copies per aim | Success % | Minus look again (95%) | CPU s per episode | Rehearsals that changed the aim % | No copy held % |",
                  "|---|---|---|---|---|---|"]
        for r in c["curve"]:
            v = r["vs_look"]
            lines.append(f"| {r['copies']} | {r['success_pct']} | {v['diff_pts']} ({v['ci_low_pts']} to {v['ci_high_pts']}) | "
                         f"{r['cpu_s_mean']} | {r['rehearsal_changed_pct']} | {r['rehearsal_none_held_pct']} |")
        lines.append("")
    lines += ["## Wrong-world copies", ""]
    sup = s["superseded_records"]
    if sup.get("mass"):
        lines += [f"{sup['mass']} records of copies with a changed block mass come from the first launch, "
                  "whose copies kept the true block's derived constants (no `mj_setConst`) and went numerically "
                  "unstable. They stay in results.jsonl but are left out here; the mass rows below are the rerun.", ""]
    if sup.get("friction"):
        lines += [f"{sup['friction']} records of copies with a changed friction come from the first launch, which scaled "
                  "only the block's own friction. The jaws outrank the block in contact priority, so that never reached "
                  "the grasp: x0.5 changed no contact at all and x1.5 changed only the block on the floor. They stay in "
                  "results.jsonl but are left out here; the friction rows below are the rerun, which scales the sliding "
                  "friction of every geom in the copies' world, so every contact the block makes changes.", ""]
    if sup.get("other"):
        lines += [f"{sup['other']} further records have conditions the plan no longer builds; they are left out.", ""]
    for c in s["wrong_world"]["cells"]:
        lines += [f"At {c['cam']:g} mm and {c['motor']:g}°, {len(c['seeds']) * 40} episodes per condition.", "",
                  "| Condition | Success % | Minus correct copies, points (95% interval) | Unstable copies |", "|---|---|---|---|"]
        for b in c["bars"]:
            v = b["vs_right"]
            diff = f"{v['diff_pts']} ({v['ci_low_pts']} to {v['ci_high_pts']})" if v else "—"
            lines.append(f"| {b['label']} | {b['success_pct']} | {diff} | {b['unstable_copies']} of {b['copies_run']} |")
        lines.append("")
    env = s["env"]
    if env:
        launches = env.get("launches", [])
        lines += ["## For the reproducibility statement", "",
                  f"- Python {env.get('python')}, MuJoCo {env.get('mujoco')}, NumPy {env.get('numpy')}, Pillow {env.get('pillow')}.",
                  f"- Riz commit `{env.get('riz_commit', '')[:7]}`{' with uncommitted changes' if env.get('riz_dirty') else ''}; "
                  f"MuJoCo Menagerie commit `{env.get('menagerie_commit', '')[:7]}`.",
                  f"- Machine: {env.get('machine')}, {env.get('cpu_count')} logical CPUs, {env.get('os')}.",
                  f"- Launches: {len(launches)}; " + "; ".join(
                      f"{l['start']} to {l['end'] or 'not finished'}, {l['episodes']} episodes, {l['cpu_h']} CPU-hours, "
                      f"{l['workers']} workers" for l in launches) + ".",
                  f"- Trims: {'; '.join(t for l in launches for t in l['trims']) or 'none'}.", ""]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
