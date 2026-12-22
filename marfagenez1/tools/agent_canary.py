#!/usr/bin/env python3
"""agent_canary.py -- канарейка целостности хода (P-201).

Зачем. В длинных строках и многострочных записях канала агента появляются случайные
юникод-глифы (`dq9_` -> `dq9_` с чужими кодпоинтами U+5F00 U+53D1 U+8005) и разрывы (`sys.argv` -> `sys,\\n.argv`). Класс
дефекта -- генерация, а не транспорт: те же глифы приходили через запись файла, которая
`wsl.exe` не проходит. Проверка дешёвая и ставится в начало длинного хода.

Как. Полезную нагрузку набирает **код**, а не модель: 809 байт печатаемого ASCII из seed
(10 строк по 80 символов, 9 переводов строки -- ровно 809 байт). `--write` пишет её в файл,
`--verify` читает и сверяет sha256. Вердикт `SAME` или `DIFF` с **первым** расхождением:
смещение, кодпоинт, имя символа. Красная канарейка -> ход дробится или сессия
перезапускается.

Метрика `canary_failures` пишется в `lab/perf-ledger.jsonl` (там же, где длительности
проверок гейта).

Запуск:
    python3 tools/agent_canary.py --write  --seed 1
    python3 tools/agent_canary.py --verify --seed 1
    python3 tools/agent_canary.py --selftest

Коды: 0 -- SAME (или успешная запись), 1 -- DIFF, 2 -- сбой прибора.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import pathlib
import sys
import time
import unicodedata

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_PATH = ROOT / "lab" / "state" / "canary.txt"
LEDGER = ROOT / "lab" / "perf-ledger.jsonl"
MASK = (1 << 64) - 1
MUL = 6364136223846793005
ADD = 1442695040888963407
LINES = 10
WIDTH = 80
SIZE = LINES * WIDTH + (LINES - 1)  # 809


def payload(seed: int) -> bytes:
    """Ровно SIZE байт печатаемого ASCII, детерминированно из seed."""
    state = (seed * 2862933555777941757 + 3037000493) & MASK
    out: list[str] = []
    for line in range(LINES):
        if line:
            out.append("\n")
        for _ in range(WIDTH):
            state = (state * MUL + ADD) & MASK
            out.append(chr(32 + (state >> 33) % 95))
    data = "".join(out).encode("ascii")
    if len(data) != SIZE:
        raise AssertionError("payload %d байт, ожидалось %d" % (len(data), SIZE))
    return data


def _char_at(data: bytes, offset: int) -> tuple[str, int, int]:
    """Символ, который покрывает байт offset: (текст, кодпоинт, байт в символе).

    Расхождение ищется побайтно, а сообщение обязано назвать **символ**: подложенный
    глиф U+5F00 -- это три байта UTF-8, и первый из них (0xE5) сам по себе не символ.
    Поэтому начало последовательности ищется назад по ведущим/продолжающим байтам.
    """
    if offset >= len(data):
        return "", -1, 0
    start = offset
    while start > 0 and start > offset - 3 and (data[start] & 0xC0) == 0x80:
        start -= 1
    try:
        ch = data[start:start + 4].decode("utf-8")[0]
    except (UnicodeDecodeError, IndexError):
        b = data[offset]
        return (chr(b) if 32 <= b <= 126 else ".", b, 1)
    return (ch, ord(ch), len(ch.encode("utf-8")))


def describe(data: bytes, offset: int) -> str:
    """Кодпоинт, имя символа и его длина в байтах на смещении offset."""
    if offset >= len(data):
        return "конец файла (смещение %d)" % offset
    ch, cp, width = _char_at(data, offset)
    try:
        name = unicodedata.name(ch)
    except ValueError:
        name = "--"
    return "U+%04X (%r, %s, байт: %d)" % (cp, ch, name, width)


def first_diff(expected: bytes, got: bytes) -> str:
    """Первое расхождение: смещение, ожидаемый и полученный символ."""
    limit = min(len(expected), len(got))
    for i in range(limit):
        if expected[i] != got[i]:
            line = expected[:i].count(0x0A) + 1
            col = i - (expected.rfind(b"\n", 0, i) + 1) + 1
            return ("смещение %d (строка %d, колонка %d): ожидалось %s, получено %s"
                    % (i, line, col, describe(expected, i), describe(got, i)))
    if len(got) < len(expected):
        return "обрезано: %d байт вместо %d (первое отсутствие на смещении %d)" % (
            len(got), len(expected), len(got))
    return "лишние байты: %d вместо %d (хвост начинается с %s)" % (
        len(got), len(expected), describe(got, len(expected)))


def record(label: str, failures: int, seconds: float, rc: int) -> None:
    """Строка метрики в леджер: canary_failures рядом с длительностями гейта."""
    try:
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        with LEDGER.open("a", encoding="utf-8") as f:
            f.write(json.dumps({
                "commit": _commit(),
                "label": label,
                "rc": rc,
                "seconds": round(seconds, 3),
                "section": "tool",
                "canary_failures": failures,
                "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            }, ensure_ascii=False) + "\n")
    except OSError:
        pass  # метрика не должна срывать проверку


def _commit() -> str:
    try:
        import subprocess
        return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True).stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def do_write(seed: int, path: pathlib.Path) -> int:
    data = payload(seed)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    print("CANARY_WRITE: %s, %d байт, sha256 %s"
          % (path, len(data), hashlib.sha256(data).hexdigest()))
    return 0


def do_verify(seed: int, path: pathlib.Path) -> int:
    if not path.is_file():
        print("CANARY_RED: нет %s -- сначала --write" % path)
        return 2
    expected = payload(seed)
    got = path.read_bytes()
    want_sha = hashlib.sha256(expected).hexdigest()
    got_sha = hashlib.sha256(got).hexdigest()
    if got == expected:
        print("CANARY_SAME: %d байт, sha256 %s" % (len(got), got_sha))
        return 0
    print("CANARY_DIFF: %s" % first_diff(expected, got))
    print("  ожидалось: %d байт, sha256 %s" % (len(expected), want_sha))
    print("  получено:  %d байт, sha256 %s" % (len(got), got_sha))
    return 1


def selftest() -> int:
    """Обе стороны: SAME на своём payload, DIFF на подложенном глифе и обрезке."""
    import tempfile
    bad: list[str] = []

    def case(cond: bool, name: str) -> None:
        if not cond:
            bad.append(name)

    case(len(payload(1)) == SIZE == 809, "payload ровно 809 байт")
    case(payload(1) == payload(1), "детерминизм: тот же seed -- те же байты")
    case(payload(1) != payload(2), "другой seed -- другие байты")
    case(all(32 <= b <= 126 or b == 0x0A for b in payload(7)), "только печатаемый ASCII и переводы строк")

    with tempfile.TemporaryDirectory() as td:
        p = pathlib.Path(td) / "canary.txt"
        case(do_write(1, p) == 0, "write rc=0")
        case(p.read_bytes() == payload(1), "файл равен payload")
        case(do_verify(1, p) == 0, "verify на своём файле -- SAME")
        case(do_verify(2, p) == 1, "verify с другим seed -- DIFF")

        raw = bytearray(p.read_bytes())
        raw[100:100] = "\u5f00".encode("utf-8")  # подложенный CJK-глиф U+5F00
        p.write_bytes(bytes(raw))
        ok = do_verify(1, p) == 1
        case(ok, "подложенный CJK -- DIFF")
        msg = first_diff(payload(1), p.read_bytes())
        case("U+5F00" in msg, "в DIFF назван кодпоинт подложенного глифа: " + msg)

        p.write_bytes(payload(1)[:-7])
        case(do_verify(1, p) == 1, "обрезанный файл -- DIFF")
        case("обрезано" in first_diff(payload(1), p.read_bytes()), "в DIFF названа обрезка")

        raw = bytearray(payload(1))
        raw[0] = ord(" ")
        p.write_bytes(bytes(raw))
        msg = first_diff(payload(1), bytes(raw))
        case("смещение 0" in msg, "первое расхождение названо смещением: " + msg)

        missing = pathlib.Path(td) / "absent.txt"
        case(do_verify(1, missing) == 2, "нет файла -- сбой прибора (rc=2), не SAME")

    if bad:
        print("SELFTEST FAIL:")
        for b in bad:
            print("  FAIL", b)
        return 1
    print("SELFTEST OK")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="канарейка целостности хода (P-201)")
    ap.add_argument("--write", action="store_true", help="сгенерировать payload и записать")
    ap.add_argument("--verify", action="store_true", help="сверить файл с payload из seed")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--path", default=str(DEFAULT_PATH))
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not (a.write or a.verify):
        ap.error("нужен --write, --verify или --selftest")
    started = time.monotonic()
    path = pathlib.Path(a.path)
    if a.write:
        rc = do_write(a.seed, path)
        record("agent_canary_write", 0, time.monotonic() - started, rc)
        return rc
    rc = do_verify(a.seed, path)
    record("agent_canary_verify", 1 if rc == 1 else 0, time.monotonic() - started, rc)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
