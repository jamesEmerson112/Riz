"""Checks that a WSL arm host starts on a seed, takes the run's block start and noise, and renders the camera.

Usage: python host_smoke.py <out_dir> [gl]
"""
import json
import sys
import time
from pathlib import Path

import hostctl

out = Path(sys.argv[1])
gl = sys.argv[2] if len(sys.argv) > 2 else "egl"
out.mkdir(parents=True, exist_ok=True)
eseed = 100000
start_mm = hostctl.episode_start(eseed)
sock = f"/tmp/riz-smoke-{gl}.sock"
t0 = time.time()
proc = hostctl.start(sys.executable, eseed, out / "home", sock, out / "host.log", gl=gl)
report = {"gl": gl, "eseed": eseed, "start_mm": start_mm, "start_s": round(time.time() - t0, 1)}
report["status"] = hostctl.call(sock, "status")
report["plant"] = hostctl.plant(sock, start_mm, 6.0, 2.0)
looks = [hostctl.call(sock, "look", timeout=120) for _ in range(3)]
report["looks"] = [{k: v for k, v in s.items() if k in ("ok", "error", "block_mm", "reachable", "holding")}
                   for s in looks]
report["clean_stop"] = hostctl.stop(proc, sock)
report["runs"] = sorted(p.name for p in (out / "home" / "runs").glob("*"))
report["frames"] = len(list((out / "home" / "frames").glob("*.png")))
(out / "report.json").write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
print(json.dumps(report, default=str)[:1500])
