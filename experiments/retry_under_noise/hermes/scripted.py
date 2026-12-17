"""Plays the noisy pick job with no LLM: a fixed follower calls the so101-arm plugin's own tools against a served
arm host and does what their hints say.

Usage (in WSL): python scripted.py --name mj4 --ks 0-999 [--workers 4] [--py <host python>] [--cam 6 --motor 2]

The Hermes runs and these runs share the plugin, the served host with its watchdog, the block starts and the seeds;
only the decision-maker differs. So the gap between this follower and policy B of the sweep is what the plugin's
flow and the host's rules cost, and the gap between this follower and Hermes is what the model's choices add or
lose. Each worker loads the plugin through its own register(), as Hermes does, and runs every call through the
plugin's pre_tool_call guard first.

The follower, written from the skill (skills/operate/SKILL.md) and the tools' hints:
1. arm_status, arm_go_home, then arm_pick_up at the taught spot.
2. Held: done.
3. A missed pick whose hint says the block is past 40 mm: stop.
4. Any other miss: arm_release, arm_rehearse with no candidates. If the rehearsal refuses (past 40 mm) or no copy
   held, stop; otherwise arm_go_home and arm_pick_up at its best aim.
5. An open incident: the repair the skill names (arm_restart_sensor for a sensor fault, arm_check for a joint) once
   per kind, then arm_go_home and the same aim again. If a kind returns after its repair, or a repair doesn't
   verify, arm_handoff and stop. A servo overload: arm_park, then retry.
6. The skill's "after two failed corrections, stop": two picks at a corrected aim that didn't hold, whether a miss
   or an approach the watchdog stopped, end the episode. Also at most 3 physical picks, as in the sweep, and at
   most 8 pick calls; a "stop retrying" hint also stops it.

APIs: main, play, Follower, load_plugin, parse.
"""
import argparse
import importlib.util
import json
import multiprocessing as mp
import os
import shutil
import sys
import time
from pathlib import Path

import hostctl

HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parents[2] / "__init__.py"
WORK = Path.home() / "riz-scripted"
REPAIR = {"joint_stall": "arm_check"}          # every us_* kind takes arm_restart_sensor
MAX_PICKS, MAX_CALLS = 3, 8


def main():
    """
    Description: Runs every requested episode not yet in the output file, in parallel workers.
    Inputs: none
    Outputs: none; appends to hermes/scripted/<name>.jsonl.
    """
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--name", required=True)
    p.add_argument("--ks", required=True)
    p.add_argument("--batch", type=int, default=1)
    p.add_argument("--cam", type=float, default=6.0)
    p.add_argument("--motor", type=float, default=2.0)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--py", default=sys.executable, help="the Python that runs the arm host")
    p.add_argument("--look-first", action="store_true", help="look before the first pick and aim at what it saw")
    a = p.parse_args()
    out_dir = HERE / "scripted"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"{a.name}.jsonl"
    done = set()
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(line)["k"])
            except (json.JSONDecodeError, KeyError):
                continue
    ks = [k for k in parse_ks(a.ks) if k not in done]
    jobs = [(a.name, k, a.batch, a.cam, a.motor, a.py, a.look_first) for k in ks]
    with mp.get_context("spawn").Pool(a.workers, initializer=init_worker) as pool, \
            out.open("a", encoding="utf-8") as f:
        for rec in pool.imap_unordered(play, jobs):
            f.write(json.dumps(rec) + "\n")
            f.flush()
            print(json.dumps({x: rec.get(x) for x in ("k", "outcome", "picks", "wall_s")}), flush=True)


_W = {}


def init_worker():
    """
    Description: Gives the worker its own socket path and its own copy of the plugin, registered against it.
    The path holds the process id, so two runs at once never share a socket.
    Inputs: none
    Outputs: none
    """
    _W["sock"] = f"/tmp/riz-scr-{os.getpid()}.sock"
    _W["plugin"], _W["ctx"] = load_plugin(_W["sock"])


