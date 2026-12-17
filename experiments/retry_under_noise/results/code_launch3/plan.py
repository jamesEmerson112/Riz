"""The conditions of the retry-under-noise run, in the order it runs them, and what each is expected to cost.

Contents:
- PARTS: the four parts in run order, each with its seeds, episodes per seed and conditions
- TRIMS: the steps that shrink the queue when the run falls behind, in the order they apply
- PRIMARY, DIAGONAL, CORNERS, NOISY, GRID: the noise cells the parts use
- condition: one condition as a plain dict
- key: the string that names one episode of one condition
- episode_seed: the seed of episode k in seed batch s
- est_cpu: the estimated CPU seconds of one episode of a condition
"""
import json

PRIMARY = (6.0, 2.0)
DIAGONAL = [(0.0, 0.0), (2.0, 0.75), (4.0, 1.5), (6.0, 2.0), (8.0, 2.5)]
CORNERS = [(8.0, 0.0), (0.0, 2.5)]
NOISY = [(4.0, 1.5), (6.0, 2.0), (8.0, 2.5)]
GRID = [(c, m) for c in (0.0, 2.0, 4.0, 6.0, 8.0) for m in (0.0, 0.75, 1.5, 2.0, 2.5)]

LOOK = {"policy": "look"}
AVERAGE = {"policy": "average"}
RIZ = {"policy": "rehearse", "aims": "cross", "copies": 3}
WRONG_WORLD = [{"assume": 0.5}, {"assume": 2.0}, {"mass": 0.5}, {"mass": 1.5}, {"friction": 0.5}, {"friction": 1.5}]

# Measured on the AMD Ryzen 5 2600X on 2026-12-16: a look 0.2 s, a pick 0.21 s, a rehearsal copy about 0.29 s.
COPY_CPU_S, LOOK_EPISODE_CPU_S, AVERAGE_EPISODE_CPU_S = 0.29, 1.1, 2.0


def nine(copies):
    """
    Description: The large-rehearsal policy: nine aims around the seen block, `copies` copies each.
    Inputs:
    - copies: copies per aim.
    Outputs: the policy fields of a condition.
    """
    return {"policy": "rehearse", "aims": "around", "copies": copies}


PARTS = [
    {"name": "primary", "seeds": list(range(1, 11)), "per_seed": 100,
     "cells": [PRIMARY], "policies": [LOOK, RIZ, nine(8), AVERAGE], "variants": [{}]},
    {"name": "grid", "seeds": list(range(1, 6)), "per_seed": 40,
     "cells": GRID, "policies": [LOOK, RIZ, AVERAGE], "variants": [{}]},
    {"name": "copies", "seeds": list(range(1, 11)), "per_seed": 40,
     "cells": NOISY, "policies": [LOOK] + [nine(n) for n in (1, 2, 4, 8, 16)], "variants": [{}]},
    {"name": "wrong_world", "seeds": list(range(1, 11)), "per_seed": 40,
     "cells": NOISY, "policies": [nine(4)], "variants": WRONG_WORLD},
]

TRIMS = [
    ("wrong_world", "keep only the 6 mm and 2 degree cell", {"cells": [PRIMARY]}),
    ("grid", "keep only the diagonal and the two single-noise corners", {"cells": DIAGONAL + CORNERS}),
    ("copies", "drop the sixteen-copy condition", {"policies": [LOOK] + [nine(n) for n in (1, 2, 4, 8)]}),
]


def conditions(part):
    """
    Description: Every condition of one part: each cell crossed with each policy and each variant.
    Inputs:
    - part: one entry of PARTS, possibly trimmed.
    Outputs: the list of condition dicts.
    """
    return [condition(cam, motor, **policy, **variant)
            for cam, motor in part["cells"] for policy in part["policies"] for variant in part["variants"]]


def condition(cam, motor, policy, aims=None, copies=0, assume=1.0, mass=1.0, friction=1.0):
    """
    Description: One condition: the true noise, the retry policy, and how the rehearsal copies see the world.
    Inputs:
    - cam, motor: the arm's camera noise (mm) and motor noise (degrees).
    - policy: "look", "average" or "rehearse".
    - aims, copies: for "rehearse", the aim pattern ("cross" or "around") and copies per aim.
    - assume: the copies' noise as a multiple of the true noise.
    - mass: the copies' block mass as a multiple of the true block's.
    - friction: the copies' sliding friction, on every geom, as a multiple of the true one.
    Outputs: the condition as a dict with every field present. A changed mass also carries
    consts="recomputed": the first launch ran the mass variants without mj_setConst, and the new field
    gives the rerun its own keys while every other condition keeps its old key. A changed friction likewise
    carries friction_on="all_geoms": the first launch scaled only the block's friction, which the jaws' higher
    contact priority overrides.
    """
    cond = {"cam": float(cam), "motor": float(motor), "policy": policy, "aims": aims, "copies": int(copies),
            "assume": float(assume), "mass": float(mass), "friction": float(friction)}
    if mass != 1.0:
        cond["consts"] = "recomputed"      # new key, so the first launch's unstable mass records are left out
    if friction != 1.0:
        cond["friction_on"] = "all_geoms"  # new key, so the first launch's block-only friction records are left out
    return cond


def key(cond, eseed):
    """
    Description: The name of one episode of one condition, so an episode two parts share runs only once.
    Inputs:
    - cond: a condition dict.
    - eseed: the episode seed.
    Outputs: a string key.
    """
    return json.dumps(cond, sort_keys=True) + f"#{eseed}"


def episode_seed(s, k):
    """
    Description: The seed of episode k in seed batch s. Batches 1 to 10 never meet the pilot's seeds 0 to 19.
    Inputs:
    - s: the seed batch, from 1.
    - k: the episode within the batch, from 0.
    Outputs: an int seed.
    """
    return 100_000 * s + k


def est_cpu(cond):
    """
    Description: The estimated CPU seconds of one episode, used only to project the finish time.
    Inputs:
    - cond: a condition dict.
    Outputs: seconds.
    Constraints: rehearsals per episode are guessed from the noise, 0.8 at 6 mm and 2 degrees; the run
    rescales every estimate by what the primary part actually cost.
    """
    if cond["policy"] == "look":
        return LOOK_EPISODE_CPU_S
    if cond["policy"] == "average":
        return AVERAGE_EPISODE_CPU_S
    severity = (cond["cam"] / 6.0 + cond["motor"] / 2.0) / 2.0
    aims = 5 if cond["aims"] == "cross" else 9
    return LOOK_EPISODE_CPU_S + 0.8 * severity * aims * cond["copies"] * COPY_CPU_S
