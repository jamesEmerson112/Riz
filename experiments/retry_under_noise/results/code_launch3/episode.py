"""One episode of the retry-under-noise run: a block at a seeded spot, a noisy arm, and up to three picks.

Contents:
- run_episode: plays one episode of one condition and returns its record
- MAX_TRIES, LIMIT_MM, AVERAGE_LOOKS: the episode's fixed settings
- helpers: main_bench, choose_aim, rehearse_aim, copy_model, pick, look, clip
"""
import shutil
import tempfile
import time
from pathlib import Path

import mujoco
import numpy as np

from so101_host import prims
from so101_host.arm import SimArm
from so101_host.camera import Eye
from so101_host.host import Skills
from so101_host.model import build
from so101_host.rehearse import around, cross, rehearse

MAX_TRIES = 3          # physical picks per episode
LIMIT_MM = 40.0        # Riz's aim limit per axis
START_MM = 30.0        # the block starts uniformly within this of its taught spot, per axis
AVERAGE_LOOKS = 5      # looks the averaging policy takes on a retry

BAD_STATE = (mujoco.mjtWarning.mjWARN_BADQPOS, mujoco.mjtWarning.mjWARN_BADQVEL, mujoco.mjtWarning.mjWARN_BADQACC)
_copy_models = {}      # the copies' benches, one per (mass, friction), built once per worker
_main = {}             # the main arm's bench and camera, built once per worker: a camera costs 0.2 s to make


def run_episode(cond, eseed):
    """
    Description: Plays one episode. Every policy makes the same first pick from the same look; they differ
    only in how they aim a retry. Rehearsal copies never draw from the main arm's random stream.
    Inputs:
    - cond: a condition dict from plan.condition.
    - eseed: the episode seed, which fixes the block's start and every noise draw of the main arm.
    Outputs: the episode record as a dict of plain JSON values.
    """
    cpu0, wall0 = time.process_time(), time.perf_counter()
    frames = tempfile.mkdtemp(prefix="run-")
    arm, eye = main_bench(eseed, frames)
    start = arm.shift_block(*np.random.default_rng([eseed, 1]).uniform(-START_MM, START_MM, 2))
    if cond["cam"]:
        arm.inject("camera_noise", mm=cond["cam"])
    if cond["motor"]:
        arm.inject("joint_noise", deg=cond["motor"])
    skills = Skills(arm)
    tries, rehearsals = [], []
    try:
        for attempt in range(1, MAX_TRIES + 1):
            skills.go_home()
            seen = look(eye)
            if seen is None:
                tries.append({"seen": None, "aim": None, "held": False, "failed_at": "no block seen"})
                break
            true_mm = arm.block_mm()                         # ground truth before this try, for the analysis only
            aim, extra = choose_aim(cond, attempt, seen, eye, eseed, rehearsals)
            held, failed_at = pick(skills, aim)
            tries.append({"seen": seen, "true_mm": true_mm, "aim": aim,
                          "beyond_limit": max(abs(v) for v in seen) > LIMIT_MM,
                          "held": held, "failed_at": failed_at, **extra})
            if held:
                break
            skills.release()
    finally:
        shutil.rmtree(frames, ignore_errors=True)
    unstable = int(any(arm.d.warning[w].number > 0 for w in BAD_STATE))
    return {"cond": cond, "eseed": eseed, "start_mm": start, "tries": tries, "rehearsals": rehearsals,
            "main_unstable": unstable,
            "held_first": bool(tries and tries[0]["held"]), "held": any(t["held"] for t in tries),
            "n_tries": len(tries), "cpu_s": round(time.process_time() - cpu0, 3),
            "wall_s": round(time.perf_counter() - wall0, 3)}


def main_bench(eseed, frames):
    """
    Description: A fresh main arm on this worker's bench model, with the worker's one camera pointed at it.
    The model's actuator settings are reset first, since parking and stuck-joint faults write into them;
    nothing else in an episode changes the model.
    Inputs:
    - eseed: the episode seed, which seeds the arm's noise.
    - frames: the episode's folder for camera frames.
    Outputs: (the arm, the camera).
    """
    if not _main:
        m = build()
        _main.update(model=m, gain=m.actuator_gainprm.copy(), bias=m.actuator_biasprm.copy(), eye=None)
    m = _main["model"]
    m.actuator_gainprm[:] = _main["gain"]
    m.actuator_biasprm[:] = _main["bias"]
    arm = SimArm(m, start=prims.REST, seed=eseed)
    if _main["eye"] is None:
        _main["eye"] = Eye(arm, frames)
    eye = _main["eye"]
    eye.arm, eye.out, eye.n = arm, Path(frames), 0
    return arm, eye


