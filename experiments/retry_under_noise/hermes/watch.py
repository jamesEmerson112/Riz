"""Shows the noisy pick job live in MuJoCo's viewer on the desktop (WSLg): a fresh viewer host per episode, the
scripted follower driving it, and each tool call printed as it returns.

Usage (in WSL, with WSLg):
  python watch.py [--ks 0-4] [--look-first] [--cam 6 --motor 2] [--batch 1] [--pause 3] [--py <host python>]
  python watch.py --replay main-t1-k00 [--pause 3]

Each episode starts its own host, `serve --view --realtime`, on /tmp/riz-watch.sock with its SO101_HOME under
~/riz-watch/, so it never meets the experiment's hosts. The block start and the noise are planted as scripted.py
plants them, and scripted.py's follower plays the episode through the plugin's guard and tools. The host runs in
this file (serve_host), which counts the viewer's syncs: while the arm moves, the terminal shows the sim time, the
joint angles and the sync count a few times a second, read from the MjData the viewer draws. After an episode the
window stays up for --pause seconds, then the host shuts down and its window closes. Nothing is written except the
host's own files under ~/riz-watch/, which the next episode clears.

Limit: WSLg gives the viewer's window llvmpipe, a software renderer, so with the experiment loading the CPU the
window redraws only about once or twice a second, a slideshow of the motion. --gpu moves the drawing to the GPU
(about 5-8 redraws a second here), at the cost of camera pixels that differ from the experiment's.

--replay sends the arm calls of one Hermes run (runs/<run_id>/session.jsonl, guard-blocked calls included) in
their recorded order to a fresh host on that run's seed, block start and noise (from runs.jsonl), through the same
guard. It shows what the model did; it is not a re-run of it. A replay may diverge from the original run, because
the viewer and realtime pacing are not tested for determinism, so each call's result prints beside the original's.

APIs: main, watch_episode, replay_run, Watcher, on_view_host, start_view_host, echo_host, serve_host, ViewerTap,
load_ctx, run_row, session_calls, as_data, show_args, brief, tail.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import hostctl
import score
import scripted

HERE = Path(__file__).resolve().parent
SOCK = "/tmp/riz-watch.sock"              # the experiment's hosts are on /tmp/so101-arm.sock and /tmp/riz-scr-*
HOME = Path.home() / "riz-watch"          # the experiment's folders are ~/.hermes, ~/riz-hermes and ~/riz-scripted
GL = "egl"                                # the camera's renderer, as in the experiment; the viewer uses GLFW regardless.
                                          # Unset (GLFW for both) worked but crashed the host on exit (SIGSEGV).
TICK_S = 0.33                             # how often the host reports what the viewer draws while the arm moves
GPU_HELP = ("draw on the GPU (Mesa's D3D12 driver) instead of llvmpipe, the software renderer WSLg's GLX gets by "
            "default. The window then updates about 5-8 times a second instead of 1-2 (measured with the experiment "
            "loading the CPU). The camera then renders on the GPU too, so its pixels differ from the experiment's, "
            "though it measured the same block in one check")
REPLAY_HELP = ("replay the arm calls of runs/<RUN_ID> in order on a fresh host with that run's seed and faults. It "
               "may diverge from the original run: the viewer and realtime pacing are not tested for determinism")


def main():
    """
    Description: Reads the command line, checks that a display is there and that the watch socket is free, then
    plays each requested episode, or one recorded run, on a viewer host.
    Inputs: none
    Outputs: none; prints to the terminal.
    """
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0].replace("\n", " "))
    p.add_argument("--ks", default="0", help="episode indexes, e.g. 0-4 or 0,5,7 (default 0)")
    p.add_argument("--batch", type=int, default=1, help="seed batch: episode seed = 100000*batch + k")
    p.add_argument("--cam", type=float, default=6.0, help="camera noise, mm (default 6)")
    p.add_argument("--motor", type=float, default=2.0, help="joint noise, degrees (default 2)")
    p.add_argument("--look-first", action="store_true", help="look before the first pick and aim at what it saw")
    p.add_argument("--pause", type=float, default=3.0, help="seconds the window stays up after each episode")
    p.add_argument("--replay", metavar="RUN_ID", default=None, help=REPLAY_HELP)
    p.add_argument("--gl", default=GL, help="MUJOCO_GL for the host's camera, or 'unset' (default egl)")
    p.add_argument("--gpu", action="store_true", help=GPU_HELP)
    p.add_argument("--py", default=sys.executable, help="the Python that runs the arm host")
    a = p.parse_args()
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        raise SystemExit("no display: run this in WSL with WSLg, where DISPLAY or WAYLAND_DISPLAY is set")
    try:
        if hostctl.call(SOCK, "ping", timeout=2).get("ok"):
            raise SystemExit(f"a host already answers on {SOCK}: another watch.py is running")
    except OSError:
        pass
    gl = None if a.gl == "unset" else a.gl
    if a.gpu:                                   # the host copies this process's environment; this one draws nothing
        os.environ["GALLIUM_DRIVER"] = "d3d12"
    try:
        if a.replay:
            replay_run(a.replay, a.py, a.pause, gl)
            return
        for k in scripted.parse_ks(a.ks):
            watch_episode(k, a.batch, a.cam, a.motor, a.look_first, a.py, a.pause, gl)
    except KeyboardInterrupt:
        print("\nstopped; the host was shut down", flush=True)


def watch_episode(k, batch, cam, motor, look_first, py, pause, gl):
    """
    Description: One episode on a viewer host, as scripted.py plays it: the episode's seed and block start, the
    noise planted, then the follower, each call printed as it returns.
    Inputs:
    - k: the episode index.
    - batch: the seed batch.
    - cam: camera noise, mm.
    - motor: joint noise, degrees.
    - look_first: the follower's look-first variant.
    - py: the Python that runs the host.
    - pause: seconds the window stays up after the episode.
    - gl: MUJOCO_GL for the host's camera, or None to leave it unset.
    Outputs: the follower's record.
    """
    eseed = hostctl.episode_seed(batch, k)
    start_mm = hostctl.episode_start(eseed)
    print(f"\n== k={k}: seed {eseed}, block start ({start_mm[0]:.1f}, {start_mm[1]:.1f}) mm, camera noise {cam:g} mm, "
          f"joint noise {motor:g} deg, {'look first' if look_first else 'blind first pick'}", flush=True)
    f = Watcher(load_ctx(), task_id=f"watch-k{k}", look_first=look_first)

    def body():
        hostctl.plant(SOCK, start_mm, cam, motor)
        return f.run()
    t0 = time.time()
    rec, final, clean, code = on_view_host(py, eseed, gl, pause, f"watch.py: scripted follower, k={k}", body)
    held = bool((final.get("grasp") or {}).get("holding"))
    print(f"== k={k}: {rec['outcome']}; {rec['picks']} pick(s); holding at the end: {held}; "
          f"incidents: {rec['incidents'] or 'none'}; host stopped {'cleanly' if clean else 'by a kill'}, "
          f"exit code {code}; {time.time() - t0:.0f} s", flush=True)
    return rec


def replay_run(run_id, py, pause, gl):
    """
    Description: Replays one Hermes run's arm calls in their recorded order on a fresh viewer host with the run's
    seed, block start and noise, through the plugin's guard, each result printed beside the original's. A replay
    may diverge from the original run: the viewer and realtime pacing are not tested for determinism.
    Inputs:
    - run_id: the run's name in runs.jsonl, e.g. main-t1-k00.
    - py: the Python that runs the host.
    - pause: seconds the window stays up after the replay.
    - gl: MUJOCO_GL for the host's camera, or None to leave it unset.
    Outputs: none
    """
    row = run_row(run_id)
    calls = session_calls(run_id)
    if not calls:
        raise SystemExit(f"no arm calls recorded in runs/{run_id}/session.jsonl")
    noise = (f"block start {row['start_mm']}, camera noise {row.get('cam_mm')} mm, joint noise {row.get('motor_deg')} deg"
             if row.get("start_mm") is not None else "no faults planted")
    print(f"\n== replay of {run_id} ({row.get('task')}): seed {row['eseed']}, {noise}, {len(calls)} arm calls", flush=True)
    print("   a replay may diverge from the original: the viewer and realtime pacing are not tested for determinism",
          flush=True)
    w = Watcher(load_ctx(), task_id=run_id)

    def body():
        if row.get("start_mm") is not None:
            hostctl.plant(SOCK, row["start_mm"], row.get("cam_mm") or 0.0, row.get("motor_deg") or 0.0)
        for name, args, was in calls:
            w.original = was
            w.tool(name, args)
    _, final, clean, code = on_view_host(py, row["eseed"], gl, pause, f"watch.py: replay of {run_id}", body)
    held = bool((final.get("grasp") or {}).get("holding"))
    print(f"== replay of {run_id}: {len(calls)} arm calls, {w.diverged} with a different result than the original; "
          f"holding at the end: {held} here, {row.get('final_holding')} in the original; host stopped "
          f"{'cleanly' if clean else 'by a kill'}, exit code {code}", flush=True)


class Watcher(scripted.Follower):
    """scripted.py's follower, printing each tool call as it starts and its result as it returns."""

    def __init__(self, ctx, task_id, look_first=False):
        """
        Description: A follower that prints its calls. A replay sets `original` before each call, and the result
        prints beside it.
        Inputs:
        - ctx: the registered plugin's tools and hooks.
        - task_id: the task id that keys the plugin's miss counter.
        - look_first: the follower's look-first variant.
        Outputs: none
        """
        super().__init__(ctx, task_id, look_first)
        self.original, self.diverged = None, 0

    def tool(self, name, args=None):
        """
        Description: One tool call as Follower.tool makes it, through the plugin's guard, printed.
        Inputs:
        - name: the tool's name.
        - args: its arguments.
        Outputs: the result as a dict ({"blocked": message} when the guard refused it).
        """
        print(f"  [{len(self.calls) + 1:2d}] {name}{show_args(args)}", flush=True)
        out = super().tool(name, args)
        said = brief(out)
        if self.original is not None:
            was = brief(self.original)
            self.diverged += was != said
            said += "   (as in the original)" if was == said else f"\n       the original: {was}"
        print(f"       -> {said}", flush=True)
        return out


