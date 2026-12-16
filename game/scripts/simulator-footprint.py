#!/usr/bin/env python3
"""Footprint of the iOS Simulator's Safari tab, sampled every second (docs/evidence/ux-mobile/REPORT.md sections 2, 13).

The WebContent and GPU processes are those under the given simulator device's launchd_sim, so another booted
simulator is ignored. Safari is terminated first so each load is cold. `footprint -p` takes a second or more under
load, so each sample runs in its own thread, stamped with the time it was started.
Usage: game/scripts/simulator-footprint.py <udid> <url> <seconds> <out.tsv>
Columns: t_s (from opening the URL), webcontent_mb (largest WebContent process), gpu_mb.
"""
import re
import subprocess
import sys
import threading
import time

udid, url, seconds, out = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4]
UNITS = {"B": 1 / 1048576, "KB": 1 / 1024, "MB": 1, "GB": 1024}


def run(*cmd, timeout=120):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout


def launchd_root():
    for line in run("pgrep", "-f", f"launchd_sim.*{udid}").split():
        return int(line)
    raise SystemExit("simulator not booted")


root = launchd_root()
pids = {"wc": [], "gpu": []}


def discover():
    table = {}
    for line in run("ps", "-Ao", "pid=,ppid=,command=").splitlines():
        parts = line.split(None, 2)
        if len(parts) == 3:
            table[int(parts[0])] = (int(parts[1]), parts[2])

    def under_root(pid):
        for _ in range(64):
            if pid == root:
                return True
            if pid not in table or pid <= 1:
                return False
            pid = table[pid][0]
        return False

    found = {"wc": [], "gpu": []}
    for pid, (_, cmd) in table.items():
        if "com.apple.WebKit.WebContent" in cmd and under_root(pid):
            found["wc"].append(pid)
        elif "com.apple.WebKit.GPU" in cmd and under_root(pid):
            found["gpu"].append(pid)
    return found


def footprint(pid):
    text = run("footprint", "-p", str(pid), timeout=30)
    m = re.search(r"phys_footprint:\s+([\d.]+)\s+(\w+)", text)
    return float(m.group(1)) * UNITS.get(m.group(2), 0) if m else 0.0


rows, lock = [], threading.Lock()


def measure(t, wc, gpu):
    w = max([footprint(p) for p in wc] or [0])
    g = max([footprint(p) for p in gpu] or [0])
    with lock:
        rows.append((t, w, g))


run("xcrun", "simctl", "terminate", udid, "com.apple.mobilesafari")
time.sleep(3)
opener = threading.Thread(target=run, args=("xcrun", "simctl", "openurl", udid, url))
start = time.time()
opener.start()
stop = False


def discovery_loop():
    while not stop:
        found = discover()
        pids.update(found)
        time.sleep(2)


threading.Thread(target=discovery_loop, daemon=True).start()
workers = []
while time.time() - start < seconds:
    t = round(time.time() - start, 1)
    th = threading.Thread(target=measure, args=(t, list(pids["wc"]), list(pids["gpu"])))
    th.start()
    workers.append(th)
    time.sleep(1)
stop = True
for th in workers:
    th.join()
with open(out, "w") as f:
    f.write("t_s\twebcontent_mb\tgpu_mb\n")
    for t, w, g in sorted(rows):
        f.write(f"{t:.0f}\t{w:.0f}\t{g:.0f}\n")
wc = [w for t, w, g in rows]
steady = [w for t, w, g in rows if t >= seconds - 30]
print(f"{out.split('/')[-1]}: peak {max(wc):.0f} MB, last 30 s {min(steady):.0f}-{max(steady):.0f} MB, "
      f"GPU peak {max(g for t, w, g in rows):.0f} MB, samples {len(rows)}")
