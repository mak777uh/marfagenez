#!/usr/bin/env python3
"""M2a: a parallel grid runner that changes no number it carries.

Why this file exists
--------------------
The experiments section of the gate runs small scripts, and each of them spawns
the Rust binary ``trace`` once per grid cell. The spawn cost is paid per cell,
so a grid is expensive for a reason that has nothing to do with the science:
the price of a cell is the price of starting a process. Sections that sweep a
grid therefore get cut to fit the time budget, and the sweep is decided by the
clock instead of by the question.

What this runner is allowed to change and what it is not
--------------------------------------------------------
It changes *how many cells run at once*. It does not change the arguments of a
cell, its seed, its binary or its output content. Every cell is the same
``subprocess.run`` call the experiment made before, at the same cwd, with the
same environment except for one marker variable. The result list is in **input
order**, not in completion order: ``ThreadPoolExecutor.map`` yields in the order
of the input, and the serial path runs the very same function in a plain loop.

Each cell gets its own output directory, and the runner refuses a grid whose
cells would write to one file: two cells sharing one path is not a slow grid,
it is one cell counted twice (and, with the old ``newest file in the output
directory`` idiom, silently the wrong cell). The check is done before any cell
runs, so it costs nothing.

The three properties the selftest proves
----------------------------------------
1. order   -- the result list order equals the command list order;
2. isolation -- every cell owns its directory and its file, and the content of
   that file is the content that cell produced;
3. equality -- the serial path and the parallel path produce identical
   (index, rc, stdout, out-file content, seed) tuples.

``--selftest`` also plants two defects into a temporary copy of this file --
completion-order results, and a grid where every cell shares one directory --
and requires the checks above to go red on both. A check that cannot fail is
not a check, so it is made to fail on every gate run rather than once in a
report.

Usage
-----
    python3 checks/parallel.py --selftest          # the gate (with plants)
    python3 checks/parallel.py --selftest-inner    # the checks only
    python3 checks/parallel.py --plant order       # does the instrument redden?
    python3 checks/parallel.py --demo 6            # order, on a real grid

From an experiment:

    from checks.parallel import run_grid_checked, summary
    cells = run_grid_checked(cmds, workers, outroot=OUT, require_seed=True)
"""

from __future__ import annotations

import concurrent.futures as futures
import os
import shutil
import subprocess
import sys
import tempfile
import time

#: Hard ceiling on worker threads. Not a suggestion: ``worker_count`` clamps to
#: it and says so. Sixteen processes of ``trace`` already oversubscribe this
#: machine (8 cores); the number exists so that a typo in a caller cannot
#: start a thousand processes.
HARD_WORKER_CAP = 16

#: Documented default: half the machine, never more than four. The gate runs
#: three experiment lanes at once (``run.sh do_exp``), so a grid that claimed
#: all eight cores would fight its own siblings. The default is a compromise,
#: and the measured numbers in docs/migrations/MIG-M2a-parallel-grid.md are
#: reported for the worker count actually used, not for this default.
DEFAULT_MAX_WORKERS = max(1, min(4, os.cpu_count() or 1))

#: ``MARFA_GRID_SERIAL=1`` reproduces the pre-M2a sequential path from the
#: outside: no thread pool at all. Used to compare the two paths.
SERIAL_ENV = "MARFA_GRID_SERIAL"


class GridError(RuntimeError):
    """The grid is not a grid: it cannot be prepared without lying.

    Raised before anything runs (missing ``--seed``, two cells on one output
    path, an unknown placeholder). It never reports a *simulation* failure --
    that is :class:`GridFailure`, which is raised only after every cell ran.
    """


class GridFailure(RuntimeError):
    """Every cell ran; at least one returned non-zero.

    The results are kept whole and in input order, so the caller can see which
    index failed *and* what the other cells produced. Nothing is dropped: a
    failed cell in the middle of a grid used to be a traceback in the middle of
    a loop, and the cells after it never ran.
    """

    def __init__(self, results, message=""):
        self.results = list(results)
        self.failed = [(c.index, c.returncode) for c in self.results if c.returncode != 0]
        super().__init__(message or self.report())

    def report(self) -> str:
        lines = ["grid failed: %d of %d cells returned non-zero: indices %s"
                 % (len(self.failed), len(self.results), [i for i, _ in self.failed])]
        for index, rc in self.failed:
            cell = self.results[index]
            lines.append("  cell %d rc=%d: %s" % (index, rc, " ".join(cell.argv[:4]) + " ..."))
            tail = (cell.stderr or cell.stdout or "").strip().splitlines()[-3:]
            lines.extend("      " + line for line in tail)
        return "\n".join(lines)


