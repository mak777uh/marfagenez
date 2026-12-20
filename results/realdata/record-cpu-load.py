#!/usr/bin/env python3
"""One-time recording of the owner-machine CPU-load series for REALDATA-001 (reality cell).

Procedure (frozen in PREREG-REALDATA-001-rev1 §6 and in the PROV manifest next to the CSV):
read /proc/stat aggregate cpu line once per second, 300 samples; utilization between
consecutive samples = 100 * (dtotal - didle) / dtotal, where idle = idle + iowait.
Output: results/realdata/cpu-load-2026-12-20.csv (t,cpu_util_pct) + .meta.json.
This script is a provenance artifact of the recording, not a gate instrument.
"""
import datetime
import json
import pathlib
import time

OUT = pathlib.Path(__file__).resolve().parent
CSV = OUT / "cpu-load-2026-12-20.csv"
META = OUT / "cpu-load-2026-12-20.meta.json"
SAMPLES = 300
PERIOD = 1.0


def read_stat():
    with open("/proc/stat") as f:
        parts = f.readline().split()
    vals = [int(x) for x in parts[1:]]
    idle = vals[3] + vals[4]  # idle + iowait
    return idle, sum(vals)


def main():
    rows = []
    prev = read_stat()
    t0 = datetime.datetime.now(datetime.timezone.utc)
    for i in range(SAMPLES):
        time.sleep(PERIOD)
        cur = read_stat()
        di = cur[0] - prev[0]
        dt = cur[1] - prev[1]
        util = 100.0 * (dt - di) / dt if dt > 0 else 0.0
        rows.append((i, util))
        prev = cur
    t1 = datetime.datetime.now(datetime.timezone.utc)
    with open(CSV, "w", encoding="utf-8") as f:
        f.write("t,cpu_util_pct\n")
        for i, u in rows:
            f.write("%d,%.3f\n" % (i, u))
    meta = {
        "entity": CSV.name,
        "activity": "one-time CPU-load recording for REALDATA-001 reality cell (skel §0, owner choice 20.12)",
        "source": "/proc/stat aggregate cpu line (WSL2 distro on the owner Windows host)",
        "procedure": "sample every %.1f s, %d samples; util = 100*(dtotal-didle)/dtotal, idle = idle+iowait" % (PERIOD, SAMPLES),
        "samples": len(rows),
        "start_utc": t0.isoformat(),
        "end_utc": t1.isoformat(),
        "recorder": pathlib.Path(__file__).name,
        "agent": "main coordinator (marfagenez lab), cycle 1423",
    }
    META.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print("done %d samples -> %s" % (len(rows), CSV))


if __name__ == "__main__":
    main()
