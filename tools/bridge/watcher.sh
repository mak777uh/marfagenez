#!/bin/bash
# tools/bridge/watcher.sh — v3.1 (CODE-2026-0021, BS-0+BS-1+BS-2+BS-3).
# Релей команд: Vibe -> WSL. Сначала ВСЕ короткие команды cmd/fast/*.sh,
# затем не более ОДНОЙ обычной из cmd/*.sh за цикл (long — фоновым воркером).
# Результат: out/fast/<имя>.out и out/<имя>.out. Квитанции: JSON в спуле.
#
# Что изменилось в v3.1 относительно v2 (фиксы №1-10, PLAN-MASTER-2026-12 §1.3):
#   1. Hot loop off-9p: пульс, лог и спул квитанций живут на tmpfs
#      ($HOT, по умолчанию /run/marf-bridge); на медленную 9p-шару остаётся
#      только очередь cmd/ и результаты out/. Зеркало пульса на 9p
#      ($BASE/watcher.alive) пишется не чаще раза в 30 с.
#   2. Воркеры long/fast под flock: long уходит в фон под отдельным замком
#      ланы, fast не ждёт за длинной командой. Дети закрывают fd 9 (`9>&-`),
#      чтобы фоновая команда не держала singleton-замок после смерти watcher'а
#      (класс P-017: мёртвый держатель flock блокировал старт).
#   3. Подъём по /proc/stat: btime при старте запоминается; если WSL-VM
#      перезапускалась (btime изменился) — watcher выходит с кодом 0,
#      супервизор поднимает чистый экземпляр без наследства старой машины.
#   4. $BASHPID вместо $$ там, где важен pid реального процесса (pid-файл,
#      имена .tmp, квитанции): в подоболочках $$ возвращает родителя.
#   5. sha256 команды считается ПОСЛЕ tr -d '\r' — квитанция заверяет ровно
#      тот текст, который исполнил bash.
#   6. timeout --kill-after для обеих лан: rc=124 -> outcome=timeout,
#      rc=137 -> outcome=timeout-killed; таймаут не смешивается с failed,
#      отсутствующий код — outcome=unknown (unknown != failed).
#   7. Квитанция JSON на каждую команду: {name, lane, published, started,
#      ended, exit, outcome, sha256} — основа метрики p50/p95 publish->start
#      (BS-0.2, checks/bridge_contract.py --latency).
#   8. Отказ при неудачном cd: именованный код 95 и строка в out, НИКАКИХ
#      `|| cd /` — команда с чужим cwd не исполняется под видом успешной.
#   9. .tmp+.ready везде: результаты out публикуются mv из .tmp (читатель
#      видит только полный файл); команда исполняется, только когда у неё
#      есть маркер <имя>.sh.ready (протокол двухфазной публикации, publisher
#      — tools/bridge_put.sh v3) ИЛИ (legacy) файл лежит дольше окна
#      стабильности — старые публикаторы маркер не ставят.
#  10. legacy-окно стабильности + WATCHER_STRICT_READY=1 после миграции всех
#      публикаторов: тогда команды без .ready не исполняются никогда.
#
# Защита от второго экземпляра — flock на файле блокировки (см. историю
# ниже). На живом мосту НЕ править: main применяет после приёмки.
#
# Патч CODE-2026-0001 (docs/CODER-TASK-0001-watcher-collision.md) сохранён:
#   * run_one при существующем out-файле НЕ удаляет команду молча:
#     SKIP-COLLISION в лог, команда в <name>.rejected, non-zero, тик
#     считает пропуски (skipped=N);
#   * WATCHER_ONCE=1 — один тик и выход (rc = число пропусков); в этом
#     режиме почтовые хуки отключены (герметичность приёмки на /tmp);
#   * WATCHER_BASE / WATCHER_HOT — переопределение баз для тестов;
#   * можно делать source: побочные эффекты только в main.

