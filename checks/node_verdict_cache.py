#!/usr/bin/env python3
"""Fail-closed cache for deterministic, self-contained Node numerical verdicts.

Schema 2 binds exact execution-start JavaScript bytes (or the current bytes when
--source-sha256 is omitted), this helper's bytes, the raw integer seed, Node
version/platform/architecture and verdict regexes.  JavaScript applies >>> 0 to
the seed; the cache deliberately keys the raw integer as well, so distinct CLI
seeds never share an entry implicitly.  NODE_OPTIONS is removed from every Node
call made by this helper and by run.sh.

Only exit-0 GREEN output is cached.  Cached bytes are hash-checked and their
verdict and node_rc are evaluated again on every lookup.  Entries expire after
seven days.  MARFA_NODE_CACHE_LIVE=1 forces live execution.  The time override
MARFA_NODE_CACHE_NOW works only together with MARFA_NODE_CACHE_SELFTEST=1;
run.sh unsets both variables in production.

This is a derived local-rerun optimisation, not independent audit evidence and
not a security boundary against a deliberately malicious local writer.  CI,
release and external reproduction must set MARFA_NODE_CACHE_LIVE=1.  Corrupt,
wrong-key, nonzero-rc, expired and forced-live lookups always fall back to
execution.  Gate scripts must remain self-contained; --selftest checks that
invariant and requires an explicit ALL CLAIMS VERIFIED line in both scripts.

CLI (used by run.sh):
  lookup     --check NAME --source FILE --seed N --success-regex RE
             [--failure-regex RE] [--source-sha256 HEX] --cache-dir DIR
  store      [same] --output FILE --node-rc N
  invalidate [same]
  --selftest

lookup returns 0 only for a valid green hit and writes cached bytes to stdout.
A miss returns 1 without output.  store returns 0 only after atomically storing
an exit-0 green verdict; red output or nonzero node_rc returns 1 and removes
the entry for that key.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import contextlib
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from unittest import mock

SCHEMA = 2
CACHE_TTL_SECONDS = 7 * 24 * 60 * 60
HEX256 = re.compile(r"[0-9a-fA-F]{64}")


def warn(message: str) -> None:
    print(f"NODE_VERDICT_CACHE_WARN {message}", file=sys.stderr)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean_node_env() -> dict[str, str]:
    env = dict(os.environ)
    env.pop("NODE_OPTIONS", None)
    return env


@contextlib.contextmanager
def isolated_selftest_env():
    """Keep production cache controls out of direct in-process selftest calls."""
    names = ("MARFA_NODE_CACHE_LIVE", "MARFA_NODE_CACHE_NOW", "MARFA_NODE_CACHE_SELFTEST")
    saved = {name: os.environ.get(name) for name in names}
    for name in names:
        os.environ.pop(name, None)
    try:
        yield
    finally:
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def now_epoch() -> int:
    override = os.environ.get("MARFA_NODE_CACHE_NOW")
    if override is not None:
        if os.environ.get("MARFA_NODE_CACHE_SELFTEST") != "1":
            warn("MARFA_NODE_CACHE_NOW ignored outside selftest")
        else:
            try:
                return int(override)
            except ValueError:
                warn("invalid MARFA_NODE_CACHE_NOW ignored")
    return int(time.time())


def utc_date(epoch: int) -> str:
    return dt.datetime.fromtimestamp(epoch, dt.timezone.utc).date().isoformat()


def node_info() -> tuple[str, str]:
    raw = subprocess.run(
        ["node", "-p", "JSON.stringify([process.version,process.platform,process.arch])"],
        check=True,
        capture_output=True,
        text=True,
        env=clean_node_env(),
    ).stdout.strip()
    version, platform, arch = json.loads(raw)
    return version, f"{platform} {arch}"


def make_key(args: argparse.Namespace, node: tuple[str, str] | None = None) -> dict:
    version, platform = node if node is not None else node_info()
    supplied = getattr(args, "source_sha256", None)
    current = sha256_bytes(args.source.read_bytes())
    if supplied:
        if not HEX256.fullmatch(supplied):
            raise ValueError("source-sha256 must be exactly 64 hexadecimal characters")
        digest = supplied.lower()
        if digest != current:
            warn("source changed after the supplied execution-start digest; key keeps supplied digest")
    else:
        digest = current
    return {
        "schema": SCHEMA,
        "check": args.check,
        "source_sha256": digest,
        "helper_sha256": sha256_bytes(Path(__file__).resolve().read_bytes()),
        "seed": args.seed,
        "node_version": version,
        "node_platform": platform,
        "success_regex": args.success_regex,
        "failure_regex": args.failure_regex,
    }


def canonical_key(key: dict) -> bytes:
    return json.dumps(key, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def safe_check_name(name: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_") or "check"
    return safe[:64]


def cache_path(args: argparse.Namespace, key: dict) -> tuple[Path, str]:
    digest = sha256_bytes(canonical_key(key))
    return args.cache_dir / f"{safe_check_name(args.check)}-{digest}.json", digest


def green_output(output: bytes, args: argparse.Namespace) -> bool:
    text = output.decode("utf-8", errors="replace")
    if re.search(args.success_regex, text, re.MULTILINE) is None:
        return False
    if args.failure_regex and re.search(args.failure_regex, text, re.MULTILINE):
        return False
    return True


def read_green(path: Path, key: dict, args: argparse.Namespace) -> tuple[bytes, int] | None:
    """Single-read validation; returns output and created_epoch, never metadata later."""
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(record, dict):
            raise ValueError("cache record is not an object")
        if record.get("key") != key or record.get("green") is not True:
            raise ValueError("key or green marker mismatch")
        if record.get("node_rc") != 0:
            raise ValueError("cached node_rc is nonzero")
        output = base64.b64decode(record["output_b64"], validate=True)
        if sha256_bytes(output) != record.get("output_sha256"):
            raise ValueError("output hash mismatch")
        if not green_output(output, args):
            raise ValueError("cached output is not green under current regexes")
        created = int(record["created_epoch"])
        now = now_epoch()
        if created > now + 300:
            raise ValueError("created timestamp is in the future")
        if now - created >= CACHE_TTL_SECONDS:
            path.unlink(missing_ok=True)
            warn(f"expired {path.name}; live run required")
            return None
        return output, created
    except (OSError, ValueError, KeyError, TypeError, AttributeError, binascii.Error, re.error, json.JSONDecodeError) as exc:
        warn(f"invalid {path.name}: {exc}; live run required")
        return None


def cmd_lookup(args: argparse.Namespace, emit: bool = True) -> int:
    if os.environ.get("MARFA_NODE_CACHE_LIVE") == "1":
        return 1
    key = make_key(args)
    if key["source_sha256"] != sha256_bytes(args.source.read_bytes()):
        warn("source changed before lookup; cached hit refused and live run required")
        return 1
    path, digest = cache_path(args, key)
    if not path.exists():
        return 1
    cached = read_green(path, key, args)
    if cached is None:
        return 1
    output, created = cached
    if emit:
        sys.stdout.buffer.write(output)
        sys.stdout.buffer.flush()
        print(
            f"NODE_VERDICT_CACHE_HIT check={args.check} key={digest[:16]} created={utc_date(created)}",
            file=sys.stderr,
        )
    return 0


def cmd_store(args: argparse.Namespace) -> int:
    key = make_key(args)
    path, digest = cache_path(args, key)
    output = args.output.read_bytes()
    if args.node_rc != 0:
        path.unlink(missing_ok=True)
        warn(f"nonzero node_rc={args.node_rc} refused for {args.check}; no verdict cached")
        return 1
    if not green_output(output, args):
        path.unlink(missing_ok=True)
        warn(f"red output refused for {args.check}; no verdict cached")
        return 1
    created = now_epoch()
    record = {
        "key": key,
        "green": True,
        "created_epoch": created,
        "created_utc": utc_date(created),
        "node_rc": 0,
        "output_sha256": sha256_bytes(output),
        "output_b64": base64.b64encode(output).decode("ascii"),
    }
    args.cache_dir.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    try:
        with temporary.open("w", encoding="utf-8") as handle:
            json.dump(record, handle, sort_keys=True, separators=(",", ":"))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    print(f"NODE_VERDICT_CACHE_STORE check={args.check} key={digest[:16]}", file=sys.stderr)
    return 0


def cmd_invalidate(args: argparse.Namespace) -> int:
    key = make_key(args)
    path, _ = cache_path(args, key)
    path.unlink(missing_ok=True)
    return 0


def add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--check", required=True)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--source-sha256")
    parser.add_argument("--seed", required=True, type=int)
    parser.add_argument("--success-regex", required=True)
    parser.add_argument("--failure-regex", default="")
    parser.add_argument("--cache-dir", required=True, type=Path)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("lookup", "invalidate"):
        add_common(sub.add_parser(name))
    store = sub.add_parser("store")
    add_common(store)
    store.add_argument("--output", required=True, type=Path)
    store.add_argument("--node-rc", required=True, type=int)
    return parser


def validate_args(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    for field in ("success_regex", "failure_regex"):
        value = getattr(args, field)
        if not value and field == "failure_regex":
            continue
        try:
            compiled = re.compile(value, re.MULTILINE)
        except re.error as exc:
            parser.error(f"invalid {field}: {exc}")
        if field == "success_regex" and compiled.search(""):
            parser.error("success-regex must not match the empty string")
    supplied = getattr(args, "source_sha256", None)
    if supplied and not HEX256.fullmatch(supplied):
        parser.error("source-sha256 must be exactly 64 hexadecimal characters")


def strip_js_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    return re.sub(r"//[^\n]*", "", text)


def gate_script_problems() -> list[str]:
    """The cache key is complete only while both gate scripts stay self-contained."""
    root = Path(__file__).resolve().parent.parent
    forbidden = {
        "require()": r"\brequire\s*\(",
        "fs access": r"\bfs\.",
        "process.env": r"\bprocess\.env\b",
        "__dirname": r"\b__dirname\b",
        "process.cwd": r"\bprocess\.cwd\s*\(",
        "Math.random": r"\bMath\.random\s*\(",
        "Date": r"\bDate\.",
    }
    problems: list[str] = []
    for name in ("verify_all.js", "audit.js"):
        path = root / "checks" / name
        text = strip_js_comments(path.read_text(encoding="utf-8"))
        for label, pattern in forbidden.items():
            if re.search(pattern, text):
                problems.append(f"{name}: forbidden {label}")
        if "ALL CLAIMS VERIFIED" not in text:
            problems.append(f"{name}: explicit ALL CLAIMS VERIFIED line missing")
    return problems


def selftest() -> int:
    if shutil.which("node") is None:
        print("node_verdict_cache selftest: SKIP node unavailable; uncached fallback remains")
        return 3
    failures: list[str] = []
    total = 0

    def check(name: str, condition: bool) -> None:
        nonlocal total
        total += 1
        if condition:
            print(f"  ok   {name}")
        else:
            failures.append(name)
            print(f"  FAIL {name}")

    with mock.patch.dict(os.environ, {"MARFA_NODE_CACHE_LIVE": "1", "MARFA_NODE_CACHE_NOW": "1"}):
        with isolated_selftest_env():
            check(
                "production cache controls cannot leak into in-process selftest (I5)",
                all(os.environ.get(name) is None for name in (
                    "MARFA_NODE_CACHE_LIVE", "MARFA_NODE_CACHE_NOW", "MARFA_NODE_CACHE_SELFTEST")),
            )

    with tempfile.TemporaryDirectory(prefix="node-verdict-cache-") as raw:
        root = Path(raw)
        cache = root / "cache"
        count = root / "count.txt"
        source = root / "fixture.js"
        output = root / "output.bin"
        original_source = (
            "const fs = require('fs');\n"
            "const i = process.argv.indexOf('--seed');\n"
            "const seed = i >= 0 ? Number(process.argv[i + 1]) >>> 0 : 20250101;\n"
            "fs.appendFileSync(process.env.COUNT_FILE, 'run\\n');\n"
            "if (process.env.FIXTURE_RED === '1') { console.log('FAIL planted'); process.exit(1); }\n"
            "console.log(`seed ${seed}`);\n"
            "console.log('10/10 verified');\n"
            "console.log('ALL CLAIMS VERIFIED — safe to port.');\n"
        )
        source.write_text(original_source, encoding="utf-8")
        original_sha = sha256_bytes(original_source.encode("utf-8"))
        env = clean_node_env()
        env["COUNT_FILE"] = str(count)
        env["MARFA_NODE_CACHE_SELFTEST"] = "1"
        env.pop("FIXTURE_RED", None)
        env.pop("MARFA_NODE_CACHE_LIVE", None)
        env.pop("MARFA_NODE_CACHE_NOW", None)
        helper = Path(__file__).resolve()

        def args(
            command: str,
            seed: int = 20250101,
            check_name: str = "fixture",
            source_sha: str | None = None,
            node_rc: int = 0,
            success: str = "ALL CLAIMS VERIFIED",
            failure: str = "^FAIL",
        ) -> list[str]:
            result = [
                sys.executable, str(helper), command,
                "--check", check_name,
                "--source", str(source),
                "--seed", str(seed),
                "--success-regex", success,
                "--failure-regex", failure,
                "--cache-dir", str(cache),
            ]
            if source_sha is not None:
                result += ["--source-sha256", source_sha]
            if command == "store":
                result += ["--output", str(output), "--node-rc", str(node_rc)]
            return result

        def cli(
            command: str,
            seed: int = 20250101,
            extra_env: dict | None = None,
            **kwargs,
        ) -> subprocess.CompletedProcess:
            merged = dict(env)
            for key, value in (extra_env or {}).items():
                if value is None:
                    merged.pop(key, None)
                else:
                    merged[key] = value
            return subprocess.run(args(command, seed, **kwargs), capture_output=True, env=merged)

        def live(seed: int = 20250101, red: bool = False) -> tuple[bytes, int]:
            with output.open("wb") as handle:
                proc = subprocess.run(
                    ["node", str(source), "--seed", str(seed)],
                    stdout=handle,
                    stderr=subprocess.STDOUT,
                    env={**env, "FIXTURE_RED": "1"} if red else env,
                )
            return output.read_bytes(), proc.returncode

        def runs() -> int:
            return len(count.read_text(encoding="utf-8").splitlines()) if count.exists() else 0

        def namespace(seed: int = 20250101, **kwargs) -> argparse.Namespace:
            return build_parser().parse_args(args("lookup", seed, **kwargs)[2:])

        def record_path(seed: int = 20250101, **kwargs) -> Path:
            ns = namespace(seed, **kwargs)
            path, _ = cache_path(ns, make_key(ns))
            return path

        check("initial lookup misses", cli("lookup").returncode == 1 and runs() == 0)
        first, rc = live()
        check("fixture live green", rc == 0 and green_output(first, namespace()))
        check("store green", cli("store").returncode == 0 and runs() == 1)
        hit = cli("lookup")
        check("hit returns identical bytes without rerun", hit.returncode == 0 and hit.stdout == first and runs() == 1)
        check("forced live bypasses valid entry", cli("lookup", extra_env={"MARFA_NODE_CACHE_LIVE": "1"}).returncode == 1 and runs() == 1)

        live(11)
        check("nonzero node rc store refused (B1)", cli("store", 11, node_rc=1).returncode == 1)
        check("nonzero node rc lookup misses (B1)", cli("lookup", 11).returncode == 1 and runs() == 2)
        valid_path = record_path()
        valid_bytes = valid_path.read_bytes()
        record = json.loads(valid_bytes)
        record["node_rc"] = 1
        valid_path.write_text(json.dumps(record), encoding="utf-8")
        check("cached nonzero rc rejected (B1)", cli("lookup").returncode == 1)
        valid_path.write_bytes(valid_bytes)

        source.write_text(original_source + "// source changed\n", encoding="utf-8")
        check("source change invalidates", cli("lookup").returncode == 1)
        live()
        check("changed source stores new key", cli("store").returncode == 0 and runs() == 3)

        output.write_bytes(b"ALL CLAIMS VERIFIED from v1\n")
        check(
            "execution-start source hash store (B2)",
            cli("store", 21, source_sha=original_sha).returncode == 0,
        )
        check("new current bytes cannot hit old output (B2)", cli("lookup", 21).returncode == 1)
        check("stale supplied hash cannot hit after edit (B2)", cli("lookup", 21, source_sha=original_sha).returncode == 1)
        source.write_text(original_source, encoding="utf-8")
        bound = cli("lookup", 21, source_sha=original_sha)
        check("supplied execution hash hits only its own key (B2)", bound.returncode == 0 and bound.stdout == output.read_bytes())
        source.write_text(original_source + "// source changed\n", encoding="utf-8")

        check("seed change invalidates", cli("lookup", 7).returncode == 1)
        seventh, _ = live(7)
        check("new seed stores separately", cli("store", 7).returncode == 0 and runs() == 4 and b"seed 7" in seventh)
        key_one = make_key(namespace(1), ("v1", "linux x64"))
        key_wrapped = make_key(namespace(2**32 + 1), ("v1", "linux x64"))
        check("raw seed cannot collide implicitly (R5)", key_one != key_wrapped)

        red, red_rc = live(99, red=True)
        check("planted red fixture fails", red_rc != 0 and b"FAIL planted" in red and runs() == 5)
        check("red store refused", cli("store", 99, node_rc=1).returncode == 1)
        check("red lookup remains miss", cli("lookup", 99).returncode == 1 and runs() == 5)
        live(99, red=True)
        check("red is never cached", cli("lookup", 99).returncode == 1 and runs() == 6)

        for path in cache.glob("*.json"):
            path.write_text("not json", encoding="utf-8")
        check("corrupt cache fails closed to live", cli("lookup", 7).returncode == 1 and runs() == 6)
        path_seven = record_path(7)
        path_seven.write_text("[]", encoding="utf-8")
        non_dict = cli("lookup", 7)
        check("non-dict JSON fails closed without traceback (R2)", non_dict.returncode == 1 and b"Traceback" not in non_dict.stderr)
        live(7)
        check("live green repairs corrupt entry", cli("store", 7).returncode == 0 and runs() == 7)
        check("repaired entry hits", cli("lookup", 7).returncode == 0 and runs() == 7)

        live(31)
        before_files = set(cache.glob("*.json"))
        check("sanitized check name store (R3)", cli("store", 31, check_name="../escape").returncode == 0 and runs() == 8)
        after_files = set(cache.glob("*.json"))
        check("check name cannot escape cache dir (R3)", after_files > before_files and not list(root.glob("escape-*.json")))
        invalid = cli("lookup", success="[")
        check("invalid regex exits two without traceback (R4)", invalid.returncode == 2 and b"Traceback" not in invalid.stderr)
        bad_digest = cli("lookup", source_sha="xyz")
        check("invalid source digest exits two", bad_digest.returncode == 2 and b"Traceback" not in bad_digest.stderr)

        ns_seven = namespace(7)
        original_read_green = read_green
        def deleting_read(path, key, ns):
            result = original_read_green(path, key, ns)
            path.unlink(missing_ok=True)
            return result
        with mock.patch.object(sys.modules[__name__], "read_green", deleting_read):
            single_rc = cmd_lookup(ns_seven, emit=False)
        check("lookup needs no second metadata read (R1)", single_rc == 0)
        live(7)
        check("restore entry after single-read fixture", cli("store", 7).returncode == 0 and runs() == 9)

        created = int(time.time())
        check("store at controlled creation time", cli("store", 7, extra_env={"MARFA_NODE_CACHE_NOW": str(created)}).returncode == 0)
        check("fresh entry valid before TTL", cli("lookup", 7, {"MARFA_NODE_CACHE_NOW": str(created + 1)}).returncode == 0)
        production = cli("lookup", 7, {"MARFA_NODE_CACHE_NOW": str(created + CACHE_TTL_SECONDS), "MARFA_NODE_CACHE_SELFTEST": None})
        check("production time override ignored (B3)", production.returncode == 0 and b"ignored outside selftest" in production.stderr)
        check("selftest TTL expiry forces live (B3)", cli("lookup", 7, {"MARFA_NODE_CACHE_NOW": str(created + CACHE_TTL_SECONDS)}).returncode == 1)

        key_a = make_key(namespace(), ("v1", "linux x64"))
        key_b = make_key(namespace(), ("v2", "linux x64"))
        check("Node version is key-bound", key_a != key_b)
        os.environ["NODE_OPTIONS"] = "--require /definitely/missing/node-option"
        try:
            info = node_info()
            check("NODE_OPTIONS cannot inject into helper Node calls (I4)", bool(info[0]) and bool(info[1]))
        finally:
            os.environ.pop("NODE_OPTIONS", None)
        check("gate scripts self-contained with explicit all-pass (I4/B4)", gate_script_problems() == [])

    print(f"node_verdict_cache selftest: {total - len(failures)}/{total}")
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["--selftest"]:
        with isolated_selftest_env():
            return selftest()
    parser = build_parser()
    args = parser.parse_args(argv)
    validate_args(parser, args)
    if args.command == "lookup":
        return cmd_lookup(args)
    if args.command == "store":
        return cmd_store(args)
    if args.command == "invalidate":
        return cmd_invalidate(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
