"""Draws one figure: the four retry policies on MuJoCo 3.17.0 and 4.2.0, with Hermes + gpt-6-astra beside them.

Usage: python make_figure.py [--versions results_mj4/analysis/version_check.json]
                             [--hermes hermes/analysis_k0-39/summary.json] [--out results_mj4/analysis]

Each point is success within 3 picks at 6 mm and 2 degrees, with its 95% Wilson interval.

APIs: main, rows, same_episodes_note.
"""
import argparse
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
SURFACE, TEXT, TEXT2, GRID = "#ffffff", "#191919", "#666666", "#e6e6e6"
AGENT = "Served host + plugin (4.2.0)"
SERIES = {"MuJoCo 3.17.0": "#257de0", "MuJoCo 4.2.0": "#f47230", AGENT: "#00b894"}
PROMPTS = {"t1": '"Pick up the block."', "t2": '"Pick up the block, then put it back."'}
FOLLOWERS = {"mj4": "Scripted follower\nplugin's flow (blind first pick)", "mj4-look": "Scripted follower\nlooks before the first pick"}


def main():
    """
    Description: Reads the two summaries and writes fig_versions_hermes.png.
    Inputs: none
    Outputs: none
    """
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--versions", default=str(HERE / "results_mj4" / "analysis" / "version_check.json"))
    p.add_argument("--hermes", default=str(HERE / "hermes" / "analysis_k0-39" / "summary.json"))
    p.add_argument("--scripted", default=str(HERE / "hermes" / "scripted" / "scripted_summary.json"))
    p.add_argument("--out", default=str(HERE / "results_mj4" / "analysis"))
    a = p.parse_args()
    v = json.loads(Path(a.versions).read_text(encoding="utf-8"))
    h = json.loads(Path(a.hermes).read_text(encoding="utf-8")) if Path(a.hermes).exists() else None
    sc = json.loads(Path(a.scripted).read_text(encoding="utf-8")) if Path(a.scripted).exists() else None
    data = rows(v, h, sc)
    labels = list(dict.fromkeys(d[0] for d in data))
    fig, ax = plt.subplots(figsize=(9.2, 0.62 * len(labels) + 1.8), dpi=200)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    lows = [d[3] for d in data]
    x0 = max(0, 10 * int((min(lows) - 2) // 10))
    for label, series, pct, lo, hi, n in data:
        row = len(labels) - 1 - labels.index(label)
        twin = sum(d[0] == label for d in data) > 1
        y = row + (0.17 if series == "MuJoCo 3.17.0" else -0.17) if twin else row
        c = SERIES[series]
        ax.plot([lo, hi], [y, y], color=c, lw=2, solid_capstyle="round", zorder=2)
        ax.plot(pct, y, "o", ms=7, color=c, mec=SURFACE, mew=2, zorder=3)
        ax.text(1.02, y, f"{pct:.1f}%  ({lo:.0f}–{hi:.0f}), n = {n}", transform=ax.get_yaxis_transform(),
                va="center", ha="left", fontsize=7.5, color=TEXT, clip_on=False)
    n_agent = sum(1 for d in dict((d[0], d[1]) for d in data).values() if d == AGENT)
    if n_agent and n_agent < len(labels):
        ax.axhline(n_agent - 0.5, color=GRID, lw=1)
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(list(reversed(labels)), fontsize=8.5, color=TEXT)
    ax.set_ylim(-0.6, len(labels) - 0.4)
    ax.set_xlim(x0, 101.5)
    ax.set_xticks(range(x0, 101, 10))
    ax.set_xlabel("Held within 3 picks (%), with 95% Wilson interval", fontsize=9, color=TEXT2)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(axis="x", colors=TEXT2, labelsize=8)
    ax.tick_params(axis="y", length=0)
    handles = [plt.Line2D([], [], marker="o", ls="-", lw=2, ms=7, color=c, label=s) for s, c in SERIES.items()
               if any(d[1] == s for d in data)]
    ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3, frameon=False, fontsize=8,
              labelcolor=TEXT)
    ax.set_title("Retry under noise at 6 mm camera noise and 2° joint noise", loc="left", fontsize=10.5,
                 color=TEXT, pad=26)
    if n_agent:
        fig.text(0.01, 0.01, "Sweep rows: all 1,000 episodes of the cell, run by episode.py, with no watchdog.\n"
                             "Served-host rows: n of the sweep's own episodes (block start and seed), run through the "
                             "plugin's tools and the host's watchdog.\n"
                             + same_episodes_note(Path(a.hermes).with_name("results.csv"),
                                                  Path(a.scripted).with_name("per_episode.csv")),
                 fontsize=7, color=TEXT2, ha="left", va="bottom", linespacing=1.4)
    fig.tight_layout(rect=(0, 0.085, 0.8, 1))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "fig_versions_hermes.png", facecolor=SURFACE)
    print(out / "fig_versions_hermes.png")


def rows(v, h, sc=None):
    """
    Description: The figure's points, top to bottom: each policy on 3.17.0 then 4.2.0, then each Hermes prompt,
    then the scripted followers on the same served host.
    Inputs:
    - v: version_check.json's contents.
    - h: the Hermes summary.json's contents, or None.
    - sc: scripted_summary.json's contents, or None.
    Outputs: a list of (label, series, pct, low, high, n).
    """
    out = []
    for ro, rn in zip(v["primary_old"]["conditions"], v["primary_new"]["conditions"]):
        for r, s in ((ro, "MuJoCo 3.17.0"), (rn, "MuJoCo 4.2.0")):
            out.append((f"{r['role']}: {r['label']}", s, r["success_pct"], r["wilson_low_pct"], r["wilson_high_pct"],
                        r["episodes"]))
    for key, p in sorted((h or {}).get("prompts", {}).items()):
        out.append((f"Hermes + gpt-6-astra\n{PROMPTS.get(key, key)}", AGENT, p["held_within_3_pct"],
                    p["wilson"][0], p["wilson"][1], p["runs"]))
    for key, label in FOLLOWERS.items():
        r = (sc or {}).get("runs", {}).get(key)
        if r:
            out.append((label, AGENT, r["held_within_3_pct"], r["wilson"][0], r["wilson"][1], r["episodes"]))
    return out


def same_episodes_note(hermes_csv, per_episode_csv):
    """
    Description: The footer's last lines. The served-host rows hold different episodes, so this gives Hermes and
    the plugin's-flow follower on exactly the episodes of the Hermes rows shown, per prompt.
    Inputs:
    - hermes_csv: results.csv beside the Hermes summary the figure plots.
    - per_episode_csv: scripted/per_episode.csv, with the follower's result on each episode.
    Outputs: the text.
    """
    if not (hermes_csv.exists() and per_episode_csv.exists()):
        return "The rows hold different episodes."
    follower = {int(r["k"]): r["mj4_held3"] for r in csv.DictReader(open(per_episode_csv, encoding="utf-8"))}
    runs = {}
    for r in csv.DictReader(open(hermes_csv, encoding="utf-8")):
        runs.setdefault(r["prompt"], []).append((r["held_within_3"] == "True", follower.get(int(r["k"]))))
    parts = []
    for pr, pairs in sorted(runs.items()):
        both = [(h, int(f)) for h, f in pairs if f not in (None, "")]
        parts.append(f"{pr}: Hermes {sum(h for h, _ in both)} of {len(both)}, follower {sum(f for _, f in both)} of "
                     f"{len(both)}")
    return ("The rows hold different episodes. On exactly the Hermes episodes, held within 3 picks:\n"
            + "; ".join(parts) + " (hermes/scripted/per_episode.csv).")


if __name__ == "__main__":
    main()
