"""Builds one SQLite database from every raw record of the experiment, so it can be queried with SQL.

Usage: python build_db.py [--out retry_under_noise.sqlite]

The database is derived: it is rebuilt from scratch on every run, from these sources.
- results/results.jsonl and results_mj4/results.jsonl: the sweep on MuJoCo 3.17.0 and 4.2.0.
- hermes/scripted/<run>.jsonl: the scripted follower's runs.
- hermes/runs.jsonl, hermes/refused.jsonl, hermes/runs/<run_id>/session.jsonl: the Hermes runs, the refused
  attempts, and every tool call of every run.
- hermes/analysis_all/results.csv and attempts.csv: score.py's scores of the Hermes runs.

Every row keeps its whole source record as JSON in a `record` (or `args`/`result`) column, so SQLite's
json_extract reaches any field the columns leave out. The table `tables` describes each table, and `sources`
lists each source file with its checksum. Start with the views `v_sweep` (the records analyze.py uses) and
`v_side_by_side` (every decision-maker on each episode of the primary cell).

APIs: main, schema, load_sweep, load_follower, load_hermes, hermes_calls, read_csv, value, xy, strip_images,
add_views, describe, sources.
"""
import argparse
import csv
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import analyze  # noqa: E402
import plan  # noqa: E402

SWEEPS = {"results": "3.17.0", "results_mj4": "4.2.0"}
ROLES = {analyze.cid(analyze.A): "A", analyze.cid(analyze.B): "B", analyze.cid(analyze.C): "C",
         analyze.cid(analyze.D): "D"}
TABLES = {
    "sweep_episodes": "One row per sweep record (episode.py), both engines. current = 1 when plan.py still builds "
                      "the condition this way (0 marks the superseded first-launch mass and friction records); "
                      "first_record = 1 for the record analyze.py keeps when an episode repeats. role is A-D for "
                      "the primary cell's four policies. k is the run index the follower and Hermes use for that "
                      "episode seed.",
    "sweep_tries": "One row per pick try of a sweep episode: the seen and true block position, the aim, and the "
                   "result.",
    "sweep_rehearsals": "One row per rehearsal of a sweep episode: what it saw, the aim it sent, and its copies.",
    "follower_episodes": "One row per scripted-follower episode (hermes/scripted.py), all runs and noise cells.",
    "follower_picks": "One row per physical pick of a follower episode.",
    "follower_incidents": "One row per watchdog incident a follower episode raised.",
    "follower_calls": "Every plugin tool call of a follower episode, in order, with its arguments and result.",
    "hermes_runs": "One row per Hermes run, main and pilot, as the driver logged it (hermes/runs.jsonl).",
    "hermes_scores": "score.py's row for each main Hermes run (hermes/analysis_all/results.csv).",
    "hermes_attempts": "score.py's row for each physical pick of a main Hermes run (attempts.csv).",
    "hermes_calls": "Every tool call of every Hermes run, in order, from its session export, with images "
                    "removed from the results.",
    "hermes_refused": "Attempts the provider refused, such as a usage cap; they were not scored and were run "
                      "again.",
    "v_sweep": "View: the sweep records analyze.py uses (current, first record, no error).",
    "v_side_by_side": "View: each episode seed of the primary cell (6 mm, 2 degrees), with the sweep's A-D on "
                      "both engines, each follower run at that cell, and Hermes under each prompt. held = held "
                      "within 3 picks.",
}


def main():
    """
    Description: Rebuilds the database from the raw records and prints each table's row count.
    Inputs: none
    Outputs: none
    """
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", default=str(HERE / "retry_under_noise.sqlite"))
    a = p.parse_args()
    out = Path(a.out)
    tmp = out.with_suffix(".building")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    db.executescript(schema())
    used = []
    for folder, engine in SWEEPS.items():
        used += load_sweep(db, HERE / folder / "results.jsonl", engine)
    used += load_follower(db, HERE / "hermes" / "scripted")
    used += load_hermes(db, HERE / "hermes")
    add_views(db)
    describe(db)
    sources(db, used)
    db.commit()
    for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name").fetchall():
        print(f"{name}: {db.execute(f'SELECT COUNT(*) FROM {name}').fetchone()[0]} rows")
    db.close()
    tmp.replace(out)
    print(out)


