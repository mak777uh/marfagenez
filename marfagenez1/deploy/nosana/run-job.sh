#!/usr/bin/env bash
# deploy/nosana/run-job.sh — единственная точка входа для батча на Nosana Grid.
#
# По умолчанию НИЧЕГО не тратит, никуда не постит и не логинится.
# Решение и обоснование — docs/agent/NOSANA-PLAN.md; правила остановки — §9 там же.
#
#   ./run-job.sh pins       проверить пины BLAS и версии в текущем окружении
#   ./run-job.sh build      собрать образ (контекст — корень репозитория)
#   ./run-job.sh estimate   цена батча по живому api.nosana.com/markets
#   ./run-job.sh validate   проверить job definition через API (нужен NOSANA_API_KEY)
#   ./run-job.sh post ...   поставить задачи в сеть. ТРАТИТ КРЕДИТЫ, нужен --spend.
#
# Переменные окружения:
#   IMAGE    тег образа (по умолчанию marfagenez-dq7:2026-12-05)
#   MARKET   slug рынка (по умолчанию самый дешёвый: nvidia-3060-community)
#   JOBS     сколько задач (по умолчанию 13, потолок 13)
#   TIMEOUT  секунды; credit-paid требует >= 3600
#   NOSANA_API_KEY   ключ владельца; в файлы не пишется, в лог не печатается
#   MARKETS_JSON     локальный снимок api.nosana.com/markets (для хостов без сети)
#
# Чего здесь нет и почему: ссылки-токена из письма. Приглашение активирует владелец
# руками в браузере; скрипт не должен уметь его прочитать.
set -uo pipefail

HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd) || exit 1
REPO_ROOT=$(cd -- "$HERE/../.." && pwd) || exit 1

