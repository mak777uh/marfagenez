#!/bin/bash
# Тест автонумерации: next_seq (в патченном watcher.sh) + tools/bridge_seq.sh.
# Критерии приёмки CODE-2026-0001 §3.3:
#   next_seq fast при out с максимумом 1460 -> 1461
#   положить cmd/fast/1461-x.sh -> 1462
# Фикстура в /tmp. rc=0 => OK.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
WATCHER_SRC="${WATCHER_SRC:-$REPO/lab/workcells/coder/outbox/CODE-2026-0001/watcher.sh}"
BRIDGE_SEQ="${BRIDGE_SEQ:-$REPO/tools/bridge_seq.sh}"

fail=0
say() { echo "[test_bridge_seq] $*"; }
check() { local desc="$1"; shift; if "$@"; then say "OK: $desc"; else say "FAIL: $desc"; fail=1; fi; }

T=$(mktemp -d /tmp/bridge-seq.XXXXXX)
mkdir -p "$T/cmd/fast" "$T/out/fast" "$T/out" "$T/cmd"
touch "$T/out/fast/1460-old.out"
touch "$T/out/fast/999-older.out"

# (a) функция next_seq внутри патченного watcher.sh
got=$(WATCHER_BASE="$T" bash -c 'source "$1"; next_seq fast' _ "$WATCHER_SRC")
check "watcher next_seq fast, max 1460 -> 1461 (got $got)" test "$got" = "1461"

touch "$T/cmd/fast/1461-x.sh"
got=$(WATCHER_BASE="$T" bash -c 'source "$1"; next_seq fast' _ "$WATCHER_SRC")
check "cmd/fast/1461-x.sh -> 1462 (got $got)" test "$got" = "1462"

# (b) standalone tools/bridge_seq.sh
got2=$(WATCHER_BASE="$T" bash "$BRIDGE_SEQ" fast)
check "bridge_seq.sh fast -> 1462 (got $got2)" test "$got2" = "1462"

# long lane: не видит out/fast; изолированная фикстура
T4=$(mktemp -d /tmp/bridge-seq-long.XXXXXX)
mkdir -p "$T4/cmd/fast" "$T4/out/fast" "$T4/out" "$T4/cmd"
touch "$T4/out/fast/9999-x.out" "$T4/out/100-long.out"
got3=$(WATCHER_BASE="$T4" bash "$BRIDGE_SEQ" long)
check "long lane не видит fast, max 100 -> 101 (got $got3)" test "$got3" = "101"

# (c) tools/bridge_put.sh: автонумерация + атомарность + CR-strip + отказ при занятом
BRIDGE_PUT="$REPO/tools/bridge_put.sh"
printf '#!/bin/bash\r\necho hi\r\n' > "$T/cmdsrc"
out=$(WATCHER_BASE="$T" bash "$BRIDGE_PUT" fast smoke "$T/cmdsrc")
rc=$?
check "bridge_put rc=0 (got rc=$rc)" test "$rc" -eq 0
published="$T/cmd/fast/1462-smoke.sh"
check "опубликовано $published" test -f "$published"
check "CR вычищены (tr -d '\\r')" sh -c "! grep -q \"$(printf '\\r')\" '$published'"
check "нет остатка .tmp" sh -c "! ls '$T'/cmd/fast/.*.tmp.* 2>/dev/null | grep -q ."

echo
if [ "$fail" -eq 0 ]; then say "ALL OK"; else say "FAILURES"; fi
exit "$fail"
