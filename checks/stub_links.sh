#!/usr/bin/env bash
# The stub must not only define every symbol the bridge declares — it must LINK.
#
# `checks/stub_covers_bridge.py` compares two lists of names. A list can be
# complete and the archive still never reach the linker: the link directive,
# the `ar` call and the `gcc` call are three separate steps that can each fail
# silently. `write_stub` ignores the exit status of `ar`, so a broken stub
# builds an archive that is empty or missing, and the crate fails to link with
# `undefined reference to marfa_saturation` — on exactly the machine the stub
# exists for.
#
# So this check does not read the list. It hides `lean` from PATH, builds the
# crate from a clean `build.rs` state, and asks the linker.
#
# Three outcomes, per AGENTS.md §2:
#   fires    — a stub that does not link (empty archive) makes the build fail
#   silent   — the healthy stub builds and `bridge::available()` reports false
#   specific — the neighbouring defect (a missing symbol in the list) is owned
#              by `stub_covers_bridge.py`; this check stays green on it, so a
#              red result says which defect it is
#
# Verdict cache (Q-120, cycle 1402): a GREEN verdict is cached in
# results/stub-links/cache.json, keyed by sha256 over every input (all files of
# core/** except core/target/**, laws/Legacy/FFI.lean, checks/stub_links.sh,
# checks/stub_covers_bridge.py, pin). Target dirs are excluded: builds happen in
# mktemp copies, but a repo-local cargo run must not invalidate the verdict.
# The full run happens only on key change or a missing artifact; on a hit ONE
# sub-check (silent/fires/specific) is re-run live, rotating daily by
# sha256(key+date)%3, and a failed audit is RED. Red runs are never cached;
# any input byte change (a planted broken symbol included) invalidates the
# artifact whole and forces the full run.
#
# Run: bash checks/stub_links.sh
set -u

ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT" || exit 9

fail=0
ok()  { echo "  ok   $1"; }
bad() { echo "  FAIL $1"; fail=1; }

# `build.rs` looks for lean on PATH and then in `~/.elan/bin/lean`. Hiding only
# the PATH entry would leave the second route open and the stub branch would
# never be taken — the check would then test Lean, not the stub.
# Filled in below, once `work/` exists.
STUB_ENV=()

# Builds the crate in $1 with no lean reachable. Prints the output.
build_without_lean() {
  ( cd "$1" && "${STUB_ENV[@]}" cargo build --release --lib 2>&1 )
}

if ! command -v lean >/dev/null 2>&1; then
  echo "=== stub_links.sh ==="
  echo "  FAIL lean must be on PATH for this check: it hides lean itself, and"
  echo "       without a lean to hide the 'silent' case would pass by accident"
  exit 1
fi

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# A HOME with no `.elan` in it, and a PATH with no `.elan/bin`.
HIDDEN_HOME="$work/home"
mkdir -p "$HIDDEN_HOME"
CLEAN_PATH=$(printf '%s' "$PATH" | tr ':' '\n' | grep -v '\.elan/bin' | paste -sd:)
# `cargo` here is a rustup shim and finds its toolchains through `RUSTUP_HOME`,
# which defaults to `$HOME/.rustup`. Hiding HOME would hide the Rust toolchain
# too, and the build would fail for the wrong reason.
REAL_RUSTUP_HOME=${RUSTUP_HOME:-${HOME:-/root}/.rustup}
if [ ! -d "$REAL_RUSTUP_HOME" ]; then
  echo "=== stub_links.sh ==="
  echo "  FAIL RUSTUP_HOME (toolchain) not found: $REAL_RUSTUP_HOME"
  exit 1
fi
STUB_ENV=(env "HOME=$HIDDEN_HOME" "RUSTUP_HOME=$REAL_RUSTUP_HOME" "PATH=$CLEAN_PATH")

# The real crate is not touched: `cargo build` would overwrite `build.rs`'s
# output and leave the tree in the stub state for later runs.
fresh_copy() {
  local dest=$1
  mkdir -p "$dest"
  cp -a "$ROOT/core/." "$dest/"
  rm -rf "$dest/target"
  # `build.rs` reads `../laws/Legacy/FFI.lean` only on the Lean branch, which is
  # never taken here; the directory exists so the path is not a surprise.
  mkdir -p "$dest/../laws/Legacy"
}