IMAGE=${IMAGE:-marfagenez-dq7:2026-12-05}
MARKET=${MARKET:-nvidia-3060-community}
JOBS=${JOBS:-13}
TIMEOUT=${TIMEOUT:-3600}
API=${API:-https://api.nosana.com}
MAX_JOBS=13

PY=$(command -v python3 || command -v python || true)

die() { echo "ОТКАЗ: $*" >&2; exit 1; }
[ -n "$PY" ] || die "нет python3"
"$PY" -c "import sys" >/dev/null 2>&1 || die "python3 не запускается (на Windows это заглушка; запускать из WSL)"
"$PY" -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" || die "нужен python >= 3.8"
say() { printf '%s\n' "$*"; }

# ---------------------------------------------------------------- pins
# P-147: без пинов потоки BLAS зависят от окружения хоста, и числа не сравнимы.
# Проверяем не «переменные в моей оболочке», а поведение дочернего процесса с ними.
cmd_pins() {
    env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
        "$PY" - <<'PYPINS'
import os, sys
import numpy, scipy
print("python", sys.version.split()[0])
print("numpy ", numpy.__version__)
print("scipy ", scipy.__version__)
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    print(f"{k}={os.environ.get(k)}")
# локальные версии на 2026-12-05: 3.14.4 / 2.5.5 / 1.16.3 — см. Dockerfile
PYPINS
    say ""
    say "Ожидание (Dockerfile ARG): numpy 2.5.5, scipy 1.16.3."
    say "Если версия отличается — записать её в environment.json сдачи и НЕ называть"
    say "результат воспроизведением локального числа."
}

# ---------------------------------------------------------------- build
cmd_build() {
    command -v docker >/dev/null 2>&1 || die "docker не найден"
    say "docker build -f deploy/nosana/Dockerfile -t $IMAGE $REPO_ROOT"
    docker build -f "$HERE/Dockerfile" -t "$IMAGE" "$REPO_ROOT" || die "сборка не прошла"
    say ""
    say "Локальная проверка квитанции (ничего не тратит):"
    say "  docker run --rm -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 \\"
    say "    -e MKL_NUM_THREADS=1 $IMAGE 0.2 3.125e-05"
    say "Для post нужен публичный registry: image = docker.io/<логин>/$IMAGE,"
    say "  docker push docker.io/<логин>/$IMAGE   # это ещё одна регистрация, см. §7"
}

# ---------------------------------------------------------------- estimate
cmd_estimate() {
    if [ -n "${MARKETS_JSON:-}" ]; then
        [ -r "$MARKETS_JSON" ] || die "MARKETS_JSON=$MARKETS_JSON не читается"
        cp -- "$MARKETS_JSON" /tmp/nosana-markets.json || die "не скопировать $MARKETS_JSON"
        say "цены из файла: $MARKETS_JSON"
    else
        command -v curl >/dev/null 2>&1 || die "curl не найден"
        curl -sS -m 25 "$API/markets" -o /tmp/nosana-markets.json \
            || die "рынки не отдались (в этом WSL нет выхода в сеть — см. README)"
    fi
    "$PY" - "$MARKET" "$JOBS" "$TIMEOUT" <<'PYEST'
import json, sys
market_slug, jobs, timeout = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
data = json.load(open("/tmp/nosana-markets.json"))
rows = [m for m in data if m.get("usd_reward_per_hour")]
if not rows:
    raise SystemExit("в ответе нет рынков с ценой")
want = [m for m in data if m.get("slug") == market_slug]
if not want:
    raise SystemExit(f"рынка {market_slug!r} нет в списке")
print(f"{'рынок':26s} {'$/ч хосту':>9s} {'$/ч нам':>8s} {'часов на $70':>12s}")
def eff(m):
    return m["usd_reward_per_hour"] * 1.1     # network_fee_percentage = 10
for m in sorted([x for x in rows if x["slug"] != market_slug], key=eff)[:6] + want:
    e = eff(m)
    print(f"{m['slug']:26s} {m['usd_reward_per_hour']:9.4f} {e:8.5f} {70/e:12.1f}")
m = want[0]; e = eff(m)
hours_min = jobs * max(timeout, 3600) / 3600.0     # резерв по timeout
print()
print(f"батч: задач {jobs}, timeout {timeout} с, рынок {market_slug}")
print(f"резерв по timeout: {hours_min:.2f} GPU-ч = ${hours_min*e:.2f}")
print(f"если фактически наработаем 27.3 ч (13 самых длинных elapsed в дереве): ${27.3*e:.2f}")
print(f"весь грант $70 на этом рынке = {70/e:.0f} GPU-ч = {70/e/jobs:.1f} ч wall при {jobs} параллельно")
PYEST
    say ""
    say "Напоминание: списание идёт по факту, резерв — по timeout (learn.nosana.com/api/first-job.html)."
}

# ---------------------------------------------------------------- validate
cmd_validate() {
    [ -n "${NOSANA_API_KEY:-}" ] || die "нет NOSANA_API_KEY (ключ с правами jobs:write)"
    "$PY" -c 'import json,sys; json.load(open(sys.argv[1]))' "$HERE/job-definition.json" \
        || die "job-definition.json не парсится"
    say "JSON валиден локально. Проверка сервером не делает деньги:"
    curl -sS -m 30 -X POST "$API/deployments/validate" \
        -H "Authorization: Bearer $NOSANA_API_KEY" \
        -H "content-type: application/json" \
        --data @"$HERE/job-definition.json" | head -c 2000
    say ""
    say "Для post нужен IPFS-хеш этого определения (пин через @nosana/kit вручную)."
}

# ---------------------------------------------------------------- post
cmd_post() {
    local spend=0 ipfs=""
    while [ $# -gt 0 ]; do
        case "$1" in
            --spend) spend=1 ;;
            --ipfs) shift; ipfs=${1:-} ;;
            --ipfs=*) ipfs=${1#--ipfs=} ;;
            *) die "неизвестный аргумент: $1" ;;
        esac
        shift
    done
    [ "$spend" = 1 ] || die "post тратит кредиты; без флага --spend не запускаюсь"
    [ "$JOBS" -le "$MAX_JOBS" ] || die "JOBS=$JOBS больше потолка $MAX_JOBS (правила остановки §9)"
    [ "$TIMEOUT" -ge 3600 ] || die "TIMEOUT=$TIMEOUT: credit-paid задачи требуют >= 3600"
    [ -n "$ipfs" ] || die "нет --ipfs Qm... (определение пиннится вручную, см. cmd_validate)"
    [ -n "${NOSANA_API_KEY:-}" ] || die "нет NOSANA_API_KEY"

    # Один рынок, один адрес — берём из того же публичного каталога.
    local addr
    addr=$(curl -sS -m 25 "$API/markets" \
        | "$PY" -c 'import json,sys;d=json.load(sys.stdin);s=sys.argv[1];
print(next((m["address"] for m in d if m.get("slug")==s), ""))' "$MARKET")
    [ -n "$addr" ] || die "не нашёл address рынка $MARKET"

    mkdir -p "$HERE/receipts"
    local out="$HERE/receipts/$(date -u +%Y%m%dT%H%M%SZ).jsonl"
    say "постановка: $JOBS задач, рынок $MARKET ($addr), timeout $TIMEOUT, квитанции -> $out"
    local i code body
    for i in $(seq 1 "$JOBS"); do
        body=$(printf '{"ipfsHash":"%s","market":"%s","timeout":%s}' "$ipfs" "$addr" "$TIMEOUT")
        code=$(curl -sS -m 60 -o /tmp/nosana-post.json -w '%{http_code}' \
            -X POST "$API/jobs/list" \
            -H "Authorization: Bearer $NOSANA_API_KEY" \
            -H "content-type: application/json" \
            -H "Idempotency-Key: dq7-$(date -u +%Y%m%dT%H%M%S)-$i" \
            --data "$body")
        if [ "$code" != "200" ]; then
            say "задача $i: HTTP $code — останавливаюсь"
            head -c 500 /tmp/nosana-post.json; say ""
            say "уже поставленные: $(wc -l < "$out" 2>/dev/null || echo 0). Остановка по правилу §9."
            exit 1
        fi
        "$PY" - /tmp/nosana-post.json "$i" >> "$out" <<'PYPOST'
import json, sys
d = json.load(open(sys.argv[1]))
print(json.dumps({"n": int(sys.argv[2]), "job": d.get("job"),
                  "costUSD": (d.get("credits") or {}).get("costUSD"),
                  "creditsUsed": (d.get("credits") or {}).get("creditsUsed"),
                  "reservationId": (d.get("credits") or {}).get("reservationId")},
                 sort_keys=True, ensure_ascii=False))
PYPOST
        say "  задача $i -> $("$PY" -c 'import json,sys;print(json.loads(sys.argv[1]).get("job","?"))' "$(tail -1 "$out")")"
    done
    say "готово. Дальше: GET /jobs/{address} — состояние и сверка timeStart/timeEnd."
    say "Артефакты для статьи: job address, costUSD, receipt.json из контейнера."
}

usage() {
    sed -n '2,30p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

case "${1:-}" in
    pins)     cmd_pins ;;
    build)    cmd_build ;;
    estimate) cmd_estimate ;;
    validate) cmd_validate ;;
    post)     shift; cmd_post "$@" ;;
    ""|-h|--help|help) usage ;;
    *) die "неизвестная команда: $1 (см. --help)" ;;
esac
