#!/bin/bash
# tools/tests/test_sorry_code.sh - CODE-2026-0002, in style of test_bridge_seq.sh.
# checks/sorry_code.py counts sorry/admit only in CODE, not comments.
# one reproduce command. fixtures in /tmp. rc=0 => OK.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
CHECK="${CHECK:-$REPO/checks/sorry_code.py}"
PY="${PYTHON:-python3}"

fail=0
say() { echo "[test_sorry_code] $*"; }
check() { local desc="$1"; shift; if "$@"; then say "OK: $desc"; else say "FAIL: $desc"; fail=1; fi; }

T=$(mktemp -d /tmp/sorry-code.XXXXXX)

# (a) current laws/ -> 0 findings, rc=0
out=$("$PY" "$CHECK" "$REPO/laws" 2>&1); rca=$?
check "(a) current laws/ -> 0 findings, rc=0 (rc=$rca out=${out:-empty})" sh -c "[ $rca -eq 0 ] && [ -z '$out' ]"

# (b) sorry in code -> found, rc=1, prints file:line
mkdir -p "$T/b"
printf 'theorem foo : P := by sorry\n' > "$T/b/Foo.lean"
out=$("$PY" "$CHECK" "$T/b" 2>&1); rcb=$?
check "(b) theorem foo : P := by sorry -> rc=1 (rc=$rcb)" test "$rcb" -eq 1
check "(b) prints file:line" sh -c "printf '%s' '$out' | grep -q 'Foo.lean:1'"

# admit in code -> found
mkdir -p "$T/b2"
printf 'example : P := by admit\n' > "$T/b2/A.lean"
out=$("$PY" "$CHECK" "$T/b2" 2>&1); rc=$?
check "(b2) admit in code -> rc=1" test "$rc" -eq 1

# (c) sorry only in comment -> 0, rc=0
mkdir -p "$T/c"
printf -- '-- sorry\n-- admit\ntheorem t : True := by trivial\n' > "$T/c/C.lean"
out=$("$PY" "$CHECK" "$T/c" 2>&1); rcc=$?
check "(c) sorry/admit only in -- comments -> 0, rc=0 (rc=$rcc)" sh -c "[ $rcc -eq 0 ] && [ -z '$out' ]"

# string literal -> 0
mkdir -p "$T/s"
printf 'def x : String := "sorry"\ntheorem t : True := by trivial\n' > "$T/s/S.lean"
out=$("$PY" "$CHECK" "$T/s" 2>&1); rcs=$?
check "sorry in string literal -> 0, rc=0 (rc=$rcs)" sh -c "[ $rcs -eq 0 ] && [ -z '$out' ]"

# (d) /- sorry -/ -> 0, rc=0
mkdir -p "$T/d"
printf '/- sorry -/\ntheorem t : True := by trivial\n' > "$T/d/D.lean"
out=$("$PY" "$CHECK" "$T/d" 2>&1); rcd=$?
check "(d) /- sorry -/ -> 0, rc=0 (rc=$rcd)" sh -c "[ $rcd -eq 0 ] && [ -z '$out' ]"

# nested block comments
mkdir -p "$T/n"
printf '/- outer sorry\n   /- inner admit -/\n   still comment sorry -/\ntheorem t : True := by trivial\n' > "$T/n/N.lean"
out=$("$PY" "$CHECK" "$T/n" 2>&1); rcn=$?
check "nested /- /- -/ -/ with sorry/admit -> 0, rc=0 (rc=$rcn)" sh -c "[ $rcn -eq 0 ] && [ -z '$out' ]"

# sorry after closing nested block -> FOUND
mkdir -p "$T/n2"
printf '/- /- inner -/ -/\ntheorem foo : P := by sorry\n' > "$T/n2/N.lean"
out=$("$PY" "$CHECK" "$T/n2" 2>&1); rc=$?
check "sorry after nested block -> rc=1" test "$rc" -eq 1

# not match sorryAx / sorryfoo / sorry'
mkdir -p "$T/w"
printf 'theorem t : True := by exact sorryAx _ _\ndef sorryfoo := 1\ntheorem t2 : True := by trivial\n' > "$T/w/W.lean"
out=$("$PY" "$CHECK" "$T/w" 2>&1); rcw=$?
check "sorryAx / sorryfoo (not exact word) -> 0, rc=0 (rc=$rcw out=${out:-empty})" sh -c "[ $rcw -eq 0 ]"

# sorry after code in -- comment same line -> 0
mkdir -p "$T/m"
printf 'theorem t : True := by trivial -- sorry\n' > "$T/m/M.lean"
out=$("$PY" "$CHECK" "$T/m" 2>&1); rcm=$?
check "sorry after code in -- comment -> 0, rc=0 (rc=$rcm)" sh -c "[ $rcm -eq 0 ] && [ -z '$out' ]"

# (e) reproduce: single command
say "reproduce: $0"

echo
if [ "$fail" -eq 0 ]; then say "ALL OK"; else say "FAILURES"; fi
exit "$fail"
