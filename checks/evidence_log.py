#!/usr/bin/env python3
"""checks/evidence_log.py — доказательство прогона лежит данными, а не текстом в /tmp.

## Зачем

Аудит по правилам GRACE 7 (цикл 1228) назвал второй разрыв: реестр законов перепрогоняет
приборы и сверяет строки, но результат живёт в выводе гейта и исчезает вместе с машиной.
Проверить «а что было месяц назад» нельзя, а значит «зелено» — утверждение о прошлом.

## Два режима

    python3 checks/evidence_log.py --record   # запустить приборы и дописать JSONL
    python3 checks/evidence_log.py            # сверить журнал с реестром (дешёво)
    python3 checks/evidence_log.py --selftest

`--record` пишет одну строку на закон: `seq`, `at`, `cycle`, `law`, `cmd`, `expect`, `ok`,
`missing`. Запись не отменяет перепрогон — она его фиксирует.

`--check` (режим гейта) не запускает приборы, а требует:

1. `seq` строго возрастает — журнал монотонен и дописывается, а не переписывается;
2. у каждого закона с `verify` есть запись, и ПОСЛЕДНЯЯ — с `ok: true`;
3. `cmd` и `expect` последней записи совпадают с реестром — иначе доказательство снято для
   другой команды или других строк, и это не доказательство;
4. `cycle` последней записи не старше последнего замера самого закона (`cycles`) — доказательство
   не отстало от того, что в законе изменили.

## Границы

Проверяется согласие журнала с реестром и свежесть, а не истинность чисел: истинность держит
сам перепрогон. Журнал дописывается гейтом, квитанция на него не берётся (как и на
`lab/perf-ledger.jsonl`): его правит прибор, а не человек.
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
REGISTRY = REPO / "lab/laws-from-literature.json"
LOG = REPO / "lab/evidence-log.jsonl"


def laws_with_verify(registry: dict) -> list[dict]:
    return [law for law in registry.get("laws", []) if law.get("verify")]


def read_log(path: pathlib.Path) -> list[dict]:
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        out.append(json.loads(line))
    return out


def record(registry: dict, path: pathlib.Path) -> int:
    rows = read_log(path)
    seq = max((r.get("seq", 0) for r in rows), default=0)
    cycle = registry.get("updated_in_cycle")
    failed = 0
    fresh: list[str] = []
    # Потолок времени — свойство ПРИБОРА, а не записи закона: closed_raf_organization упомянут
    # в двух законах (L-RAF-5 и L-RAF-6), и точечный таймаут у одного из них не спасал второй —
    # запись 484 цикла 1260 упала по 600 с, хотя строки-свидетели прибор печатает (проверено
    # прогоном: CLOSURE_UNION_STRATIFIED, CLOSURE_UNION_LONG и «с контуром» на месте).
    # Поэтому берётся максимум по всем законам, ссылающимся на ту же команду.
    timeout_by_cmd: dict[str, int] = {}
    for law in laws_with_verify(registry):
        v = law.get("verify") or {}
        cmd_key = (v.get("cmd") or "").strip()
        timeout_by_cmd[cmd_key] = max(
            timeout_by_cmd.get(cmd_key, 0), int(v.get("timeout") or 600)
        )
    for law in laws_with_verify(registry):
        verify = law["verify"]
        cmd = verify.get("cmd") or ""
        expect = verify.get("expect") or []
        # Потолок времени — свойство прибора, а не общая константа: closed_raf_organization
        # идёт ~19 минут, и жёсткие 600 с превращали «прибор медленный» в «закон не
        # подтверждён» (запись 294 цикла 1252: все три ожидаемые строки на месте, а запись
        # провалена). Теперь закон может задать `verify.timeout`, по умолчанию 600.
        timeout_s = timeout_by_cmd.get(cmd.strip(), int(verify.get("timeout") or 600))
        try:
            proc = subprocess.run(cmd, cwd=str(REPO), shell=True, capture_output=True,
                                  text=True, timeout=timeout_s)
            out, rc = proc.stdout, proc.returncode
        except subprocess.TimeoutExpired:
            out, rc = f"команда не уложилась в {timeout_s} с", 1
        except (OSError, subprocess.SubprocessError) as exc:
            out, rc = f"команда не выполнилась: {exc}", 1
        missing = [needle for needle in expect if needle not in out]
        ok = rc == 0 and not missing
        if not ok:
            failed += 1
        seq += 1
        fresh.append(json.dumps({
            "seq": seq,
            "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "cycle": cycle,
            "law": law.get("id"),
            "cmd": cmd,
            "expect": expect,
            "ok": ok,
            "missing": missing,
        }, ensure_ascii=False))
    with path.open("a", encoding="utf-8") as fh:
        for line in fresh:
            fh.write(line + chr(10))
    print(f"EVIDENCE_RECORDED: записей {len(fresh)}, провалов {failed}")
    return 0 if failed == 0 else 1


def check(registry: dict, path: pathlib.Path) -> list[str]:
    problems: list[str] = []
    rows = read_log(path)
    if not rows:
        return ["журнала доказательств нет: ни одной записи"]
    last_seq = None
    for row in rows:
        seq = row.get("seq")
        if not isinstance(seq, int):
            problems.append(f"запись без целого seq: {row}")
            continue
        if last_seq is not None and seq <= last_seq:
            problems.append(f"seq не растёт: {last_seq} → {seq}")
        last_seq = seq
    for law in laws_with_verify(registry):
        tag = law.get("id")
        mine = [r for r in rows if r.get("law") == tag]
        if not mine:
            problems.append(f"{tag}: нет записи доказательства")
            continue
        last = mine[-1]
        verify = law["verify"]
        if not last.get("ok"):
            problems.append(f"{tag}: последняя запись — провал ({last.get('missing')})")
        if last.get("cmd") != (verify.get("cmd") or ""):
            problems.append(f"{tag}: доказательство снято для другой команды")
        if last.get("expect") != (verify.get("expect") or []):
            problems.append(f"{tag}: доказательство снято для других ожидаемых строк")
        own = [c for c in (law.get("cycles") or []) if isinstance(c, int)]
        if own and isinstance(last.get("cycle"), int) and last["cycle"] < max(own):
            problems.append(
                f"{tag}: запись цикла {last['cycle']} старше последнего замера закона ({max(own)})"
            )
    return problems


def selftest() -> int:
    import tempfile
    registry = {"updated_in_cycle": 7, "laws": [{"id": "L-T-1", "cycles": [5], "verify": {"cmd": "echo go", "expect": ["go"]}}]}
    good = {"seq": 1, "cycle": 7, "law": "L-T-1", "cmd": "echo go", "expect": ["go"], "ok": True}
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "log.jsonl"
        def put(rows) -> list[str]:
            path.write_text(chr(10).join(json.dumps(r, ensure_ascii=False) for r in rows) + chr(10), encoding="utf-8")
            return check(registry, path)
        if put([good]):
            print("SELFTEST FAIL: правильная запись не принята")
            return 1
        cases = {
            "провал в записи": [dict(good, ok=False)],
            "другая команда": [dict(good, cmd="echo other")],
            "другие строки": [dict(good, expect=["no"])],
            "отставший цикл": [dict(good, cycle=4)],
            "seq назад": [good, dict(good, seq=1)],
        }
        for name, rows in cases.items():
            if not put(rows):
                print(f"SELFTEST FAIL: {name} не покраснел")
                return 1
        if not put([dict(good, law="L-OTHER")]):
            print("SELFTEST FAIL: пропавший закон не покраснел")
            return 1
        print("SELFTEST: 6 ok, 0 bad")
    return 0


def take_record_lock() -> object | None:
    """Исключительный замок на запись журнала.

    Зачем (цикл 1238): два одновременных `--record` читают журнал, оба видят один и тот же максимум `seq`
    и дописывают один и тот же блок номеров — монотонность ломается, и гейт краснеет по вине гонки, а не
    по существу. Замок превращает это в отказ с понятным сообщением: писать журнал может один процесс.
    """
    import fcntl

    lock_path = pathlib.Path(__file__).resolve().parents[1] / "lab/state/locks/evidence-log.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(lock_path, "w", encoding="utf-8")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    if args.record:
        lock = take_record_lock()
        if lock is None:
            print("EVIDENCE_RECORD_BUSY: другой --record уже пишет журнал "
                  "(замок lab/state/locks/evidence-log.lock)")
            return 1
        try:
            return record(registry, LOG)
        finally:
            lock.close()
    problems = check(registry, LOG)
    if problems:
        print("EVIDENCE_LOG_RED:")
        for line in problems:
            print(f"  {line}")
        return 1
    print(f"EVIDENCE_LOG_GREEN: записей {len(read_log(LOG))}, законов {len(laws_with_verify(registry))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