def on_view_host(py, seed, gl, pause, label, body):
    """
    Description: Runs `body` against a fresh viewer host. It clears ~/riz-watch/, starts the host, echoes its
    reports, and puts `label` at the top of the window's log. After `body` it keeps the window up for `pause`
    seconds, then shuts the host down, even when `body` raised.
    Inputs:
    - py: the Python that runs the host.
    - seed: the sim's seed.
    - gl: MUJOCO_GL for the host's camera, or None.
    - pause: seconds the window stays up after `body`.
    - label: the first line of the window's log.
    - body: a function of no arguments that drives the host.
    Outputs: (what `body` returned, the host's final status, whether it shut down cleanly, its exit code).
    """
    if HOME.exists():
        shutil.rmtree(HOME)
    HOME.mkdir(parents=True)
    log = HOME / "host.log"
    proc = start_view_host(py, seed, HOME / "home", SOCK, log, gl)
    print(f"   viewer host up: pid {proc.pid}, log {log}", flush=True)
    done = threading.Event()
    echo = threading.Thread(target=echo_host, args=(log, done), daemon=True)
    echo.start()
    try:
        hostctl.call(SOCK, "note", lane="agent", text=label)
        out = body()
        final = hostctl.call(SOCK, "status")
        if pause > 0:
            print(f"   keeping the window up for {pause:g} s", flush=True)
            time.sleep(pause)
    finally:
        clean = hostctl.stop(proc, SOCK)
        done.set()
        echo.join(5)
    return out, final, clean, proc.returncode


