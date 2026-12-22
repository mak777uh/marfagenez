#!/bin/sh
# 10-canon-guard.sh — коммит в канон-ветку только из канона и только осознанно.
#
# P-133 / P-139 / M-133 (задача X5). За сутки 11 коммитов легли прямо в
# insurance/F-016 из сессий агентов мимо ветки (ca4e1880, 778f0635, ee5d3f34,
# 077b5fff, 8389d16f, 24b52b17, 9ef68f5e): общий чекаут один, HEAD под агентом
# переключается, и `git commit` пишет в текущую ветку. Правило §18 п.6 было
# записано и повторено в задании — и всё равно нарушалось, потому что проверка
# ручная. Этот файл и есть автоматическая проверка.
#
# Атрибуция по автору невозможна (P-139): git-идентичность в среде общая,
# два разных агента дают две разные подписи, часть агентов — чужую. Надёжный
# признак не автор и не имя, а toplevel рабочего дерева плюс ветка. Отсюда:
#
#   ветка != insurance/F-016                              -> 0, не наше дело;
#   ветка = insurance/F-016, toplevel = канон-чекаут        -> только MAIN_COMMIT=1;
#   ветка = insurance/F-016, toplevel = любой другой        -> отказ всегда.
#
# Третья строка — это и есть «из /root/wt/* в канон нельзя никогда»:
# MAIN_COMMIT=1 внутри worktree не пропуск, а признак перепутанной ветки
# (в worktree должна быть своя vibe/<задача>, канон сливает main).
#
# Коммиты не на канон-ветку не трогаем намеренно: работа агента в своей ветке
# в worktree — штатный путь, и хук не имеет права её останавливать. Коммит в
# detached HEAD тоже пропускается: он не двигает insurance/F-016 (rebase,
# cherry-pick), а значение имеет только ветка-цель.
#
# Переопределения (selftest и другая раскладка каталогов):
#   CANON_GUARD_ROOT    — канонический чекаут        (по умолчанию /root/marfagenez)
#   CANON_GUARD_BRANCH  — канон-ветка                (по умолчанию insurance/F-016)
#   CANON_GUARD_WT_ROOT — каталог worktree агентов   (по умолчанию /root/wt)
#
# Коды: 0 — коммит разрешён, 1 — отказ (git отменяет коммит), 2 — сломан selftest.
# Проверка: sh .githooks/pre-commit.d/10-canon-guard.sh --selftest
set -u

CANON_GUARD_ROOT=${CANON_GUARD_ROOT:-/root/marfagenez}
CANON_GUARD_BRANCH=${CANON_GUARD_BRANCH:-insurance/F-016}
CANON_GUARD_WT_ROOT=${CANON_GUARD_WT_ROOT:-/root/wt}

# Физический путь: /root/wt/x и симлинк на него должны сравниваться как одно.
phys() {
  if [ -d "$1" ]; then
    ( cd "$1" 2>/dev/null && pwd -P ) || printf '%s\n' "$1"
  else
    printf '%s\n' "$1"
  fi
}

# Кто коммитит. Печатается ровно то, что известно (P-139: подпись общая,
# поэтому это справка, а не улика), плюс uid — чтобы отчёт был воспроизводим.
identity() {
  gname=$(git config user.name 2>/dev/null || true)
  gmail=$(git config user.email 2>/dev/null || true)
  osuser=$(id -un 2>/dev/null || whoami 2>/dev/null || echo '?')
  if [ -n "$gname$gmail" ]; then
    printf '%s <%s>, uid %s\n' "${gname:-?}" "${gmail:-?}" "$osuser"
  else
    printf 'git-идентичность не задана, uid %s\n' "$osuser"
  fi
}