BASE="${WATCHER_BASE:-/mnt/c/111/wsl-bridge}"
HOT="${WATCHER_HOT:-/run/marf-bridge}"
REPO="${WATCHER_CWD:-/root/marfagenez}"
LOCK="$BASE/watcher.lock"

PULSE="$HOT/watcher.alive"          # горячий пульс (tmpfs, каждый тик)
PULSE_9P="$BASE/watcher.alive"      # зеркало пульса на 9p (не чаще 30 с)
PULSE_9P_INTERVAL="${WATCHER_PULSE_9P_INTERVAL:-30}"
LOG="$HOT/log/watcher.log"
SPOOL="$HOT/spool"

WATCHER_TIMEOUT_FAST="${WATCHER_TIMEOUT_FAST:-120}"
WATCHER_TIMEOUT_LONG="${WATCHER_TIMEOUT_LONG:-1800}"
WATCHER_KILL_AFTER="${WATCHER_KILL_AFTER:-10}"
WATCHER_LEGACY_WINDOW="${WATCHER_LEGACY_WINDOW:-5}"   # сек, legacy-окно стабильности
WATCHER_STRICT_READY="${WATCHER_STRICT_READY:-0}"     # 1 — только команды с .ready

log() { echo "$(date -Is) $*" | tee -a "$LOG"; }

btime() { awk '/^btime/ { print $2; exit }' /proc/stat 2>/dev/null; }

# next_seq <lane>   # lane: long | fast — следующий номер из состояния
# Сохранён из v2 для совместимости (источник истины — tools/bridge_seq.sh v3).
next_seq() {
  local lane="$1" dir="$BASE/out" max=0 n f
  [ "$lane" = fast ] && dir="$BASE/out/fast"
  for f in "$dir"/*.out "$BASE"/cmd/*.sh "$BASE"/cmd/fast/*.sh; do
    [ -e "$f" ] || continue
    n=$(basename "$f" | sed -n 's/^\.?\([0-9]\{1,\}\)-.*/\1/p')
    [ -n "$n" ] && [ "$n" -gt "$max" ] && max=$n
  done
  echo $((max + 1))
}

# Команда готова к исполнению: есть маркер .ready (протокол v3) или, в
# legacy-режиме, файл лежит дольше окна стабильности (публикаторы v2 маркер
# не ставят, но mv-публикация у них атомарна; окно страхует от чтения
# недописанного файла при прямых записях).
is_ready() {
  local f="$1" age
  [ -e "${f}.ready" ] && return 0
  [ "$WATCHER_STRICT_READY" = "1" ] && return 1
  age=$(( $(date +%s) - $(stat -c %Y "$f" 2>/dev/null || echo 0) ))
  [ "$age" -ge "$WATCHER_LEGACY_WINDOW" ]
}

write_receipt() {
  # write_receipt <lane> <name> <published> <started> <ended> <rc> <outcome> <sha>
  local lane="$1" name="$2" published="$3" started="$4" ended="$5" \
        rc="$6" outcome="$7" sha="$8" dir tmp pid
  pid=$BASHPID   # фиксируем ДО fork'ов: $BASHPID в redirect-целях внешних
                 # команд разворачивается в ребёнке (другой pid) — сироты .tmp
  dir="$SPOOL/$lane"
  [ -n "$rc" ] || rc=null
  tmp="$dir/.$name.json.tmp.$pid"
  printf '{"name":"%s","lane":"%s","published":%s,"started":%s,"ended":%s,"exit":%s,"outcome":"%s","sha256":"%s"}\n' \
    "$name" "$lane" "$published" "$started" "$ended" "$rc" "$outcome" "$sha" \
    > "$tmp" && mv -f "$tmp" "$dir/$name.json"
}