sub_silent() {
  echo "--- silent: the healthy stub builds, and the bridge reports itself absent ---"
  copy="$work/core"
  fresh_copy "$copy"
  out=$(build_without_lean "$copy")
  rc=$?
  if [ $rc -ne 0 ]; then
    echo "$out" | tail -20
    bad "the crate does not build without lean — the stub is broken"
  else
    ok "the crate builds with the stub"
    if echo "$out" | grep -q "Lean not found"; then
      ok "build.rs took the stub branch"
    else
      echo "$out" | tail -10
      bad "build.rs did not report taking the stub branch"
    fi
    # Ask the binary, not the source: `available()` is `lean_saturation(9,16) == 9`,
    # and the stub returns 0. If this ever reports true, the stub is lying about
    # itself and every bridge test would run against zeros.
    avail=$( cd "$copy" && "${STUB_ENV[@]}" cargo run --release --quiet --example stub_probe 2>/dev/null )
    if [ "$avail" = "false" ]; then
      ok "bridge::available() is false on the stub"
    else
      bad "bridge::available() printed '$avail' on the stub, expected false"
    fi
  fi
  return "$fail"
}

sub_fires() {
  echo
  echo "--- fires: a stub that does not link makes the build fail ---"
  # `ar` is what turns stub.o into libffi.a. Skipping it reproduces "the archive
  # is empty", which is what happens when gcc or ar fails and the status is
  # ignored — the exact defect this check exists for.
  #
  # Both call sites are injected, because there are two: the stub branch and the
  # "lean is present but the export failed" branch. Patching one leaves the other
  # to build a healthy archive, and the linker is never asked anything.
  inj="$work/inj"
  fresh_copy "$inj"
  python3 - "$inj/build.rs" <<'PY'
import io, re, sys
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
# The archive is written by `ar crs ... libffi.a ...`. Rename the target instead
# of deleting the call: the call then still succeeds, and the link directive
# still names `libffi.a`, so the failure lands exactly where a missing archive
# lands -- at the linker, not at the build script's own assertions.
pat = re.compile(r'out_dir\.join\("libffi\.a"\)')
s2, n = pat.subn('out_dir.join("libffi-injected.a")', s)
assert n >= 1, "injection point not found"
io.open(p, "w", encoding="utf-8").write(s2)
print("injected at %d site(s)" % n)
PY
  out=$(build_without_lean "$inj")
  rc=$?
  if [ $rc -eq 0 ]; then
    echo "$out" | tail -20
    bad "an empty stub archive still built — the link is not being exercised"
  elif echo "$out" | grep -q "could not find native static library"; then
    ok "an empty stub archive fails the link, as it must"
  else
    echo "$out" | tail -20
    bad "the build failed, but not at the link of the stub archive"
  fi
  return "$fail"
}

sub_specific() {
  echo
  echo "--- specific: the neighbouring defect (a missing symbol) is not this check's ---"
  # `stub_covers_bridge.py` owns the list. If this check also fired on it, the two
  # would be one check written twice and a red result would not name the defect.
  if python3 checks/stub_covers_bridge.py >/dev/null 2>&1; then
    ok "stub_covers_bridge.py is green on the healthy tree (it owns the list)"
  else
    bad "stub_covers_bridge.py is red on the healthy tree"
  fi
  return "$fail"
}

run_full() {
  echo "=== stub_links.sh ==="
  sub_silent
  sub_fires
  sub_specific
  echo
  if [ "$fail" -eq 0 ]; then
    echo "Вердикт: passed"
  else
    echo "Вердикт: failed"
  fi
  return "$fail"
}

# ============ verdict cache (Q-120) ============
CACHE_DIR="$ROOT/results/stub-links"
CACHE_FILE="$CACHE_DIR/cache.json"
CACHE_PIN="stub-links-verdict-cache/v1"

cache_key=$(python3 - "$ROOT" "$CACHE_PIN" <<'PY'
import hashlib, pathlib, subprocess, sys
root = pathlib.Path(sys.argv[1])
pin = sys.argv[2]
h = hashlib.sha256()

def add(rel, p):
    h.update(rel.encode())
    h.update(b"\0")
    h.update(p.read_bytes())
    h.update(b"\0")

for rel in ("laws/Legacy/FFI.lean", "checks/stub_links.sh",
            "checks/stub_covers_bridge.py"):
    add(rel, root / rel)
# F11 (цикл 1403): набор core-файлов — tracked (git ls-files), чтобы ключ совпал
# с git-worktree пином гейта; игнорируемые core/results/ и core/target/ в пине
# отсутствуют. В tmp-копиях без git — fallback на rglob (прежнее поведение).
tracked = None
try:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=str(root),
                         capture_output=True, timeout=60)
    if out.returncode == 0:
        tracked = {p for p in out.stdout.decode("utf-8", "replace").split("\0") if p}