def start_view_host(py, seed, home, sock, log_path, gl, wait_s=120.0):
    """
    Description: Starts this file's serve_host, which runs `so101_host serve --view --realtime` with the viewer's
    syncs counted, and waits until it answers a ping. hostctl.start can't: its command line has no viewer flags.
    The host binds its socket only after launch_passive returns, so a ping means the window is up. A viewer that
    can't open hangs the host instead of raising, so on a timeout this kills its own host and shows its log.
    Inputs:
    - py: the Python that has so101_host and MuJoCo installed.
    - seed: the seed of the sim's random stream.
    - home: $SO101_HOME for this host; it is also the host's working folder, so a MUJOCO_LOG.TXT lands there.
    - sock: the Unix socket path the host listens on.
    - log_path: the host's stdout and stderr go here.
    - gl: MUJOCO_GL for the camera, or None to leave it unset.
    - wait_s: how long to wait for the first ping.
    Outputs: the host's Popen.
    """
    Path(home).mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, SO101_HOME=str(home), SO101_SOCK=str(sock))
    env.pop("MUJOCO_GL", None)
    if gl:
        env["MUJOCO_GL"] = gl
    log = open(log_path, "w", encoding="utf-8")
    proc = subprocess.Popen([py, "-u", str(Path(__file__).resolve()), "serve-host", "--view", "--realtime",
                             "--seed", str(seed), "--sock", str(sock)],
                            env=env, cwd=str(home), stdout=log, stderr=subprocess.STDOUT)
    t0 = time.time()
    while time.time() - t0 < wait_s:
        if proc.poll() is not None:
            raise RuntimeError(f"the viewer host exited with {proc.returncode}:\n{tail(log_path)}")
        try:
            if hostctl.call(sock, "ping", timeout=5).get("ok"):
                return proc
        except OSError:
            pass
        time.sleep(0.5)
    proc.kill()
    proc.wait()
    raise RuntimeError(f"the viewer host didn't answer within {wait_s:g} s; a viewer that can't open hangs it:\n"
                       f"{tail(log_path)}")


