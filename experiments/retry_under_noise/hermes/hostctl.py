"""Starts, plants and stops one sim arm host for a Hermes run, so each run gets a fresh arm on its own seed.

APIs: start, call, plant, stop, episode_seed, episode_start.
"""
import json
import os
import socket
import subprocess
import time
from pathlib import Path

import numpy as np

START_MM = 30.0   # as episode.py: the block starts uniformly within this of its taught spot, per axis


def start(py, seed, home, sock, log_path, gl="egl", wait_s=120.0):
    """
    Description: Starts `python -m so101_host serve --seed <seed>` and waits until it answers a ping.
    Inputs:
    - py: the Python that has so101_host and MuJoCo installed.
    - seed: the seed of the sim's random stream (noise faults and sensor jitter).
    - home: $SO101_HOME for this host: its run record and camera frames go under it.
    - sock: the Unix socket path the host listens on.
    - log_path: the host's stdout and stderr go here.
    - gl: MUJOCO_GL for the camera.
    - wait_s: how long to wait for the first ping.
    Outputs: the host's Popen.
    """
    Path(home).mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, SO101_HOME=str(home), SO101_SOCK=str(sock), MUJOCO_GL=gl)
    log = open(log_path, "w", encoding="utf-8")
    proc = subprocess.Popen([py, "-m", "so101_host", "serve", "--seed", str(seed), "--sock", str(sock)],
                            env=env, stdout=log, stderr=subprocess.STDOUT)
    t0 = time.time()
    while time.time() - t0 < wait_s:
        if proc.poll() is not None:
            raise RuntimeError(f"the host exited with {proc.returncode}; see {log_path}")
        try:
            if call(sock, "ping", timeout=5).get("ok"):
                return proc
        except OSError:
            pass
        time.sleep(0.5)
    proc.kill()
    raise RuntimeError(f"the host didn't answer within {wait_s} s; see {log_path}")


def call(sock, op, timeout=60.0, **fields):
    """
    Description: One request to the host, as so101_host.client.call does.
    Inputs:
    - sock: the host's socket path.
    - op: the operation.
    - timeout: seconds to wait for the reply.
    - fields: the request's other fields.
    Outputs: the reply dict.
    """
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        s.connect(str(sock))
        s.sendall((json.dumps({"op": op, **fields}) + "\n").encode())
        buf = b""
        while not buf.endswith(b"\n"):
            chunk = s.recv(65536)
            if not chunk:
                break
            buf += chunk
    return json.loads(buf or b'{"ok": false, "error": "no reply"}')


def plant(sock, start_mm, cam_mm, motor_deg):
    """
    Description: Moves the block to the run's start and turns on the noise faults, in episode.py's order. As in
    episode.py, a noise of zero is not planted at all.
    Inputs:
    - sock: the host's socket path.
    - start_mm: (dx, dy) of the block from its taught spot, in mm.
    - cam_mm: camera noise, in mm.
    - motor_deg: joint noise, in degrees.
    Outputs: the replies.
    """
    out = [call(sock, "inject", fault="block_shift", params={"dx_mm": float(start_mm[0]), "dy_mm": float(start_mm[1])})]
    if cam_mm:
        out.append(call(sock, "inject", fault="camera_noise", params={"mm": float(cam_mm)}))
    if motor_deg:
        out.append(call(sock, "inject", fault="joint_noise", params={"deg": float(motor_deg)}))
    return out


def stop(proc, sock, wait_s=60.0):
    """
    Description: Asks the host to shut down so it writes its run record's end line, and kills it if it won't.
    Inputs:
    - proc: the host's Popen.
    - sock: the host's socket path.
    - wait_s: how long to wait for it to exit.
    Outputs: True if it shut down cleanly.
    """
    try:
        call(sock, "shutdown", timeout=10)
        proc.wait(wait_s)
        return True
    except (OSError, subprocess.TimeoutExpired):
        proc.kill()
        proc.wait()
        return False


def episode_seed(batch, k):
    """
    Description: The sweep's episode seed for run index k. Each seed batch of the sweep has 100 episodes, seeds
    100000*b + 0..99, so k = 0..99 is batch `batch`, k = 100..199 the next batch, and so on.
    Inputs:
    - batch: the first seed batch.
    - k: the run's episode index.
    Outputs: the episode seed.
    """
    return 100000 * (batch + k // 100) + k % 100


def episode_start(eseed):
    """
    Description: The block start episode.py draws for this episode seed, before any MuJoCo call.
    Inputs:
    - eseed: the episode seed.
    Outputs: (dx_mm, dy_mm).
    """
    dx, dy = np.random.default_rng([eseed, 1]).uniform(-START_MM, START_MM, 2)
    return float(dx), float(dy)