def schema():
    """
    Description: The tables' definitions.
    Inputs: none
    Outputs: the SQL script.
    """
    return """
    CREATE TABLE sweep_episodes (id INTEGER PRIMARY KEY, engine TEXT, part TEXT, cond_id TEXT, role TEXT,
        policy TEXT, aims TEXT, copies INTEGER, cam_mm REAL, motor_deg REAL, assume REAL, mass REAL, friction REAL,
        consts TEXT, friction_on TEXT, current INTEGER, first_record INTEGER, seed_batch INTEGER, eseed INTEGER,
        k INTEGER, start_dx REAL, start_dy REAL, held INTEGER, held_first INTEGER, n_tries INTEGER,
        main_unstable INTEGER, cpu_s REAL, wall_s REAL, is_error INTEGER, record TEXT);
    CREATE TABLE sweep_tries (episode_id INTEGER, n INTEGER, seen_dx REAL, seen_dy REAL, true_dx REAL,
        true_dy REAL, aim_dx REAL, aim_dy REAL, beyond_limit INTEGER, held INTEGER, failed_at TEXT);
    CREATE TABLE sweep_rehearsals (episode_id INTEGER, try INTEGER, seen_dx REAL, seen_dy REAL, sent_dx REAL,
        sent_dy REAL, changed INTEGER, best_none INTEGER, copies INTEGER, unstable INTEGER, record TEXT);
    CREATE TABLE follower_episodes (id INTEGER PRIMARY KEY, run TEXT, engine TEXT, cam_mm REAL, motor_deg REAL,
        look_first INTEGER, k INTEGER, eseed INTEGER, start_dx REAL, start_dy REAL, outcome TEXT, picks INTEGER,
        held INTEGER, held_within_3 INTEGER, held_first INTEGER, final_holding INTEGER, host_clean_stop INTEGER,
        n_incidents INTEGER, wall_s REAL, record TEXT);
    CREATE TABLE follower_picks (episode_id INTEGER, n INTEGER, aim_dx REAL, aim_dy REAL, held INTEGER,
        failed_at TEXT, measured_dx REAL, measured_dy REAL, after_rehearsal INTEGER);
    CREATE TABLE follower_incidents (episode_id INTEGER, n INTEGER, kind TEXT);
    CREATE TABLE follower_calls (episode_id INTEGER, n INTEGER, tool TEXT, args TEXT, result TEXT);
    CREATE TABLE hermes_runs (run_id TEXT PRIMARY KEY, kind TEXT, prompt TEXT, task TEXT, k INTEGER,
        eseed INTEGER, start_dx REAL, start_dy REAL, cam_mm REAL, motor_deg REAL, model TEXT, provider TEXT,
        reasoning TEXT, max_turns INTEGER, budget_s REAL, t_start TEXT, exit INTEGER, wall_s REAL,
        final_holding INTEGER, host_clean_stop INTEGER, session TEXT, record TEXT);
    CREATE TABLE hermes_calls (run_id TEXT, n INTEGER, tool TEXT, args TEXT, result TEXT);
    CREATE TABLE hermes_refused (run_id TEXT, n INTEGER, t_start TEXT, record TEXT);
    CREATE TABLE tables (name TEXT PRIMARY KEY, description TEXT);
    CREATE TABLE sources (path TEXT PRIMARY KEY, bytes INTEGER, sha256 TEXT);
    """