def echo_host(log_path, done):
    """
    Description: Prints the host log's own lines as they come: the viewer's reports, its start line, warnings and
    tracebacks. The per-request JSON lines are left out; the follower prints the calls itself.
    Inputs:
    - log_path: the host's log.
    - done: set when the host has stopped.
    Outputs: none
    """
    with open(log_path, encoding="utf-8", errors="replace") as f:
        while True:
            line = f.readline()
            if not line:
                if done.is_set():
                    return
                time.sleep(0.1)
                continue
            if line.strip() and not line.startswith("{"):
                print(f"   host| {line.rstrip()}", flush=True)


def serve_host(argv):
    """
    Description: The host process: so101_host's serve, with mujoco.viewer.launch_passive wrapped by a ViewerTap
    so that every viewer sync is counted and reported.
    Inputs:
    - argv: serve's arguments.
    Outputs: none
    """
    import mujoco.viewer
    from so101_host import host
    tap = ViewerTap(mujoco.viewer.launch_passive)
    mujoco.viewer.launch_passive = tap.launch
    host.main(argv)
    mean = tap.texts_s / tap.texts if tap.texts else 0.0
    print(f"[viewer] host stopped after {tap.syncs} syncs, {tap.live} of them to an open window; {tap.texts} log "
          f"updates, {mean:.2f} s each on average, {tap.texts_max_s:.2f} s at most", flush=True)