class Cell:
    """One grid cell: the command, its own directory, and what it returned."""

    __slots__ = ("index", "argv", "workdir", "out_path", "seed",
                 "started_at", "finished_at", "returncode", "stdout", "stderr")

    def __init__(self, index, argv, workdir, out_path, seed):
        self.index = index
        self.argv = list(argv)
        self.workdir = workdir
        self.out_path = out_path
        self.seed = seed
        self.started_at = 0.0
        self.finished_at = 0.0
        self.returncode = 0
        self.stdout = ""
        self.stderr = ""

    @property
    def seconds(self) -> float:
        return round(self.finished_at - self.started_at, 3)

    def __repr__(self) -> str:
        return "<Cell %d seed=%s rc=%d %.3fs>" % (self.index, self.seed, self.returncode, self.seconds)


def worker_count(max_workers=None) -> int:
    """The number of workers actually used, after the hard cap."""
    if max_workers in (None, 0):
        requested = DEFAULT_MAX_WORKERS
    else:
        try:
            requested = int(max_workers)
        except (TypeError, ValueError):
            raise GridError("max_workers must be an integer, got %r" % (max_workers,))
    if requested > HARD_WORKER_CAP:
        print("grid: max_workers %d clamped to the hard cap %d"
              % (requested, HARD_WORKER_CAP), file=sys.stderr)
        requested = HARD_WORKER_CAP
    return max(1, requested)


def _option(argv, name):
    """The value of ``--name VALUE`` or ``--name=VALUE`` in an argv, or None."""
    for i, arg in enumerate(argv):
        if arg == name and i + 1 < len(argv):
            return argv[i + 1]
        if arg.startswith(name + "="):
            return arg.split("=", 1)[1]
    return None


def _cell_dir(outroot, index):
    """The directory of one cell. Its own, by construction.

    The one-line body below is the marker the selftest mutates into a grid
    where every cell shares cell 0's directory -- the defect this runner
    exists to make impossible. Keep it a single line.
    """
    return os.path.join(outroot, "cell-%02d" % index)  # M2A-MARK-DIR


def _prepare(cmds, outroot, require_out, require_seed, outname):
    """Resolve placeholders, create one directory per cell, refuse a fake grid."""
    cells = []
    seen_out = {}
    for index, cmd in enumerate(cmds):
        argv = [str(a) for a in cmd]
        workdir = _cell_dir(outroot, index)
        os.makedirs(workdir, exist_ok=True)
        out_path = os.path.join(workdir, outname[index] if isinstance(outname, (list, tuple)) else outname)
        filled = [a.replace("{dir}", workdir).replace("{out}", out_path) for a in argv]
        named = sum(1 for a in filled if a == "--out" or a.startswith("--out="))
        if named > 1:
            raise GridError("cell %d names %d output paths: one cell, one file; argv=%r"
                            % (index, named, argv))
        resolved_out = _option(filled, "--out")
        if require_out and resolved_out is None:
            raise GridError(
                "cell %d names no output: pass --out {out} (or {out} anywhere in the "
                "argv) so that two cells cannot write to one file; argv=%r"
                % (index, argv))
        if resolved_out:
            if resolved_out in seen_out:
                raise GridError(
                    "cells %d and %d share the output path %r: one cell would "
                    "overwrite the other and the grid would be one cell counted twice"
                    % (seen_out[resolved_out], index, resolved_out))
            seen_out[resolved_out] = index
        seed = _option(filled, "--seed")
        if require_seed and seed is None:
            raise GridError(
                "cell %d has no --seed: a cell without a seed is not reproducible, "
                "and the runner will not invent one (that would change the numbers); "
                "argv=%r" % (index, argv))
        cells.append(Cell(index, filled, workdir, resolved_out or out_path, seed))
    return cells


def _run_one(cell, timeout=None, cwd=None, env=None):
    """Run one cell. The same call in both paths: serial is not a second code path."""
    cell.started_at = time.time()
    try:
        proc = subprocess.run(cell.argv, capture_output=True, text=True,
                              timeout=timeout, cwd=cwd, env=env)
        cell.returncode = proc.returncode
        cell.stdout = proc.stdout
        cell.stderr = proc.stderr
    except subprocess.TimeoutExpired as exc:
        cell.returncode = 124
        out = exc.stdout if isinstance(exc.stdout, str) else ""
        err = exc.stderr if isinstance(exc.stderr, str) else ""
        cell.stdout = out
        cell.stderr = err + "\ngrid: cell %d timed out after %ss" % (cell.index, timeout)
    except OSError as exc:
        cell.returncode = 127
        cell.stderr = "grid: cell %d could not start: %s" % (cell.index, exc)
    finally:
        cell.finished_at = time.time()
    return cell