def load_sweep(db, path, engine):
    """
    Description: Loads one sweep's records, with their tries and rehearsals.
    Inputs:
    - db: the open database.
    - path: the sweep's results.jsonl.
    - engine: its MuJoCo version.
    Outputs: the source paths read.
    """
    seen = set()
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue                                   # a half-written last line, as analyze.load skips
        c = r.get("cond", {})
        cid = analyze.cid(c)
        first = (cid, r.get("eseed")) not in seen
        seen.add((cid, r.get("eseed")))
        rebuilt = plan.condition(c["cam"], c["motor"], c["policy"], c.get("aims"), c.get("copies", 0),
                                 c.get("assume", 1.0), c.get("mass", 1.0), c.get("friction", 1.0)) if c else None
        eseed = r.get("eseed")
        start = r.get("start_mm") or [None, None]
        cur = db.execute(
            "INSERT INTO sweep_episodes (engine, part, cond_id, role, policy, aims, copies, cam_mm, motor_deg, assume, "
            "mass, friction, consts, friction_on, current, first_record, seed_batch, eseed, k, start_dx, start_dy, held, "
            "held_first, n_tries, main_unstable, cpu_s, wall_s, is_error, record) VALUES "
            "(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (engine, r.get("part"), cid, ROLES.get(cid), c.get("policy"), c.get("aims"), c.get("copies"), c.get("cam"),
             c.get("motor"), c.get("assume"), c.get("mass"), c.get("friction"), c.get("consts"), c.get("friction_on"),
             int(rebuilt == c), int(first), r.get("s"), eseed,
             (eseed // 100000 - 1) * 100 + eseed % 100000 if isinstance(eseed, int) and eseed >= 100000 else None,
             start[0], start[1], value(r.get("held")), value(r.get("held_first")), r.get("n_tries"),
             r.get("main_unstable"), r.get("cpu_s"), r.get("wall_s"), int("error" in r), line))
        eid = cur.lastrowid
        for n, t in enumerate(r.get("tries") or [], 1):
            db.execute("INSERT INTO sweep_tries VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                       (eid, n, *xy(t.get("seen")), *xy(t.get("true_mm")), *xy(t.get("aim")),
                        value(t.get("beyond_limit")), value(t.get("held")), t.get("failed_at")))
        for h in r.get("rehearsals") or []:
            db.execute("INSERT INTO sweep_rehearsals VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                       (eid, h.get("try"), *xy(h.get("seen")), *xy(h.get("sent")), value(h.get("changed")),
                        value(h.get("best_none")), h.get("copies"), h.get("unstable"), json.dumps(h)))
    return [path] if path.exists() else []


def load_follower(db, folder):
    """
    Description: Loads every scripted-follower run in the folder (not the discarded ones), with picks, incidents
    and calls.
    Inputs:
    - db: the open database.
    - folder: hermes/scripted.
    Outputs: the source paths read.
    """
    used = []
    for path in sorted(folder.glob("*.jsonl")):
        run = path.stem
        used.append(path)
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            start = r.get("start_mm") or [None, None]
            cur = db.execute(
                "INSERT INTO follower_episodes (run, engine, cam_mm, motor_deg, look_first, k, eseed, start_dx, start_dy, "
                "outcome, picks, held, held_within_3, held_first, final_holding, host_clean_stop, n_incidents, wall_s, "
                "record) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (run, "3.17.0" if run.endswith("317") else "4.2.0", r.get("cam_mm"), r.get("motor_deg"),
                 value(r.get("look_first")), r.get("k"), r.get("eseed"), start[0], start[1], r.get("outcome"),
                 r.get("picks"), value(r.get("held")), value(r.get("held_within_3")), value(r.get("held_first")),
                 value(r.get("final_holding")), value(r.get("host_clean_stop")), len(r.get("incidents") or []),
                 r.get("wall_s"), line))
            eid = cur.lastrowid
            for n, pk in enumerate(r.get("pick_log") or [], 1):
                db.execute("INSERT INTO follower_picks VALUES (?,?,?,?,?,?,?,?,?)",
                           (eid, n, *xy(pk.get("aim")), value(pk.get("held")), pk.get("failed_at"),
                            *xy(pk.get("measured")), value(pk.get("after_rehearsal"))))
            for n, kind in enumerate(r.get("incidents") or [], 1):
                db.execute("INSERT INTO follower_incidents VALUES (?,?,?)", (eid, n, kind))
            for n, call in enumerate(r.get("calls") or [], 1):
                tool, args, res = (list(call) + [None, None, None])[:3]
                db.execute("INSERT INTO follower_calls VALUES (?,?,?,?,?)",
                           (eid, n, tool, json.dumps(args), json.dumps(res)))
    return used


