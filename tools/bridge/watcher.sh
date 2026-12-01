#!/bin/bash
# Релей команд: Vibe -> WSL (приоритетная версия).
# Опрашивает очередь каждую 1 с. Сначала ВСЕ короткие команды cmd/fast/*.sh,
# затем не более ОДНОЙ обычной из cmd/*.sh за цикл.
# Результат: out/fast/<имя>.out и out/<имя>.out. Пульс: watcher.alive.
#
# Защита от второго экземпляра — flock на файле блокировки.
# Почему не pid-файл: 2026-12-01 наблюдался цикл перезапусков каждые 34-36 с.
# Причины были две:
#   1) проверка `kill -0 $(cat pid)` принимала ЧУЖОЙ процесс за watcher (номера
#      pid переиспользуются после перезапуска WSL);
#   2) проверка по cmdline принимала watcher САМ СЕБЯ — pid в файле совпадал
#      с $$ читающего процесса, скрипт выходил с кодом 0, systemd поднимал заново.
# flock решает обе: блокировку держит ядро и только реально живой процесс;
# он же не может взять её дважды, поэтому дубли невозможны.
#
# Патч CODE-2026-0001 (см. docs/CODER-TASK-0001-watcher-collision.md):
#   * run_one при уже существующем out-файле НЕ удаляет команду молча:
#     пишет SKIP-COLLISION в log/watcher.log, переименовывает команду в
#     <name>.rejected, возвращает non-zero; тик считает пропуски (skipped=N);
#   * next_seq <lane> — следующий номер из состояния (out/ + cmd/), +1;
#   * WATCHER_ONCE=1 — прогнать один тик и выйти (для тестов), rc=число пропусков;
#   * WATCHER_BASE=... — переопределить BASE (для тестов на /tmp); по умолчанию
#     путь НЕ меняется: /mnt/c/111/wsl-bridge;
#   * можно делать source для юнит-тестов: побочные эффекты только в main.
# На живом мосту НЕ править: main применяет патч отдельно после приёмки.

BASE="${WATCHER_BASE:-/mnt/c/111/wsl-bridge}"
LOCK="$BASE/watcher.lock"

log() { echo "$(date -Is) $*" | tee -a "$BASE/log/watcher.log"; }

# next_seq <lane>   # lane: long | fast — следующий номер из состояния
next_seq() {
  local lane="$1" dir="$BASE/out" max=0 n f
  [ "$lane" = fast ] && dir="$BASE/out/fast"
  # учитываем и уже исполненные, и ещё лежащие в очереди
  for f in "$dir"/*.out "$BASE"/cmd/*.sh "$BASE"/cmd/fast/*.sh; do
    [ -e "$f" ] || continue
    n=$(basename "$f" | sed -n 's/^\.\?\([0-9]\{1,\}\)-.*/\1/p')
    [ -n "$n" ] && [ "$n" -gt "$max" ] && max=$n
  done
  echo $((max + 1))
}

run_one() {
  local f="$1" kind="$2" name out label mtime
  name=$(basename "$f" .sh)
  if [ "$kind" = fast ]; then
    out="$BASE/out/fast/$name.out"; label="fast/$name"
  else
    out="$BASE/out/$name.out"; label="$name"
  fi
  if [ -e "$out" ]; then
    # КОЛЛИЗИЯ НОМЕРА: громкий отказ вместо молчаливого rm -f.
    mtime=$(stat -c '%y' "$out" 2>/dev/null || date -r "$out" -Is 2>/dev/null || echo unknown)
    log "SKIP-COLLISION: $label (out уже есть от $mtime), файл оставлен как $name.rejected"
    mv -f "$f" "${f%.sh}.rejected" 2>/dev/null || true
    return 1
  fi
  log "run: $label"
  (
    cd /root/marfagenez 2>/dev/null || cd /
    bash "$f"
  ) > "$out" 2>&1
  echo "[exit=$?]" >> "$out"
  rm -f "$f"
  log "done: $label"
  return 0
}

tick() {
  local f skipped=0
  date -Is > "$BASE/watcher.alive"
  for f in "$BASE"/cmd/fast/*.sh; do
    [ -e "$f" ] || continue
    run_one "$f" fast || skipped=$((skipped + 1))
  done
  for f in "$BASE"/cmd/*.sh; do
    [ -e "$f" ] || continue
    run_one "$f" long || skipped=$((skipped + 1))
    break
  done
  SKIPS=$skipped
  log "tick done: skipped=$SKIPS"
}

SKIPS=0

main() {
  mkdir -p "$BASE/cmd" "$BASE/cmd/fast" "$BASE/out" "$BASE/out/fast" "$BASE/log" "$BASE/cmd/rejected" 2>/dev/null ||     mkdir -p "$BASE/cmd" "$BASE/cmd/fast" "$BASE/out" "$BASE/out/fast" "$BASE/log"
  exec 9>"$LOCK" || { echo "не открыть $LOCK"; exit 1; }
  if ! flock -n 9; then
    echo "$(date -Is) watcher уже работает (lock занят), выходим"
    exit 0
  fi
  echo $$ > "$BASE/watcher.pid"
  log "watcher start (priority), pid $$, интервал 1 с, lock=$LOCK"
  if [ "${WATCHER_ONCE:-0}" = "1" ]; then
    tick
    exit "$SKIPS"
  fi
  while true; do
    tick
    sleep 1
  done
}

# побочные эффекты (flock/pid/log/цикл) — только при прямом запуске, не при source
if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  main "$@"
fi
