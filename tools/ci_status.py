#!/usr/bin/env python3
"""ci_status.py — что говорит hosted-гейт на GitHub, без `gh` и без токена.

Зачем прибор. `docs/agent/MAIN-BOARD.md` M-124 («hosted-гейт красный и не проверяет
ничего», импакт 5) висел со статусом «ждёт-владельца» не из-за неясной задачи, а
из-за отсутствия инструмента: на боксе нет `gh`, а `gh run view --log-failed` был
единственным названным способом узнать причину. При этом репозиторий публичный, а
значит прогоны и шаги читаются публичным API GitHub **без авторизации**.

Что даёт:

  * `ci_status.py` — последние прогоны: коммит, статус, вывод, и для упавших —
    какие ИМЕННО шаги упали (по имени, а не «failure»);
  * `ci_status.py --sha <sha>` — то же для конкретного коммита (проверка своего пуша);
  * `ci_status.py --wait <sha>` — ждать завершения до 30 минут, затем напечатать итог;
  * `ci_status.py --expect-green <sha>` — код возврата 0 только если прогон зелёный;
    иначе 1 (красный) или 3 (не дождались). Так проверку можно ставить в скрипты.

Границы, которые прибор не размывает:

  * он читает **чужой** ответ и ничего не доказывает про локальное дерево; локальные
    гейты — `run.sh preflight`/`run.sh all`;
  * публичный API отдаёт не больше 60 запросов в час без токена — прибор делает один
    запрос на прогон и не крутит их в цикле;
  * статус `cancelled` — не «зелено» и не «красно»: прогон отменён новым пушем
    (группа concurrency), и вердикта по нему нет. Прибор печатает это отдельно.

Usage:
    python3 tools/ci_status.py
    python3 tools/ci_status.py --sha e9afe941
    python3 tools/ci_status.py --expect-green e9afe941
    python3 tools/ci_status.py --wait e9afe941
"""
from __future__ import annotations

import argparse
import http.client
import json
import sys
import time
import urllib.error
import urllib.request

OWNER = "mak777uh"
REPO = "marfagenez"
API = f"https://api.github.com/repos/{OWNER}/{REPO}"


RETRIES = 4


def api(path: str) -> dict:
    """Запрос к публичному API с повторами.

    Прибор падал не на логике, а на канале: `http.client.IncompleteRead` —
    сервер закрыл соединение посреди тела ответа, и `--wait` умирал, хотя прогон
    жив (цикл 971, ожидание `7c0642c4`). Обрыв канала — не вердикт: повторяем с
    нарастающей паузой, а после исчерпания попыток говорим ЧТО случилось, а не
    бросаем трейсбек.
    """
    request = urllib.request.Request(f"{API}{path}", headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "marfagenez-ci-status",
    })
    last: Exception | None = None
    for attempt in range(RETRIES):
        try:
            with urllib.request.urlopen(request, timeout=40) as response:
                return json.loads(response.read().decode("utf-8"))
        except (http.client.IncompleteRead, urllib.error.URLError, TimeoutError, OSError) as error:
            last = error
            if attempt + 1 < RETRIES:
                time.sleep(2 * (attempt + 1))
        except json.JSONDecodeError as error:
            last = error
            if attempt + 1 < RETRIES:
                time.sleep(2 * (attempt + 1))
    raise SystemExit(f"ci_status: канал к api.github.com не отдал ответ за {RETRIES} попыток: {last!r}")


def run_of_sha(sha: str) -> dict | None:
    runs = api("/actions/runs?per_page=30").get("workflow_runs", [])
    exact = [r for r in runs if r.get("head_sha", "").startswith(sha)]
    return exact[0] if exact else None


def failed_steps(run_id: int) -> list[tuple[str, list[str]]]:
    jobs = api(f"/actions/runs/{run_id}/jobs").get("jobs", [])
    out = []
    for job in jobs:
        bad = [s.get("name", "?") for s in job.get("steps", []) if s.get("conclusion") == "failure"]
        if bad or job.get("conclusion") == "failure":
            out.append((job.get("name", "?"), bad))
    return out


def describe(run: dict) -> str:
    return (f"{run['head_sha'][:8]} {run.get('status'):9s} {str(run.get('conclusion')):9s} "
            f"{run.get('created_at')}  {run.get('name')}")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sha", help="только этот коммит")
    parser.add_argument("--wait", metavar="SHA", help="ждать завершения прогона этого коммита")
    parser.add_argument("--expect-green", metavar="SHA", help="rc=0 только для зелёного прогона")
    parser.add_argument("--timeout", type=int, default=1800, help="сколько ждать, секунд (по умолчанию 1800)")
    args = parser.parse_args(argv)

    waiting_for = args.wait or args.expect_green
    if waiting_for:
        deadline = time.time() + args.timeout
        run = None
        while time.time() < deadline:
            run = run_of_sha(waiting_for)
            if run and run.get("status") == "completed":
                break
            time.sleep(30)
            print(".", end="", file=sys.stderr, flush=True)
        print(file=sys.stderr)
        if not run:
            print(f"CI: прогона для {waiting_for} не найдено (пуш не доехал или API-лимит)")
            return 3
        if run.get("status") != "completed":
            print(f"CI: {describe(run)} — не дождались за {args.timeout} с")
            return 3
        print(f"CI: {describe(run)}")
        if run.get("conclusion") != "success":
            for job, steps in failed_steps(run["id"]):
                print(f"  красный шаг: {job}: {', '.join(steps) if steps else '—'}")
        if args.expect_green:
            return 0 if run.get("conclusion") == "success" else 1
        return 0

    runs = api("/actions/runs?per_page=10").get("workflow_runs", [])
    if args.sha:
        runs = [r for r in runs if r.get("head_sha", "").startswith(args.sha)]
        if not runs:
            print(f"CI: прогона для {args.sha} нет в последних десяти")
            return 3
    print("последние прогоны (публичный API, без токена):")
    for run in runs:
        print("  " + describe(run))
        if run.get("conclusion") == "failure":
            for job, steps in failed_steps(run["id"]):
                print(f"    красный шаг: {job}: {', '.join(steps) if steps else '—'}")
        elif run.get("conclusion") == "cancelled":
            print("    отменён новым пушем — вердикта нет (группа concurrency)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
