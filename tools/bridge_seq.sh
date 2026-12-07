#!/bin/bash
# tools/bridge_seq.sh — следующий свободный номер команды моста. v3.
# Использование: bridge_seq.sh <long|fast>
#
# v3 (CODE-2026-0021): счётчик ведётся в ФАЙЛЕ $BASE/seq/<lane> — выдача
# номера O(1) при любой длине очереди (v2 сканировала все файлы каталогов).
# Холодный старт: файла нет — один раз строим номер из состояния (максимум
# по out/, cmd/, отклонённым и сиротам неатомарных публикаций) и записываем.
# Гонки публикаторов: чтение+инкремент+запись под flock.
#
# Файл счётчика — авторитет. Ручная публикация с номером выше счётчика
# приводит к отказу по занятому номеру (bridge_put проверяет существование
# цели); после холодного пересчёта счётчик снова обгоняет максимум.
set -u

lane="${1:-}"
case "$lane" in
  long|fast) ;;
  *) echo "usage: $(basename "$0") <long|fast>" >&2; exit 2 ;;
esac

BASE="${WATCHER_BASE:-/mnt/c/111/wsl-bridge}"
seq_dir="$BASE/seq"
counter="$seq_dir/$lane"
lock="$seq_dir/.lock"
mkdir -p "$seq_dir"

# Холодный старт: максимум по фактическому состоянию (как в v2), включая
# .rejected-файлы и сироты *.cmd / *.sh.tmp — их номера переиспользовать нельзя.
derived_max() {
  # shellcheck disable=SC2086
  ls -1 "$BASE"/out/*.out "$BASE"/out/fast/*.out \
        "$BASE"/cmd/*.sh "$BASE"/cmd/fast/*.sh \
        "$BASE"/cmd/*.rejected "$BASE"/cmd/fast/*.rejected \
        "$BASE"/cmd/*.cmd "$BASE"/cmd/*.sh.tmp \
        2>/dev/null |
  awk -F'/' '{
    n = $NF
    sub(/^\./, "", n)          # скрытые .NNN- временные файлы
    if (match(n, /^[0-9]+-/)) {
      v = substr(n, 1, RLENGTH-1) + 0
      if (v > max) max = v
    }
  } END { print max + 0 }'
}

(
  exec 8>"$lock" || exit 1
  # -w 5, а не -n: публикаторы могут прийти одновременно — выдача номера
  # обязана подождать своей очереди, а не ронять публикацию (урок selftest:
  # два bridge_put одного slug одновременно, оба обязаны получить номер).
  if ! flock -w 5 8; then
    echo "seq занят другим публикатором (wait 5c)" >&2
    exit 1
  fi
  last=$(cat "$counter" 2>/dev/null || true)
  case "$last" in
    ''|*[!0-9]*)
      last=$(derived_max)
      printf '%s\n' "$last" > "$counter"
      ;;
  esac
  printf '%s\n' $((last + 1))
  printf '%s\n' $((last + 1)) > "$counter"
)
