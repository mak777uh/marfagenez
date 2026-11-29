#!/usr/bin/env python3
"""Run the frozen D-Q5 runner while heartbeating its claimed lease."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading

TASK_ID = "EXP-2026-4109"
TASK_VERSION = 1
TASK_HASH = "ecf0333d4a6a79e2736cdb799146f90e02734c988feb03f24e9e58f2396116e3"


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--claim", required=True, type=Path)
    parser.add_argument("--driver", required=True, type=Path)
    parser.add_argument("--runner", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--cli", required=True, type=Path)
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--agent", default="exper")
    parser.add_argument("--heartbeat-seconds", type=int, default=60)
    args = parser.parse_args()
    if args.heartbeat_seconds < 1:
        raise SystemExit("heartbeat interval must be >=1 second")

    claim_doc = load(args.claim)
    claim = claim_doc.get("claimed")
    if not isinstance(claim, dict):
        raise SystemExit("claim JSON has no claimed object")
    if claim.get("task_id") != TASK_ID or int(claim.get("version", -1)) != TASK_VERSION:
        raise SystemExit(f"claim is not D-Q5 version {TASK_VERSION}")
    if claim.get("task_version_sha256") != TASK_HASH:
        raise SystemExit("claim task-version hash mismatch")
    lease = str(claim["lease_id"])
    epoch = int(claim["lease_epoch"])

    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if (out / "raw/ramp.csv").exists():
        raise SystemExit(f"refusing to overwrite {out / 'raw/ramp.csv'}")
    (out / "claim.json").write_text(
        json.dumps(claim_doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    heartbeat_log = out / "heartbeat.log"
    run_stdout = out / "run.stdout.log"
    run_stderr = out / "run.stderr.log"
    stop = threading.Event()
    failure: dict[str, object] = {"message": None}
    heartbeat_count = 0
    process_ref: dict[str, subprocess.Popen] = {}

    def terminate_runner() -> None:
        process = process_ref.get("process")
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass

    def heartbeat() -> None:
        nonlocal heartbeat_count
        command = [
            sys.executable, str(args.cli), "--db", str(args.db),
            "heartbeat", "--lease", lease, "--epoch", str(epoch),
            "--agent", args.agent,
        ]
        while not stop.is_set():
            started = utc_now()
            try:
                result = subprocess.run(
                    command, capture_output=True, text=True, timeout=30,
                )
                record = {
                    "started_utc": started,
                    "finished_utc": utc_now(),
                    "returncode": result.returncode,
                    "stdout": result.stdout.strip(),
                    "stderr": result.stderr.strip(),
                }
                with heartbeat_log.open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
                heartbeat_count += 1
                if result.returncode != 0:
                    failure["message"] = f"heartbeat failed with status {result.returncode}"
                    stop.set()
                    terminate_runner()
                    return
            except Exception as exc:
                failure["message"] = f"heartbeat exception: {exc!r}"
                stop.set()
                terminate_runner()
                return
            stop.wait(args.heartbeat_seconds)

    thread = threading.Thread(target=heartbeat, name="dq5-lease-heartbeat", daemon=True)
    thread.start()
    started = utc_now()
    with run_stdout.open("w", encoding="utf-8") as stdout_handle, \
            run_stderr.open("w", encoding="utf-8") as stderr_handle:
        process = subprocess.Popen(
            ["bash", args.runner.resolve().as_posix(), out.as_posix(), args.driver.resolve().as_posix()],
            stdout=stdout_handle,
            stderr=stderr_handle,
            start_new_session=True,
        )
        process_ref["process"] = process
        try:
            status = process.wait()
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            process.wait()
            stop.set()
            thread.join(timeout=35)
            raise
    stop.set()
    thread.join(timeout=35)
    ended = utc_now()

    final_heartbeat: dict[str, object] | None = None
    if failure["message"] is None:
        command = [
            sys.executable, str(args.cli), "--db", str(args.db),
            "heartbeat", "--lease", lease, "--epoch", str(epoch),
            "--agent", args.agent,
        ]
        result = subprocess.run(command, capture_output=True, text=True, timeout=30)
        final_heartbeat = {
            "finished_utc": utc_now(),
            "returncode": result.returncode,
            "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip(),
        }
        with heartbeat_log.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"final": True, **final_heartbeat}, ensure_ascii=False, sort_keys=True) + "\n")
        if result.returncode != 0:
            failure["message"] = "final heartbeat failed"

    record = {
        "task": TASK_ID,
        "version": TASK_VERSION,
        "task_version_sha256": TASK_HASH,
        "lease_id": lease,
        "lease_epoch": epoch,
        "attempt_id": claim.get("attempt_id"),
        "started_utc": started,
        "ended_utc": ended,
        "heartbeat_interval_seconds": args.heartbeat_seconds,
        "heartbeat_count": heartbeat_count,
        "final_heartbeat": final_heartbeat,
        "heartbeat_failure": failure["message"],
        "runner_status": status,
        "scientific_evidence": "only analysis/summary.json determines the outcome",
    }
    (out / "lease-run.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(record, ensure_ascii=False, sort_keys=True))
    if failure["message"] is not None:
        return 4
    return int(status)


if __name__ == "__main__":
    raise SystemExit(main())
