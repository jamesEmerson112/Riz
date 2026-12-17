# Checks behind the bug fixes and the replay

Three small checks made on 2026-12-16 while the run was going. Each folder keeps the script and what it wrote. Run each one with the Riz virtual environment, from this folder's parent: `../../.venv/Scripts/python.exe -I checks/<folder>/<script> ...`.

## `mass_check/`: changed mass without and with `mj_setConst`

`mass_check.py <mass> <asis|setconst>` builds the bench, scales the block's mass and inertia, optionally recomputes the constants, and runs 8 rehearsals of 9 aims × 4 copies (288 copies) at 6 mm and 2°. MuJoCo's warnings go to stderr, saved here as `err_<mass>_<mode>.txt`.

| Mass | Mode | Copies | Held | Counted unstable (bad velocity only) | Warnings in stderr |
|---|---|---|---|---|---|
| ×1.5 | as is | 288 | 83 | 37 | 107 |
| ×1.5 | `mj_setConst` | 288 | 135 | 0 | 0 |
| ×0.5 | as is | 288 | 122 | 10 | 22 |
| ×0.5 | `mj_setConst` | 288 | 129 | 0 | 0 |

The "counted unstable" column came from the first launch's counter, which read only the bad-velocity flag. `rehearse.py` now counts all three flags, so a rerun prints higher counts for the "as is" rows.

## `friction_probe/`: which friction a grasp actually uses

`probe.py <experiment dir>` scales only the block's sliding friction, as the first launch did. It makes a noise-free grasp and prints the friction of each contact the block makes. `probe_fixed.py` scales every geom's sliding friction instead, as launch 3 does. Output on 2026-12-16:

| Setting | Jaw–block contacts | Block–floor contact |
|---|---|---|
| block only, ×1 | 1.0 (condim 6) | 1.0 (condim 3) |
| block only, ×0.5 | 1.0 | 1.0 |
| block only, ×1.5 | 1.0 | 1.5 |
| every geom, ×0.5 | 0.5 | 0.5 |
| every geom, ×1.5 | 1.5 | 1.5 |

The jaw geoms have contact priority 1 and the block 0, so a jaw contact takes the jaw's friction. Every grasp held in all five settings.

## `replay/`: determinism and stability with the full counter

`replay.py <experiment dir> <wrong_world|primary> <out.json>` replays stored episodes on one process and compares each to its stored record. It leaves out the timings and the `part` and `s` labels that `run.py` adds. `wrong_world` covers the first launch's noise and friction variants at 8 mm and 2.5°, and `primary` covers B and C at 6 mm and 2°. Each takes seed batch 1, episodes 0 to 39.

| Set | Episodes | Matched | Copies | Copies flagged (all three flags) | Main arm flagged | Stderr |
|---|---|---|---|---|---|---|
| wrong_world | 160 | 160 | 4,428 | 0 | 0 | empty |
| primary | 80 | 80 | 2,160 | 0 | 0 | empty |

The friction variants were replayed with the first launch's friction code, before the fix, so they match the stored first-launch records. After the fix, `plan.condition` gives those conditions new keys, so running `replay.py wrong_world` now replays the friction reruns with the fixed code instead.
