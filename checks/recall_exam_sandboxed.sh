#!/usr/bin/env bash
# checks/recall_exam_sandboxed.sh - P-9: recall-экзамен в одноразовом worktree.
#
# Зачем: checks/gate_recall_exam.py мутирует файлы рабочего дерева и уже оставил
# мутацию core/src/organ.rs (<= 0.0 -> <= NEG_INFINITY), задокументировано в
# docs/agent/GATE-RECALL.md. Маркер+восстановление в самом чеке есть, но
# прерывание (poweroff/kill -9) между мутацией и восстановлением всё равно
# портит живое дерево, а параллельная работа агента блокируется на время экзамена.
#
# Решение без правки существующего чека: копия HEAD в отдельном git worktree,
# экзамен идёт там, живое дерево не трогается вообще. С --write отчёт
# docs/agent/GATE-RECALL.md копируется обратно только если он не изменён локально.
#
# Запуск:
#   bash checks/recall_exam_sandboxed.sh              # матрица, без записи
#   bash checks/recall_exam_sandboxed.sh --write      # + GATE-RECALL.md из прогона
#   bash checks/recall_exam_sandboxed.sh --selftest   # проверка песочницы на фейке
#
# rc: 0 зелёный; 1 экзамен красный; 2 ошибка песочницы; 3 отчёт не скопирован
#     (локальные правки GATE-RECALL.md); 4 живое дерево изменилось (не должно).
set -uo pipefail

ROOT=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "FAIL: не git-репозиторий" >&2; exit 2; }
cd "$ROOT" || exit 2
EXAM="checks/gate_recall_exam.py"
[ -f "$EXAM" ] || { echo "FAIL: нет $EXAM" >&2; exit 2; }

if [ "${1:-}" = "--selftest" ]; then
  tmp=$(mktemp -d /tmp/recall-selftest.XXXXXX) || exit 2
  trap 'rm -rf "$tmp"' EXIT
  git init -q "$tmp/repo" || exit 2
  mkdir -p "$tmp/repo/checks" "$tmp/repo/docs/agent"
  cat > "$tmp/repo/checks/gate_recall_exam.py" <<'PY'
import pathlib, sys
root = pathlib.Path(__file__).resolve().parents[1]
t = root / "core.txt"
t.write_text("MUTATED\n", encoding="utf-8")
if "--write" in sys.argv:
    (root / "docs/agent/GATE-RECALL.md").write_text("report\n", encoding="utf-8")
print("fake exam ran in", root)
PY
  echo "clean" > "$tmp/repo/core.txt"
  echo "old" > "$tmp/repo/docs/agent/GATE-RECALL.md"
  git -C "$tmp/repo" add -A
  git -C "$tmp/repo" -c user.name=t -c user.email=t@t commit -qm init
  before=$(cat "$tmp/repo/core.txt")
  ( cd "$tmp/repo" && bash "$ROOT/checks/recall_exam_sandboxed.sh" --write >/dev/null 2>&1 )
  rc=$?
  after=$(cat "$tmp/repo/core.txt")
  if [ "$before" != "$after" ]; then echo "selftest FAIL: живое дерево изменено" >&2; exit 1; fi
  if [ "$rc" -ne 0 ]; then echo "selftest FAIL: rc=$rc" >&2; exit 1; fi
  if [ "$(cat "$tmp/repo/docs/agent/GATE-RECALL.md")" != "report" ]; then
    echo "selftest FAIL: отчёт не скопирован" >&2; exit 1
  fi
  echo "selftest OK: экзамен мутировал только свою копию, отчёт скопирован"
  exit 0
fi

git worktree prune >/dev/null 2>&1 || true
wt=$(mktemp -d "${TMPDIR:-/tmp}/marfagenez-recall.XXXXXX") || exit 2
cleanup() {
  cd "$ROOT" 2>/dev/null || true
  git worktree remove --force "$wt" >/dev/null 2>&1 || rm -rf "$wt"
}
trap cleanup EXIT INT TERM

git worktree add --detach "$wt" HEAD >/dev/null 2>&1 || {
  echo "FAIL: git worktree add $wt" >&2; exit 2; }
echo "recall: песочница $wt @ $(git rev-parse --short HEAD)"

( cd "$wt" && python3 "$EXAM" "$@" )
rc=$?

write=0
for a in "$@"; do [ "$a" = "--write" ] && write=1; done
if [ "$write" = 1 ] && [ "$rc" -eq 0 ]; then
  if [ -n "$(git status --porcelain -- docs/agent/GATE-RECALL.md)" ]; then
    echo "FAIL: docs/agent/GATE-RECALL.md изменён локально — не перезаписываю" >&2
    rc=3
  else
    cp "$wt/docs/agent/GATE-RECALL.md" "$ROOT/docs/agent/GATE-RECALL.md"
    echo "recall: отчёт скопирован в docs/agent/GATE-RECALL.md (проверь git diff)"
  fi
fi

dirty=$(git status --porcelain -- core/src 2>/dev/null)
if [ -n "$dirty" ]; then
  echo "FAIL: живое дерево изменено после экзамена:" >&2
  echo "$dirty" >&2
  rc=4
fi
exit "$rc"