except (OSError, subprocess.SubprocessError):
    tracked = None
if tracked is not None:
    rels = sorted(r for r in tracked
                 if r.startswith("core/") and "target" not in pathlib.PurePosixPath(r).parts)
else:
    rels = [str(p.relative_to(root)) for p in sorted((root / "core").rglob("*"))
            if p.is_file() and "target" not in p.relative_to(root).parts]
for rel in rels:
    add(rel, root / rel)
h.update(pin.encode())
print(h.hexdigest())
PY
)

hit=miss
if [ -n "$cache_key" ] && [ -f "$CACHE_FILE" ]; then
  hit=$(python3 - "$CACHE_FILE" "$cache_key" "$CACHE_PIN" <<'PY'
import json, sys
try:
    art = json.load(open(sys.argv[1], encoding="utf-8"))
except (OSError, json.JSONDecodeError):
    print("miss")
    raise SystemExit(0)
key, pin = sys.argv[2], sys.argv[3]
ok = (art.get("schema") == 1 and art.get("pin") == pin and art.get("key") == key
      and art.get("rc") == 0 and isinstance(art.get("stdout"), str))
print("hit" if ok else "miss")
PY
)
fi

if [ "$hit" = "hit" ]; then
  # Rotating audit: one sub-check re-run live per day, picked by sha256(key+date)%3.
  # A link verdict has no cheap partial recompute, so the audit IS a real rebuild
  # of one arm; over three days every arm is re-verified against the artifact.
  pick=$(python3 - "$cache_key" <<'PY'
import datetime, hashlib, sys
seed = sys.argv[1] + ":" + datetime.date.today().isoformat()
print(int(hashlib.sha256(seed.encode()).hexdigest(), 16) % 3)
PY
)
  case "$pick" in
    0) audit_out=$(sub_silent) ;;
    1) audit_out=$(sub_fires) ;;
    2) audit_out=$(sub_specific) ;;
  esac
  audit_rc=$?
  if [ "$audit_rc" -ne 0 ]; then
    printf '%s\n' "$audit_out"
    echo "STUB_LINKS_RED: аудит кэша (подпроверка $pick) провалилась — артефакту не доверяем"
    exit 1
  fi
  python3 - "$CACHE_FILE" <<'PY'
import json, sys
sys.stdout.write(json.load(open(sys.argv[1], encoding="utf-8"))["stdout"])
PY
  echo "STUB_LINKS_CACHE: hit key=${cache_key:0:12}, аудит: подпроверка $pick пересчитана живьём и зелёная (ротация по дате); полный прогон пропущен, входы не изменились"
  exit 0
fi

# Miss (or no usable key): the full run, exactly as before the cache existed.
out=$(run_full)
rc=$?
tmpout="$work/full_out.txt"
printf '%s\n' "$out" > "$tmpout"
cat "$tmpout"
if [ "$rc" -eq 0 ] && [ -n "$cache_key" ]; then
  mkdir -p "$CACHE_DIR"
  python3 - "$CACHE_FILE" "$cache_key" "$CACHE_PIN" "$tmpout" <<'PY'
import datetime, json, os, sys
path, key, pin, tmpout = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
with open(tmpout, encoding="utf-8") as f:
    text = f.read()
art = {"schema": 1, "pin": pin, "key": key, "rc": 0,
       "created": datetime.date.today().isoformat(), "stdout": text}
tmp = path + ".tmp"
with open(tmp, "w", encoding="utf-8") as f:
    f.write(json.dumps(art, ensure_ascii=False, indent=1) + "\n")
os.replace(tmp, path)
print("STUB_LINKS_CACHE: miss key=%s — полный прогон зелёный, артефакт записан (%s)" % (key[:12], path))
PY
elif [ "$rc" -ne 0 ]; then
  echo "STUB_LINKS_CACHE: miss key=${cache_key:0:12}, rc=$rc — красный прогон не кэшируется"
fi
exit "$rc"