def load_hermes(db, folder):
    """
    Description: Loads the Hermes runs, their scores and attempts, every tool call, and the refused attempts.
    Inputs:
    - db: the open database.
    - folder: hermes/.
    Outputs: the source paths read.
    """
    used = []
    path = folder / "runs.jsonl"
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        rid = r.get("run_id", "")
        start = r.get("start_mm") or [None, None]
        prompt = r.get("prompt") or ("t2" if "put it back" in (r.get("task") or "") else "t1")
        status = (r.get("final_status") or {}) if isinstance(r.get("final_status"), dict) else {}
        db.execute("INSERT OR REPLACE INTO hermes_runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (rid, rid.split("-")[0], prompt, r.get("task"), r.get("k"), r.get("eseed"), start[0], start[1],
                    r.get("cam_mm"), r.get("motor_deg"), r.get("model"), r.get("provider"), r.get("reasoning"),
                    r.get("max_turns"), r.get("budget_s"), r.get("t_start"), r.get("exit"), r.get("wall_s"),
                    value(r.get("final_holding", status.get("holding"))), value(r.get("host_clean_stop")),
                    r.get("session"), line))
        session = folder / "runs" / rid / "session.jsonl"
        if session.exists():
            used.append(session)
            for n, (tool, args, res) in enumerate(hermes_calls(session), 1):
                db.execute("INSERT INTO hermes_calls VALUES (?,?,?,?,?)", (rid, n, tool, args, res))
    used += [path] if path.exists() else []
    path = folder / "refused.jsonl"
    counts = {}
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        counts[r.get("run_id")] = counts.get(r.get("run_id"), 0) + 1
        db.execute("INSERT INTO hermes_refused VALUES (?,?,?,?)",
                   (r.get("run_id"), counts[r.get("run_id")], r.get("t_start"), line))
    used += [path] if path.exists() else []
    for name, file in (("hermes_scores", "results.csv"), ("hermes_attempts", "attempts.csv")):
        p = folder / "analysis_all" / file
        if p.exists():
            read_csv(db, name, p)
            used.append(p)
    return used


def hermes_calls(session):
    """
    Description: A Hermes run's tool calls in order, from its session export. Hermes 1.0.6 can wrap calls in a
    `tool_call` request with a `calls` list; each result message names its own tool, and its arguments are taken
    from the matching entry of that list.
    Inputs:
    - session: the run's session.jsonl.
    Outputs: a list of (tool name, arguments as JSON text, result as JSON text).
    """
    sess = json.loads(session.read_text(encoding="utf-8").splitlines()[0])
    asked, out = {}, []
    for m in sess.get("messages") or []:
        if m.get("role") == "assistant" and m.get("tool_calls"):
            tc = m["tool_calls"]
            if isinstance(tc, str):
                try:
                    tc = json.loads(tc)
                except json.JSONDecodeError:
                    tc = []
            for c in tc:
                fn = c.get("function") or {}
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except (TypeError, json.JSONDecodeError):
                    args = fn.get("arguments")
                inner = args.get("calls") if isinstance(args, dict) and isinstance(args.get("calls"), list) else None
                asked[c.get("id")] = inner if inner is not None else [{"name": fn.get("name"), "arguments": args}]
        if m.get("role") == "tool":
            tool = m.get("tool_name")
            pending = asked.get(m.get("tool_call_id")) or []
            match = next((x for x in pending if x.get("name") == tool), pending[0] if pending else {})
            if match in pending:
                pending.remove(match)
            try:
                res, _ = json.JSONDecoder().raw_decode(m.get("content") or "")
            except (TypeError, json.JSONDecodeError):
                res = m.get("content")
            out.append((tool, json.dumps(match.get("arguments")), json.dumps(strip_images(res))))
    return out


def read_csv(db, table, path):
    """
    Description: Loads a CSV into a new table, one column per header, with numbers and True/False converted.
    Inputs:
    - db: the open database.
    - table: the table's name.
    - path: the CSV file.
    Outputs: none
    """
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return
    cols = list(rows[0])
    db.execute(f"CREATE TABLE {table} (" + ", ".join(f'"{c}"' for c in cols) + ")")
    db.executemany(f"INSERT INTO {table} VALUES (" + ",".join("?" * len(cols)) + ")",
                   [[value(r[c]) for c in cols] for r in rows])


