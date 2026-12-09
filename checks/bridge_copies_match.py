#!/usr/bin/env python3
"""Сверка копий watcher'а моста: живой экземпляр vs репозиторий.

Сравнение CRLF-нормализованное (живой файл на 9p может прийти с CRLF — это
не дрейф; байт-в-байт сравниваются нормализованные тексты). Квитанция —
lab/state/bridge-deploy.json, поле last_check (запись никогда не меняет rc).

Стороны selftest (--selftest, всё на временных файлах через переменные
окружения BRIDGE_LIVE_PATH / BRIDGE_REPO_PATH):
  1. green        — копии совпадают (одна CRLF, другая LF) -> GREEN;
  2. live-drift   — живой файл новее и отличается -> RED по имени;
  3. missing      — живого файла нет -> RED по имени;
  4. repo-drift   — репо-копия новее и отличается -> RED по имени.

Запуск: python3 checks/bridge_copies_match.py [--quiet]
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO_WATCHER = ROOT / "tools" / "bridge" / "watcher.sh"
LIVE_WATCHER = Path(os.environ.get("BRIDGE_LIVE_PATH", "/mnt/c/111/wsl-bridge/watcher.sh"))
RECEIPT = Path(os.environ.get("BRIDGE_DEPLOY_RECEIPT", str(ROOT / "lab/state/bridge-deploy.json")))


def normalize(data: bytes) -> bytes:
    """CRLF -> LF и одиночные CR -> LF: 9p-перенос строк не считается дрейфом."""
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def sha_norm(path: Path) -> str | None:
    try:
        return hashlib.sha256(normalize(path.read_bytes())).hexdigest()
    except OSError:
        return None


def record_check(status: str, detail: str, receipt: Path = RECEIPT) -> None:
    """Дописать last_check в квитанцию деплоя (не меняет rc проверки)."""
    try:
        doc: dict = {}
        if receipt.exists():
            doc = json.loads(receipt.read_text(encoding="utf-8"))
        doc["last_check"] = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "status": status,
            "detail": detail,
            "repo_sha256": sha_norm(REPO_WATCHER),
            "live_sha256": sha_norm(LIVE_WATCHER),
            "live_path": str(LIVE_WATCHER),
        }
        receipt.parent.mkdir(parents=True, exist_ok=True)
        tmp = receipt.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(receipt)
    except OSError as e:
        print(f"BRIDGE_DEPLOY_WARN: квитанция не записана: {e}", file=sys.stderr)


def compare() -> tuple[str, str]:
    """('green'|'live-drift'|'missing'|'repo-drift', detail).

    Дрейф именуется по СВЕЖЕЙ стороне: что изменили последним, то и дрейфует.
    """
    live = sha_norm(LIVE_WATCHER)
    if live is None:
        return "missing", f"живого watcher'а нет: {LIVE_WATCHER}"
    repo = sha_norm(REPO_WATCHER)
    if repo is None:
        return "repo-drift", f"репо-копии нет: {REPO_WATCHER}"
    if live == repo:
        return "green", f"копии совпадают (sha256 {repo[:12]}…, CRLF-нормализованно)"
    try:
        live_newer = LIVE_WATCHER.stat().st_mtime > REPO_WATCHER.stat().st_mtime
    except OSError:
        live_newer = True
    if live_newer:
        return "live-drift", (
            f"живой watcher изменён: live {live[:12]}… != repo {repo[:12]}… "
            f"({LIVE_WATCHER} vs {REPO_WATCHER})")
    return "repo-drift", (
        f"репо-копия изменена: repo {repo[:12]}… != live {live[:12]}… "
        f"({REPO_WATCHER} vs {LIVE_WATCHER})")


def main() -> int:
    args = sys.argv[1:]
    if "--selftest" in args:
        return selftest()
    status, detail = compare()
    # «Живого экземпляра нет» — это не провал сверки, а её невозможность: мост живёт на стороне
    # Windows, которой на хостед-раннере не существует. Раньше это красное было спрятано за
    # selftest (в preflight шёл только `--selftest`), то есть копии не сверялись никогда
    # (sceptic, цикл 1160). Теперь сверка в гейте есть, а её отсутствие названо кодом 3.
    if status == "missing":
        print(f"BRIDGE_COPIES_SKIP: {detail} — сверять не с чем")
        return 3
    print(f"{'GREEN' if status == 'green' else 'RED'}  bridge_copies_match [{status}]: {detail}")
    record_check(status, detail)
    return 0 if status == "green" else 1


def selftest() -> int:
    bad = 0
    tmp = Path(tempfile.mkdtemp(prefix="bridge-copies-"))
    print("# Сверка копий watcher'а: 4 стороны selftest")
    print()
    body = b"#!/bin/bash\necho x\n"

    def scenario(name: str, expect_green: bool, live_body: bytes | None,
                 repo_body: bytes | None, live_mtime: float | None,
                 repo_mtime: float | None) -> None:
        nonlocal bad
        live = tmp / f"{name}-live.sh"
        repo = tmp / f"{name}-repo.sh"
        old_live, old_repo = globals()["LIVE_WATCHER"], globals()["REPO_WATCHER"]
        try:
            if live_body is not None:
                live.write_bytes(live_body)
            if repo_body is not None:
                repo.write_bytes(repo_body)
            if live_mtime is not None:
                os.utime(live, (live_mtime, live_mtime))
            if repo_mtime is not None:
                os.utime(repo, (repo_mtime, repo_mtime))
            globals()["LIVE_WATCHER"], globals()["REPO_WATCHER"] = live, repo
            status, detail = compare()
            ok = (status == "green") == expect_green
            print(f"{'GREEN' if ok else 'RED'}  {name}: {status}: {detail}")
            if not ok:
                bad += 1
        finally:
            globals()["LIVE_WATCHER"], globals()["REPO_WATCHER"] = old_live, old_repo

    now = time.time()
    scenario("green-crlf-vs-lf", True,
             body.replace(b"\n", b"\r\n"), body, now, now)
    scenario("live-drift", False,
             body + "# посторонняя правка\n".encode("utf-8"), body, now + 10, now)
    scenario("missing", False,
             None, body, None, now)
    scenario("repo-drift", False,
             body, body + "# правка в репо\n".encode("utf-8"), now, now + 10)
    shutil.rmtree(tmp, ignore_errors=True)
    print()
    if bad:
        print(f"ИТОГ: RED — провалено сторон: {bad}")
        return 1
    print("ИТОГ: GREEN — green/live-drift/missing/repo-drift пойманы по имени")
    return 0


if __name__ == "__main__":
    sys.exit(main())
