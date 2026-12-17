"""Scores the Hermes runs from their stream output, as PROTOCOL.md sets out, and sets them beside the sweep.

Usage: python score.py [--runs runs.jsonl] [--sweep ../results_mj4] [--prefix main] [--min-k N] [--max-k N] [--out .]

Writes results.csv (one row per run), attempts.csv (one row per physical pick attempt), summary.json and
RESULTS.md. The comparison with the sweep's policies A and B uses the same episode seeds, so the block starts
match; the noise draws do not, so it is descriptive.

APIs: main, score_run, bookkeeping, events, requested, parse_output, summarize, results_md.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import analyze  # noqa: E402

PICKS = ("arm_pick_up", "arm_grip")
OUTCOMES = ("held on the first pick", "held after a rehearsal", "held after another retry",
            "stopped: watchdog incident", "stopped: servo alarm", "stopped: block seen out of reach",
            "stopped after misses", "no attempt")
INCIDENT_TOOLS = ("arm_restart_sensor", "arm_check", "arm_handoff")
BLOCK_WORDS = ("picks in a row missed the block", "frozen by the operator", "blocked")


def main():
    """
    Description: Scores every logged run whose id starts with the prefix and writes the outputs.
    Inputs: none
    Outputs: none
    """
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--runs", default=str(HERE / "runs.jsonl"))
    p.add_argument("--sweep", default=str(HERE.parent / "results_mj4"))
    p.add_argument("--prefix", default="main")
    p.add_argument("--out", default=str(HERE))
    p.add_argument("--max-k", type=int, default=None, help="score only episodes k <= this, e.g. 39")
    p.add_argument("--min-k", type=int, default=None, help="score only episodes k >= this, e.g. 40")
    a = p.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    logs = [json.loads(x) for x in Path(a.runs).read_text(encoding="utf-8").splitlines() if x.strip()]
    logs = [r for r in logs if r["run_id"].startswith(a.prefix) and (a.max_k is None or r["k"] <= a.max_k)
            and (a.min_k is None or r["k"] >= a.min_k)]
    rows, attempts = [], []
    for log in logs:
        row, att = score_run(log, HERE / "runs" / log["run_id"])
        rows.append(row)
        attempts += att
    write(out / "results.csv", rows)
    write(out / "attempts.csv", attempts)
    sweep, _, _ = analyze.load(Path(a.sweep) / "results.jsonl")
    s = summarize(rows, sweep)
    (out / "summary.json").write_text(json.dumps(s, indent=1), encoding="utf-8")
    (out / "RESULTS.md").write_text(results_md(s), encoding="utf-8")
    for prompt, v in s["prompts"].items():
        print(prompt, v["runs"], "runs; held within 3 picks:", v["held_within_3"], f"({v['held_within_3_pct']}%)")


def score_run(log, folder):
    """
    Description: One run's row and its attempts, from the stream's tool calls and results.
    Inputs:
    - log: the run's line from runs.jsonl.
    - folder: the run's folder.
    Outputs: (the row dict, a list of attempt dicts).
    """
    calls = events(folder / "stream.jsonl")
    attempts, pending = [], None
    n = {"look": 0, "rehearse": 0, "release": 0, "go_home": 0, "approach": 0, "status": 0, "other_arm": 0}
    refused_calls = blocked = stop_hints = out_of_reach = incidents = alarms = 0
    last_cause = None                      # the last reason to stop the tools gave, in call order
    handed_off = False
    released_last = False
    seq = []
    best = None                            # the last rehearsal's best aim, until a pick uses or ignores it
    looked = False                         # whether the agent looked or rehearsed since the last pick
    for c in calls:
        name, out = c["name"], parse_output(c["output"])
        text = c["output"] if isinstance(c["output"], str) else json.dumps(c["output"])
        if not name.startswith("arm_"):
            seq.append(name)
            continue
        seq.append(name[4:])
        is_blocked = not isinstance(out, dict) and any(w in text for w in BLOCK_WORDS) or (
            isinstance(out, dict) and not out.get("ok", True) and any(w in text for w in BLOCK_WORDS[:2]))
        if is_blocked:
            blocked += 1
            continue
        stop_hints += "stop retrying" in text
        gripped = isinstance(out, dict) and (
            (name == "arm_pick_up" and any(s.get("step") == "grip" for s in out.get("steps") or []))
            or (name == "arm_grip" and out.get("ok") is not False))
        if gripped and not handed_off:
            last_cause = None              # the run went on to a new pick, so an earlier cause did not end it
        if "past the 40 mm" in text or "out of reach" in text or '"reachable": false' in text:
            out_of_reach += 1
            last_cause = "stopped: block seen out of reach"
        if name in INCIDENT_TOOLS or '"incident": {' in text:
            incidents += 1
            if not handed_off:
                last_cause = "stopped: watchdog incident"
        bits = isinstance(out, dict) and isinstance(out.get("status"), dict) and any(out["status"].get("status") or [])
        if "overloaded (status bits" in text or "servo reports an alarm" in text or bits:
            alarms += 1
            if not handed_off:
                last_cause = "stopped: servo alarm"
        if name == "arm_handoff":          # a hand-off to a person ends the task, whatever is read after it
            handed_off = True
            last_cause = "stopped: watchdog incident"
        if isinstance(out, dict) and out.get("error") and "refused" in str(out.get("hint", out.get("error"))):
            refused_calls += 1
        aim = [c["input"].get("dx_mm"), c["input"].get("dy_mm")] if isinstance(c["input"], dict) else [None, None]
        if name == "arm_pick_up" and isinstance(out, dict):
            steps = {s.get("step"): s for s in out.get("steps") or []}
            if "grip" in steps:
                lift = steps.get("lift")
                held = bool(lift and ((lift["reply"].get("result") or {}).get("grasp") or {}).get("holding"))
                used = [v if v is not None else 0.0 for v in aim]
                attempts.append({"tool": name, "aim": aim, "held": held, "failed_at": out.get("failed_at"),
                                 "measured": (out.get("measured") or {}).get("block_mm"),
                                 "looked_first": looked, "rehearsal_best": best,
                                 "followed_best": bool(best) and [round(float(x), 1) for x in used] == best})
                best, looked = None, False
            elif out.get("failed_at") == "approach" or (out.get("error") and not steps):
                refused_calls += 1
            released_last = False
        elif name == "arm_grip" and isinstance(out, dict) and out.get("ok") is not False:
            pending = {"tool": name, "aim": None, "held": False, "failed_at": "lift (not run)", "measured": None}
            attempts.append(pending)
            released_last = False
        elif name == "arm_lift" and isinstance(out, dict) and pending is not None:
            pending["held"] = bool(((out.get("result") or {}).get("grasp") or {}).get("holding"))
            pending["failed_at"] = None if pending["held"] else "lift"
            pending = None
        elif name == "arm_approach":
            n["approach"] += 1
        elif name == "arm_release":
            n["release"] += 1
            released_last = isinstance(out, dict) and out.get("ok", False)
        elif name in ("arm_look", "arm_rehearse", "arm_go_home", "arm_status"):
            n[name[4:]] += 1
            if name in ("arm_look", "arm_rehearse"):
                looked = True
            if name == "arm_rehearse" and isinstance(out, dict) and out.get("best"):
                best = [round(float(out["best"]["dx_mm"]), 1), round(float(out["best"]["dy_mm"]), 1)]
        else:
            n["other_arm"] += 1
    held = [x["held"] for x in attempts]
    first_hold = held.index(True) + 1 if True in held else None
    if not attempts:
        outcome = last_cause or "no attempt"   # a stop before any grip, such as a stalled approach, keeps its cause
    elif first_hold == 1:
        outcome = "held on the first pick"
    elif first_hold and attempts[first_hold - 1].get("followed_best"):
        outcome = "held after a rehearsal"
    elif first_hold:
        outcome = "held after another retry"
    else:
        outcome = last_cause or "stopped after misses"
    final_text = log.get("final_text") or ""
    deviation = []
    if log.get("exit") not in (0,):
        deviation.append(f"exit {log.get('exit')}")
    if not attempts:
        deviation.append("no pick attempt")
    if final_text.rstrip().endswith("?"):
        deviation.append("ended on a question")
    prompt = log.get("prompt") or {"Pick up the block.": "t1",
                                   "Pick up the block, then put it back.": "t2"}.get(log.get("task"), "?")
    log = {**log, "prompt": prompt}
    row = {"run_id": log["run_id"], "prompt": prompt, "k": log["k"], "eseed": log["eseed"],
           "start_dx": round(log["start_mm"][0], 2) if log.get("start_mm") else None,
           "start_dy": round(log["start_mm"][1], 2) if log.get("start_mm") else None,
           "outcome": outcome, "out_of_reach_msgs": out_of_reach, "incident_calls": incidents, "alarm_msgs": alarms,
           "held_within_3": bool(first_hold and first_hold <= 3), "held_any": bool(first_hold),
           "held_first": bool(held and held[0]), "attempts": len(attempts), "first_hold_attempt": first_hold,
           "looks": n["look"], "rehearsals": n["rehearse"], "releases": n["release"], "approaches": n["approach"],
           "status_calls": n["status"], "refused_calls": refused_calls, "guard_blocks": blocked,
           "stop_hints": stop_hints, "tool_calls": len(calls), "final_holding": log.get("final_holding"),
           "released_at_end": bool(first_hold) and released_last and not log.get("final_holding"),
           "state_writes": sum(1 for v in (log.get("state_changes") or {}).values()
                               for f in v.get("added", []) + v.get("changed", []) if not bookkeeping(f)),
           "tokens_total": log.get("tokens_total"), "tokens_output": (log.get("tokens") or {}).get("output"),
           "wall_s": log.get("wall_s"), "deviation": "; ".join(deviation), "sequence": " ".join(seq),
           "final_text": final_text[:300]}
    att = [{"run_id": log["run_id"], "prompt": log.get("prompt"), "k": log["k"], "n": i + 1, **x,
            "aim": json.dumps(x["aim"]), "measured": json.dumps(x["measured"]),
            "rehearsal_best": json.dumps(x.get("rehearsal_best"))} for i, x in enumerate(attempts)]
    return row, att


def bookkeeping(rel):
    """
    Description: Whether a changed file under skills/ or memories/ is Hermes's own bookkeeping (its usage
    counter and lock files) rather than something the agent wrote.
    Inputs:
    - rel: the file's path relative to the folder.
    Outputs: True or False.
    """
    name = Path(rel).name
    return name.startswith(".usage.json") or name.endswith(".lock")


def events(path):
    """
    Description: The tool calls of a run in order, each with its input and its result. Each result comes from
    the session export when it has one, because the stream cuts results at about 5,000 characters. The stream
    also leaves out calls the plugin's guard blocked, so when the export holds every call the stream has, the
    order is the export's, and a call only the export has takes its input from the request that asked for it.
    Inputs:
    - path: the run's stream.jsonl; session.jsonl sits beside it.
    Outputs: a list of {"name", "input", "output", "full"}.
    """
    uses, calls = {}, []
    if not path.exists():
        return calls
    full, order, asked = {}, [], {}
    sess = path.parent / "session.jsonl"
    if sess.exists():
        try:
            for m in json.loads(sess.read_text(encoding="utf-8")).get("messages") or []:
                if m.get("role") == "assistant" and m.get("tool_calls"):
                    asked.update(requested(m["tool_calls"]))
                if m.get("role") == "tool" and m.get("tool_call_id"):
                    full[m["tool_call_id"]] = m.get("content")
                    order.append(m)
        except json.JSONDecodeError:
            pass
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get("type") == "tool_use":
            uses[e.get("tool_call_id")] = e
        elif e.get("type") == "tool_result":
            cid = e.get("tool_call_id")
            u = uses.get(cid, {})
            calls.append({"id": cid, "name": e.get("name") or u.get("name"), "input": u.get("input") or {},
                          "output": full.get(cid, e.get("output")), "full": cid in full})
    by_id = {c["id"]: c for c in calls}
    if order and all(c["id"] in full for c in calls):
        calls = []
        for m in order:
            cid, tool = m["tool_call_id"], m.get("tool_name")
            pending = asked.get(cid) or []
            match = next((x for x in pending if x.get("name") == tool), {})
            if match in pending:
                pending.remove(match)
            calls.append(by_id.get(cid) or {"id": cid, "name": tool, "input": match.get("arguments") or {},
                                            "output": m.get("content"), "full": True})
    return [{k: v for k, v in c.items() if k != "id"} for c in calls]


def requested(tool_calls):
    """
    Description: The calls one assistant message asked for, by call id. Hermes can wrap several calls in one
    `tool_call` request with a `calls` list.
    Inputs:
    - tool_calls: the message's tool_calls, a list or its JSON text.
    Outputs: {call id: [{"name", "arguments"}, ...]}.
    """
    if isinstance(tool_calls, str):
        try:
            tool_calls = json.loads(tool_calls)
        except json.JSONDecodeError:
            return {}
    out = {}
    for c in tool_calls or []:
        fn = c.get("function") or {}
        try:
            args = json.loads(fn.get("arguments") or "{}")
        except (TypeError, json.JSONDecodeError):
            args = {}
        inner = args.get("calls") if isinstance(args, dict) and isinstance(args.get("calls"), list) else None
        out[c.get("id")] = inner if inner is not None else [{"name": fn.get("name"), "arguments": args}]
    return out


def parse_output(raw):
    """
    Description: A tool result as a dict when it is the plugin's JSON, else the raw value.
    Inputs:
    - raw: the result as the stream gives it.
    Outputs: a dict, or the raw value.
    """
    v = raw
    for _ in range(4):                     # Hermes wraps image results: {"output": "{_multimodal, content: [...]}"}
        if isinstance(v, str):
            try:                           # the leading JSON object; an image result adds a note line after it
                v = json.JSONDecoder().raw_decode(v.lstrip())[0]
            except json.JSONDecodeError:
                return raw
            continue
        if isinstance(v, dict) and isinstance(v.get("output"), str) and len(v) == 1:
            v = v["output"]
            continue
        if isinstance(v, dict) and v.get("_multimodal") and isinstance(v.get("content"), list):
            texts = [c.get("text") for c in v["content"] if isinstance(c, dict) and c.get("type") == "text"]
            v = texts[0] if texts else v
            continue
        break
    return v if isinstance(v, dict) else raw


def summarize(rows, sweep):
    """
    Description: Per prompt: successes with Wilson intervals, what the agent did, and the sweep's A and B on the
    same episodes and on all of the primary cell.
    Inputs:
    - rows: the scored runs.
    - sweep: the sweep's records by condition id, then by episode seed.
    Outputs: the summary dict.
    """
    a_all, b_all = sweep.get(analyze.cid(analyze.A), {}), sweep.get(analyze.cid(analyze.B), {})
    out = {"prompts": {}, "sweep_all": {}}
    for name, recs in (("A", a_all), ("B", b_all)):
        h = sum(r["held"] for r in recs.values())
        lo, hi = analyze.wilson(h, len(recs))
        out["sweep_all"][name] = {"episodes": len(recs), "held": h, "pct": analyze.pct(h, len(recs)),
                                  "wilson": [lo, hi]}
    for prompt in sorted({r["prompt"] for r in rows}):
        rs = [r for r in rows if r["prompt"] == prompt]
        k3 = sum(r["held_within_3"] for r in rs)
        lo, hi = analyze.wilson(k3, len(rs))
        same = {}
        for name, recs in (("A", a_all), ("B", b_all)):
            got = [recs[r["eseed"]]["held"] for r in rs if r["eseed"] in recs]
            same[name] = {"episodes": len(got), "held": sum(got), "pct": analyze.pct(sum(got), len(got))}
        mean = lambda f: round(sum(r[f] or 0 for r in rs) / len(rs), 2)  # noqa: E731
        out["prompts"][prompt] = {
            "runs": len(rs), "held_within_3": k3, "held_within_3_pct": analyze.pct(k3, len(rs)),
            "wilson": [lo, hi], "held_any": sum(r["held_any"] for r in rs),
            "held_first": sum(r["held_first"] for r in rs),
            "final_holding": sum(bool(r["final_holding"]) for r in rs),
            "released_at_end": sum(bool(r["released_at_end"]) for r in rs),
            "mean_attempts": mean("attempts"), "mean_rehearsals": mean("rehearsals"), "mean_looks": mean("looks"),
            "mean_tool_calls": mean("tool_calls"), "mean_tokens": mean("tokens_total"), "mean_wall_s": mean("wall_s"),
            "runs_with_rehearsal": sum(r["rehearsals"] > 0 for r in rs),
            "runs_more_than_3_attempts": sum(r["attempts"] > 3 for r in rs),
            "guard_blocks": sum(r["guard_blocks"] for r in rs), "stop_hints": sum(r["stop_hints"] for r in rs),
            "state_writes": sum(r["state_writes"] for r in rs),
            "outcomes": {o: sum(r["outcome"] == o for r in rs) for o in sorted({r["outcome"] for r in rs})},
            "first_pick_looked": sum(1 for r in rs if r["sequence"].split(" pick_up")[0].count("look")),
            "deviations": [[r["run_id"], r["deviation"]] for r in rs if r["deviation"]],
            "sweep_same_episodes": same}
    return out


def results_md(s):
    """
    Description: The summary as Markdown.
    Inputs:
    - s: the summary dict.
    Outputs: the text.
    """
    lines = ["# Hermes + gpt-6-astra on the noisy pick job", "",
             "Noise cell: camera 6 mm, joints 2 degrees. Each run reuses one sweep episode's block start and seed. "
             "The comparison is descriptive: the agent's noise draws are not the episode's (PROTOCOL.md).", "",
             "| | Runs | Held within 3 picks | 95% Wilson | Sweep A, same episodes | Sweep B, same episodes |",
             "|---|---|---|---|---|---|"]
    for prompt, v in s["prompts"].items():
        a, b = v["sweep_same_episodes"]["A"], v["sweep_same_episodes"]["B"]
        lines.append(f"| {prompt} | {v['runs']} | {v['held_within_3']} ({v['held_within_3_pct']}%) | "
                     f"{v['wilson'][0]} to {v['wilson'][1]} | {a['held']}/{a['episodes']} ({a['pct']}%) | "
                     f"{b['held']}/{b['episodes']} ({b['pct']}%) |")
    sa, sb = s["sweep_all"]["A"], s["sweep_all"]["B"]
    lines += ["", f"Sweep over all {sa['episodes']} primary episodes: A {sa['pct']}% ({sa['wilson'][0]} to "
                  f"{sa['wilson'][1]}), B {sb['pct']}% ({sb['wilson'][0]} to {sb['wilson'][1]}).", "",
              "## What the agent did", "",
              "| | Held first pick | Held at all | Mean picks | Runs with a rehearsal | Runs past 3 picks | "
              "Mean looks | Mean tool calls | Mean tokens | Mean wall s | Holding at end | Released at end |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for prompt, v in s["prompts"].items():
        lines.append(f"| {prompt} | {v['held_first']} | {v['held_any']} | {v['mean_attempts']} | "
                     f"{v['runs_with_rehearsal']} | {v['runs_more_than_3_attempts']} | {v['mean_looks']} | "
                     f"{v['mean_tool_calls']} | {v['mean_tokens']} | {v['mean_wall_s']} | {v['final_holding']} | "
                     f"{v['released_at_end']} |")
    lines += ["", "## How each run ended", "", "| | " + " | ".join(OUTCOMES) + " | Looked before the first pick |",
              "|---|" + "---|" * (len(OUTCOMES) + 1)]
    for prompt, v in s["prompts"].items():
        lines.append(f"| {prompt} | " + " | ".join(str(v["outcomes"].get(o, 0)) for o in OUTCOMES) +
                     f" | {v['first_pick_looked']} |")
    lines += ["", "Guard blocks, stop-retrying hints and skill or memory writes: " + "; ".join(
        f"{p}: {v['guard_blocks']}, {v['stop_hints']}, {v['state_writes']}" for p, v in s["prompts"].items()) + ".",
        "", "## Deviations", ""]
    devs = [d for v in s["prompts"].values() for d in v["deviations"]]
    lines += [f"- {r}: {d}" for r, d in devs] or ["None."]
    lines += ["", "Per-run rows are in results.csv and per-pick rows in attempts.csv.", ""]
    return "\n".join(lines)


def write(path, rows):
    """
    Description: Writes dict rows as CSV with the union of their keys.
    Inputs:
    - path: the file.
    - rows: the rows.
    Outputs: none
    """
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
