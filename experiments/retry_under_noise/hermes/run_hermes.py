"""Runs Hermes with gpt-6-astra on the noisy pick job, one fresh sim arm host per run, and logs each run.

Usage (in WSL, with the Linux venv that has so101_host and MuJoCo):
  python run_hermes.py --name main --ks 0-39 [--tasks t1,t2] [--deadline ISO] [--cam 6 --motor 2] [--no-faults]
                       [--dry-run]

Each run reuses one experiment episode: the block starts where episode.py starts it for that episode seed, and
the host's random stream is seeded with the episode seed. Hermes's skills and memories folders are restored from
a snapshot before every run and compared with it after, so nothing an agent writes carries into the next run.
Runs already in runs.jsonl are skipped, so the driver resumes after a crash.

APIs: main, refused, run_one, gateway_stop, parse_ks, snapshot_restore, tree_diff.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import hostctl

HERE = Path(__file__).resolve().parent
HERMES = str(Path.home() / ".local" / "bin" / "hermes")
HERMES_HOME = Path.home() / ".hermes"
WORK = Path.home() / "riz-hermes"            # per-run scratch on the Linux disk
SNAP = WORK / "snapshot"                     # skills/ and memories/ as they were before the first run
SOCK = "/tmp/so101-arm.sock"                 # the plugin's default, so it reaches the host wherever it runs
TASKS = {"t1": "Pick up the block.", "t2": "Pick up the block, then put it back."}
SESSION = re.compile(r"local-[0-9a-f]{64}")
CAP = re.compile(r"usage.?limit|rate.?limit|too many requests|\b429\b|quota|limit (reached|exceeded)", re.I)


def main():
    """
    Description: Reads the command line and runs every requested run that isn't logged yet, prompts interleaved
    per episode. A run the provider refused is not logged as done: on a usage cap the driver waits and tries it
    again, and on any other refusal it stops, so a broken setup doesn't burn through the episodes.
    Inputs: none
    Outputs: none; writes under hermes/runs/.
    """
    a = args()
    out = HERE / "runs"
    out.mkdir(exist_ok=True)
    log = HERE / "runs.jsonl"
    done = set()
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(line)["run_id"])
            except (json.JSONDecodeError, KeyError):
                continue
    if not SNAP.exists():
        SNAP.mkdir(parents=True)
        for d in ("skills", "memories"):
            if (HERMES_HOME / d).exists():
                shutil.copytree(HERMES_HOME / d, SNAP / d, symlinks=True)
    if a.keep_memory:
        snapshot_restore(("memories",))           # memory starts from the snapshot, then carries over
    deadline = datetime.fromisoformat(a.deadline) if a.deadline else None
    for k in parse_ks(a.ks):
        for t in a.tasks.split(","):
            run_id = f"{a.name}-{t}-k{k:02d}"
            while run_id not in done:
                if deadline and datetime.now(timezone.utc) >= deadline:
                    print(f"deadline {a.deadline} reached before {run_id}; stopping", flush=True)
                    return
                rec = run_one(a, k, t, run_id, out / run_id)
                why = refused(rec)
                if why is None:
                    with log.open("a", encoding="utf-8") as f:
                        f.write(json.dumps(rec) + "\n")
                    done.add(run_id)
                    print(json.dumps({x: rec.get(x) for x in ("run_id", "exit", "wall_s", "final_holding",
                                                              "tokens_total", "session")}), flush=True)
                    continue
                n = len(list((HERE / "refused").glob(f"{run_id}-*"))) if (HERE / "refused").exists() else 0
                (HERE / "refused").mkdir(exist_ok=True)
                shutil.move(str(out / run_id), str(HERE / "refused" / f"{run_id}-{n}"))
                rec["refused"] = why
                with (HERE / "refused.jsonl").open("a", encoding="utf-8") as f:
                    f.write(json.dumps(rec) + "\n")
                if why != "cap":
                    print(f"{run_id}: the run was refused ({rec.get('stream_error')!r}); stopping", flush=True)
                    raise SystemExit(3)
                print(f"{run_id}: usage cap ({rec.get('stream_error')!r}); waiting {a.cap_wait} min", flush=True)
                time.sleep(60 * a.cap_wait)


def refused(rec):
    """
    Description: Whether the provider or Hermes refused a run before the model did anything.
    Inputs:
    - rec: the run's log line.
    Outputs: "cap" for a usage cap or rate limit, "other" for any other refusal, or None for a real run.
    """
    err = rec.get("stream_error") or ""
    if err and CAP.search(err):
        return "cap"
    if rec.get("exit") not in (0, "dry-run") and not rec.get("tokens_total"):
        return "other"
    return None


def run_one(a, k, t, run_id, dest):
    """
    Description: One run: restore Hermes's skills and memories, start a seeded host, plant the episode's block
    start and noise, run Hermes one-shot, then save its session export, the host's log and run record, and
    any change Hermes made to its skills or memories.
    Inputs:
    - a: the parsed command line.
    - k: the episode index within seed batch a.batch.
    - t: the prompt's key in TASKS.
    - run_id: the run's name.
    - dest: the run's folder on the shared disk.
    Outputs: the run's log line as a dict.
    """
    task = TASKS[t]
    eseed = hostctl.episode_seed(a.batch, k)
    start_mm = hostctl.episode_start(eseed)
    work = WORK / run_id
    if work.exists():
        shutil.rmtree(work)
    (work / "cwd").mkdir(parents=True)
    dest.mkdir(parents=True, exist_ok=True)
    snapshot_restore(("skills",) if a.keep_memory else ("skills", "memories"))
    rec = {"run_id": run_id, "k": k, "eseed": eseed, "start_mm": None if a.no_faults else start_mm,
           "cam_mm": None if a.no_faults else a.cam, "motor_deg": None if a.no_faults else a.motor,
           "prompt": t, "task": task, "model": a.model, "provider": a.provider, "reasoning": a.reasoning,
           "max_turns": a.max_turns, "budget_s": a.budget, "toolsets": a.toolsets,
           "keep_memory": a.keep_memory, "t_start": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    proc = hostctl.start(a.py, eseed, work / "home", SOCK, dest / "host.log")
    try:
        if not a.no_faults:
            rec["plant"] = hostctl.plant(SOCK, start_mm, a.cam, a.motor)
        rec["gateway_fresh"] = gateway_stop()        # the plugin lives in the gateway: a new one per run
        cmd = [HERMES, "chat", "--oneshot", "--source", "tool", "--format", "stream-json",
               "--max-turns", str(a.max_turns),
               "-m", a.model, "--provider", a.provider, "--reasoning", a.reasoning,
               "-t", a.toolsets, "-q", task]
        rec["cmd"] = cmd
        t0 = time.time()
        if a.dry_run:
            rec["exit"] = "dry-run"
        else:
            with open(dest / "stream.jsonl", "w", encoding="utf-8") as so, \
                 open(dest / "hermes_stderr.txt", "w", encoding="utf-8") as se:
                try:
                    rec["exit"] = subprocess.run(cmd, cwd=work / "cwd", stdout=so, stderr=se, stdin=subprocess.DEVNULL,
                                                 env=dict(os.environ, SO101_SOCK=SOCK),
                                                 timeout=a.budget + 180).returncode
                except subprocess.TimeoutExpired:
                    rec["exit"] = "timeout"
        rec["wall_s"] = round(time.time() - t0, 1)
        final = hostctl.call(SOCK, "status")
        rec["final_holding"] = bool((final.get("grasp") or {}).get("holding"))
        rec["final_status"] = final
    finally:
        rec["host_clean_stop"] = hostctl.stop(proc, SOCK)
    for p in (work / "home" / "runs").glob("*.jsonl"):
        shutil.copy2(p, dest / "host_record.jsonl")
    if (work / "home" / "frames").exists():
        shutil.copytree(work / "home" / "frames", dest / "frames", dirs_exist_ok=True)
    text = "".join(p.read_text(encoding="utf-8", errors="replace")
                   for p in (dest / "stream.jsonl", dest / "hermes_stderr.txt") if p.exists())
    ids = SESSION.findall(text)
    rec["session"] = ids[-1] if ids else None
    result = {}
    for line in (dest / "stream.jsonl").read_text(encoding="utf-8", errors="replace").splitlines() \
            if (dest / "stream.jsonl").exists() else []:
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "result":
            result = ev
    rec["stream_exit"] = result.get("exit_code")
    rec["stream_error"] = result.get("error") or (None if result else "no result line")
    rec["tokens"] = result.get("tokens")
    rec["tokens_total"] = (result.get("tokens") or {}).get("total")
    rec["final_text"] = result.get("text")
    rec["duration_ms"] = result.get("duration_ms")
    if rec["session"]:
        r = subprocess.run([HERMES, "sessions", "export", "--session-id", rec["session"], "--format", "jsonl",
                            str(dest / "session.jsonl")], capture_output=True, text=True, timeout=300)
        rec["export_exit"] = r.returncode
        if r.returncode:
            (dest / "export_err.txt").write_text(r.stdout + r.stderr, encoding="utf-8")
    rec["state_changes"] = {d: tree_diff(SNAP / d, HERMES_HOME / d, dest / "state_changes" / d)
                            for d in ("skills", "memories")}
    return rec


def gateway_stop(wait_s=90.0):
    """
    Description: Stops the auto-started Hermes gateway and waits until it is gone. `hermes chat` runs every
    session inside that shared gateway, plugins included, so a fresh gateway per run gives the plugin a fresh
    miss counter.
    Inputs:
    - wait_s: how long to wait for it to exit.
    Outputs: True once no gateway is running.
    """
    subprocess.run([HERMES, "gateway", "stop"], capture_output=True, text=True, timeout=120)
    t0 = time.time()
    while time.time() - t0 < wait_s:
        r = subprocess.run([HERMES, "gateway", "status"], capture_output=True, text=True, timeout=120)
        if "not running" in (r.stdout + r.stderr):
            return True
        time.sleep(2)
    return False


def snapshot_restore(dirs=("skills", "memories")):
    """
    Description: Puts the named Hermes folders back as they were in the snapshot.
    Inputs:
    - dirs: which of skills/ and memories/ to restore.
    Outputs: none
    """
    for d in dirs:
        if not (SNAP / d).exists():
            continue
        live = HERMES_HOME / d
        if live.exists():
            shutil.rmtree(live)
        shutil.copytree(SNAP / d, live, symlinks=True)


def tree_diff(before, after, keep):
    """
    Description: Files added, removed or changed between two folders; copies of the added and changed ones go
    to `keep`.
    Inputs:
    - before: the snapshot folder.
    - after: the live folder after the run.
    - keep: where to copy what changed.
    Outputs: {"added": [...], "removed": [...], "changed": [...]} of relative paths.
    """
    def files(root):
        if not root.exists():
            return {}
        return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in root.rglob("*") if p.is_file() and not p.is_symlink()}
    b, a = files(before), files(after)
    diff = {"added": sorted(set(a) - set(b)), "removed": sorted(set(b) - set(a)),
            "changed": sorted(x for x in set(a) & set(b) if a[x] != b[x])}
    for rel in diff["added"] + diff["changed"]:
        (keep / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(after / rel, keep / rel)
    return diff


def parse_ks(spec):
    """
    Description: Episode indexes from "0-39", "3" or "0,5,7".
    Inputs:
    - spec: the text.
    Outputs: a list of ints.
    """
    ks = []
    for part in spec.split(","):
        lo, _, hi = part.partition("-")
        ks += list(range(int(lo), int(hi or lo) + 1))
    return ks


def args():
    """
    Description: Reads the command line.
    Inputs: none
    Outputs: the parsed arguments.
    """
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--name", required=True, help="run-name prefix, e.g. pilot or main")
    p.add_argument("--ks", required=True, help="episode indexes, e.g. 0-39")
    p.add_argument("--batch", type=int, default=1, help="seed batch: episode seed = 100000*batch + k")
    p.add_argument("--cam", type=float, default=6.0, help="camera noise, mm")
    p.add_argument("--motor", type=float, default=2.0, help="joint noise, degrees")
    p.add_argument("--no-faults", action="store_true", help="plain pick: no block shift, no noise")
    p.add_argument("--tasks", default="t1,t2", help="prompt keys, run in this order on each episode")
    p.add_argument("--deadline", default=None, help="ISO time with UTC offset; no run starts after it")
    p.add_argument("--cap-wait", type=int, default=15, help="minutes to wait after a usage cap")
    p.add_argument("--model", default="gpt-6-astra")
    p.add_argument("--provider", default="openai-codex")
    p.add_argument("--reasoning", default="medium")
    p.add_argument("--max-turns", type=int, default=40)
    p.add_argument("--budget", type=int, default=900,
                   help="seconds; must match agent.run_budget_seconds in ~/.hermes/config.yaml")
    p.add_argument("--toolsets", default="so101_arm,vision,skills", help="Hermes -t toolsets")
    p.add_argument("--keep-memory", action="store_true",
                   help="restore memories/ once at the start, then let it carry over between runs")
    p.add_argument("--py", default=sys.executable, help="the Python that runs the arm host")
    p.add_argument("--dry-run", action="store_true", help="everything but Hermes")
    return p.parse_args()


if __name__ == "__main__":
    main()