def run_grid(cmds, max_workers=None, *, serial=None, timeout=None, outroot=None,
             cwd=None, require_out=True, require_seed=True, outname="trace.json",
             env_extra=None):
    """Run every cell, return the results **in input order**.

    ``serial=None`` reads ``MARFA_GRID_SERIAL``; ``serial=True`` is the old
    sequential path: the same ``_run_one`` in a plain ``for`` loop, no pool.
    Failures are collected, not raised: call :func:`raise_failures` (or use
    :func:`run_grid_checked`) to turn them into a non-zero exit.

    ``outname`` is the file name inside a cell's own directory; pass a list to
    name each cell's file differently (the file still lives in that cell's own
    directory, so the names cannot collide).
    """
    cmds = [list(c) for c in cmds]
    if not cmds:
        raise GridError("empty grid: nothing to run")
    if outroot is None:
        outroot = tempfile.mkdtemp(prefix="marfa-grid-")
    os.makedirs(outroot, exist_ok=True)
    cells = _prepare(cmds, outroot, require_out, require_seed, outname)

    if serial is None:
        serial = os.environ.get(SERIAL_ENV, "") not in ("", "0")
    env = dict(os.environ)
    env.update(env_extra or {})

    workers = worker_count(max_workers)
    env["MARFA_GRID_WORKERS"] = str(workers)
    if serial:
        results = [_run_one(cell, timeout, cwd, env) for cell in cells]
    else:
        with futures.ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(lambda cell: _run_one(cell, timeout, cwd, env), cells))
    return results  # M2A-MARK-ORDER


def raise_failures(results):
    """Raise :class:`GridFailure` if any cell failed; otherwise return the results."""
    if any(cell.returncode != 0 for cell in results):
        raise GridFailure(results)
    return results


def run_grid_checked(cmds, max_workers=None, **kwargs):
    """``run_grid`` plus ``raise_failures``: a failed cell cannot disappear."""
    return raise_failures(run_grid(cmds, max_workers, **kwargs))


def summary(results, label="grid", workers=None, labels=None, extra=""):
    """One line: how many cells, in which order, with which codes and seconds."""
    wall = (max(c.finished_at for c in results) - min(c.started_at for c in results)) if results else 0.0
    order = [c.index for c in results]
    named = (" [%s]" % ", ".join(labels)) if labels else ""
    return ("%s: %d cells, workers=%s, order=%s%s, seeds=%s, rc=%s, cell_seconds=%.2f, wall=%.2fs%s"
            % (label, len(results), workers if workers is not None else worker_count(),
               order, named, [c.seed for c in results], [c.returncode for c in results],
               sum(c.seconds for c in results), wall, extra))


# ---------------------------------------------------------------------------
# The selftest. Cheap by design: six cells that sleep a few tens of milliseconds.
# ---------------------------------------------------------------------------

#: The cell body used by the checks. Sleeps, writes its index to its own file,
#: prints its index. The delays are set so that completion order is the reverse
#: of input order: a runner that returns completion order cannot pass by luck.
BODY = (
    "import sys, time, os\n"
    "a = sys.argv[1:]\n"
    "index = int(a[0])\n"
    "path = a[a.index('--out') + 1]\n"
    "delay = float(a[a.index('--delay') + 1])\n"
    "time.sleep(delay)\n"
    "os.makedirs(os.path.dirname(path), exist_ok=True)\n"
    "open(path, 'w', encoding='utf-8').write(str(index))\n"
    "print('cell %d' % index)\n"
)


def _cell_cmd(index, cells=6, rate=0.04, seed=None):
    cmd = [sys.executable, "-c", BODY, str(index), "--out", "{out}",
           "--delay", "%.2f" % (rate * (cells - index))]
    if seed is not None:
        cmd += ["--seed", str(seed)]
    return cmd


def _out_text(cell):
    try:
        with open(cell.out_path, encoding="utf-8") as f:
            return f.read().strip()
    except OSError as exc:
        return "unreadable: %s" % exc


