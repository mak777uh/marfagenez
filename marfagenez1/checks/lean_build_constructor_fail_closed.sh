#!/usr/bin/env bash
# Prove that a failed second gcc invocation (the Lean runtime constructor)
# aborts the build instead of leaving the first, constructor-free object in place.
set -euo pipefail

ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
REAL_GCC=$(command -v gcc)
command -v lean >/dev/null 2>&1 || {
  echo "FAIL: lean is required for the constructor compile probe"
  exit 1
}

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/core" "$work/laws/Legacy" "$work/bin"
cp -a "$ROOT/core/." "$work/core/"
# The gate has already built core/target; do not duplicate it into this probe.
rm -rf "$work/core/target"
cp "$ROOT/laws/Legacy/FFI.lean" "$work/laws/Legacy/FFI.lean"
# Anchor the elan shim to the pinned toolchain: build.rs runs lean with CWD
# ../laws/Legacy and elan resolves the toolchain from the nearest
# lean-toolchain file. Without this copy the probe degrades to the stub path
# on runners with no default toolchain (hosted CI installs elan with none).
cp "$ROOT/laws/lean-toolchain" "$work/laws/lean-toolchain"

cat > "$work/bin/gcc" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
count_file=$MARFA_GCC_COUNT_FILE
count=0
[ ! -f "$count_file" ] || count=$(cat "$count_file")
count=$((count + 1))
printf '%s' "$count" > "$count_file"
if [ "$count" -eq 2 ]; then
  echo "injected failure on constructor compile" >&2
  exit 42
fi
exec "$MARFA_REAL_GCC" "$@"
SH
chmod +x "$work/bin/gcc"

set +e
output=$(cd "$work/core" && \
  MARFA_LEAN_STRICT=1 \
  MARFA_GCC_COUNT_FILE="$work/gcc-count" \
  MARFA_REAL_GCC="$REAL_GCC" \
  PATH="$work/bin:$PATH" \
  cargo check --lib --target-dir "$work/target" 2>&1)
rc=$?
set -e

count=$(cat "$work/gcc-count" 2>/dev/null || printf '0')
if [ "$count" -ne 2 ]; then
  echo "$output" | tail -40
  echo "FAIL: expected exactly two gcc calls, observed $count"
  exit 1
fi
if [ "$rc" -eq 0 ]; then
  echo "$output" | tail -40
  echo "FAIL: build accepted a failed constructor compile"
  exit 1
fi
if ! printf '%s' "$output" | grep -q "gcc (with constructor) failed"; then
  echo "$output" | tail -40
  echo "FAIL: build failed for an unexpected reason"
  exit 1
fi

echo "OK: the second gcc failure aborts the build (rc=$rc, calls=$count)"
