#!/bin/bash
# Тест коллизии + не-регрессии + порядка полос для патченного watcher.sh.
# Фикстура — в /tmp, живое дерево и мост не трогаются. rc=0 => всё OK.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
WATCHER_SRC="${WATCHER_SRC:-$REPO/lab/workcells/coder/outbox/CODE-2026-0001/watcher.sh}"

fail=0
say() { echo "[test_watcher_collision] $*"; }
check() { # check <desc> <condition...>
  local desc="$1"; shift
  if "$@"; then say "OK: $desc"; else say "FAIL: $desc"; fail=1; fi
}

# ---------- 1. коллизия: out уже есть ----------
T=$(mktemp -d /tmp/watcher-collision.XXXXXX)
mkdir -p "$T/cmd/fast" "$T/out/fast" "$T/log"
cp "$WATCHER_SRC" "$T/watcher.sh"
MARKER="$T/EXECUTED"
printf '#!/bin/bash\necho ran >> "%s"\n' "$MARKER" > "$T/cmd/fast/100-test.sh"
printf 'old output\n' > "$T/out/fast/100-test.out"

WATCHER_BASE="$T" WATCHER_ONCE=1 bash "$T/watcher.sh"; rc=$?
say "collision tick rc=$rc"
[ "$rc" -ne 0 ] && say "OK: tick rc!=0 on collision" || { say "FAIL: tick rc!=0 on collision"; fail=1; }

check "команда НЕ исполнена (marker нет)" test ! -e "$MARKER"
check "лог содержит SKIP-COLLISION" grep -q "SKIP-COLLISION: fast/100-test" "$T/log/watcher.log"
check "исходный .sh с этим именем убран из cmd/fast" test ! -e "$T/cmd/fast/100-test.sh"
check "появился .rejected" test -e "$T/cmd/fast/100-test.rejected"
check "out-файл не тронут" grep -q "old output" "$T/out/fast/100-test.out"
check "команда не исполняется на следующем тике" test ! -e "$MARKER"

# ---------- 2. не-регрессия: свободный номер ----------
T2=$(mktemp -d /tmp/watcher-normal.XXXXXX)
mkdir -p "$T2/cmd/fast" "$T2/out/fast" "$T2/log"
cp "$WATCHER_SRC" "$T2/watcher.sh"
M2="$T2/EXECUTED"
printf '#!/bin/bash\necho ran >> "%s"\necho hello\n' "$M2" > "$T2/cmd/fast/200-ok.sh"

WATCHER_BASE="$T2" WATCHER_ONCE=1 bash "$T2/watcher.sh"; rc2=$?
say "normal tick rc=$rc2"
check "нормальная команда rc=0" test "$rc2" -eq 0
check "исполнена ровно один раз" test "$(wc -l < "$M2" 2>/dev/null || echo 0)" -eq 1
check "out-файл создан" test -f "$T2/out/fast/200-ok.out"
check ".sh удалён после исполнения" test ! -e "$T2/cmd/fast/200-ok.sh"
check "нет .rejected в нормальном случае" test ! -e "$T2/cmd/fast/200-ok.rejected"

# ---------- 3. порядок полос: все fast до одной long ----------
T3=$(mktemp -d /tmp/watcher-order.XXXXXX)
mkdir -p "$T3/cmd/fast" "$T3/out/fast" "$T3/log"
cp "$WATCHER_SRC" "$T3/watcher.sh"
ORDER="$T3/order"
printf '#!/bin/bash\necho LONG1 >> "%s"\n' "$ORDER" > "$T3/cmd/300-long.sh"
printf '#!/bin/bash\necho FAST1 >> "%s"\n' "$ORDER" > "$T3/cmd/fast/300-f1.sh"
printf '#!/bin/bash\necho FAST2 >> "%s"\n' "$ORDER" > "$T3/cmd/fast/301-f2.sh"

WATCHER_BASE="$T3" WATCHER_ONCE=1 bash "$T3/watcher.sh" >/dev/null 2>&1 || true
check "fast перед long, все fast за тик, одна long"   sh -c "grep -q FAST1 '$ORDER' && grep -q FAST2 '$ORDER' && grep -q LONG1 '$ORDER' && [ \"\$(grep -c LONG1 '$ORDER')\" -eq 1 ] && [ \"\$(grep -n LONG1 '$ORDER' | cut -d: -f1)\" -eq 3 ]"

echo
if [ "$fail" -eq 0 ]; then say "ALL OK"; else say "FAILURES"; fi
exit "$fail"