def play(job):
    """
    Description: One episode: a fresh host on the episode's seed, the block start and noise planted, then the
    follower.
    Inputs:
    - job: (name, k, batch, cam, motor, host python).
    Outputs: the episode's record.
    """
    name, k, batch, cam, motor, py, look_first = job
    eseed = hostctl.episode_seed(batch, k)
    start_mm = hostctl.episode_start(eseed)
    work = WORK / f"{name}-k{k:03d}"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    sock = _W["sock"]
    t0 = time.time()
    proc = hostctl.start(py, eseed, work / "home", sock, work / "host.log")
    try:
        hostctl.plant(sock, start_mm, cam, motor)
        f = Follower(_W["ctx"], task_id=f"{name}-k{k}", look_first=look_first)
        rec = f.run()
        final = hostctl.call(sock, "status")
    finally:
        clean = hostctl.stop(proc, sock)
    rec.update({"k": k, "eseed": eseed, "start_mm": start_mm, "cam_mm": cam, "motor_deg": motor,
                "look_first": look_first,
                "final_holding": bool((final.get("grasp") or {}).get("holding")), "host_clean_stop": clean,
                "wall_s": round(time.time() - t0, 1)})
    shutil.rmtree(work, ignore_errors=True)
    return rec


class Follower:
    """The fixed follower of the plugin's hints, for one episode."""

    def __init__(self, ctx, task_id, look_first=False):
        """
        Description: A follower that calls tools through the plugin's guard, as Hermes does.
        Inputs:
        - ctx: the registered plugin's tools and hooks.
        - task_id: the episode's task id, which keys the plugin's miss counter.
        - look_first: the variant that looks before the first pick and aims at what it saw.
        Outputs: none
        """
        self.ctx, self.task_id, self.look_first = ctx, task_id, look_first
        self.calls, self.picks, self.repaired, self.incidents = [], [], set(), []
        self.stop = None

    def run(self):
        """
        Description: Plays the episode to a hold or a stop.
        Inputs: none
        Outputs: the record: picks, outcome, the call sequence and the incidents.
        """
        self.tool("arm_status")
        self.tool("arm_go_home")
        aim, rehearsed, corrections = None, False, 0
        if self.look_first:                               # the variant: aim the first pick at a look
            seen = self.tool("arm_look")
            if seen.get("reachable") is False:
                return self.record("stopped: block seen out of reach")
            if seen.get("block_mm"):
                aim = [float(v) for v in seen["block_mm"]]
        for _ in range(MAX_CALLS):
            out = self.tool("arm_pick_up", {"dx_mm": aim[0], "dy_mm": aim[1]} if aim else {})
            steps = {s.get("step"): s for s in out.get("steps") or []}
            if "grip" in steps:
                lift = steps.get("lift")
                held = bool(lift and ((lift["reply"].get("result") or {}).get("grasp") or {}).get("holding"))
                self.picks.append({"aim": aim, "held": held, "failed_at": out.get("failed_at"),
                                   "measured": (out.get("measured") or {}).get("block_mm"),
                                   "after_rehearsal": rehearsed})
                if held:
                    return self.record("held after a rehearsal" if rehearsed else "held on the first pick"
                                       if len(self.picks) == 1 else "held after another retry")
            if out.get("blocked"):                        # the guard's message names the repair: do it, retry
                healed = self.heal()
                if healed is None:
                    return self.record("stopped: guard blocked")
                if healed is False:
                    return self.record("stopped: watchdog incident" if self.incidents[-1:] != ["overload"]
                                       else "stopped: servo alarm")
                self.tool("arm_go_home")
                continue
            hint = str(out.get("hint") or out.get("next") or "")
            corrections += aim is not None and (rehearsed or not self.look_first)   # a corrected pick that missed
            healed = self.heal()
            if healed is False:
                return self.record("stopped: servo alarm" if self.incidents[-1:] == ["overload"]
                                   else "stopped: watchdog incident")
            if corrections >= 2:                          # the skill: "After two failed corrections, stop"
                return self.record("stopped: watchdog incident" if self.incidents else "stopped after misses")
            if "stop retrying" in hint or len(self.picks) >= MAX_PICKS:
                return self.record("stopped after misses")
            if "grip" not in steps:
                self.tool("arm_go_home")
                continue                                  # the approach was stopped: the same aim again
            if "past the 40 mm" in hint:
                self.tool("arm_release")
                return self.record("stopped: block seen out of reach")
            self.tool("arm_release")
            r = self.tool("arm_rehearse", {})
            rehearsed = True
            if not r.get("ok"):
                return self.record("stopped: block seen out of reach" if "past the 40 mm" in str(r.get("error"))
                                   else "stopped: rehearsal failed")
            if not r.get("best"):
                return self.record("stopped: no copy held")
            aim = [float(r["best"]["dx_mm"]), float(r["best"]["dy_mm"])]
            self.tool("arm_go_home")
        return self.record("stopped: call limit")

    def heal(self):
        """
        Description: Repairs open incidents the way the skill says.
        Inputs: none
        Outputs: None if nothing was open, True if repaired, False if it had to hand off.
        """
        st = self.tool("arm_status").get("status") or {}
        open_ = [i for i in st.get("incidents") or [] if not i.get("handed_off")]
        bits = any(st.get("status") or [])
        if bits and not open_:                            # a servo alarm: park, then the alarm must be gone
            self.incidents.append("overload")
            self.tool("arm_park")
            again = self.tool("arm_status").get("status") or {}
            return not any(again.get("status") or [])
        if not open_:
            return None
        kind = open_[0].get("kind", "")
        self.incidents.append(kind)
        if kind in self.repaired:
            self.tool("arm_handoff", {"reason": f"{kind} came back after its repair"})
            return False
        self.repaired.add(kind)
        r = self.tool(REPAIR.get(kind, "arm_restart_sensor" if kind.startswith("us_") else "arm_check"))
        if not r.get("verified"):
            self.tool("arm_handoff", {"reason": f"{kind} did not verify"})
            return False
        return True

    def tool(self, name, args=None):
        """
        Description: One tool call through the plugin's guard, then its post-call hook, as Hermes runs them.
        Inputs:
        - name: the tool's name.
        - args: its arguments.
        Outputs: the result as a dict ({"blocked": message} when the guard refused it).
        """
        args = args or {}
        verdict = self.ctx.hooks["pre_tool_call"](tool_name=name, args=args, task_id=self.task_id)
        if verdict:
            self.calls.append([name, args, "blocked", (verdict.get("message") or "")[:160]])
            return {"blocked": verdict.get("message")}
        raw = self.ctx.tools[name](args, task_id=self.task_id)
        self.ctx.hooks["post_tool_call"](tool_name=name, args=args, result=raw if isinstance(raw, str) else
                                         json.dumps(raw), task_id=self.task_id)
        out = parse(raw)
        self.calls.append([name, args, {k: out.get(k) for k in ("ok", "failed_at", "error", "verified", "best",
                                                                 "block_mm_seen", "measured") if k in out}])
        return out

    def record(self, outcome):
        """
        Description: The episode's record.
        Inputs:
        - outcome: how it ended.
        Outputs: the record dict.
        """
        held = [p["held"] for p in self.picks]
        return {"outcome": outcome, "picks": len(self.picks), "held": any(held),
                "held_within_3": any(held[:3]), "held_first": bool(held and held[0]), "pick_log": self.picks,
                "incidents": self.incidents, "calls": self.calls}