class ViewerTap:
    """Stands in for mujoco.viewer.launch_passive in the host process and counts what the viewer is sent."""

    def __init__(self, launch):
        """
        Description: A tap around the real launch_passive.
        Inputs:
        - launch: the real launch_passive.
        Outputs: none
        """
        self.real_launch, self.syncs, self.live = launch, 0, 0
        self.texts, self.texts_s, self.texts_max_s = 0, 0.0, 0.0

    def launch(self, m, d, **kwargs):
        """
        Description: Opens the real viewer, wraps its sync to count the calls and its set_texts (the log beside
        the arm) to time them, and starts the reporting thread.
        Inputs:
        - m: the host's MjModel.
        - d: the host's MjData, the one the arm steps.
        - kwargs: launch_passive's other arguments.
        Outputs: the viewer's handle.
        """
        from so101_host.arm import JOINTS
        viewer = self.real_launch(m, d, **kwargs)
        real_sync = viewer.sync

        def sync(*args, **kw):
            self.syncs += 1
            self.live += viewer.is_running()
            return real_sync(*args, **kw)
        viewer.sync = sync
        real_texts = viewer.set_texts

        def set_texts(*args, **kw):
            t0 = time.monotonic()
            real_texts(*args, **kw)
            took = time.monotonic() - t0
            self.texts, self.texts_s, self.texts_max_s = self.texts + 1, self.texts_s + took, max(self.texts_max_s, took)
        viewer.set_texts = set_texts
        qadr = [int(m.joint(j).qposadr[0]) for j in JOINTS]
        print(f"[viewer] window open: launch_passive returned; drawing the host's MjData (t={d.time:.2f} s)", flush=True)
        threading.Thread(target=self.report, args=(viewer, d, qadr), daemon=True).start()
        return viewer

    def report(self, viewer, d, qadr):
        """
        Description: Every TICK_S while syncs keep coming, prints the sim time, the joint angles and the sync
        count from the MjData the viewer draws; silent while the arm is idle.
        Inputs:
        - viewer: the viewer's handle.
        - d: the MjData it draws.
        - qadr: the qpos index of each joint.
        Outputs: none
        """
        import numpy as np
        last = 0
        while True:
            time.sleep(TICK_S)
            if self.syncs == last:
                continue
            last = self.syncs
            q = " ".join(f"{np.rad2deg(d.qpos[a]):6.1f}" for a in qadr)
            print(f"[viewer] t={d.time:7.2f} s  joints deg [{q}]  syncs {self.syncs}, to an open window "
                  f"{self.live}, window open: {viewer.is_running()}", flush=True)


def load_ctx():
    """
    Description: A fresh copy of the plugin registered against the watch socket, so each episode starts with a
    clean miss counter, as a fresh Hermes gateway does. It stops if the plugin would reach any other socket.
    Inputs: none
    Outputs: the plugin's Ctx.
    """
    plugin, ctx = scripted.load_plugin(SOCK)
    if plugin._socket_path() != SOCK:
        raise SystemExit(f"the plugin would talk to {plugin._socket_path()}, not {SOCK}; stopping")
    return ctx


def run_row(run_id):
    """
    Description: A run's line in runs.jsonl, read without writing. The file grows while the driver runs, so a
    partial last line is skipped.
    Inputs:
    - run_id: the run's name.
    Outputs: the line as a dict.
    """
    row = None
    for line in (HERE / "runs.jsonl").read_text(encoding="utf-8").splitlines():
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if rec.get("run_id") == run_id:
            row = rec
    if row is None:
        raise SystemExit(f"{run_id} is not in runs.jsonl")
    return row


def session_calls(run_id):
    """
    Description: A Hermes run's arm calls in order, from its session export. The export holds the calls the guard
    blocked, which stream.jsonl leaves out. Hermes wraps each call in a `tool_call` function whose arguments are
    {"calls": [{"name", "arguments"}]}; in these runs every wrapper holds one call. Hermes reports a guard block
    as a bare {"error": message}, which comes back here as {"blocked": message}, the follower's form.
    Inputs:
    - run_id: the run's name.
    Outputs: a list of (tool name, arguments, the original result as a dict or raw text).
    """
    sess = json.loads((HERE / "runs" / run_id / "session.jsonl").read_text(encoding="utf-8").splitlines()[0])
    asked, out = {}, []
    for m in sess.get("messages") or []:
        if m.get("role") == "assistant" and m.get("tool_calls"):
            for c in as_data(m["tool_calls"]) or []:
                asked[c.get("id")] = c.get("function") or {}
        if m.get("role") == "tool" and str(m.get("tool_name", "")).startswith("arm_"):
            fn = asked.get(m.get("tool_call_id")) or {}
            args = as_data(fn.get("arguments")) or {}
            if fn.get("name") == "tool_call":
                inner = [c for c in args.get("calls") or [] if c.get("name") == m["tool_name"]]
                args = as_data(inner[0].get("arguments")) if inner else {}
            was = score.parse_output(m.get("content"))
            if isinstance(was, dict) and set(was) == {"error"}:
                was = {"blocked": was["error"]}
            out.append((m["tool_name"], args if isinstance(args, dict) else {}, was))
    return out


