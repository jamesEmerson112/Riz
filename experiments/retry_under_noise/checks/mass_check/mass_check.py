"""Checks whether scaling the block's mass without mj_setConst makes rehearsal copies unstable.

Usage: python mass_check.py <mass> <asis|setconst>   (stderr carries MuJoCo's warnings; count them)
"""
import sys

import mujoco
import numpy as np

from so101_host.model import build
from so101_host.rehearse import around, rehearse

mass, mode = float(sys.argv[1]), sys.argv[2]
m = build()
body = m.body("box").id
m.body_mass[body] *= mass
m.body_inertia[body] *= mass
if mode == "setconst":
    mujoco.mj_setConst(m, mujoco.MjData(m))
rng = np.random.default_rng(7)
held = copies = counted = 0
for i in range(8):
    seen = tuple(rng.uniform(-30, 30, 2))
    out = rehearse(seen, around(seen), trials=4, noise={"camera_noise": {"mm": 6.0}, "joint_noise": {"deg": 2.0}},
                   picture=False, seed=5000 + 100 * i, model=m)
    held += out["held"]; copies += out["copies"]; counted += out["unstable"]
print(f"mass {mass} {mode}: {copies} copies, {held} held, {counted} counted unstable", flush=True)
