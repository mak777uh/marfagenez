#!/usr/bin/env python3
"""lab/validators/sha_eol.py — одно правило сверки объявленного sha256 с файлом.

## Зачем отдельный модуль

09.12 (цикл 1137) pre-run gate заблокировал три принятых дизайна из-за хеша драйвера: объявленный
`3c41fb50…` — это те же байты с CRLF, а на диске `59567cf8…` — они же с LF. Причина не в дизайнах:
нормализация корпуса (`6e91682d`, CRLF->LF, 49 файлов) перевела замороженные драйверы на LF, а `R013` и
`G007` сравнивали хеш только с сырыми байтами.

Правило теперь одно и живёт здесь, чтобы следующая проверка целостности не открывала ту же ловушку заново.

## Что считается совпадением

Три дайджеста одних и тех же байтов: `raw` (как есть), `lf`, `crlf`. Совпадение с любым — совпадение;
в ответе называется, какой именно сработал, чтобы «legacy-CRLF» было видно, а не спрятано.

Прощаются **только** переводы строк: любая другая правка байта меняет все три дайджеста. Это держат
отрицательные контроли в `experiment_spec_check.py --selftest`.
"""
from __future__ import annotations

import hashlib
import pathlib


def digests(path: pathlib.Path) -> dict[str, str]:
    """Три sha256 файла: сырые байты, байты с LF и байты с CRLF. Пустой словарь, если файла нет."""
    try:
        data = path.read_bytes()
    except OSError:
        return {}
    lf = data.replace(b"\r\n", b"\n")
    return {
        "raw": hashlib.sha256(data).hexdigest(),
        "lf": hashlib.sha256(lf).hexdigest(),
        "crlf": hashlib.sha256(lf.replace(b"\n", b"\r\n")).hexdigest(),
    }


def match(path: pathlib.Path, declared: str | None) -> str:
    """`raw` / `lf` / `crlf` — совпало в таком виде; `mismatch` — не совпало; `missing` — нет файла."""
    if not declared:
        return "missing"
    found = digests(path)
    if not found:
        return "missing"
    return next((name for name, value in found.items() if value == declared), "mismatch")
