#!/bin/bash
# tools/bridge_put.sh — атомарная публикация команды в очередь моста. v3.
# Использование: bridge_put.sh <long|fast> <slug> [файл-команды|-]
#   lane: long | fast; slug — имя без номера; контент — из файла или stdin.
# Номер выдаётся из состояния (tools/bridge_seq.sh v3 — счётчик из файла).
# Атомарность: пишем в соседний .tmp, вычищаем CR (tr -d '\r'), затем mv -n.
# Отказ (rc!=0), если номер уже занят (файл с таким именем существует).
#
# ФИКС MAIN (CODE-2026-0021): tmp="$cdir/.$slug.tmp.$$" — PID в имени tmp.
# В присланном v3 было `tmp=".$slug.tmp.$"` без PID: два публикатора одного
# slug писали в ОДИН tmp -> порча контента. Теперь у каждого публикатора свой
# tmp; публикация mv -n (без перезаписи) + проверка исчезновения tmp; при
# занятом номере — именованный отказ.
#
# Двухфазная публикация для watcher v3.1: после mv команды ставится маркер
# <имя>.sh.ready (тоже через .tmp+mv); watcher исполняет только маркированное
# (или лежащее дольше legacy-окна — старые публикаторы).
set -u

lane="${1:-}"; slug="${2:-}"; src="${3:--}"
case "$lane" in
  long|fast) ;;
  *) echo "usage: $(basename "$0") <long|fast> <slug> [file|-]" >&2; exit 2 ;;
esac
[ -n "$slug" ] || { echo "пустой slug" >&2; exit 2; }

BASE="${WATCHER_BASE:-/mnt/c/111/wsl-bridge}"
SEQ="$(dirname "$0")/bridge_seq.sh"

cmd_dir="$BASE/cmd"
[ "$lane" = fast ] && cmd_dir="$BASE/cmd/fast"
mkdir -p "$cmd_dir"

# slug: только безопасные символы, без слешей и точек-разделителей
slug=$(printf '%s' "$slug" | tr -c 'A-Za-z0-9._-' '-' | sed 's/^-*//; s/-*$//; s/^\.*//')
[ -n "$slug" ] || { echo "пустой slug после нормализации" >&2; exit 2; }

num=$("$SEQ" "$lane") || { echo "не удалось выдать номер" >&2; exit 1; }

name=$(printf '%03d-%s.sh' "$num" "$slug")
target="$cmd_dir/$name"
# ФИКС MAIN: PID реального процесса в имени tmp — два публикатора одного slug
# не делят tmp и не портят контент друг друга.
tmp="$cmd_dir/.$slug.tmp.$$"

# отказ, если номер/имя заняты
if [ -e "$target" ]; then
  echo "номер занят: $target" >&2; exit 1
fi

rm -f "$tmp"
trap 'rm -f "$tmp" "$tmp.lf"' EXIT

if [ "$src" = "-" ]; then
  cat > "$tmp"
else
  if [ ! -f "$src" ]; then echo "нет файла команды: $src" >&2; exit 2; fi
  cat -- "$src" > "$tmp"
fi
tr -d '\r' < "$tmp" > "$tmp.lf" && mv -f "$tmp.lf" "$tmp"

# повторная проверка прямо перед публикацией + атомарный mv БЕЗ перезаписи
if [ -e "$target" ]; then
  echo "номер занят: $target" >&2; exit 1
fi
mv -n "$tmp" "$target"
if [ -e "$tmp" ]; then
  # mv -n не перезаписал: номер перехвачен конкурентом между проверкой и mv
  echo "номер занят (гонка публикации): $target" >&2
  rm -f "$tmp"
  exit 1
fi
trap - EXIT

# маркер готовности для watcher v3.1 — последним шагом, тоже атомарно
ready="$target.ready"
printf '%s\n' "$(date -Is)" > "$cmd_dir/.$name.ready.tmp.$$" \
  && mv -f "$cmd_dir/.$name.ready.tmp.$$" "$ready"

printf '%s\n' "$target"