# ── selftest ────────────────────────────────────────────────────────────────
# Чистая временная репа: канон-чекаут + worktree. Проверяются обе стороны —
# отказ там, где должен быть отказ, и проход там, где работа штатная.
selftest() {
  st_tmp=$(mktemp -d "${TMPDIR:-/tmp}/canon-guard-selftest.XXXXXX") || {
    echo "selftest: mktemp не сработал" >&2
    return 2
  }
  st_canon="$st_tmp/canon"
  st_wtroot="$st_tmp/wt"
  st_self_dir=$(cd "$(dirname "$0")" && pwd -P)
  st_self="$st_self_dir/$(basename "$0")"
  st_bad=0
  st_total=0
  st_req_total=0

  mkdir -p "$st_canon" "$st_wtroot" || { rm -rf "$st_tmp"; return 2; }

  if ! (
    cd "$st_canon" &&
    git init -q -b trunk . &&
    git config user.name "canon-guard selftest" &&
    git config user.email "selftest@example.invalid" &&
    git config commit.gpgsign false &&
    git config core.hooksPath .git/hooks &&
    printf 'seed\n' > seed.txt &&
    git add seed.txt &&
    git commit -qm seed &&
    git branch "$CANON_GUARD_BRANCH" &&
    git worktree add -q "$st_wtroot/agent" "$CANON_GUARD_BRANCH"
  ); then
    echo "selftest: не удалось приготовить временную репу в $st_tmp" >&2
    rm -rf "$st_tmp"
    return 2
  fi

  # st_case <label> <cwd> <MAIN_COMMIT|-> <ожидаемый rc> <required 1|0>
  st_case() {
    st_label=$1
    st_cwd=$2
    st_var=$3
    st_want=$4
    st_req=$5
    st_total=$((st_total + 1))
    if [ "$st_req" = 1 ]; then st_req_total=$((st_req_total + 1)); fi
    st_out="$st_tmp/out.$st_total"
    (
      cd "$st_cwd" || exit 97
      CANON_GUARD_ROOT="$st_canon"
      CANON_GUARD_BRANCH="$CANON_GUARD_BRANCH"
      CANON_GUARD_WT_ROOT="$st_wtroot"
      export CANON_GUARD_ROOT CANON_GUARD_BRANCH CANON_GUARD_WT_ROOT
      if [ "$st_var" = "-" ]; then
        unset MAIN_COMMIT
      else
        MAIN_COMMIT="$st_var"
        export MAIN_COMMIT
      fi
      sh "$st_self"
    ) >"$st_out" 2>&1
    st_rc=$?
    st_why=""
    if [ "$st_rc" != "$st_want" ]; then
      st_why="rc=$st_rc, ожидался $st_want"
    elif [ "$st_want" = 0 ] && [ -s "$st_out" ]; then
      st_why="rc=0, но хук что-то напечатал (на проходе он молчит)"
    elif [ "$st_want" != 0 ] && ! grep -q "ОТКАЗ canon-guard" "$st_out" 2>/dev/null; then
      st_why="rc=$st_rc без текста ОТКАЗ canon-guard"
    fi
    if [ -z "$st_why" ]; then
      printf '  OK   %-52s rc=%s\n' "$st_label" "$st_rc"
    else
      st_bad=$((st_bad + 1))
      printf '  ПРОВАЛ %-50s %s\n' "$st_label" "$st_why"
      sed 's/^/       | /' "$st_out"
    fi
  }

  echo "canon-guard selftest: репа $st_tmp"
  echo "  канон-чекаут: $st_canon (ветка trunk)"
  echo "  канон-ветка:  $CANON_GUARD_BRANCH"
  echo "  worktree:     $st_wtroot/agent"
  echo ""

  # Кейс 2 (обязательный): из worktree в канон нельзя ни при каком значении.
  st_case "K2 worktree, MAIN_COMMIT не задан" "$st_wtroot/agent" - 1 1
  st_case "K2 worktree, MAIN_COMMIT=1" "$st_wtroot/agent" 1 1 1
  st_case "K2 worktree, MAIN_COMMIT=0" "$st_wtroot/agent" 0 1 0

  # Освобождаем канон-ветку и берём её в канон-чекауте.
  if ! (
    cd "$st_canon" &&
    git worktree remove --force "$st_wtroot/agent" &&
    git switch -q "$CANON_GUARD_BRANCH"
  ); then
    echo "selftest: не удалось перевести канон-чекаут на $CANON_GUARD_BRANCH" >&2
    rm -rf "$st_tmp"
    return 2
  fi

  # Кейс 1 и 3 (обязательные): канон без переменной — отказ, с MAIN_COMMIT=1 — проход.
  st_case "K1 канон, MAIN_COMMIT не задан" "$st_canon" - 1 1
  st_case "K1 канон, MAIN_COMMIT=0" "$st_canon" 0 1 0
  st_case "K3 канон, MAIN_COMMIT=1" "$st_canon" 1 0 1

  # Вне кейсов: штатная работа не должна задеваться (иначе хук не примут).
  if ! ( cd "$st_canon" && git switch -q trunk && git branch -q vibe/selftest &&
         git worktree add -q "$st_wtroot/agent2" vibe/selftest ); then
    echo "selftest: не удалось приготовить штатный worktree" >&2
    rm -rf "$st_tmp"
    return 2
  fi
  st_case "E1 worktree со своей веткой vibe/selftest" "$st_wtroot/agent2" - 0 0
  st_case "E1 worktree со своей веткой, MAIN_COMMIT=1" "$st_wtroot/agent2" 1 0 0
  st_case "E2 канон-чекаут на ветке trunk" "$st_canon" - 0 0

  echo ""
  if [ "$st_bad" -eq 0 ]; then
    echo "SELFTEST OK: $st_total/$st_total проверок, обязательных $st_req_total/$st_req_total (K1, K2, K3)."
    rm -rf "$st_tmp"
    return 0
  fi
  echo "SELFTEST ПРОВАЛЕН: $st_bad из $st_total проверок; временная репа оставлена: $st_tmp"
  return 1
}