def as_data(v):
    """
    Description: A value that may be JSON text, as data.
    Inputs:
    - v: the value.
    Outputs: the decoded value, v itself if it isn't text, or None if the text isn't JSON.
    """
    if not isinstance(v, str):
        return v
    try:
        return json.loads(v)
    except json.JSONDecodeError:
        return None


def show_args(args):
    """
    Description: A tool call's arguments, short.
    Inputs:
    - args: the arguments.
    Outputs: text such as "(dx=-25, dy=-21)", or "" for none.
    """
    args = args or {}
    if args.get("dx_mm") is not None or args.get("dy_mm") is not None:
        return f"(dx={float(args.get('dx_mm') or 0):g}, dy={float(args.get('dy_mm') or 0):g})"
    if args.get("candidates"):
        return f"({len(args['candidates'])} candidate aims)"
    return f"({json.dumps(args)[:80]})" if args else ""


def brief(out):
    """
    Description: One phrase for what a tool's result says.
    Inputs:
    - out: the result as a dict, or the raw text of one.
    Outputs: the phrase.
    """
    if not isinstance(out, dict):
        return f"text: {str(out)[:100]}"
    if out.get("blocked"):
        return f"BLOCKED by the guard: {str(out['blocked'])[:100]}"
    if isinstance(out.get("status"), dict):                       # arm_status
        st = out["status"]
        return (f"incidents {len(st.get('incidents') or [])}, servo bits {st.get('status')}, "
                f"holding {bool((st.get('grasp') or {}).get('holding'))}")
    if out.get("picked_up"):
        return "HELD the block"
    if out.get("failed_at"):
        steps = out.get("steps") or [{}]
        inc = (steps[-1].get("reply") or {}).get("incident")
        seen = (out.get("measured") or {}).get("block_mm")
        why = (f"; the watchdog parked the arm: {inc.get('kind')}" if inc else
               f"; the camera measured the block at {seen}" if seen else "")
        return f"missed at {out['failed_at']}{why}"
    if out.get("incident"):
        return f"the watchdog parked the arm: {out['incident'].get('kind')}"
    if out.get("ok") is False:
        return f"refused: {str(out.get('error'))[:100]}"
    if out.get("skill") in ("grip", "lift"):                      # arm_grip or arm_lift by hand
        return "holding" if ((out.get("result") or {}).get("grasp") or {}).get("holding") else "closed on nothing"
    if "best" in out:                                           # arm_rehearse
        b = out["best"]
        return (f"rehearsed on {out.get('copies')} copies: best aim ({b['dx_mm']:g}, {b['dy_mm']:g}) held "
                f"{b['held']}/{b['trials']}" if b else f"rehearsed on {out.get('copies')} copies: none held")
    if out.get("handed_off"):
        return "handed to a person"
    if "verified" in out:
        return "repaired and verified" if out["verified"] else "not verified"
    if out.get("block_mm") is not None:                           # arm_look
        return f"sees the block at {out['block_mm']}, reachable {out.get('reachable')}"
    return "ok"


def tail(path, n=25):
    """
    Description: The last lines of a log.
    Inputs:
    - path: the log.
    - n: how many lines.
    Outputs: the text.
    """
    try:
        return "\n".join(Path(path).read_text(encoding="utf-8", errors="replace").splitlines()[-n:])
    except OSError as exc:
        return f"(no log: {exc})"


if __name__ == "__main__":
    if sys.argv[1:2] == ["serve-host"]:
        serve_host(sys.argv[2:])
    else:
        main()