run_one() {
  # run_one <файл> <kind: long|fast>   — исполняет ОДНУ команду под замком ланы.
  local f="$1" kind="$2" name out label rc outcome published started ended sha tmo
  # pid фиксируем обычной переменной: $BASHPID в redirect-целях внешних команд
  # разворачивается в fork-нутом ребёнке — tmp-сироты и потеря вывода (урок v3.1).
  local pid
  pid=$BASHPID
  name=$(basename "$f" .sh)
  if [ "$kind" = fast ]; then
    out="$BASE/out/fast/$name.out"; label="fast/$name"; tmo="$WATCHER_TIMEOUT_FAST"
  else
    out="$BASE/out/$name.out"; label="$name"; tmo="$WATCHER_TIMEOUT_LONG"
  fi
  if [ -e "$out" ]; then
    # КОЛЛИЗИЯ НОМЕРА: громкий отказ вместо молчаливого rm -f (CODE-2026-0001).
    local mtime
    mtime=$(stat -c '%y' "$out" 2>/dev/null || date -r "$out" -Is 2>/dev/null || echo unknown)
    log "SKIP-COLLISION: $label (out уже есть от $mtime), файл оставлен как $name.rejected"
    mv -f "$f" "${f%.sh}.rejected" 2>/dev/null || true
    rm -f "${f}.ready" 2>/dev/null || true
    return 1
  fi
  # забираем команду: сначала маркер, потом контент (двухфазная публикация)
  rm -f "${f}.ready" 2>/dev/null || true
  published=$(stat -c %Y "$f" 2>/dev/null || echo 0)
  sha=$(tr -d '\r' < "$f" | sha256sum | cut -d' ' -f1)
  log "run: $label (pid $BASHPID)"
  started=$(date +%s)
  (
    # 9>&-: ребёнок НЕ держит singleton-замок (P-017); отказ cd — именованный.
    cd "$REPO" 2>/dev/null || {
      echo "WATCHER: отказ cd '$REPO' — команда не исполнялась в чужом cwd" >&2
      exit 95
    }
    timeout --kill-after="$WATCHER_KILL_AFTER" "$tmo" bash "$f"
  ) > "$out.tmp.$pid" 2>&1 9>&-
  rc=$?
  ended=$(date +%s)
  case "$rc" in
    0)   outcome="ok" ;;
    95)  outcome="cd-refused" ;;
    124) outcome="timeout" ;;
    137) outcome="timeout-killed" ;;
    "")  outcome="unknown" ;;
    *)   outcome="failed" ;;
  esac
  echo "[exit=$rc]" >> "$out.tmp.$pid"
  # результат публикуется атомарно: читатель видит только полный файл
  mv -f "$out.tmp.$pid" "$out"
  rm -f "$f"
  write_receipt "$kind" "$name" "$published" "$started" "$ended" "$rc" "$outcome" "$sha"
  log "done: $label exit=$rc outcome=$outcome sha256=$sha"
  return 0
}

run_fast() {
  # fast — синхронно в тике, под замком ланы (не ждёт за long).
  local f="$1" rc
  (
    exec 8>"$HOT/worker-fast.lock" || exit 75
    flock -n 8 || exit 75
    run_one "$f" fast
  ) 9>&-
  rc=$?
  [ "$rc" = 75 ] && log "SKIP-BUSY: fast/$f (замок ланы занят)"
  return "$rc"
}

long_worker() {
  # long — фоновый воркер под замком ланы: fast-полоса не ждёт.
  local f="$1"
  (
    exec 8>"$HOT/worker-long.lock" || exit 75
    flock -n 8 || exit 75
    run_one "$f" long
  ) 9>&- 8>"$HOT/worker-long.lock" &
  LONG_PID=$!
  log "worker long: pid $LONG_PID, $f"
}