if [ "${1:-}" = "--selftest" ]; then
  selftest
  exit $?
fi

# ── решение ─────────────────────────────────────────────────────────────────
# Не git-дерево — проверять нечего (хук вызывается git, так что это защита от
# запуска руками, а не путь обхода).
if ! st_top=$(git rev-parse --show-toplevel 2>/dev/null); then
  echo "canon-guard: это не git-дерево, проверять нечего — коммита здесь нет." >&2
  exit 0
fi
st_top=$(phys "$st_top")
st_canon=$(phys "$CANON_GUARD_ROOT")

# Не канон-ветка — не наше дело: агент в своей ветке коммитит штатно.
st_branch=$(git symbolic-ref --quiet --short HEAD 2>/dev/null || true)
if [ "$st_branch" != "$CANON_GUARD_BRANCH" ]; then
  exit 0
fi

st_who=$(identity)

# Кейс «канон-чекаут»: только осознанный коммит main.
if [ "$st_top" = "$st_canon" ]; then
  if [ "${MAIN_COMMIT:-0}" = "1" ]; then
    exit 0
  fi
  cat >&2 <<EOF

ОТКАЗ canon-guard: коммит прямо в канон-ветку $CANON_GUARD_BRANCH без MAIN_COMMIT=1.

  кто:          $st_who
  где:          $st_top (ветка $st_branch)
  канон-чекаут: $st_canon

Коммит в канон — осознанное действие main, а не побочный эффект работы агента.
За сутки в эту ветку мимо работы легли 11 коммитов (P-133), поэтому проверка
теперь машинная: подпись в среде общая (P-139), и различить агента иначе нельзя.

Что делать:
  * агент: работа идёт в своей ветке, а не в канон:
        git switch -c vibe/<задача>
        git commit -m "..."
    канон сливает main (git merge --no-ff), а не агент коммитом поверх;
  * если это действительно main и коммит в канон осознан:
        MAIN_COMMIT=1 git commit ...

EOF
  exit 1
fi

# Кейс «любой другой toplevel»: worktree агента или чужой чекаут канон-ветки.
st_kind="worktree агента"
case "$st_top" in
  "$(phys "$CANON_GUARD_WT_ROOT")"|"$(phys "$CANON_GUARD_WT_ROOT")"/*) ;;
  *) st_kind="чекаут вне канона" ;;
esac

cat >&2 <<EOF

ОТКАЗ canon-guard: коммит в канон-ветку $CANON_GUARD_BRANCH из $st_kind.

  кто:          $st_who
  где:          $st_top (ветка $st_branch)
  канон-чекаут: $st_canon
  откуда нельзя: $CANON_GUARD_WT_ROOT

Из worktree и из любого чекаута вне канона в канон-ветку нельзя НИКОГДА:
MAIN_COMMIT=1 здесь не пропуск, а признак того, что ветка перепутана — в
worktree должна быть своя ветка. Коммит в канон двигает общую ветку мимо
слияния, и его потом никто не проверял (P-139: признак — toplevel и ветка,
потому что подпись общая).

Что делать:
  1) своя ветка в этом worktree:
        git switch -c vibe/<задача>
  2) коммит в неё:
        git commit -m "..."
  3) сдачу сливает main в канон; из worktree в $CANON_GUARD_BRANCH не коммитят.
     Если ветка уже перепутана, вернись на свою:
        git switch vibe/<задача>

EOF
exit 1
