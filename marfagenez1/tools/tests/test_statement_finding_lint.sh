#!/bin/bash
# tools/tests/test_statement_finding_lint.sh - CODE-2026-0010. statement_lint + finding_lint.
# one reproduce command. read-only; fixtures in /tmp. rc=0 => OK.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
SL="$REPO/checks/statement_lint.py"; FL="$REPO/checks/finding_lint.py"
PY=python3; fail=0; say() { echo "[test_statement_finding_lint] $*"; }
check() { local d="$1"; shift; if "$@"; then say "OK: $d"; else say "FAIL: $d"; fail=1; fi; }

# (a) real laws: finding_lint rc=0 ; statement_lint prints signatures (no fail)
"$PY" "$FL" "$REPO" >/tmp/fl.out 2>&1; check "(a) finding_lint real tree rc=0" test $? -eq 0
"$PY" "$SL" "$REPO/laws" >/tmp/sl.out 2>&1; check "(a) statement_lint real laws rc=0" test $? -eq 0

# (b) statement mutation <= -> < caught by --compare rc=1
printf 'theorem foo (h : a <= b) : a + 1 <= b + 1 := by sorry\n' > /tmp/slA.lean
printf 'theorem foo (h : a <= b) : a + 1 < b + 1 := by sorry\n' > /tmp/slB.lean
"$PY" "$SL" --compare /tmp/slA.lean /tmp/slB.lean >/tmp/slc.out 2>&1; check "(b) <= -> < caught rc=1" test $? -eq 1
grep -q 'foo' /tmp/slc.out && say "OK: prints theorem" || { say "FAIL: prints"; fail=1; }
# mutation +hypothesis / number caught
printf 'theorem foo (h : a <= b) (h2 : a >= 0) : a + 1 <= b + 1 := by sorry\n' > /tmp/slH.lean
"$PY" "$SL" --compare /tmp/slA.lean /tmp/slH.lean >/dev/null 2>&1; check "(b2) +hypothesis rc=1" test $? -eq 1

# selftest
"$PY" "$SL" --selftest >/tmp/sls.out 2>&1; check "(b3) selftest rc=0" test $? -eq 0

# (c) finding: vague without number -> rc=1 ; concrete -> rc=0
T=$(mktemp -d); mkdir -p "$T/docs"
printf '# FINDING-x\n\nпродлевает жизнь; позднее — нет\n' > "$T/docs/FINDING-x.md"
"$PY" "$FL" "$T" >/tmp/flc.out 2>&1; check "(c) vague contrast rc=1" test $? -eq 1
grep -q 'FINDING-x' /tmp/flc.out && say "OK: names file" || { say "FAIL: names"; fail=1; }
printf '# FINDING-y\n\nat recovery 0.5 energy, death at damage >= 1.0, 100 consecutive failures\n' > "$T/docs/FINDING-y.md"
rm "$T/docs/FINDING-x.md"
"$PY" "$FL" "$T" >/tmp/flc2.out 2>&1; check "(c2) concrete finding rc=0" test $? -eq 0

# (d) baseline 124 untouched
( cd "$REPO" && "$PY" -m unittest discover -s lab/tests -t . >/dev/null 2>&1 ); check "(d) 124 OK (lab unchanged)" test $? -eq 0

# (e) reproduce single command
say "reproduce: $0"
echo; [ $fail -eq 0 ] && say "ALL OK" || say "FAILURES"; exit $fail
