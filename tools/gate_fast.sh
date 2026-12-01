#!/bin/bash
# tools/gate_fast.sh - CODE-2026-0004. Быстрый гейт БЕЗ Lean.
# Секции (порядок: сначала дешёвые): test reach dispatcher kg claims audit agents lab
#   * каждая секция: timeout 300 с; вызов bash run.sh <section>;
#   * печать: секция | результат | время ;  rc-секции сохраняется;
#   * итог rc=0 если все зелёные, rc=1 иначе + поимённо кто красный;
#   * НЕ запускать lean, verus, exp, build (и не preflight/all).
# usage: bash tools/gate_fast.sh   (reproduce). GATE_LOG_DIR/GATE_FAST_SECTIONS опц.
set -u

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/.." && pwd)
cd "$ROOT" || { echo "не перейти в $ROOT"; exit 1; }

SECTIONS="${GATE_FAST_SECTIONS:-test reach dispatcher kg claims audit agents lab}"
TIMEOUT="${GATE_FAST_TIMEOUT:-300}"
FORBIDDEN="lean verus exp build"

TMP="${GATE_LOG_DIR:-$(mktemp -d /tmp/gate-fast.XXXXXX)}"
mkdir -p "$TMP"
KEEP="${GATE_LOG_DIR:+keep}"; [ -n "${GATE_LOG_DIR:-}" ] || trap 'rm -rf "$TMP"' EXIT

# защита: никогда не запускать запрещённые тяжёлые секции
for s in $SECTIONS; do
  for bad in $FORBIDDEN; do
    if [ "$s" = "$bad" ]; then echo "GATE_FAST: refusing forbidden section '$s'" >&2; exit 2; fi
  done
done

echo "== gate_fast: sections = $SECTIONS ; timeout=${TIMEOUT}s ; logs=$TMP =="
echo "== (NOT running: lean verus exp build preflight all) =="

overall=0
RED=""
START=$(date +%s)

for s in $SECTIONS; do
  log="$TMP/$s.log"
  t0=$(date +%s)
  timeout "$TIMEOUT" bash run.sh "$s" >"$log" 2>&1; rc=$?
  t1=$(date +%s); dur=$((t1 - t0))
  if [ "$rc" -eq 124 ]; then
    result="TIMEOUT($TIMEOUT s)"; rrc=1
  elif [ "$rc" -eq 0 ]; then
    result="OK"; rrc=0
  else
    result="FAIL(rc=$rc)"; rrc=1
  fi
  printf '%s | %s | %ss
' "$s" "$result" "$dur"
  if [ "$rrc" -ne 0 ]; then
    overall=1
    RED="$RED $s"
    # показать хвост лога красной секции
    echo "   --- tail $log ---"; tail -n 5 "$log" 2>/dev/null | sed 's/^/   /'
  fi
done

END=$(date +%s); TOTAL=$((END - START))
echo
echo "total time: ${TOTAL}s"
if [ "$overall" -eq 0 ]; then
  echo "GATE_FAST: ALL GREEN ($SECTIONS)"
else
  echo "GATE_FAST: RED sections:$RED"
fi
echo "== NOT run: lean verus exp build (and preflight/all) =="
[ "$overall" -eq 0 ]
