"""Runs the retry-under-noise queue in a pool of worker processes, resumably, until it finishes or hits its stop time.

Usage: python run.py --stop 2026-12-16T12:45-08:00 [--workers 10] [--parts primary,grid,copies,wrong_world]
       [--out results] [--smoke]

Contents:
- main: runs every part in order, one seed batch at a time, and trims the queue when the run falls behind
- run_batch: runs one seed batch of one part and appends each finished episode to the results file
- project_and_trim: projects the finish time from what has run so far and applies TRIMS until it fits
- work: the worker's entry point: one episode, with any error caught and recorded
- helpers: load_done, batch_tasks, write_progress, write_env, log, now
"""
import os

for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):   # one thread per worker
    os.environ.setdefault(_var, "1")

import argparse
import copy
import json
import multiprocessing as mp
import platform
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import plan  # noqa: E402

STOP_MARGIN_S = 15 * 60       # the projection must finish this long before the stop time
ERROR_PAUSE_RATE = 0.02       # a condition erroring on more than this share of its episodes is paused
ERROR_PAUSE_MIN = 25          # ...once it has at least this many episodes


def main():
    args = parse_args()
    out = (HERE / args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    results, stop = out / "results.jsonl", datetime.fromisoformat(args.stop).timestamp()
    parts = [copy.deepcopy(p) for p in plan.PARTS if p["name"] in args.parts.split(",")]
    if args.smoke:                               # 3 episodes of seed 1, at 6 mm and 2 degrees only
        for p in parts:
            p["seeds"], p["per_seed"], p["cells"] = p["seeds"][:1], 3, [plan.PRIMARY]
    done, errors = load_done(results)
    state = {"start": now(), "stop": stop, "trims": [], "paused": set(), "cpu": 0.0, "est": 0.0,
             "episodes": 0, "workers": args.workers, "done_by_part": {}}
    write_env(out, args, state)
    log(out, f"start: {len(done)} episodes already done, stop at {args.stop}, {args.workers} workers")

    with mp.get_context("spawn").Pool(args.workers, maxtasksperchild=200) as pool:
        for i, part in enumerate(parts):
            for s in part["seeds"]:
                if now() >= stop:
                    break
                ok = run_batch(pool, part, s, results, done, errors, state, out)
                if not ok:
                    log(out, "stop time reached: workers stopped")
                    pool.terminate()
                    write_env(out, args, state)
                    return
            log(out, f"part {part['name']} finished")
            if i + 1 < len(parts) and not args.smoke:
                project_and_trim(parts[i + 1:], done, state, out)
    state["end"] = now()
    write_env(out, args, state)
    log(out, "all parts finished")


def run_batch(pool, part, s, results, done, errors, state, out):
    """
    Description: Runs every episode of seed batch s of one part that isn't already done.
    Inputs:
    - pool: the worker pool.
    - part: the part, possibly trimmed.
    - s: the seed batch.
    - results: the results file, appended to and flushed after each episode.
    - done: the set of finished episode keys, updated.
    - errors: errors and episode counts per condition, updated.
    - state: the run's shared state.
    - out: the output folder.
    Outputs: False if the stop time came first, else True.
    """
    tasks = batch_tasks(part, s, done, state["paused"])
    if not tasks:
        return True
    t0 = now()
    with results.open("a", encoding="utf-8") as f:
        for rec in pool.imap_unordered(work, tasks, chunksize=1):
            rec["part"], rec["s"] = part["name"], s
            f.write(json.dumps(rec) + "\n")
            f.flush()
            k = plan.key(rec["cond"], rec["eseed"])
            done.add(k)
            ck = json.dumps(rec["cond"], sort_keys=True)
            n, e = errors.get(ck, (0, 0))
            errors[ck] = (n + 1, e + ("error" in rec))
            if errors[ck][0] >= ERROR_PAUSE_MIN and errors[ck][1] / errors[ck][0] > ERROR_PAUSE_RATE \
                    and ck not in state["paused"]:
                state["paused"].add(ck)
                log(out, f"paused after {errors[ck][1]} errors in {errors[ck][0]} episodes: {ck}")
            state["cpu"] += rec.get("cpu_s", 0.0)
            state["est"] += plan.est_cpu(rec["cond"])
            state["episodes"] += 1
            state["done_by_part"][part["name"]] = state["done_by_part"].get(part["name"], 0) + 1
            if state["episodes"] % 25 == 0:
                write_progress(out, state)
            if now() >= state["stop"]:
                return False
    log(out, f"{part['name']} seed {s}: {len(tasks)} episodes in {now() - t0:.0f} s")
    write_progress(out, state)
    return True


def project_and_trim(remaining, done, state, out):
    """
    Description: Projects the finish from the measured CPU rate and the estimated cost of what remains,
    then applies plan.TRIMS in order until the projection ends STOP_MARGIN_S before the stop time.
    Inputs:
    - remaining: the parts still to run, trimmed in place.
    - done: the finished episode keys.
    - state: the run's state, including the CPU spent and the trims made.
    - out: the output folder.
    Outputs: none.
    """
    elapsed = max(1.0, now() - state["start"])
    throughput = state["cpu"] / elapsed                          # CPU seconds done per wall second
    scale = state["cpu"] / state["est"] if state["est"] else 1.0  # measured cost over estimated, this launch

    def finish():
        todo = sum(plan.est_cpu(c) for p in remaining for s in p["seeds"]
                   for c, _ in batch_tasks(p, s, done, state["paused"]))
        return now() + todo * scale / max(throughput, 1e-6)

    projected = finish()
    log(out, f"projection: {throughput:.1f} CPU-s per s, cost scale {scale:.2f}, "
             f"finish {datetime.fromtimestamp(projected):%H:%M}")
    for name, why, change in plan.TRIMS:
        if projected <= state["stop"] - STOP_MARGIN_S:
            break
        for p in remaining:
            if p["name"] == name:
                p.update(copy.deepcopy(change))
                state["trims"].append(f"{datetime.now():%H:%M} {name}: {why}")
                projected = finish()
                log(out, f"trim {name}: {why}; finish now {datetime.fromtimestamp(projected):%H:%M}")


def work(task):
    """
    Description: The worker's entry point: one episode, with any error caught so it counts but never kills
    the run.
    Inputs:
    - task: (condition, episode seed).
    Outputs: the episode record, with an "error" field if it failed.
    """
    cond, eseed = task
    try:
        from episode import run_episode
        return run_episode(cond, eseed)
    except Exception as exc:                     # recorded and counted toward pausing the condition
        return {"cond": cond, "eseed": eseed, "error": f"{type(exc).__name__}: {exc}", "held": False,
                "held_first": False, "n_tries": 0, "tries": [], "rehearsals": [], "cpu_s": 0.0}


def parse_args():
    """
    Description: Reads the command line.
    Inputs: none
    Outputs: the parsed arguments.
    """
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--stop", required=True, help="ISO time to stop, with its UTC offset")
    p.add_argument("--workers", type=int, default=10)
    p.add_argument("--parts", default=",".join(p["name"] for p in plan.PARTS))
    p.add_argument("--out", default="results")
    p.add_argument("--smoke", action="store_true", help="5 episodes of the first seed of each part")
    return p.parse_args()


def load_done(results):
    """
    Description: The episodes already in the results file, so a restart skips them. A half-written last
    line from a crash is ignored, and that episode runs again.
    Inputs:
    - results: the results file.
    Outputs: (the set of finished keys, error and episode counts per condition).
    """
    done, errors = set(), {}
    if results.exists():
        for line in results.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            done.add(plan.key(rec["cond"], rec["eseed"]))
            ck = json.dumps(rec["cond"], sort_keys=True)
            n, e = errors.get(ck, (0, 0))
            errors[ck] = (n + 1, e + ("error" in rec))
    return done, errors


def batch_tasks(part, s, done, paused):
    """
    Description: The episodes of seed batch s of a part that still need to run, in a fixed order.
    Inputs:
    - part: the part.
    - s: the seed batch.
    - done: the finished keys.
    - paused: the conditions paused for errors.
    Outputs: a list of (condition, episode seed).
    """
    tasks, seen = [], set()
    for k in range(part["per_seed"]):
        eseed = plan.episode_seed(s, k)
        for cond in plan.conditions(part):
            key = plan.key(cond, eseed)
            if key in done or key in seen or json.dumps(cond, sort_keys=True) in paused:
                continue
            seen.add(key)
            tasks.append((cond, eseed))
    return tasks


def write_progress(out, state):
    """
    Description: Writes progress.json: episodes done per part, CPU spent and the run's elapsed time.
    Inputs:
    - out: the output folder.
    - state: the run's state.
    Outputs: none.
    """
    elapsed = now() - state["start"]
    (out / "progress.json").write_text(json.dumps({
        "updated": datetime.now().isoformat(timespec="seconds"), "elapsed_h": round(elapsed / 3600, 2),
        "episodes_this_launch": state["episodes"], "by_part": state["done_by_part"],
        "cpu_h": round(state["cpu"] / 3600, 2), "cpu_per_wall": round(state["cpu"] / max(elapsed, 1), 2),
        "trims": state["trims"], "paused": sorted(state["paused"])}, indent=1), encoding="utf-8")


def write_env(out, args, state):
    """
    Description: Writes env.json: versions, the Riz commit, the machine, the workers, the times and the
    trims, which the reproducibility statement needs.
    Inputs:
    - out: the output folder.
    - args: the command line.
    - state: the run's state.
    Outputs: none.
    """
    import mujoco
    import numpy
    import PIL
    git = lambda *a: subprocess.run(["git", *a], cwd=HERE, capture_output=True, text=True).stdout.strip()
    env_path = out / "env.json"
    launches = json.loads(env_path.read_text(encoding="utf-8")).get("launches", []) if env_path.exists() else []
    entry = {"start": datetime.fromtimestamp(state["start"]).isoformat(timespec="seconds"),
             "end": datetime.fromtimestamp(state["end"]).isoformat(timespec="seconds") if "end" in state else None,
             "stop": args.stop, "workers": args.workers, "parts": args.parts, "smoke": args.smoke,
             "episodes": state["episodes"], "cpu_h": round(state["cpu"] / 3600, 2), "trims": state["trims"],
             "paused": sorted(state["paused"])}
    if launches and launches[-1]["start"] == entry["start"]:
        launches[-1] = entry
    else:
        launches.append(entry)
    env_path.write_text(json.dumps({
        "python": platform.python_version(), "mujoco": mujoco.__version__, "numpy": numpy.__version__,
        "pillow": PIL.__version__, "riz_commit": git("rev-parse", "HEAD"),
        "riz_dirty": bool(git("status", "--porcelain")), "menagerie_commit": "98a70c569c4c1b6da467a20012f766ee1f8dc521",
        "machine": platform.processor(), "cpu_count": os.cpu_count(), "os": platform.platform(),
        "launches": launches}, indent=1), encoding="utf-8")


def log(out, text):
    """
    Description: Appends a timestamped line to run_log.txt and prints it.
    Inputs:
    - out: the output folder.
    - text: the line.
    Outputs: none.
    """
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {text}"
    print(line, flush=True)
    with (out / "run_log.txt").open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def now():
    """
    Description: The wall-clock time in seconds.
    Inputs: none
    Outputs: a float timestamp.
    """
    return time.time()


if __name__ == "__main__":
    main()
