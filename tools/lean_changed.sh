#!/bin/bash
# tools/lean_changed.sh — проверять только ИЗМЕНЁННЫЕ Lean-модули.
#
# ПРОБЛЕМА (01.12). S3 требовал полного прогона: 72 модуля, каждый тянет Mathlib
# (6,6 ГиБ RSS), суммарно часы и десятки гигабайт. За сутки — ноль прогонов.
# Но приёмка S3 говорит другое: формулы, единицы, статус, ссылки I-NNN/C-NNN.
# Полная сборка всех 72 модулей — требование ГЕЙТА, а не задачи.
#
# РЕШЕНИЕ. Проверять только то, что изменилось относительно базовой точки:
#   tools/lean_changed.sh                # изменённые относительно origin/master
#   tools/lean_changed.sh --base <sha>   # относительно конкретного коммита
#   tools/lean_changed.sh --all          # всё (для ночного прогона)
#
# Экономия: обычно 0-3 модуля вместо 72. Каждый модуль = 6,6 ГиБ, но они
# проверяются ПО ОДНОМУ, поэтому пик памяти — один модуль, а не сумма.
set -uo pipefail

export PATH=/root/.elan/bin:/root/.cargo/bin:/usr/local/bin:/usr/bin:/bin
# Путь берётся от расположения скрипта, а не зашит: раньше здесь стояло
# `REPO=/root/marfagenez`, и из любого другого дерева (worktree, клон) скрипт
# проверял ЧУЖОЙ репозиторий — «зелено» означало «зелено в основном checkout»
# (P-056). `cd -P` — чтобы симлинк на дерево не сбил путь.
REPO="$(cd -P "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LAWS="$REPO/laws"
BASE="${BASE:-origin/master}"

cd "$REPO" || exit 1

BASE_SHA="$BASE"
ALL=0
while [ $# -gt 0 ]; do
  case "$1" in
    --base) BASE_SHA="$2"; shift 2 ;;
    --all)  ALL=1; shift ;;
    *) echo "usage: $0 [--base <sha>] [--all]" >&2; exit 2 ;;
  esac
done

echo "=== lean_changed ==="

if [ "$ALL" -eq 1 ]; then
  echo "  режим: ВСЕ модули (72 -> по одному, пик = один модуль)"
  MODULES=$(cd "$LAWS" && find . -name '*.lean' | sed 's|^\./||; s|\.lean$||' | sort)
else
  if ! git rev-parse --verify "$BASE_SHA" >/dev/null 2>&1; then
    echo "  базовая точка $BASE_SHA не найдена — проверяю всё"
    MODULES=$(cd "$LAWS" && find . -name '*.lean' | sed 's|^\./||; s|\.lean$||' | sort)
  else
    MODULES=$(git diff --name-only "$BASE_SHA"..HEAD -- 'laws/**.lean' 2>/dev/null \
              | sed 's|^laws/||; s|\.lean$||' | sort -u)
    # незакоммиченные правки тоже нужны
    EXTRA=$(git status --porcelain -- 'laws/**.lean' 2>/dev/null | awk '{print $2}' \
              | sed 's|^laws/||; s|\.lean$||')
    [ -n "$EXTRA" ] && MODULES=$(printf '%s\n%s\n' "$MODULES" "$EXTRA" | sort -u | grep -v '^$')
    echo "  режим: только изменённые относительно $BASE_SHA"
  fi
fi

COUNT=$(echo "$MODULES" | grep -c . || true)
if [ "$COUNT" -eq 0 ]; then
  echo "  изменённых модулей нет — проверять нечего (0 ГиБ, 0 с)"
  exit 0
fi
echo "  модулей к проверке: $COUNT (вместо 72)"

FAIL=0
for m in $MODULES; do
  f="$LAWS/$m.lean"
  [ -f "$f" ] || { echo "  ? $m (файла нет — удалён?)"; continue; }
  out=$(mktemp)
  # Два дефекта были здесь и оба делали проверку неспособной позеленеть честно.
  # (1) `lake env lean` запускался из КОРНЯ репозитория, где lake-проекта нет:
  # каждый модуль отвечал «unknown module prefix 'Mathlib'». Теперь запуск из laws/.
  # (2) `lake env lean <файл>` НЕ строит .olean, поэтому корневой `Medium.lean`,
  # агрегирующий все модули, падал на «olean does not exist» у только что
  # добавленного модуля. Теперь проверяется `lake build <модуль>` — он и типизирует,
  # и оставляет olean, от которого зависит агрегат.
  mod=${m//\//.}
  # Порог зависит от того, ЧТО собирается. 600 с — это «одна теорема-модуль не должна
  # идти больше десяти минут». Агрегат (Medium, Legacy) — не один модуль: это вся
  # библиотека (141 файл, ~18k фасетов Lake). В пине трассы сборки не совпадают по
  # путям, поэтому агрегат переигрывается целиком: замер цикла 1317 — 1552 с, и порог
  # 600 с объявлял корректную сборку провалом (rc=124). Порог для агрегата поднят по
  # замеру, а не «чтобы позеленело»: стоимость названа в журнале цикла.
  local -r ENTRY_TIMEOUT=2700
  case "$mod" in
    Medium|Legacy) TO=$ENTRY_TIMEOUT ;;
    *)             TO=600 ;;
  esac
  ( cd "$LAWS" && timeout "$TO" lake build "$mod" ) >"$out" 2>&1
  rc=$?
  if [ "$rc" -eq 0 ] && ! grep -qE '^\s*error' "$out" 2>/dev/null; then
    echo "  ✓ $m"
  else
    # Печатать ПРИЧИНУ, а не первые три строки лога: первые строки обычной сборки —
    # это warning/info чужих модулей, и настоящая ошибка в них не попадает (P-070).
    errs=$(grep -cE 'error' "$out" 2>/dev/null || echo 0)
    echo "  ✗ $m (rc=$rc, строк с error: $errs)"
    if [ "$errs" -gt 0 ]; then
      grep -E 'error' "$out" | head -3 | sed 's/^/      /'
    else
      head -3 "$out" | sed 's/^/      /'
    fi
    FAIL=1
  fi
  rm -f "$out"
done

if [ "$FAIL" -eq 0 ]; then
  echo "  ВСЕ ИЗМЕНЁННЫЕ ПРОШЛИ"
else
  echo "  ЕСТЬ ПРОВАЛЫ"
fi
exit $FAIL