def choose_aim(cond, attempt, seen, eye, eseed, rehearsals):
    """
    Description: The aim for this try. The first try always aims at what the camera saw.
    Inputs:
    - cond: the condition.
    - attempt: the try number, from 1.
    - seen: the block as this try's look measured it, in mm.
    - eye: the arm's camera, for the averaging policy's extra looks.
    - eseed: the episode seed, which seeds the rehearsal copies.
    - rehearsals: the episode's rehearsal log, appended to.
    Outputs: (aim in mm, extra fields for the try's record).
    """
    if attempt == 1 or cond["policy"] == "look":
        return clip(seen), {}
    if cond["policy"] == "average":
        looks = [seen] + [look(eye) for _ in range(AVERAGE_LOOKS - 1)]
        looks = [v for v in looks if v is not None]
        mean = [round(float(np.mean([v[i] for v in looks])), 1) for i in (0, 1)]
        return clip(mean), {"looks": looks}
    return rehearse_aim(cond, attempt, seen, eseed, rehearsals), {}


def rehearse_aim(cond, attempt, seen, eseed, rehearsals):
    """
    Description: Rehearses candidate aims on simulated copies built from what the camera saw, and logs it.
    Inputs:
    - cond: the condition: aim pattern, copies per aim, and how the copies see the world.
    - attempt: the try number, which keeps each rehearsal's copy seeds apart.
    - seen: the block as the camera measured it, in mm.
    - eseed: the episode seed.
    - rehearsals: the episode's rehearsal log, appended to.
    Outputs: the aim to send: the best aim, or the seen aim when no copy held.
    """
    aims = (cross if cond["aims"] == "cross" else around)(seen)
    noise = {}
    if cond["cam"]:
        noise["camera_noise"] = {"mm": cond["cam"] * cond["assume"]}
    if cond["motor"]:
        noise["joint_noise"] = {"deg": cond["motor"] * cond["assume"]}
    out = rehearse(seen, aims, trials=cond["copies"], noise=noise, picture=False,
                   seed=eseed * 10_000 + attempt * 1_000, model=copy_model(cond["mass"], cond["friction"]))
    best = out["best"]
    sent = [best["dx_mm"], best["dy_mm"]] if best else clip(seen)
    rehearsals.append({"try": attempt, "seen": list(seen), "sent": sent, "changed": sent != clip(seen),
                       "best_none": best is None, "copies": out["copies"], "unstable": out["unstable"],
                       "hits": [[r["dx_mm"], r["dy_mm"], r["held"]] for r in out["results"]]})
    return sent


def copy_model(mass, friction):
    """
    Description: The rehearsal copies' bench, with the block's mass and the world's sliding friction scaled.
    Only the copies use it; the main arm always has the true block.
    Inputs:
    - mass: a multiple of the true block's mass.
    - friction: a multiple of the sliding friction of every geom, so of every contact the block makes.
    Outputs: a MuJoCo model, cached per worker. Copies never park or change torque, so sharing it is safe.
    Constraints: a changed mass needs mj_setConst, or the stale constants make the copies unstable. The
    first launch lacked it, so its mass records are superseded (see plan.condition). The jaws have contact
    priority 1 and the block 0, so a jaw contact takes the jaw's friction and a floor contact the larger of the
    two: scaling only the block, as the first launch did, never reached the grasp, so friction scales every geom.
    """
    if (mass, friction) not in _copy_models:
        m = build()
        body = m.body("box").id
        m.body_mass[body] *= mass
        m.body_inertia[body] *= mass
        m.geom_friction[:, 0] *= friction           # every geom: the jaws outrank the block in contact priority
        if mass != 1.0:
            mujoco.mj_setConst(m, mujoco.MjData(m))    # recompute the constants that depend on mass
        _copy_models[(mass, friction)] = m
    return _copy_models[(mass, friction)]


def pick(skills, aim):
    """
    Description: Approach at the aim, grip and lift, as arm_pick_up does.
    Inputs:
    - skills: the arm's skills.
    - aim: (dx_mm, dy_mm).
    Outputs: (held after the lift, the step it stopped at or None).
    """
    if not skills.approach(tuple(aim)).get("arrived"):
        return False, "approach"
    if not (skills.grip().get("grasp") or {}).get("holding"):
        return False, "grip"
    if not (skills.lift().get("grasp") or {}).get("holding"):
        return False, "lift"
    return True, None


def look(eye):
    """
    Description: One look at the table from the camera, noisy when camera noise is planted.
    Inputs:
    - eye: the arm's camera.
    Outputs: the block's measured position in mm, or None when the camera can't find it.
    """
    seen = eye.look((0.0, 0.0)).get("block_mm")
    return list(seen) if seen is not None else None


def clip(mm):
    """
    Description: An aim kept within Riz's 40 mm limit on each axis, as Riz's own aim patterns keep it.
    Inputs:
    - mm: (dx_mm, dy_mm).
    Outputs: the clipped aim as a list.
    """
    return [max(-LIMIT_MM, min(LIMIT_MM, float(v))) for v in mm]
