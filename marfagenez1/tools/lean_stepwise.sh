#!/bin/bash
# tools/lean_stepwise.sh — проверка Lean ПО МОДУЛЮ, с чекпойнтом и продолжением.
#
# ПРОБЛЕМА (01.12). S3-formulas потратила 18 попыток за сутки, ноль прогонов.
# Причина не в науке: прогон проверял 63 модуля В ОДНОМ процессе. Каждый модуль,
# импортирующий Medium.Bridge (47 из 62), тянет Mathlib; память суммируется до 6+ ГиБ,
# а один сбой (перезапуск WSL, OOM, таймаут) обнуляет ВСЮ работу. Дистрибутив умирал
# каждые 1-10 минут — окна на 2-3 часа не было ни разу.
#
# РЕШЕНИЕ. Проверять модуль за модулем:
#   * память ОДНОГО модуля вместо суммы всех;
#   * результат пишется сразу после модуля;
#   * повторный запуск продолжает с первого непроверенного;
#   * любой сбой стоит один модуль, не весь прогон.
# Работает в любом окне — 10 секунд или 3 часа: прогресс не теряется.
#
# Использование:
#   tools/lean_stepwise.sh start     # начать или продолжить
#   tools/lean_stepwise.sh status    # сколько проверено
#   tools/lean_stepwise.sh reset     # сбросить чекпойнт
#
# Переменные: PER_MODULE_TIMEOUT (10 мин), MAX_PER_RUN (6 модулей за запуск).
# Состояние: /var/tmp/marfagene-lean-step/{done,failed}/<module>, run.log
set -uo pipefail

# PATH ЯВНО (01.12): lake живёт в /root/.elan/bin и НЕ в PATH по умолчанию.
# Без этого `lake env lean` падает "No such file or directory", а прогон выглядит
# как "упал от неизвестной причины" — именно так сгорели 18 попыток S3.
export PATH=/root/.elan/bin:/root/.cargo/bin:/usr/local/bin:/usr/bin:/bin
REPO=/root/marfagenez
LAWS="$REPO/laws"
STATE=/var/tmp/marfagene-lean-step
DONE="$STATE/done"; FAILED="$STATE/failed"; LOG="$STATE/run.log"
PER_MODULE_TIMEOUT="${PER_MODULE_TIMEOUT:-600}"
MAX_PER_RUN="${MAX_PER_RUN:-6}"

mkdir -p "$DONE" "$FAILED"
log() { echo "$(date -Is) $*" | tee -a "$LOG"; }
key() { echo "$1" | tr '/' '_'; }

module_list() {
  ( cd "$LAWS" 2>/dev/null && find . -name '*.lean' | sed 's|^\./||; s|\.lean$||' | sort )
}

cmd_status() {
  local total done_n failed_n
  total=$(module_list | wc -l)
  done_n=$(find "$DONE" -type f 2>/dev/null | wc -l)
  failed_n=$(find "$FAILED" -type f 2>/dev/null | wc -l)
  echo "=== lean_stepwise: $done_n/$total проверено, провалено $failed_n, осталось $(( total - done_n - failed_n )) ==="
  if [ "$failed_n" -gt 0 ]; then
    echo "  провалы:"
    for f in "$FAILED"/*; do
      [ -f "$f" ] || continue
      echo "    $(basename "$f") — $(head -1 "$f" | cut -c1-100)"
    done | head -10
  fi
}

cmd_reset() {
  rm -rf "$DONE" "$FAILED"; mkdir -p "$DONE" "$FAILED"; : > "$LOG"
  log "reset"; echo "чекпойнт сброшен"
}

cmd_start() {
  [ -d "$LAWS" ] || { echo "нет $LAWS" >&2; exit 1; }
  local n=0 m k out rc
  cd "$LAWS" || exit 1
  while IFS= read -r m; do
    [ -z "$m" ] && continue
    k=$(key "$m")
    [ -f "$DONE/$k" ] && continue
    [ -f "$FAILED/$k" ] && continue
    if [ "$n" -ge "$MAX_PER_RUN" ]; then
      log "лимит $MAX_PER_RUN модулей за запуск — стоп (продолжи командой start)"
      break
    fi
    n=$((n+1))
    log "проверяю $m"
    out=$(mktemp)
    # КЛЮЧЕВОЕ: по ОДНОМУ модулю. Память одного вместо суммы всех.
    timeout "$PER_MODULE_TIMEOUT" lake env lean "$LAWS/$m.lean" >"$out" 2>&1
    rc=$?
    if [ "$rc" -eq 0 ]; then
      if grep -qE '^\s*error' "$out" 2>/dev/null; then
        echo "$(date -Is) FAIL: $(head -2 "$out" | tr '\n' ' ')" > "$FAILED/$k"
        log "  ✗ $m (ошибки в выводе)"
      else
        echo "$(date -Is) OK" > "$DONE/$k"
        log "  ✓ $m"
      fi
    else
      echo "$(date -Is) rc=$rc: $(head -2 "$out" | tr '\n' ' ' | cut -c1-200)" > "$FAILED/$k"
      log "  ✗ $m (rc=$rc)"
    fi
    rm -f "$out"
  done < <(module_list)
  cmd_status
}

case "${1:-status}" in
  start)  cmd_start ;;
  status) cmd_status ;;
  reset)  cmd_reset ;;
  *) echo "usage: $0 {start|status|reset}" >&2; exit 2 ;;
esac
