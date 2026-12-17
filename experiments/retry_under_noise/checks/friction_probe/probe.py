"""Reads the friction MuJoCo uses in the block's contacts during a noise-free grasp, for block friction x1 and x0.5.

Usage: python probe.py <experiment_dir>
"""
import sys

sys.path.insert(0, sys.argv[1])
import mujoco                       # noqa: E402
from so101_host import prims        # noqa: E402
from so101_host.arm import SimArm   # noqa: E402
from so101_host.host import Skills  # noqa: E402
import episode                      # noqa: E402

for scale in (1.0, 0.5, 1.5):
    m = episode.build()
    box = m.geom("box").id
    m.geom_friction[box, 0] *= scale
    arm = SimArm(m, start=prims.REST, seed=1)
    skills = Skills(arm)
    skills.go_home()
    skills.approach((0.0, 0.0))
    g = skills.grip()
    d = arm.d
    seen = {}
    for i in range(d.ncon):
        c = d.contact[i]
        if box not in (c.geom1, c.geom2):
            continue
        other = c.geom2 if c.geom1 == box else c.geom1
        name = mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_GEOM, other) or f"geom{other}"
        seen[name] = (round(float(c.friction[0]), 3), int(c.dim))
    print(f"box friction x{scale}: holding={(g.get('grasp') or {}).get('holding')}, contacts {seen}")
