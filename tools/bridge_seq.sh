#!/bin/bash
# tools/bridge_seq.sh — следующий свободный номер команды моста.
# Использование: bridge_seq.sh <long|fast>
#
# Номер берётся из СОСТОЯНИЯ (максимум по уже исполненным out-файлам и
# лежащим в очереди командам), а не из памяти.
#
# Производительность (правка main 01.12): прежняя реализация перебирала каждый
# файл через basename+sed в цикле — на 2195 файлах это 14.6 с, что блокировало
# fast-полосу при каждой публикации. Здесь один `ls` на каталог, всё разбирает
# awk; на тех же данных ~0.05 с.
set -u

lane="${1:-}"
case "$lane" in
  long|fast) ;;
  *) echo "usage: $(basename "$0") <long|fast>" >&2; exit 2 ;;
esac

BASE="${WATCHER_BASE:-/mnt/c/111/wsl-bridge}"

if [ "$lane" = fast ]; then
  dirs="$BASE/out/fast $BASE/cmd/fast"
else
  dirs="$BASE/out $BASE/cmd"
fi

# Один ls на каталог (2>/dev/null: пустой каталог — не ошибка), один awk на всё.
max=$(
  # shellcheck disable=SC2086
  ls -1 $dirs/*.out $dirs/*.sh 2>/dev/null |
  awk -F'/' '{
    n = $NF
    sub(/^\./, "", n)          # скрытые .NNN- временные файлы
    if (match(n, /^[0-9]+-/)) {
      v = substr(n, 1, RLENGTH-1) + 0
      if (v > max) max = v
    }
  } END { print max + 0 }'
)

echo $((max + 1))
