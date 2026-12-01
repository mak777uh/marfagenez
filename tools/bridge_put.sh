#!/bin/bash
# tools/bridge_put.sh — атомарная публикация команды в очередь моста.
# Использование: bridge_put.sh <long|fast> <slug> [файл-команды|-]
#   lane: long | fast; slug — имя без номера; контент — из файла или stdin.
# Номер выдаётся из состояния (next_seq / tools/bridge_seq.sh).
# Атомарность: пишем в соседний .tmp, вычищаем CR (tr -d '\r'), затем mv.
# Отказ (rc!=0), если номер уже занят (файл с таким именем существует).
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
tmp="$cmd_dir/.$name.tmp.$$"

# отказ, если номер/имя заняты
if [ -e "$target" ]; then
  echo "номер занят: $target" >&2; exit 1
fi

rm -f "$tmp"
trap 'rm -f "$tmp"' EXIT

if [ "$src" = "-" ]; then
  cat > "$tmp"
else
  if [ ! -f "$src" ]; then echo "нет файла команды: $src" >&2; exit 2; fi
  cat -- "$src" > "$tmp"
fi
tr -d '\r' < "$tmp" > "$tmp.lf" && mv -f "$tmp.lf" "$tmp"

# повторная проверка прямо перед публикацией + атомарный mv
if [ -e "$target" ]; then
  echo "номер занят: $target" >&2; exit 1
fi
mv -f "$tmp" "$target"
trap - EXIT
printf '%s\n' "$target"