def value(v):
    """
    Description: A value as SQLite stores it: booleans and "True"/"False" as 1/0, numeric text as a number, an
    empty string as NULL.
    Inputs:
    - v: the value.
    Outputs: the stored value.
    """
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, str):
        if v in ("True", "False"):
            return int(v == "True")
        if v == "":
            return None
        for kind in (int, float):
            try:
                return kind(v)
            except ValueError:
                pass
    return v


def xy(p):
    """
    Description: A position as two columns.
    Inputs:
    - p: [x, y], or None.
    Outputs: (x, y), each None when missing.
    """
    return (p[0], p[1]) if isinstance(p, (list, tuple)) and len(p) >= 2 else (None, None)


def strip_images(o):
    """
    Description: A tool result without its images: keys that carry image data, and data: URLs, are dropped.
    Inputs:
    - o: a decoded result.
    Outputs: the result without images.
    """
    if isinstance(o, dict):
        return {k: strip_images(v) for k, v in o.items() if k not in ("_multimodal", "image", "images", "image_url")}
    if isinstance(o, list):
        return [strip_images(v) for v in o]
    if isinstance(o, str) and o.startswith("data:image"):
        return "<image removed>"
    return o


def add_views(db):
    """
    Description: The two views: the sweep records analyze.py uses, and the primary cell side by side.
    Inputs:
    - db: the open database.
    Outputs: none
    """
    roles = [(e, r) for e in ("4.2.0", "3.17.0") for r in "ABCD"]
    sweep_cols = ",\n".join(f"MAX(CASE WHEN engine = '{e}' AND role = '{r}' THEN held END) AS sweep_{e.replace('.', '')}_{r}"
                            for e, r in roles)
    runs = [r for (r,) in db.execute("SELECT DISTINCT run FROM follower_episodes WHERE cam_mm = 6 AND motor_deg = 2 "
                                     "ORDER BY run").fetchall()]
    follower_cols = "".join(f",\n (SELECT held_within_3 FROM follower_episodes f WHERE f.run = '{r}' AND f.eseed = p.eseed)"
                            f" AS follower_{r.replace('-', '_')}" for r in runs)
    hermes_cols = "".join(f",\n (SELECT held_within_3 FROM hermes_scores h WHERE h.prompt = '{t}' AND h.eseed = p.eseed)"
                          f" AS hermes_{t}" for t in ("t1", "t2"))
    db.executescript(f"""
    CREATE VIEW v_sweep AS SELECT * FROM sweep_episodes WHERE current = 1 AND first_record = 1 AND is_error = 0;
    CREATE VIEW v_primary AS SELECT eseed, k, MIN(start_dx) AS start_dx, MIN(start_dy) AS start_dy,
    {sweep_cols}
    FROM v_sweep WHERE role IS NOT NULL GROUP BY eseed;
    CREATE VIEW v_side_by_side AS SELECT p.*{follower_cols}{hermes_cols}
    FROM v_primary p;
    """)


def describe(db):
    """
    Description: Fills the `tables` table with each table's and view's description.
    Inputs:
    - db: the open database.
    Outputs: none
    """
    db.executemany("INSERT INTO tables VALUES (?, ?)", list(TABLES.items()) +
                   [("tables", "This list."), ("sources", "Each source file, with its size and SHA-256."),
                    ("v_primary", "View: the sweep's A-D on both engines, per episode seed of the primary cell.")])


def sources(db, paths):
    """
    Description: Records each source file's size and checksum, so a query can be tied to the exact data.
    Inputs:
    - db: the open database.
    - paths: the files read.
    Outputs: none
    """
    for p in paths:
        data = p.read_bytes()
        db.execute("INSERT OR REPLACE INTO sources VALUES (?,?,?)",
                   (p.relative_to(HERE).as_posix(), len(data), hashlib.sha256(data).hexdigest()))


if __name__ == "__main__":
    main()