def _check_order():
    cmds = [_cell_cmd(i) for i in range(5)]
    results = run_grid(cmds, 4, require_seed=False)
    order = [c.index for c in results]
    printed = [c.stdout.strip() for c in results]
    want = ["cell %d" % i for i in range(5)]
    ok = order == list(range(5)) and printed == want
    return ok, "order: results %s, commands %s" % (order, list(range(5)))


def _check_isolation():
    cmds = [_cell_cmd(i) for i in range(5)]
    try:
        results = run_grid(cmds, 4, require_seed=False)
    except GridError as exc:
        return False, "isolation: refused before running -- %s" % exc
    dirs = [c.workdir for c in results]
    paths = [c.out_path for c in results]
    dirs_ok = len(set(dirs)) == len(dirs) and all(os.path.isdir(d) for d in dirs)
    paths_ok = len(set(paths)) == len(paths) and all(os.path.exists(p) for p in paths)
    own_ok = all(_out_text(c) == str(c.index) for c in results)
    ok = dirs_ok and paths_ok and own_ok
    detail = ("isolation: dirs distinct=%s, files distinct=%s, each file holds its own "
              "index=%s, example=%s" % (dirs_ok, paths_ok, own_ok, os.path.relpath(paths[0]) if paths else "-"))
    return ok, detail


def _check_equality():
    cmds = [_cell_cmd(i, cells=4, rate=0.02, seed=100 + i) for i in range(4)]
    serial = run_grid(cmds, 4, serial=True)
    parallel = run_grid(cmds, 4, serial=False)

    def fingerprint(cells):
        return [(c.index, c.returncode, c.stdout.strip(), _out_text(c), c.seed) for c in cells]

    fs, fp = fingerprint(serial), fingerprint(parallel)
    ok = fs == fp and [c.seed for c in parallel] == ["100", "101", "102", "103"]
    return ok, "equality: serial == parallel (%s), seeds %s" % (
        fs == fp, [c.seed for c in parallel])


def _check_failure():
    cmds = [
        [sys.executable, "-c", "print('fine')"],
        [sys.executable, "-c", "import sys; print('bad', file=sys.stderr); sys.exit(3)"],
        [sys.executable, "-c", "print('fine')"],
    ]
    results = run_grid(cmds, 3, require_out=False, require_seed=False)
    try:
        raise_failures(results)
    except GridFailure as exc:
        ok = exc.failed == [(1, 3)] and len(exc.results) == 3 and "cell 1 rc=3" in str(exc)
        return ok, "failure: indices %s, all results kept (%d), message names cell 1 rc=3" % (
            exc.failed, len(exc.results))
    return False, "failure: a non-zero cell did not fail the grid (results kept: %d)" % len(results)


def _check_refusals():
    cases, bad = [
        ("same path", [["prog", "--out", "/tmp/shared.json", "--seed", "1"]] * 2),
        ("no out", [["prog", "--seed", "1"]]),
        ("no seed", [["prog", "--out", "{out}"]]),
    ], []
    for name, cmds in cases:
        try:
            run_grid(cmds, 2)
        except GridError as exc:
            print("      refused %s: %s" % (name, str(exc).split(":")[0]))
            continue
        bad.append(name)
    cap_ok = worker_count(10 ** 6) == HARD_WORKER_CAP and worker_count(None) == DEFAULT_MAX_WORKERS
    ok = not bad and cap_ok
    return ok, "refusals: shared path / missing --out / missing --seed refused=%s, worker cap %d=%s" % (
        not bad, HARD_WORKER_CAP, cap_ok)


CHECKS = [
    ("order", _check_order),
    ("isolation", _check_isolation),
    ("equality", _check_equality),
    ("failure", _check_failure),
    ("refusals", _check_refusals),
]

#: The two planted defects. Each is a single-line mutation of a marked line in
#: this very file, applied to a temporary copy; the copy then runs
#: ``--selftest-inner`` and must exit non-zero.
#:
#: The marker strings are written split (``"...  # M2A-" "MARK-ORDER"``) on
#: purpose: written whole, the same literal would occur twice in this file --
#: once in the code it marks and once in this table -- and ``_planted_copy``
#: would refuse to mutate a marker it cannot find exactly once.
MUTATIONS = {
    "order": (
        "    return results  # M2A-" "MARK-ORDER",
        "    return sorted(results, key=lambda c: c.finished_at)  # PLANTED: completion order",
    ),
    "shared-dir": (
        '    return os.path.join(outroot, "cell-%02d" % index)  # M2A-' "MARK-DIR",
        '    return os.path.join(outroot, "cell-%02d" % 0)  # PLANTED: one directory for all',
    ),
}


