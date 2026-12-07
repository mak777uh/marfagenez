#!/bin/bash
# tools/bridge/deploy.sh — перенос watcher.sh v3.1 из репо на живой мост.
# (CODE-2026-0021; PLAN-MASTER §1.3: «деплой только main».)
#
# Запускается ТОЛЬКО main:
#   * из канон-чекаута репо (/root/marfagenez или его канон-воркри),
#   * после зелёного preflight (bash run.sh preflight),
#   * в окне без идущего гейта (скрипт сам проверяет pgrep run.sh),
#   * с явным подтверждением: WATCHER_DEPLOY_CONFIRM=1.
# Без подтверждения скрипт только печатает план и уходит с rc=2.
#
# Порядок: bash -n репо-копии -> selftest сверщика копий -> инсталляция
# (.tmp+mv, CRLF не создаём) -> сверка копий GREEN -> чистка сирот очереди
# (cmd/*.cmd, cmd/*.sh.tmp — мусор неатомарных публикаций) -> квитанция
# lab/state/bridge-deploy.json.
#
# Сам перезапуск сервиса — не здесь: watcher v3.1 перезапускается сам
# (self-mtime чек тика), супервизор systemd поднимает новый код.
set -u

REPO="$(cd "$(dirname "$0")/../.." && pwd)"
SRC="$REPO/tools/bridge/watcher.sh"
LIVE="${BRIDGE_LIVE_PATH:-/mnt/c/111/wsl-bridge/watcher.sh}"
LIVE_DIR="$(dirname "$LIVE")"
CHECK="$REPO/checks/bridge_copies_match.py"
RECEIPT="${BRIDGE_DEPLOY_RECEIPT:-$REPO/lab/state/bridge-deploy.json}"

die() { echo "DEPLOY-REFUSAL: $*" >&2; exit 1; }

sha256_lf() { tr -d '\r' < "$1" | sha256sum | cut -d' ' -f1; }

write_receipt() {
  # write_receipt <event> <detail-json-строка>
  python3 - "$RECEIPT" "$1" "$2" <<'PY'
import json, sys
from datetime import datetime, timezone
receipt, event, detail = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
doc = {}
try:
    doc = json.load(open(receipt, encoding="utf-8"))
except FileNotFoundError:
    pass
except json.JSONDecodeError:
    print("DEPLOY-WARN: квитанция битая, перезаписываю", file=sys.stderr)
doc.setdefault("deploys", []).append({"ts": datetime.now(timezone.utc).isoformat(), **detail})
doc["last_event"] = event
tmp = receipt + ".tmp"
json.dump(doc, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
open(tmp, "a", encoding="utf-8").write("\n")
import os
os.replace(tmp, receipt)
PY
}

plan() {
  echo "План деплоя моста v3.1:"
  echo "  источник : $SRC"
  echo "  приёмник : $LIVE"
  echo "  квитанция: $RECEIPT"
  if [ -e "$LIVE" ]; then
    echo "  было     : $(sha256_lf "$LIVE")"
  else
    echo "  было     : (файла нет)"
  fi
  echo "  станет   : $(sha256_lf "$SRC")"
}

clean_orphans() {
  # Сироты неатомарных публикаций: *.cmd (1057/1058) и *.sh.tmp (1351-1416),
  # плюс .ready-маркеры, чья команда уже ушла. Список удаляемого — в лог.
  local removed=0 f
  for f in "$LIVE_DIR"/cmd/*.cmd "$LIVE_DIR"/cmd/*.sh.tmp \
           "$LIVE_DIR"/cmd/fast/*.cmd "$LIVE_DIR"/cmd/fast/*.sh.tmp; do
    [ -e "$f" ] || continue
    echo "orphan: $f"
    rm -f -- "$f"
    removed=$((removed + 1))
  done
  for f in "$LIVE_DIR"/cmd/*.sh.ready "$LIVE_DIR"/cmd/fast/*.sh.ready; do
    [ -e "$f" ] || continue
    [ -e "${f%.ready}" ] && continue
    echo "orphan-ready: $f"
    rm -f -- "$f"
    removed=$((removed + 1))
  done
  echo "сирот вычищено: $removed"
  echo "$removed"
}

[ -f "$SRC" ] || die "нет репо-копии: $SRC"
bash -n "$SRC" || die "репо-копия не проходит bash -n"

if [ "${1:-}" = "--clean-orphans" ]; then
  [ "${WATCHER_DEPLOY_CONFIRM:-0}" = "1" ] || die "чистка сирот в живой очереди — только с WATCHER_DEPLOY_CONFIRM=1"
  n=$(clean_orphans)
  write_receipt "clean-orphans" "{\"removed\": $n}"
  exit 0
fi

plan

if [ "${WATCHER_DEPLOY_CONFIRM:-0}" != "1" ]; then
  echo
  echo "DEPLOY-REFUSAL: без WATCHER_DEPLOY_CONFIRM=1 — только план (деплой делает main)"
  exit 2
fi

# окно без идущего гейта: чужой run.sh в процессе — стоп
if pgrep -f "bash run\.sh" >/dev/null 2>&1; then
  die "идёт гейт (pgrep run.sh) — деплой в окне без гейта"
fi

# selftest сверщика копий обязан быть зелёным ДО инсталляции
if ! python3 "$CHECK" --selftest >/dev/null 2>&1; then
  die "selftest checks/bridge_copies_match.py красный"
fi

before=""
[ -e "$LIVE" ] && before=$(sha256_lf "$LIVE")

# инсталляция: .tmp + mv, байт-в-байт из репо (LF; CRLF на 9p не создаём)
tmp="$LIVE_DIR/.watcher.sh.tmp.$$"
tr -d '\r' < "$SRC" > "$tmp" || { rm -f "$tmp"; die "не записать tmp на $LIVE_DIR"; }
chmod 755 "$tmp"
mv -f "$tmp" "$LIVE" || { rm -f "$tmp"; die "mv не прошёл: $LIVE"; }

# пост-проверка: копии совпадают (CRLF-нормализованно)
if ! python3 "$CHECK" --quiet >/dev/null 2>&1; then
  write_receipt "deploy-failed" "{\"before\": \"$before\", \"after\": \"$(sha256_lf "$LIVE" 2>/dev/null || echo none)\", \"reason\": \"post-check red\"}"
  die "после инсталляции копии НЕ совпадают — смотри checks/bridge_copies_match.py"
fi

after=$(sha256_lf "$LIVE")
write_receipt "deploy" "{\"before\": \"${before:-none}\", \"after\": \"$after\", \"source\": \"$SRC\", \"live\": \"$LIVE\"}"
echo "DEPLOY-OK: watcher v3.1 на мосту, sha256 $after"
echo "Дальше (вручную, main): watcher перезапустится сам (self-mtime чек тика);"
echo "после миграции публикаторов — WATCHER_STRICT_READY=1 в окружении сервиса."