class Ctx:
    """Collects what the plugin registers, in place of Hermes's plugin context."""

    def __init__(self, sock):
        self.sock, self.tools, self.hooks = sock, {}, {}

    def get_config(self, name, default=None):
        return self.sock if name == "socket" else default

    def register_tool(self, name, toolset=None, schema=None, handler=None, **kwargs):
        self.tools[name] = handler

    def register_hook(self, name, fn):
        self.hooks[name] = fn

    def register_command(self, *args, **kwargs):
        pass

    def register_skill(self, *args, **kwargs):
        pass


def load_plugin(sock):
    """
    Description: Imports the repo's plugin file as its own module and registers it against `sock`.
    Inputs:
    - sock: the host socket this worker's plugin talks to.
    Outputs: (the module, its Ctx).
    """
    spec = importlib.util.spec_from_file_location("so101_arm_plugin", PLUGIN)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    ctx = Ctx(sock)
    mod.register(ctx)
    return mod, ctx


def parse(raw):
    """
    Description: A tool result as a dict: the plugin's JSON, or the text part of an image result.
    Inputs:
    - raw: what the handler returned.
    Outputs: a dict.
    """
    if isinstance(raw, dict) and raw.get("_multimodal"):
        raw = next((c.get("text") for c in raw.get("content") or [] if c.get("type") == "text"), "{}")
    if isinstance(raw, dict):
        return raw
    try:
        v = json.JSONDecoder().raw_decode(str(raw).lstrip())[0]
    except json.JSONDecodeError:
        return {"raw": str(raw)[:500]}
    return v if isinstance(v, dict) else {"raw": v}


def parse_ks(spec):
    """
    Description: Episode indexes from "0-999", "3" or "0,5,7".
    Inputs:
    - spec: the text.
    Outputs: a list of ints.
    """
    ks = []
    for part in spec.split(","):
        lo, _, hi = part.partition("-")
        ks += list(range(int(lo), int(hi or lo) + 1))
    return ks


if __name__ == "__main__":
    main()