def selftest_inner(verbose=True):
    """Run the checks in-process. Returns 0 when every check is green."""
    bad = 0
    for name, check in CHECKS:
        try:
            ok, detail = check()
        except Exception as exc:  # a check that crashes is a red check, not a green one
            ok, detail = False, "%s: raised %s: %s" % (name, type(exc).__name__, exc)
        if verbose:
            print("  %s %s" % ("ok  " if ok else "FAIL", detail))
        bad += 0 if ok else 1
    return 0 if bad == 0 else 1


def _planted_copy(name):
    """A temporary copy of this file with one realistic defect planted in it."""
    if name not in MUTATIONS:
        raise GridError("unknown plant %r; known: %s" % (name, sorted(MUTATIONS)))
    old, new = MUTATIONS[name]
    with open(os.path.abspath(__file__), encoding="utf-8") as f:
        source = f.read()
    hits = source.count(old)
    if hits != 1:
        raise GridError("plant %r: its marker line occurs %d times in %s, not 1 -- "
                        "the mutation cannot be applied, so the instrument cannot be "
                        "shown to redden" % (name, hits, os.path.abspath(__file__)))
    path = os.path.join(tempfile.mkdtemp(prefix="marfa-plant-%s-" % name),
                        "parallel_planted_%s.py" % name.replace("-", "_"))
    with open(path, "w", encoding="utf-8") as f:
        f.write(source.replace(old, new))
    return path


def plant_probe(name):
    """Plant defect ``name`` in a copy and require the checks to catch it.

    Returns ``(caught, rc, tail)``. ``caught`` is True only when the planted copy
    exits non-zero *and* names the check that broke.
    """
    path = _planted_copy(name)
    proc = subprocess.run([sys.executable, path, "--selftest-inner"],
                          capture_output=True, text=True, timeout=300)
    lines = (proc.stdout + proc.stderr).strip().splitlines()
    fails = [l.strip() for l in lines if l.strip().startswith("FAIL")]
    caught = proc.returncode != 0 and bool(fails)
    return caught, proc.returncode, (fails[0] if fails else (lines[-1] if lines else ""))


def selftest():
    """The gate entry point: the checks, then the proof that they can redden."""
    print("checks/parallel.py --selftest: order, isolation, equality, failure, refusals")
    rc = selftest_inner()
    if rc != 0:
        print("SELFTEST_FAIL: a check is red before any defect was planted")
        return 1
    for name in sorted(MUTATIONS):
        caught, prc, detail = plant_probe(name)
        if not caught:
            print("SELFTEST_FAIL: planted defect %r stayed GREEN (rc=%d) -- the "
                  "instrument cannot see this defect: %s" % (name, prc, detail))
            return 1
        print("  ok   planted defect %-10s caught: rc=%d, %s" % (name, prc, detail))
    print("SELFTEST_OK: 5 checks green, 2 planted defects caught")
    return 0


def demo(cells=6, workers=None):
    """A real grid on a real pool: show the order against the command list."""
    cmds = [_cell_cmd(i, cells) for i in range(cells)]
    outroot = tempfile.mkdtemp(prefix="marfa-demo-")
    try:
        parallel = run_grid(cmds, workers, outroot=outroot, require_seed=False)
        print("commands: %s" % [i for i in range(cells)])
        print("results : %s" % [c.index for c in parallel])
        print("order preserved: %s" % ([c.index for c in parallel] == list(range(cells))))
        print("dirs    : %s" % [os.path.basename(c.workdir) for c in parallel])
        print("finish  : %s (completion order, for contrast)" % [i for i, _ in sorted(
            ((c.index, c.finished_at) for c in parallel), key=lambda p: p[1])])
        print(summary(parallel, "demo", worker_count(workers)))
    finally:
        shutil.rmtree(outroot, ignore_errors=True)
    return 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    if "--selftest-inner" in argv:
        return selftest_inner()
    if "--plant" in argv:
        name = argv[argv.index("--plant") + 1]
        caught, rc, detail = plant_probe(name)
        print("plant %-10s caught=%s rc=%d: %s" % (name, caught, rc, detail))
        return 0 if caught else 1
    if "--demo" in argv:
        i = argv.index("--demo")
        cells = int(argv[i + 1]) if i + 1 < len(argv) and argv[i + 1].isdigit() else 6
        return demo(cells)
    print(__doc__)
    print("nothing to do: pass --selftest, --selftest-inner, --plant NAME or --demo N")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
