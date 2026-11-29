#!/usr/bin/env python3
"""Record observed CPU/WSL hardware in a D-Q5 environment JSON file."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import platform


def cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.lower().startswith("model name") and ":" in line:
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--environment", required=True, type=Path)
    args = parser.parse_args()
    environment = json.loads(args.environment.read_text(encoding="utf-8"))
    pages = os.sysconf("SC_PHYS_PAGES") if hasattr(os, "sysconf") else 0
    page_size = os.sysconf("SC_PAGE_SIZE") if hasattr(os, "sysconf") else 0
    environment["hardware"] = {
        "selected_pool": "CPU WSL",
        "gpu_used": False,
        "network_used": False,
        "cpu_model": cpu_model(),
        "logical_cpus": os.cpu_count(),
        "physical_memory_bytes": int(pages * page_size),
        "observation_source": "/proc/cpuinfo and os.sysconf",
    }
    environment["hardware_observed_utc"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    args.environment.write_text(
        json.dumps(environment, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"hardware": environment["hardware"], "observed_utc": environment["hardware_observed_utc"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
