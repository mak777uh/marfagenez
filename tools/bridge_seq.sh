#!/bin/bash
# tools/bridge_seq.sh — следующий свободный номер команды моста.
# Использование: bridge_seq.sh <long|fast>
# Номер берётся из СОСТОЯНИЯ, а не из памяти: максимум по уже исполненным
# out-файлам и ещё лежащим в очереди командам, +1.
set -u

lane="${1:-}"
case "$lane" in
  long|fast) ;;
  *) echo "usage: $(basename "$0") <long|fast>" >&2; exit 2 ;;
esac

BASE="${WATCHER_BASE:-/mnt/c/111/wsl-bridge}"
dir="$BASE/out"
[ "$lane" = fast ] && dir="$BASE/out/fast"

max=0
for f in "$dir"/*.out "$BASE"/cmd/*.sh "$BASE"/cmd/fast/*.sh; do
  [ -e "$f" ] || continue
  n=$(basename "$f" | sed -n 's/^\.\?\([0-9]\{1,\}\)-.*/\1/p')
  [ -n "$n" ] && [ "$n" -gt "$max" ] && max=$n
done
echo $((max + 1))