tick() {
  local f skipped=0 busy=0
  date -Is > "$PULSE"
  # зеркало пульса на 9p — не чаще PULSE_9P_INTERVAL (hot loop off-9p)
  if [ "$(( $(date +%s) - ${PULSE9P_LAST:-0} ))" -ge "$PULSE_9P_INTERVAL" ]; then
    PULSE9P_LAST=$(date +%s)
    pid9p=$BASHPID
    date -Is > "$PULSE_9P.tmp.$pid9p" && mv -f "$PULSE_9P.tmp.$pid9p" "$PULSE_9P"
  fi
  # ПОДЪЁМ ПО /proc/stat: WSL-VM перезапускалась — выйти, супервизор поднимет
  # чистый экземпляр (наследие старой машины: stale-замки, чужие pids).
  if [ "$(btime)" != "$BOOT0" ]; then
    log "btime изменился ($BOOT0 -> $(btime)): WSL перезапускалась, выходим для чистого подъёма"
    exit 0
  fi
  # watcher.sh изменён на диске — перезапуск, чтобы bash крутил новый код
  # (урок 02.12: bash читает скрипт инкрементально и может жить в старой версии).
  local now_mtime
  now_mtime=$(stat -c %Y "$0" 2>/dev/null || echo 0)
  if [ "$now_mtime" -gt "$SELF_MTIME" ]; then
    log "watcher.sh изменён ($SELF_MTIME -> $now_mtime): перезапуск для загрузки нового кода"
    echo "$(date -Is) watcher.sh изменён, выходим для перезапуска" >> /var/log/watcher-reload.log 2>/dev/null || true
    exit 0
  fi
  for f in "$BASE"/cmd/fast/*.sh; do
    [ -e "$f" ] || continue
    is_ready "$f" || continue
    run_fast "$f" || skipped=$((skipped + 1))
  done
  # long: не стартовать новый воркер, пока предыдущий жив (одна long за цикл)
  if [ -n "${LONG_PID:-}" ] && kill -0 "$LONG_PID" 2>/dev/null; then
    busy=1
  else
    for f in "$BASE"/cmd/*.sh; do
      [ -e "$f" ] || continue
      is_ready "$f" || continue
      long_worker "$f"
      break
    done
  fi
  # ХУКИ ПОЧТЫ — перенос из живого watcher'а (строки 75 и 85) ДО деплоя
  # (PLAN-MASTER §1.3, блокер: без них deploy тихо убивает координацию).
  # В WATCHER_ONCE (тесты на /tmp) отключены намеренно.
  if [ "${WATCHER_ONCE:-0}" != "1" ]; then
    local now
    now=$(date +%s)
    if [ "$(( now - ${INBOX_LAST:-0} ))" -ge 60 ]; then
      INBOX_LAST=$now
      ( cd "$REPO" && timeout 20 python3 tools/inbox_sync.py --quiet ) >>/var/log/inbox-sync.log 2>&1 || true
      ( cd "$REPO" && timeout 60 python3 tools/main_inbox.py --write ) >>/var/log/main-inbox.log 2>&1 || true
    fi
  fi
  [ "${WATCHER_ONCE:-0}" = "1" ] && [ -n "${LONG_PID:-}" ] && wait "$LONG_PID"
  SKIPS=$skipped
  log "tick done: skipped=$SKIPS busy_long=$busy"
}

SKIPS=0

main() {
  mkdir -p "$BASE/cmd" "$BASE/cmd/fast" "$BASE/out" "$BASE/out/fast" \
           "$BASE/cmd/rejected" "$BASE/log" 2>/dev/null || \
  mkdir -p "$BASE/cmd" "$BASE/cmd/fast" "$BASE/out" "$BASE/out/fast" "$BASE/log"
  mkdir -p "$HOT/log" "$HOT/spool/long" "$HOT/spool/fast"
  exec 9>"$LOCK" || { echo "не открыть $LOCK"; exit 1; }
  if ! flock -n 9; then
    echo "$(date -Is) watcher уже работает (lock занят), выходим"
    exit 0
  fi
  echo "$BASHPID" > "$BASE/watcher.pid"
  BOOT0=$(btime)
  SELF_MTIME=$(stat -c %Y "$0" 2>/dev/null || echo 0)
  log "watcher v3.1 start, pid $BASHPID, base=$BASE, hot=$HOT, strict_ready=$WATCHER_STRICT_READY"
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
